"""API request/response schemas for Career Goals, Roadmaps, Schedules, Progress, and Resources."""

from datetime import date, datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field

from app.ai.roadmap.schemas import (
    ProficiencyLevel,
    ProgressAnalysisDraft,
    ProjectRecommendationsDraft,
    SchedulePriority,
    TaskStatus,
    VerifiedResourceItem,
)


class CareerGoalCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    target_role: str = Field(..., min_length=2, max_length=200)
    current_experience_level: ProficiencyLevel = "beginner"
    current_skills: list[str] = Field(default_factory=list)
    target_skills: list[str] = Field(default_factory=list)
    weekly_hours: float = Field(default=10.0, gt=0.0, le=80.0)
    target_completion_date: date | None = None
    preferred_language: str | None = Field(default=None, max_length=60)
    learning_preferences: dict[str, Any] = Field(default_factory=dict)


class CareerGoalUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    target_role: str | None = Field(default=None, min_length=2, max_length=200)
    current_experience_level: ProficiencyLevel | None = None
    current_skills: list[str] | None = None
    target_skills: list[str] | None = None
    weekly_hours: float | None = Field(default=None, gt=0.0, le=80.0)
    target_completion_date: date | None = None
    preferred_language: str | None = Field(default=None, max_length=60)
    learning_preferences: dict[str, Any] | None = None


class CareerGoalResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    target_role: str
    current_experience_level: str
    current_skills: list[str]
    target_skills: list[str]
    weekly_hours: float
    target_completion_date: date | None = None
    preferred_language: str | None = None
    learning_preferences: dict[str, Any]
    created_at: datetime
    updated_at: datetime


class GenerateRoadmapRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    goal_id: str = Field(..., min_length=1, max_length=36)
    resume_id: str | None = Field(default=None, max_length=36)
    job_id: str | None = Field(default=None, max_length=36)
    use_knowledge_base: bool = False


class RoadmapTaskResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    roadmap_id: str
    phase_id: str
    task_order: int
    title: str
    description: str
    category: str
    difficulty: str
    estimated_hours: float
    prerequisites: list[str]
    learning_objectives: list[str]
    completion_criteria: str
    related_skills: list[str]
    suggested_project: str | None = None
    status: str
    actual_hours_spent: float = 0.0
    notes: str | None = None


class RoadmapPhaseResponse(BaseModel):
    id: str
    phase_number: int
    title: str
    description: str
    learning_objectives: list[str]
    tasks: list[RoadmapTaskResponse] = Field(default_factory=list)


class CareerRoadmapSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    goal_id: str
    resume_id: str | None = None
    job_id: str | None = None
    title: str
    target_role: str
    version_number: int
    is_active: bool
    weekly_hours_budget: float
    total_estimated_hours: float
    estimated_weeks: int
    assumptions: list[str]
    model_name: str
    prompt_version: str
    created_at: datetime
    updated_at: datetime


class CareerRoadmapDetail(CareerRoadmapSummary):
    phases: list[RoadmapPhaseResponse] = Field(default_factory=list)


class UpdateTaskProgressRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    status: TaskStatus
    actual_hours_spent: float | None = Field(default=None, ge=0.0, le=500.0)
    notes: str | None = Field(default=None, max_length=2000)
    feedback: str | None = Field(default=None, max_length=1000)


class GenerateScheduleRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    roadmap_id: str = Field(..., min_length=1, max_length=36)
    start_date: date | None = None
    rest_weekdays: list[int] = Field(default_factory=lambda: [6])


class UpdateScheduleRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    scheduled_date: date | None = None
    planned_hours: float | None = Field(default=None, ge=0.0, le=16.0)
    priority: SchedulePriority | None = None
    status: str | None = Field(default=None, pattern="^(scheduled|completed|overdue|rescheduled)$")


class LearningScheduleResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    roadmap_id: str
    task_id: str | None = None
    scheduled_date: date
    planned_hours: float
    priority: str
    is_rest_day: bool
    status: str


class SkillProgressUpdateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    self_reported_proficiency: ProficiencyLevel


class SkillProgressResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    skill_name: str
    initial_proficiency: str
    self_reported_proficiency: str
    ai_assessed_level: str | None = None
    ai_evidence: list[str]
    related_completed_tasks: list[str]
    related_projects: list[str]
    related_interview_avg_score: float | None = None
    last_updated: datetime


class ProgressReportResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    roadmap_id: str | None = None
    snapshot_metrics: dict[str, Any]
    ai_analysis: dict[str, Any]
    model_name: str
    prompt_version: str
    created_at: datetime


class AnalyzeProgressRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    roadmap_id: str | None = Field(default=None, max_length=36)


class AddVerifiedResourceRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: str = Field(..., min_length=2, max_length=250)
    resource_type: str = Field(..., min_length=2, max_length=50)
    url: str = Field(..., min_length=8, max_length=500)
    provider: str = Field(..., min_length=2, max_length=120)
    difficulty: ProficiencyLevel = "beginner"
    related_skill: str | None = Field(default=None, max_length=120)
    task_id: str | None = Field(default=None, max_length=36)
    relevance_reason: str = Field(default="", max_length=1000)


class VerifiedResourcesResponse(BaseModel):
    items: list[VerifiedResourceItem]
    total: int


class ProjectRecommendationsResponse(ProjectRecommendationsDraft):
    pass


class ProgressOverviewResponse(BaseModel):
    roadmap_id: str
    target_role: str
    metrics: dict[str, Any]
