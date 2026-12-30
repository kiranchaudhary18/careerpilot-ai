"""Pydantic v2 schemas for 5-phase roadmaps, progress analysis, resources, and projects."""

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

ProficiencyLevel = Literal["beginner", "basic", "intermediate", "advanced"]
TaskStatus = Literal["pending", "in_progress", "completed", "skipped"]
SchedulePriority = Literal["high", "medium", "low"]


class RoadmapTaskDraft(BaseModel):
    model_config = ConfigDict(extra="ignore")

    title: str = Field(..., min_length=3, max_length=250)
    description: str = Field(..., min_length=5)
    category: str = Field(default="learning", max_length=60)
    difficulty: ProficiencyLevel = "beginner"
    estimated_hours: float = Field(..., gt=0.0, le=120.0)
    prerequisites: list[str] = Field(default_factory=list)
    learning_objectives: list[str] = Field(default_factory=list)
    completion_criteria: str = Field(default="Complete exercises and summarize key takeaways.")
    related_skills: list[str] = Field(default_factory=list)
    suggested_project: str | None = None


class RoadmapPhaseDraft(BaseModel):
    model_config = ConfigDict(extra="ignore")

    phase_number: int = Field(..., ge=1, le=5)
    title: str = Field(..., min_length=3, max_length=200)
    description: str = ""
    learning_objectives: list[str] = Field(default_factory=list)
    tasks: list[RoadmapTaskDraft] = Field(default_factory=list)


class GeneratedRoadmapDraft(BaseModel):
    model_config = ConfigDict(extra="ignore")

    title: str = Field(..., min_length=3, max_length=200)
    target_role: str
    phases: list[RoadmapPhaseDraft] = Field(..., min_length=1, max_length=5)
    assumptions: list[str] = Field(default_factory=list)


class ProgressAnalysisDraft(BaseModel):
    model_config = ConfigDict(extra="ignore")

    progress_summary: str = Field(..., min_length=5)
    strong_learning_areas: list[str] = Field(default_factory=list)
    weak_learning_areas: list[str] = Field(default_factory=list)
    suggested_next_steps: list[str] = Field(default_factory=list)
    topics_needing_revision: list[str] = Field(default_factory=list)
    recommended_roadmap_changes: list[str] = Field(default_factory=list)


class ProjectRecommendationItem(BaseModel):
    model_config = ConfigDict(extra="ignore")

    project_name: str = Field(..., min_length=3)
    problem_statement: str
    technologies: list[str] = Field(default_factory=list)
    features: list[str] = Field(default_factory=list)
    learning_objectives: list[str] = Field(default_factory=list)
    difficulty: ProficiencyLevel = "intermediate"
    estimated_completion_hours: float = Field(..., gt=0.0, le=300.0)
    portfolio_value: str
    skills_demonstrated: list[str] = Field(default_factory=list)


class ProjectRecommendationsDraft(BaseModel):
    model_config = ConfigDict(extra="ignore")

    target_role: str
    projects: list[ProjectRecommendationItem] = Field(default_factory=list)


class VerifiedResourceItem(BaseModel):
    title: str
    resource_type: str
    url: str
    provider: str
    difficulty: ProficiencyLevel = "beginner"
    related_skill: str
    relevance_reason: str
    is_verified: bool = True
