"""Structured request logging, correlation IDs, and lightweight in-process metrics."""

import json
import logging
import threading
import time
from contextvars import ContextVar
from datetime import datetime, timezone
from typing import Any

request_id_ctx: ContextVar[str] = ContextVar("request_id", default="-")


def get_request_id() -> str:
    return request_id_ctx.get()


class MetricsCollector:
    """Thread-safe in-process metrics registry (no sensitive values stored)."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self.reset()

    def reset(self) -> None:
        with self._lock:
            self.total_requests: int = 0
            self.error_4xx: int = 0
            self.error_5xx: int = 0
            self.rate_limited_429: int = 0
            self.total_latency_ms: float = 0.0
            self.llm_calls: int = 0
            self.llm_failures: int = 0
            self.llm_input_tokens: int = 0
            self.llm_output_tokens: int = 0
            self.calls_by_provider: dict[str, dict[str, int]] = {}
            self.gemini_calls: int = 0
            self.gemini_failures: int = 0
            self.gemini_input_tokens: int = 0
            self.gemini_output_tokens: int = 0
            self.db_queries_timed: int = 0
            self.db_total_latency_ms: float = 0.0
            self.background_task_failures: int = 0

    def record_request(self, status_code: int, duration_ms: float) -> None:
        with self._lock:
            self.total_requests += 1
            self.total_latency_ms += duration_ms
            if status_code == 429:
                self.rate_limited_429 += 1
            elif 400 <= status_code < 500:
                self.error_4xx += 1
            elif status_code >= 500:
                self.error_5xx += 1

    def record_llm_call(
        self,
        *,
        provider: str,
        success: bool,
        input_tokens: int = 0,
        output_tokens: int = 0,
    ) -> None:
        in_tok = max(0, int(input_tokens))
        out_tok = max(0, int(output_tokens))
        key = (provider or "unknown").strip().lower()
        with self._lock:
            self.llm_calls += 1
            if not success:
                self.llm_failures += 1
            self.llm_input_tokens += in_tok
            self.llm_output_tokens += out_tok

            bucket = self.calls_by_provider.setdefault(
                key,
                {"calls": 0, "failures": 0, "input_tokens": 0, "output_tokens": 0},
            )
            bucket["calls"] += 1
            if not success:
                bucket["failures"] += 1
            bucket["input_tokens"] += in_tok
            bucket["output_tokens"] += out_tok

            if key == "gemini":
                self.gemini_calls += 1
                if not success:
                    self.gemini_failures += 1
                self.gemini_input_tokens += in_tok
                self.gemini_output_tokens += out_tok

    def record_gemini_call(self, *, success: bool, input_tokens: int = 0, output_tokens: int = 0) -> None:
        """Backward-compatible helper delegating to provider-neutral `record_llm_call`."""
        self.record_llm_call(
            provider="gemini",
            success=success,
            input_tokens=input_tokens,
            output_tokens=output_tokens,
        )

    def record_db_latency(self, duration_ms: float) -> None:
        with self._lock:
            self.db_queries_timed += 1
            self.db_total_latency_ms += duration_ms

    def snapshot(self) -> dict[str, Any]:
        with self._lock:
            avg_req = round(self.total_latency_ms / self.total_requests, 2) if self.total_requests else 0.0
            avg_db = round(self.db_total_latency_ms / self.db_queries_timed, 2) if self.db_queries_timed else 0.0
            total_errors = self.error_4xx + self.error_5xx + self.rate_limited_429
            error_rate = round((total_errors / self.total_requests) * 100, 2) if self.total_requests else 0.0
            llm_fail_rate = (
                round((self.llm_failures / self.llm_calls) * 100, 2) if self.llm_calls else 0.0
            )
            gemini_fail_rate = (
                round((self.gemini_failures / self.gemini_calls) * 100, 2) if self.gemini_calls else 0.0
            )
            return {
                "total_requests": self.total_requests,
                "error_4xx": self.error_4xx,
                "error_5xx": self.error_5xx,
                "rate_limited_429": self.rate_limited_429,
                "error_rate_percentage": error_rate,
                "avg_request_latency_ms": avg_req,
                "llm_calls": self.llm_calls,
                "llm_failures": self.llm_failures,
                "llm_failure_rate_percentage": llm_fail_rate,
                "llm_input_tokens": self.llm_input_tokens,
                "llm_output_tokens": self.llm_output_tokens,
                "llm_providers": {k: dict(v) for k, v in self.calls_by_provider.items()},
                "gemini_calls": self.gemini_calls,
                "gemini_failures": self.gemini_failures,
                "gemini_failure_rate_percentage": gemini_fail_rate,
                "gemini_input_tokens": self.gemini_input_tokens,
                "gemini_output_tokens": self.gemini_output_tokens,
                "avg_db_check_latency_ms": avg_db,
                "background_task_failures": self.background_task_failures,
            }


metrics = MetricsCollector()


def emit_access_log(
    *,
    request_id: str,
    method: str,
    path: str,
    status_code: int,
    duration_ms: float,
    error_category: str | None = None,
    user_id: str | None = None,
    ai_provider_status: str | None = None,
) -> None:
    """Emit structured JSON log line with ZERO passwords, tokens, keys, or PII."""
    logger = logging.getLogger("careerpilot.access")
    payload: dict[str, Any] = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "level": "ERROR" if status_code >= 500 else ("WARNING" if status_code >= 400 else "INFO"),
        "request_id": request_id,
        "method": method,
        "route": path,
        "status_code": status_code,
        "duration_ms": round(duration_ms, 2),
    }
    if user_id:
        payload["user_id"] = user_id
    if error_category:
        payload["error_category"] = error_category
    if ai_provider_status:
        payload["ai_provider_status"] = ai_provider_status
    logger.info(json.dumps(payload))


def configure_logging(level: str = "INFO") -> None:
    logging.basicConfig(
        level=getattr(logging, level.upper(), logging.INFO),
        format="%(levelname)s %(name)s %(message)s",
    )


def monotonic_ms(start: float) -> float:
    return (time.perf_counter() - start) * 1000.0
