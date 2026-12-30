"""Centralized multi-provider LLM usage, latency, retry, and health tracker.

Never fabricates token counts or hardcodes stale pricing.
Never stores prompts, resume contents, tool arguments, or API keys.
"""

from dataclasses import dataclass, field
from datetime import datetime, timezone
import threading
from typing import Any


@dataclass(frozen=True)
class ProviderUsageRecord:
    """Single LLM request usage record."""

    provider_name: str
    model_name: str
    input_tokens: int | None
    output_tokens: int | None
    total_tokens: int | None
    usage_source: str  # "provider_reported" | "estimated" | "unavailable"
    duration_ms: float
    retry_count: int
    success: bool
    error_type: str | None = None
    timestamp: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())


class ProviderUsageTracker:
    """Thread-safe aggregate tracker across LLM providers."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._records: list[ProviderUsageRecord] = []
        self._last_success_at: dict[str, str] = {}
        self._last_request_status: dict[str, str] = {}

    def reset(self) -> None:
        with self._lock:
            self._records.clear()
            self._last_success_at.clear()
            self._last_request_status.clear()

    def record(
        self,
        *,
        provider_name: str,
        model_name: str,
        input_tokens: int | None,
        output_tokens: int | None,
        total_tokens: int | None = None,
        usage_source: str = "provider_reported",
        duration_ms: float,
        retry_count: int = 0,
        success: bool,
        error_type: str | None = None,
    ) -> ProviderUsageRecord:
        if total_tokens is None and (input_tokens is not None or output_tokens is not None):
            resolved_total: int | None = (input_tokens or 0) + (output_tokens or 0)
        else:
            resolved_total = total_tokens

        resolved_source = usage_source if resolved_total is not None else "unavailable"
        ts = datetime.now(timezone.utc).isoformat()
        rec = ProviderUsageRecord(
            provider_name=provider_name,
            model_name=model_name,
            input_tokens=input_tokens,
            output_tokens=output_tokens,
            total_tokens=resolved_total,
            usage_source=resolved_source,
            duration_ms=round(max(0.0, duration_ms), 2),
            retry_count=max(0, retry_count),
            success=success,
            error_type=error_type,
            timestamp=ts,
        )
        with self._lock:
            self._records.append(rec)
            # Keep memory bounded in long-running workers
            if len(self._records) > 2000:
                self._records = self._records[-1000:]
            self._last_request_status[provider_name] = "success" if success else f"failed:{error_type or 'error'}"
            if success:
                self._last_success_at[provider_name] = ts
        return rec

    def last_status(self, provider_name: str) -> tuple[str | None, str | None]:
        with self._lock:
            return (
                self._last_success_at.get(provider_name),
                self._last_request_status.get(provider_name),
            )

    def aggregate(self, provider_name: str | None = None) -> dict[str, Any]:
        with self._lock:
            rows = (
                [r for r in self._records if r.provider_name == provider_name]
                if provider_name
                else list(self._records)
            )
            n = len(rows)
            if n == 0:
                return {
                    "provider_name": provider_name or "all",
                    "total_calls": 0,
                    "successful_calls": 0,
                    "failed_calls": 0,
                    "total_retries": 0,
                    "avg_duration_ms": 0.0,
                    "input_tokens": 0,
                    "output_tokens": 0,
                    "total_tokens": 0,
                    "estimated_calls": 0,
                    "unavailable_usage_calls": 0,
                }
            return {
                "provider_name": provider_name or "all",
                "total_calls": n,
                "successful_calls": sum(1 for r in rows if r.success),
                "failed_calls": sum(1 for r in rows if not r.success),
                "total_retries": sum(r.retry_count for r in rows),
                "avg_duration_ms": round(sum(r.duration_ms for r in rows) / n, 2),
                "input_tokens": sum(r.input_tokens or 0 for r in rows),
                "output_tokens": sum(r.output_tokens or 0 for r in rows),
                "total_tokens": sum(r.total_tokens or 0 for r in rows),
                "estimated_calls": sum(1 for r in rows if r.usage_source == "estimated"),
                "unavailable_usage_calls": sum(1 for r in rows if r.usage_source == "unavailable"),
            }


provider_usage_tracker = ProviderUsageTracker()
