"""Prompt versioning registry and reproducible A/B experiment comparator."""

from collections.abc import Callable
from dataclasses import dataclass

from app.ai.evaluation.schemas import ABComparisonReport
from app.ai.improvement.prompts import IMPROVEMENT_PROMPT_VERSION
from app.ai.intelligence.prompts import INTELLIGENCE_PROMPT_VERSION
from app.ai.interview.prompts import INTERVIEW_PROMPT_VERSION
from app.ai.prompts.resume_analysis import ANALYSIS_PROMPT_VERSION
from app.ai.prompts.resume_extraction import EXTRACTION_PROMPT_VERSION
from app.ai.rag.prompts import RAG_ANSWER_PROMPT_VERSION
from app.ai.roadmap.prompts import ROADMAP_PROMPT_VERSION


@dataclass(frozen=True)
class PromptVersionEntry:
    prompt_id: str
    version: str
    module: str
    description: str


PROMPT_REGISTRY: dict[str, PromptVersionEntry] = {
    "resume_extraction": PromptVersionEntry("resume_extraction", EXTRACTION_PROMPT_VERSION, "Step 4", "Structured resume entity extraction"),
    "resume_analysis": PromptVersionEntry("resume_analysis", ANALYSIS_PROMPT_VERSION, "Step 4", "Weighted rubric resume evaluation"),
    "rag_answer": PromptVersionEntry("rag_answer", RAG_ANSWER_PROMPT_VERSION, "Step 7", "Grounded RAG Q&A with citations"),
    "resume_improvement": PromptVersionEntry("resume_improvement", IMPROVEMENT_PROMPT_VERSION, "Step 8", "ATS-friendly section & tailoring editor"),
    "interview_agent": PromptVersionEntry("interview_agent", INTERVIEW_PROMPT_VERSION, "Step 9", "Mock interviewer, evaluator, coding reviewer"),
    "career_roadmap": PromptVersionEntry("career_roadmap", ROADMAP_PROMPT_VERSION, "Step 10", "5-phase roadmap & progress analyst"),
    "career_intelligence": PromptVersionEntry("career_intelligence", INTELLIGENCE_PROMPT_VERSION, "Step 11", "Weekly career review mentor"),
}


def run_ab_prompt_comparison(
    *,
    experiment_name: str,
    dataset_version: str,
    model_identifier: str,
    prompt_a_id: str,
    prompt_a_version: str,
    prompt_b_id: str,
    prompt_b_version: str,
    dataset: list[dict],
    scorer_fn: Callable[[list[dict], str], dict[str, float]],
) -> ABComparisonReport:
    """Evaluate two prompt versions over the IDENTICAL dataset without modifying production prompts."""
    metrics_a = scorer_fn(dataset, prompt_a_version)
    metrics_b = scorer_fn(dataset, prompt_b_version)
    all_keys = sorted(set(metrics_a.keys()) | set(metrics_b.keys()))
    deltas = {
        k: round(metrics_b.get(k, 0.0) - metrics_a.get(k, 0.0), 4)
        for k in all_keys
    }
    return ABComparisonReport(
        experiment_name=experiment_name,
        dataset_version=dataset_version,
        model_identifier=model_identifier,
        prompt_a_id=prompt_a_id,
        prompt_a_version=prompt_a_version,
        prompt_b_id=prompt_b_id,
        prompt_b_version=prompt_b_version,
        metrics_a=metrics_a,
        metrics_b=metrics_b,
        metric_deltas=deltas,
    )
