"""Pydantic v2 schemas for Unified Profile, Readiness, Path Comparison, Recommendations, and Reviews."""

from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

RecommendationStatus = Literal["new", "viewed", "accepted", "dismissed", "completed"]
RecommendationPriority = Literal["high", "medium", "low"]
MilestoneStatus = Literal["pending", "in_progress", "completed"]


class UnifiedCareerProfile(BaseModel):
    """Aggregated user profile strictly separating verified vs user-reported data."""

    user_id: str
    full_name: str
    verified_data: dict[str, Any] = Field(default_factory=dict)
    user_reported_data: dict[str, Any] = Field(default_factory=dict)
    summary_counts: dict[str, int] = Field(default_factory=dict)
    data_completeness_notes: list[str] = Field(default_factory=list)


class ReadinessAssessmentResult(BaseModel):
    """Transparent deterministic career readiness report (0-100)."""

    target_role: str
    overall_readiness_score: float = Field(..., ge=0.0, le=100.0)
    technical_skill_readiness: float = Field(..., ge=0.0, le=100.0)
    project_readiness: float = Field(..., ge=0.0, le=100.0)
    resume_readiness: float = Field(..., ge=0.0, le=100.0)
    interview_readiness: float = Field(..., ge=0.0, le=100.0)
    experience_readiness: float = Field(..., ge=0.0, le=100.0)
    education_readiness: float = Field(..., ge=0.0, le=100.0)
    demonstrated_skills: list[str] = Field(default_factory=list)
    missing_requirements: list[str] = Field(default_factory=list)
    recommended_next_actions: list[str] = Field(default_factory=list)
    scoring_explanation: str
    evidence_notes: list[str] = Field(default_factory=list)
    disclaimer: str = (
        "Readiness scores are deterministic estimates based on available data and do not guarantee hiring or interview selection."
    )


class CareerPathMetrics(BaseModel):
    path_name: str
    required_skills: list[str] = Field(default_factory=list)
    matched_skills: list[str] = Field(default_factory=list)
    skill_gaps: list[str] = Field(default_factory=list)
    skill_alignment_percentage: float = Field(..., ge=0.0, le=100.0)
    relevant_projects: list[str] = Field(default_factory=list)
    estimated_prep_effort: str
    matching_jobs_in_db: int = 0
    data_limitations: list[str] = Field(default_factory=list)


class CareerPathComparisonResult(BaseModel):
    path_a: CareerPathMetrics
    path_b: CareerPathMetrics
    comparison_summary: str
    disclaimer: str = (
        "Comparisons reflect your stored skills and available database job listings only — "
        "no unsupported salary or market-demand claims are made."
    )


class ProactiveRecommendationDraft(BaseModel):
    dedup_key: str
    title: str
    category: str
    priority: RecommendationPriority = "medium"
    reason: str
    supporting_evidence: list[str] = Field(default_factory=list)
    suggested_action: str
    estimated_effort: str = "2-4 hours"
    source: str = "rule_based"
    goal_id: str | None = None


class WeeklyReviewNarrativeDraft(BaseModel):
    model_config = ConfigDict(extra="ignore")

    weekly_progress_summary: str = Field(..., min_length=5)
    achievements: list[str] = Field(default_factory=list)
    areas_needing_improvement: list[str] = Field(default_factory=list)
    next_week_priorities: list[str] = Field(default_factory=list)
    suggested_schedule_adjustments: list[str] = Field(default_factory=list)
