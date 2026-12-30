"""LLM-powered qualitative weekly review mentor reusing deterministic snapshots (default: Groq)."""

import json
from typing import Any

from app.ai.intelligence.prompts import WEEKLY_REVIEW_SYSTEM_PROMPT
from app.ai.intelligence.schemas import WeeklyReviewNarrativeDraft
from app.ai.providers import get_llm_provider


def generate_weekly_review_narrative(
    *,
    period_label: str,
    metrics_snapshot: dict[str, Any],
    client: Any = None,
) -> tuple[WeeklyReviewNarrativeDraft, str]:
    """Generate a personalized weekly career review grounded in exact DB snapshot totals."""
    llm = client or get_llm_provider()
    prompt = (
        f"Reporting Period: {period_label}\n"
        f"Exact Stored Metrics Snapshot (DO NOT alter totals): "
        f"{json.dumps(metrics_snapshot, ensure_ascii=False)[:8000]}\n\n"
        "Provide an encouraging, actionable weekly summary, achievements, areas needing "
        "improvement, next week priorities, and realistic schedule adjustments."
    )
    draft, _usage = llm.generate_structured(
        system_instruction=WEEKLY_REVIEW_SYSTEM_PROMPT,
        prompt=prompt,
        response_schema=WeeklyReviewNarrativeDraft,
    )
    return draft, llm.model_name
