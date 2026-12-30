"""API schemas for persisted job matches and skill gap responses."""

from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict

from app.ai.schemas.job_matching import SkillGapReport
from app.schemas.job import JobResponse


class JobMatchResponse(BaseModel):
    """Persisted hybrid match record paired with safe job details."""

    model_config = ConfigDict(from_attributes=True)

    id: str
    resume_id: str
    job_id: str
    overall_score: float
    semantic_score: float
    skill_score: float
    experience_score: float
    education_score: float
    preference_score: float
    matching_skills: list[str]
    missing_skills: dict[str, Any]
    explanation: dict[str, Any]
    embedding_model: str
    scoring_version: str
    created_at: datetime
    job: JobResponse | None = None


class PaginatedJobMatchesResponse(BaseModel):
    """Paginated list of ranked job matches."""

    items: list[JobMatchResponse]
    total: int
    page: int
    page_size: int


class SkillGapApiResponse(BaseModel):
    """Skill gap analysis response for a user's resume against a job."""

    resume_id: str
    job_id: str
    job_title: str
    company_name: str
    report: SkillGapReport
