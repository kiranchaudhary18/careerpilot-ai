"""Pydantic schemas for job listings, semantic search, and saved jobs."""

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, model_validator


class JobCreateRequest(BaseModel):
    """Admin payload for creating a job listing."""

    model_config = ConfigDict(extra="forbid")

    title: str = Field(..., min_length=2, max_length=200)
    company_name: str = Field(..., min_length=2, max_length=200)
    company_description: str | None = None
    location: str = Field(..., min_length=2, max_length=200)
    employment_type: str = Field(..., min_length=2, max_length=60)
    experience_min: float | None = Field(default=None, ge=0)
    experience_max: float | None = Field(default=None, ge=0)
    salary_min: int | None = Field(default=None, ge=0)
    salary_max: int | None = Field(default=None, ge=0)
    description: str = Field(..., min_length=10)
    responsibilities: list[str] = Field(default_factory=list)
    required_skills: list[str] = Field(default_factory=list)
    preferred_skills: list[str] = Field(default_factory=list)
    education_requirements: str | None = None
    job_url: str | None = Field(default=None, max_length=500)
    source: str = Field(default="admin", max_length=100)
    is_active: bool = True

    @model_validator(mode="after")
    def validate_ranges(self) -> "JobCreateRequest":
        if (
            self.experience_min is not None
            and self.experience_max is not None
            and self.experience_max < self.experience_min
        ):
            raise ValueError("experience_max must be >= experience_min")
        if (
            self.salary_min is not None
            and self.salary_max is not None
            and self.salary_max < self.salary_min
        ):
            raise ValueError("salary_max must be >= salary_min")
        return self


class JobUpdateRequest(BaseModel):
    """Admin payload for partially updating a job listing."""

    model_config = ConfigDict(extra="forbid")

    title: str | None = Field(default=None, min_length=2, max_length=200)
    company_name: str | None = Field(default=None, min_length=2, max_length=200)
    company_description: str | None = None
    location: str | None = Field(default=None, min_length=2, max_length=200)
    employment_type: str | None = Field(default=None, min_length=2, max_length=60)
    experience_min: float | None = Field(default=None, ge=0)
    experience_max: float | None = Field(default=None, ge=0)
    salary_min: int | None = Field(default=None, ge=0)
    salary_max: int | None = Field(default=None, ge=0)
    description: str | None = Field(default=None, min_length=10)
    responsibilities: list[str] | None = None
    required_skills: list[str] | None = None
    preferred_skills: list[str] | None = None
    education_requirements: str | None = None
    job_url: str | None = Field(default=None, max_length=500)
    source: str | None = Field(default=None, max_length=100)
    is_active: bool | None = None


class JobResponse(BaseModel):
    """Public job listing representation (raw vectors are never exposed)."""

    model_config = ConfigDict(from_attributes=True)

    id: str
    title: str
    company_name: str
    company_description: str | None
    location: str
    employment_type: str
    experience_min: float | None
    experience_max: float | None
    salary_min: int | None
    salary_max: int | None
    description: str
    responsibilities: list[str]
    required_skills: list[str]
    preferred_skills: list[str]
    education_requirements: str | None
    job_url: str | None
    source: str
    is_active: bool
    created_at: datetime
    updated_at: datetime


class PaginatedJobsResponse(BaseModel):
    """Paginated list of job listings."""

    items: list[JobResponse]
    total: int
    page: int
    page_size: int


class SemanticJobResult(BaseModel):
    """Job listing paired with cosine similarity score from vector search."""

    job: JobResponse
    similarity_score: float = Field(..., ge=-1.0, le=1.0)
    calibrated_score: float = Field(..., ge=0.0, le=100.0)


class SemanticSearchResponse(BaseModel):
    """Semantic search response containing ranked jobs and provenance."""

    query: str
    embedding_model: str
    items: list[SemanticJobResult]
    total: int
    page: int
    page_size: int


class SavedJobResponse(BaseModel):
    """Saved job bookmark paired with job listing details."""

    id: str
    job_id: str
    created_at: datetime
    job: JobResponse
