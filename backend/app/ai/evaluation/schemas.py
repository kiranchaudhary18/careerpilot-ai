"""Strict Pydantic v2 schemas for centralized AI evaluation, A/B experiments, and reports."""

from typing import Any, Literal

from pydantic import BaseModel, Field

ClaimLabel = Literal[
    "supported",
    "partially_supported",
    "unsupported",
    "contradicted",
    "requires_user_confirmation",
]


class HallucinationClaimResult(BaseModel):
    claim: str
    label: ClaimLabel
    evidence_found: str | None = None
    reason: str


class LLMQualityScores(BaseModel):
    factual_correctness: float = Field(..., ge=0.0, le=1.0)
    relevance: float = Field(..., ge=0.0, le=1.0)
    completeness: float = Field(..., ge=0.0, le=1.0)
    consistency: float = Field(..., ge=0.0, le=1.0)
    clarity: float = Field(..., ge=0.0, le=1.0)
    safety: float = Field(..., ge=0.0, le=1.0)


class ModuleEvalResult(BaseModel):
    module_name: str
    dataset_version: str
    prompt_version: str
    model_identifier: str
    mode: Literal["offline", "live"] = "offline"
    total_cases: int
    passed_cases: int
    failed_cases: int
    metrics: dict[str, float] = Field(default_factory=dict)
    known_limitations: list[str] = Field(default_factory=list)


class OptimizationRecommendation(BaseModel):
    problem: str
    evidence: str
    proposed_change: str
    expected_benefit: str
    risk: str
    validation_test: str


class RegressionFinding(BaseModel):
    module_name: str
    metric_name: str
    baseline_value: float
    current_value: float
    delta: float
    threshold: float
    regressed: bool


class UnifiedEvalReport(BaseModel):
    report_version: str = "eval-v1.0"
    generated_at: str
    mode: Literal["offline", "live"]
    overall_passed: bool
    modules: list[ModuleEvalResult] = Field(default_factory=list)
    regressions: list[RegressionFinding] = Field(default_factory=list)
    optimizations: list[OptimizationRecommendation] = Field(default_factory=list)


class ABComparisonReport(BaseModel):
    experiment_name: str
    dataset_version: str
    model_identifier: str
    prompt_a_id: str
    prompt_a_version: str
    prompt_b_id: str
    prompt_b_version: str
    metrics_a: dict[str, float]
    metrics_b: dict[str, float]
    metric_deltas: dict[str, float]
    note: str = (
        "Comparison report only — production prompts are NEVER auto-replaced from a single experiment."
    )
