"""Centralized Gemini usage, latency, retry, and versioned optional cost tracker.

Never fabricates token counts or hardcodes outdated provider pricing.
Cost stays `None` unless the caller supplies an explicit versioned PricingConfig.
"""

import threading
from dataclasses import dataclass, field
from typing import Any


@dataclass(frozen=True)
class PricingConfig:
    """Explicit, updateable per-1M-token pricing table (never hardcoded to stale rates)."""

    pricing_version: str
    rates_per_million: dict[str, tuple[float, float]] = field(default_factory=dict)
    # Mapping: model_name -> (input_usd_per_1m, output_usd_per_1m)


@dataclass
class UsageRecord:
    model_name: str
    input_tokens: int | None
    output_tokens: int | None
    total_tokens: int | None
    usage_source: str  # "provider_reported" | "unavailable" | "estimated"
    latency_ms: float
    retry_count: int
    success: bool
    estimated_cost_usd: float | None


class UsageTracker:
    """Thread-safe aggregate usage recorder (never stores prompt or resume content)."""

    def __init__(self, pricing: PricingConfig | None = None) -> None:
        self._lock = threading.Lock()
        self._pricing = pricing
        self._records: list[UsageRecord] = []

    def reset(self) -> None:
        with self._lock:
            self._records.clear()

    def record(
        self,
        *,
        model_name: str,
        input_tokens: int | None,
        output_tokens: int | None,
        latency_ms: float,
        success: bool,
        retry_count: int = 0,
        usage_source: str = "provider_reported",
    ) -> UsageRecord:
        total = (
            (input_tokens or 0) + (output_tokens or 0)
            if (input_tokens is not None or output_tokens is not None)
            else None
        )
        cost: float | None = None
        if (
            self._pricing
            and model_name in self._pricing.rates_per_million
            and input_tokens is not None
            and output_tokens is not None
        ):
            in_rate, out_rate = self._pricing.rates_per_million[model_name]
            cost = round(
                (input_tokens / 1_000_000.0) * in_rate + (output_tokens / 1_000_000.0) * out_rate,
                8,
            )

        rec = UsageRecord(
            model_name=model_name,
            input_tokens=input_tokens,
            output_tokens=output_tokens,
            total_tokens=total,
            usage_source=usage_source if total is not None else "unavailable",
            latency_ms=round(max(0.0, latency_ms), 2),
            retry_count=max(0, retry_count),
            success=success,
            estimated_cost_usd=cost,
        )
        with self._lock:
            self._records.append(rec)
        return rec

    def aggregate(self) -> dict[str, Any]:
        with self._lock:
            n = len(self._records)
            if n == 0:
                return {
                    "total_calls": 0,
                    "successful_calls": 0,
                    "failed_calls": 0,
                    "total_retries": 0,
                    "avg_latency_ms": 0.0,
                    "provider_reported_input_tokens": 0,
                    "provider_reported_output_tokens": 0,
                    "estimated_cost_usd": None,
                    "pricing_version": self._pricing.pricing_version if self._pricing else None,
                }
            known_costs = [r.estimated_cost_usd for r in self._records if r.estimated_cost_usd is not None]
            return {
                "total_calls": n,
                "successful_calls": sum(1 for r in self._records if r.success),
                "failed_calls": sum(1 for r in self._records if not r.success),
                "total_retries": sum(r.retry_count for r in self._records),
                "avg_latency_ms": round(sum(r.latency_ms for r in self._records) / n, 2),
                "provider_reported_input_tokens": sum(
                    r.input_tokens or 0 for r in self._records if r.usage_source == "provider_reported"
                ),
                "provider_reported_output_tokens": sum(
                    r.output_tokens or 0 for r in self._records if r.usage_source == "provider_reported"
                ),
                "estimated_cost_usd": round(sum(known_costs), 8) if known_costs else None,
                "pricing_version": self._pricing.pricing_version if self._pricing else None,
            }


usage_tracker = UsageTracker()
