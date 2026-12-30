"""API request/response schemas for Career Intelligence, Readiness, Comparisons, Reviews & Milestones."""

from datetime import date, datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field

from app.ai.intelligence.schemas import (
    CareerPathComparisonResult,
    MilestoneStatus,
    ReadinessAssessmentResult,
    RecommendationStatus,
    UnifiedCareerProfile,
)


class ReadinessRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    target_role: str = Field(..., min_length=2, max_length=200)
    resume_id: str | None = Field(default=None, max_length=36)
    job_id: str | None = Field(default=None, max_length=36)
    required_skills: list[str] = Field(default_factory=list)
    preferred_skills: list[str] = Field(default_factory=list)
    required_experience_min: float | None = Field(default=None, ge=0.0)


class ComparePathsRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    path_a_name: str = Field(..., min_length=2, max_length=120)
    path_a_skills: list[str] = Field(default_factory=list)
    path_b_name: str = Field(..., min_length=2, max_length=120)
    path_b_skills: list[str] = Field(default_factory=list)
    resume_id: str | None = Field(default=None, max_length=36)


class WeeklyReviewRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    period_start: date | None = None
    period_end: date | None = None


class RecommendationUpdateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    status: RecommendationStatus


class CareerRecommendationResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    goal_id: str | None = None
    title: str
    category: str
    priority: str
    reason: str
    supporting_evidence: list[str]
    suggested_action: str
    estimated_effort: str
    source: str
    status: str
    created_at: datetime
    updated_at: datetime


class WeeklyCareerReviewResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    period_start: date
    period_end: date
    metrics_snapshot: dict[str, Any]
    ai_summary: dict[str, Any]
    model_name: str
    prompt_version: str
    created_at: datetime


class MilestoneCreateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: str = Field(..., min_length=2, max_length=200)
    description: str = Field(default="", max_length=2000)
    category: str = Field(default="custom", max_length=60)
    goal_id: str | None = Field(default=None, max_length=36)
    roadmap_task_id: str | None = Field(default=None, max_length=36)
    evidence: list[str] = Field(default_factory=list)


class MilestoneUpdateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: str | None = Field(default=None, min_length=2, max_length=200)
    description: str | None = Field(default=None, max_length=2000)
    status: MilestoneStatus | None = None
    evidence: list[str] | None = None


class CareerMilestoneResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    goal_id: str | None = None
    roadmap_task_id: str | None = None
    title: str
    description: str
    category: str
    status: str
    evidence: list[str]
    completed_at: datetime | None = None
    created_at: datetime
    updated_at: datetime


class ProfileResponse(UnifiedCareerProfile):
    pass


class ReadinessResponse(ReadinessAssessmentResult):
    pass


class ComparePathsResponse(CareerPathComparisonResult):
    pass
