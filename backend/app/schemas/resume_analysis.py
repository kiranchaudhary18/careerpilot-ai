"""API response schemas for persisted resume analysis records."""

from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict


class ResumeAnalysisResponse(BaseModel):
    """Complete stored analysis report returned by resume analysis endpoints."""

    model_config = ConfigDict(from_attributes=True)

    id: str
    resume_id: str
    overall_score: int | None
    category_scores: dict[str, Any] | None
    extracted_resume_data: dict[str, Any] | None
    analysis_result: dict[str, Any] | None
    model_name: str
    prompt_version: str
    input_token_count: int | None
    output_token_count: int | None
    processing_status: str
    error_message: str | None
    created_at: datetime
    updated_at: datetime


class ExtractedResumeResponse(BaseModel):
    """Extracted resume data payload along with provenance metadata."""

    analysis_id: str
    resume_id: str
    model_name: str
    prompt_version: str
    extracted_resume_data: dict[str, Any]
    created_at: datetime
