"""Liveness, readiness, health, and safe operational metrics endpoints."""

import time
from typing import Annotated

from fastapi import APIRouter, Depends, Response, status
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.observability import metrics, monotonic_ms
from app.core.rate_limiter import get_rate_limiter
from app.db.session import get_db

router = APIRouter(tags=["Health"])


@router.get("/health", summary="Service health check")
async def health_check() -> dict[str, str]:
    """Return basic service status confirming the backend is operational."""
    return {
        "status": "success",
        "message": "CareerPilot AI backend is running",
    }


@router.get("/health/live", summary="Kubernetes/container liveness probe")
async def liveness_check() -> dict[str, str]:
    return {"status": "alive"}


@router.get("/health/ready", summary="Readiness probe verifying database and optional Redis")
def readiness_check(
    response: Response,
    db: Annotated[Session, Depends(get_db)],
) -> dict:
    settings = get_settings()
    checks: dict[str, str] = {}
    ready = True

    start = time.perf_counter()
    try:
        db.execute(text("SELECT 1"))
        checks["database"] = "ok"
    except Exception:
        checks["database"] = "unavailable"
        ready = False
    finally:
        metrics.record_db_latency(monotonic_ms(start))

    if settings.redis_url:
        limiter = get_rate_limiter(settings.redis_url)
        if hasattr(limiter, "ping"):
            try:
                checks["redis"] = "ok" if limiter.ping() else "unavailable"
            except Exception:
                checks["redis"] = "unavailable"
                ready = False
        else:
            checks["redis"] = "fallback_local"
    else:
        checks["redis"] = "not_configured"

    # Surface safe configuration status only — NEVER expose API keys.
    checks["llm_provider"] = settings.llm_provider
    checks["groq"] = "configured" if settings.is_groq_configured else "not_configured"
    checks["gemini_embeddings"] = "configured" if settings.is_gemini_configured else "not_configured"
    # Backward-compatible alias retained for existing monitoring scripts
    checks["gemini"] = checks["gemini_embeddings"]

    if not ready:
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
    return {
        "status": "ready" if ready else "degraded",
        "checks": checks,
    }


@router.get("/metrics", summary="Lightweight in-process operational metrics (no PII/secrets)")
async def metrics_snapshot() -> dict:
    return metrics.snapshot()
