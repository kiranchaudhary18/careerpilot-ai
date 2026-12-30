"""Strict Pydantic v2 schema for Gemini-powered resume quality analysis."""

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator


class CategoryScores(BaseModel):
    """Weighted resume evaluation scores (application-defined, total = 100).

    Note: These weights reflect CareerPilot AI's transparent rubric and are
    not an official ATS or hiring standard.
    """

    model_config = ConfigDict(extra="ignore")

    skills: int = Field(..., ge=0, le=25, description="Skills relevance (0–25).")
    experience: int = Field(..., ge=0, le=20, description="Experience quality (0–20).")
    projects: int = Field(..., ge=0, le=20, description="Projects quality (0–20).")
    education: int = Field(..., ge=0, le=10, description="Education & certifications (0–10).")
    achievements: int = Field(..., ge=0, le=15, description="Measurable achievements (0–15).")
    clarity: int = Field(..., ge=0, le=10, description="Clarity & completeness (0–10).")

    @property
    def total(self) -> int:
        return (
            self.skills
            + self.experience
            + self.projects
            + self.education
            + self.achievements
            + self.clarity
        )


class StrengthItem(BaseModel):
    """A concrete resume strength backed by evidence."""

    model_config = ConfigDict(extra="ignore")

    title: str = Field(..., min_length=2)
    description: str = Field(..., min_length=4)
    evidence: str = Field(..., min_length=2, description="Quote or factual reference from resume.")


class WeaknessItem(BaseModel):
    """A concrete gap or weakness with an actionable recommendation."""

    model_config = ConfigDict(extra="ignore")

    title: str = Field(..., min_length=2)
    description: str = Field(..., min_length=4)
    suggestion: str = Field(..., min_length=4)


class CategoryRationale(BaseModel):
    """Score explanation, supporting evidence, missing info, and next step per category."""

    model_config = ConfigDict(extra="ignore")

    category: Literal[
        "skills",
        "experience",
        "projects",
        "education",
        "achievements",
        "clarity",
    ]
    score: int = Field(..., ge=0, le=25)
    max_score: int = Field(..., gt=0, le=25)
    rationale: str = Field(..., min_length=4)
    evidence: str | None = Field(default=None)
    missing_information: list[str] = Field(default_factory=list)
    suggestion: str | None = Field(default=None)


class ResumeAnalysisResult(BaseModel):
    """Complete validated resume analysis report returned by Gemini."""

    model_config = ConfigDict(extra="ignore")

    overall_score: int = Field(
        ...,
        ge=0,
        le=100,
        description="Total score (0–100); must equal the sum of category_scores.",
    )
    category_scores: CategoryScores
    summary: str = Field(..., min_length=10)
    category_rationales: list[CategoryRationale] = Field(default_factory=list)
    strengths: list[StrengthItem] = Field(default_factory=list)
    weaknesses: list[WeaknessItem] = Field(default_factory=list)
    technical_skills: list[str] = Field(default_factory=list)
    missing_keywords: list[str] = Field(default_factory=list)
    missing_information: list[str] = Field(default_factory=list)
    ats_suggestions: list[str] = Field(default_factory=list)
    formatting_suggestions: list[str] = Field(default_factory=list)
    project_suggestions: list[str] = Field(default_factory=list)
    experience_suggestions: list[str] = Field(default_factory=list)
    recommended_actions: list[str] = Field(default_factory=list)
    confidence: Literal["low", "medium", "high"] = "medium"

    @model_validator(mode="after")
    def verify_score_sum(self) -> "ResumeAnalysisResult":
        """Ensure overall_score matches the sum of category_scores exactly."""
        expected_total = self.category_scores.total
        if self.overall_score != expected_total:
            raise ValueError(
                f"overall_score ({self.overall_score}) must equal the sum of "
                f"category_scores ({expected_total})"
            )
        return self
