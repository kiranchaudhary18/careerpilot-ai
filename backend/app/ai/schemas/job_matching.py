"""Structured schemas for candidate profiles, skill gaps, and job match explanations."""

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class CandidateProfile(BaseModel):
    """Normalized candidate profile built strictly from extracted resume data."""

    model_config = ConfigDict(extra="ignore")

    technical_skills: list[str] = Field(default_factory=list)
    soft_skills: list[str] = Field(default_factory=list)
    experience_entries: list[dict] = Field(default_factory=list)
    internship_entries: list[dict] = Field(default_factory=list)
    education: list[dict] = Field(default_factory=list)
    projects: list[dict] = Field(default_factory=list)
    certifications: list[dict] = Field(default_factory=list)
    career_interests: list[str] = Field(default_factory=list)
    estimated_professional_years: float | None = Field(
        default=None,
        description="Full-time professional experience years (excluding academic projects).",
    )
    has_internship_experience: bool = False
    has_project_experience: bool = False


class SkillGapItem(BaseModel):
    """Single missing skill prioritized with job-grounded learning rationale."""

    skill: str
    priority: Literal["required", "preferred"]
    importance_rank: int = Field(..., ge=1)
    reason: str
    recommended_action: str


class SkillGapReport(BaseModel):
    """Skill gap analysis comparing candidate resume skills against a target job."""

    matching_skills: list[str] = Field(default_factory=list)
    missing_required_skills: list[str] = Field(default_factory=list)
    missing_preferred_skills: list[str] = Field(default_factory=list)
    skill_gaps: list[SkillGapItem] = Field(default_factory=list)
    coverage_ratio: float = Field(..., ge=0.0, le=1.0)
    limited_evidence: bool = False


class MatchExplanationPayload(BaseModel):
    """Explainable deterministic hybrid match result with optional AI narrative."""

    overall_score: float = Field(..., ge=0.0, le=100.0)
    semantic_score: float = Field(..., ge=0.0, le=100.0)
    skill_score: float = Field(..., ge=0.0, le=100.0)
    experience_score: float = Field(..., ge=0.0, le=100.0)
    education_score: float = Field(..., ge=0.0, le=100.0)
    preference_score: float = Field(..., ge=0.0, le=100.0)
    matching_skills: list[str] = Field(default_factory=list)
    missing_required_skills: list[str] = Field(default_factory=list)
    missing_preferred_skills: list[str] = Field(default_factory=list)
    strengths: list[str] = Field(default_factory=list)
    concerns: list[str] = Field(default_factory=list)
    recommendation_explanation: str
    evidence_limited: bool = False
    evidence_notes: list[str] = Field(default_factory=list)
    raw_cosine_similarity: float | None = None
    ai_explanation_generated: bool = False
