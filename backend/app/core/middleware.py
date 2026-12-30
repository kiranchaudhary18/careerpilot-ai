"""Security headers, correlation ID logging, and configurable rate-limiting middleware."""

import time
from uuid import uuid4

from fastapi import Request
from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware

from app.core.config import get_settings
from app.core.observability import emit_access_log, metrics, monotonic_ms, request_id_ctx
from app.core.rate_limiter import get_rate_limiter
from app.core.security import decode_access_token

_EXPENSIVE_PATH_FRAGMENTS = (
    "/analyze",
    "/re-analyze",
    "/assistant/chat",
    "/assistant/chat/stream",
    "/knowledge/ask",
    "/knowledge/chat",
    "/knowledge/documents/upload",
    "/resumes/upload",
    "/resume-improvement/",
    "/interviews/questions/generate",
    "/interviews/sessions",
    "/interviews/coding/evaluate",
    "/career/roadmaps/generate",
    "/career/progress/analyze",
    "/career/intelligence/weekly-review",
)

_AUTH_PATHS = (
    "/api/v1/auth/login",
    "/api/v1/auth/register",
    "/api/v1/auth/forgot-password",
    "/api/v1/auth/reset-password",
)

_HEALTH_PATHS = (
    "/health",
    "/health/live",
    "/health/ready",
    "/api/v1/health",
    "/api/v1/health/live",
    "/api/v1/health/ready",
)


def _extract_rate_limit_subject(request: Request) -> str:
    auth_header = request.headers.get("authorization", "")
    if auth_header.lower().startswith("bearer "):
        token = auth_header[7:].strip()
        try:
            payload = decode_access_token(token)
            sub = payload.get("sub")
            if isinstance(sub, str) and sub:
                return f"user:{sub}"
        except Exception:
            pass
    client_host = request.client.host if request.client else "unknown"
    return f"ip:{client_host}"


def _classify_limit(path: str, settings) -> tuple[str, int]:
    if path in _AUTH_PATHS:
        return "auth", settings.rate_limit_auth_per_minute
    if any(frag in path for frag in _EXPENSIVE_PATH_FRAGMENTS):
        return "expensive", settings.rate_limit_expensive_per_minute
    return "default", settings.rate_limit_default_per_minute


class RequestObservabilityMiddleware(BaseHTTPMiddleware):
    """Attach X-Request-ID, record structured JSON access logs, and inject security headers."""

    async def dispatch(self, request: Request, call_next):
        settings = get_settings()
        incoming_id = request.headers.get("x-request-id", "").strip()
        req_id = incoming_id[:64] if incoming_id else str(uuid4())
        token = request_id_ctx.set(req_id)
        start = time.perf_counter()
        status_code = 500
        err_cat: str | None = None

        try:
            if settings.rate_limit_enabled and request.url.path not in _HEALTH_PATHS:
                bucket_name, limit = _classify_limit(request.url.path, settings)
                subject = _extract_rate_limit_subject(request)
                limiter = get_rate_limiter(settings.redis_url)
                allowed, remaining, retry_after = limiter.check(
                    f"{bucket_name}:{subject}", limit=limit, window_seconds=60
                )
                if not allowed:
                    status_code = 429
                    err_cat = "rate_limit_exceeded"
                    resp = JSONResponse(
                        status_code=429,
                        headers={
                            "Retry-After": str(retry_after),
                            "X-RateLimit-Limit": str(limit),
                            "X-RateLimit-Remaining": "0",
                            "X-Request-ID": req_id,
                        },
                        content={
                            "status": "error",
                            "message": "Rate limit exceeded. Please retry after the indicated interval.",
                        },
                    )
                    self._apply_security_headers(resp, settings.app_env)
                    return resp

            response = await call_next(request)
            status_code = response.status_code
            if 400 <= status_code < 500:
                err_cat = "client_error"
            elif status_code >= 500:
                err_cat = "server_error"
            response.headers["X-Request-ID"] = req_id
            self._apply_security_headers(response, settings.app_env)
            return response
        finally:
            duration_ms = monotonic_ms(start)
            metrics.record_request(status_code, duration_ms)
            emit_access_log(
                request_id=req_id,
                method=request.method,
                path=request.url.path,
                status_code=status_code,
                duration_ms=duration_ms,
                error_category=err_cat,
            )
            request_id_ctx.reset(token)

    @staticmethod
    def _apply_security_headers(response, app_env: str) -> None:
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("X-Frame-Options", "DENY")
        response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
        response.headers.setdefault("Permissions-Policy", "geolocation=(), microphone=(), camera=()")
        response.headers.setdefault("Cache-Control", "no-store")
        if app_env.lower() == "production":
            response.headers.setdefault(
                "Strict-Transport-Security", "max-age=31536000; includeSubDomains"
            )
