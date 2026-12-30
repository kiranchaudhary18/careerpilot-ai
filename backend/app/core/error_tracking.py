"""Provider-independent error tracking interface (disabled until explicitly configured).

Never sends passwords, JWTs, API keys, resume text, or private user documents.
Do not claim third-party alerting is active until an actual SDK adapter is configured and tested.
"""

import logging
import re
from typing import Any, Protocol

logger = logging.getLogger("careerpilot.errors")

_SENSITIVE_KEYS = {
    "password",
    "token",
    "authorization",
    "secret",
    "secret_key",
    "api_key",
    "groq_api_key",
    "gemini_api_key",
    "resume_text",
    "content",
    "email",
}
_SECRET_VALUE_RE = re.compile(
    r"(?:Bearer\s+\S+|AIza[0-9A-Za-z_-]{15,}|gsk_[0-9A-Za-z_-]{15,}|sk-[0-9A-Za-z]{12,})",
    re.IGNORECASE,
)


def scrub_error_context(context: dict[str, Any] | None) -> dict[str, Any]:
    """Strip sensitive keys and secret-like values before forwarding error telemetry."""
    if not context:
        return {}
    cleaned: dict[str, Any] = {}
    for key, val in context.items():
        if key.lower() in _SENSITIVE_KEYS:
            cleaned[key] = "[REDACTED]"
        elif isinstance(val, str):
            cleaned[key] = _SECRET_VALUE_RE.sub("[REDACTED]", val)[:200]
        elif isinstance(val, (int, float, bool)) or val is None:
            cleaned[key] = val
        else:
            cleaned[key] = type(val).__name__
    return cleaned


class ErrorTracker(Protocol):
    def capture_exception(
        self,
        exc: BaseException,
        *,
        category: str,
        request_id: str = "-",
        context: dict[str, Any] | None = None,
    ) -> None: ...


class LoggingErrorTracker:
    """Default safe local error tracker (no external third-party calls)."""

    active_provider: str = "local_logging_only"

    def capture_exception(
        self,
        exc: BaseException,
        *,
        category: str,
        request_id: str = "-",
        context: dict[str, Any] | None = None,
    ) -> None:
        safe_ctx = scrub_error_context(context)
        logger.error(
            "error_event category=%s req_id=%s exc_type=%s ctx=%s",
            category,
            request_id,
            type(exc).__name__,
            safe_ctx,
        )


error_tracker: ErrorTracker = LoggingErrorTracker()
