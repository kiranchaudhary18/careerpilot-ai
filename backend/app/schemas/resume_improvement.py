"""Pydantic request/response schemas for AI Resume Improvement endpoints."""

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

from app.ai.improvement.schemas import (
    ComparisonResult,
    CoverLetterTone,
    ResumeSectionName,
)


class ImproveSectionRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    resume_id: str = Field(..., min_length=1, max_length=36)
    section_name: ResumeSectionName
    original_content: str = Field(..., min_length=1, max_length=12000)
    target_role: str | None = Field(default=None, max_length=200)
    additional_context: str | None = Field(default=None, max_length=2000)
    parent_version_id: str | None = Field(default=None, max_length=36)
    use_knowledge_base: bool = False


class GenerateBulletsRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    resume_id: str = Field(..., min_length=1, max_length=36)
    original_lines: list[str] = Field(..., min_length=1, max_length=25)
    target_role: str | None = Field(default=None, max_length=200)
    parent_version_id: str | None = Field(default=None, max_length=36)


class GenerateSummaryRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    resume_id: str = Field(..., min_length=1, max_length=36)
    target_role: str | None = Field(default=None, max_length=200)
    job_id: str | None = Field(default=None, max_length=36)
    job_description: str | None = Field(default=None, max_length=10000)
    parent_version_id: str | None = Field(default=None, max_length=36)
    use_knowledge_base: bool = False


class TailorResumeRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    resume_id: str = Field(..., min_length=1, max_length=36)
    job_id: str | None = Field(default=None, max_length=36)
    job_title: str | None = Field(default=None, max_length=200)
    company_name: str | None = Field(default=None, max_length=200)
    job_description: str | None = Field(default=None, max_length=12000)
    required_skills: list[str] = Field(default_factory=list)
    preferred_skills: list[str] = Field(default_factory=list)
    parent_version_id: str | None = Field(default=None, max_length=36)
    use_knowledge_base: bool = False


class CoverLetterRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    resume_id: str = Field(..., min_length=1, max_length=36)
    job_id: str | None = Field(default=None, max_length=36)
    job_title: str | None = Field(default=None, max_length=200)
    company_name: str | None = Field(default=None, max_length=200)
    job_description: str | None = Field(default=None, max_length=12000)
    tone: CoverLetterTone = "professional"
    parent_version_id: str | None = Field(default=None, max_length=36)
    use_knowledge_base: bool = False


class CompareVersionsRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    resume_id: str | None = Field(default=None, max_length=36)
    original_section: str = Field(..., min_length=1, max_length=15000)
    improved_section: str = Field(..., min_length=1, max_length=15000)
    explanation_of_changes: str = Field(
        default="Manual or AI-generated revision comparison.",
        max_length=1000,
    )
    disallowed_skills: list[str] = Field(default_factory=list)


class RejectVersionRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    reason: str | None = Field(default=None, max_length=1000)


class ResumeVersionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    resume_id: str
    parent_version_id: str | None = None
    version_number: int
    version_type: str
    target_job_id: str | None = None
    section_name: str | None = None
    title: str
    original_content: dict[str, Any] | None = None
    generated_content: dict[str, Any]
    change_summary: dict[str, Any]
    approval_status: Literal["pending", "approved", "rejected"]
    is_active: bool
    model_name: str
    prompt_version: str
    input_token_count: int | None = None
    output_token_count: int | None = None
    approved_at: datetime | None = None
    rejected_at: datetime | None = None
    rejection_reason: str | None = None
    created_at: datetime
    updated_at: datetime


class PaginatedResumeVersionsResponse(BaseModel):
    items: list[ResumeVersionResponse]
    total: int
    page: int
    page_size: int


class CompareResponse(ComparisonResult):
    pass
