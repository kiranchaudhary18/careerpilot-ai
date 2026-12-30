"""Pydantic v2 schemas for Gemini improvement drafts, skill buckets, and comparisons."""

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

ResumeSectionName = Literal[
    "summary",
    "skills",
    "experience",
    "projects",
    "achievements",
    "education",
]

CoverLetterTone = Literal["professional", "enthusiastic", "concise", "executive"]


class UnsupportedClaimFinding(BaseModel):
    """Single potentially unsupported metric, skill, or claim flagged by guardrails."""

    claim_type: Literal["unverified_metric", "unsupported_skill", "potential_fabrication"]
    value: str
    reason: str
    requires_user_confirmation: bool = True


class SkillClassification(BaseModel):
    """Strict 4-bucket classification separating verified evidence from gaps."""

    demonstrated_skills: list[str] = Field(default_factory=list)
    mentioned_not_demonstrated_skills: list[str] = Field(default_factory=list)
    missing_skills: list[str] = Field(default_factory=list)
    skills_requiring_confirmation: list[str] = Field(default_factory=list)


class ComparisonResult(BaseModel):
    """Before-and-after review object enabling explicit human approval."""

    original_section: str
    improved_section: str
    explanation_of_changes: str
    keywords_added: list[str] = Field(default_factory=list)
    keywords_removed: list[str] = Field(default_factory=list)
    unsupported_claims_detected: list[UnsupportedClaimFinding] = Field(default_factory=list)
    user_confirmation_required: bool = False
    confirmation_items: list[str] = Field(default_factory=list)


class ImprovedSectionDraft(BaseModel):
    """Gemini structured output for improving one resume section."""

    model_config = ConfigDict(extra="ignore")

    improved_content: str = Field(..., min_length=1)
    explanation_of_changes: str = Field(..., min_length=1)
    keywords_used: list[str] = Field(default_factory=list)
    clarification_questions: list[str] = Field(default_factory=list)


class BulletImprovementItem(BaseModel):
    """Single original-to-improved ATS-friendly resume bullet."""

    model_config = ConfigDict(extra="ignore")

    original: str = Field(..., min_length=1)
    improved: str = Field(..., min_length=1)
    why_better: str = Field(..., min_length=1)
    clarification_question: str | None = None


class BulletBatchDraft(BaseModel):
    """Gemini structured output for batch ATS bullet generation."""

    model_config = ConfigDict(extra="ignore")

    bullets: list[BulletImprovementItem] = Field(default_factory=list)


class SummaryVariation(BaseModel):
    """One grounded professional summary variation with source facts."""

    model_config = ConfigDict(extra="ignore")

    style: Literal["concise", "technical", "job_specific"]
    summary_text: str = Field(..., min_length=1)
    facts_used: list[str] = Field(default_factory=list)


class SummaryGenerationDraft(BaseModel):
    """Gemini structured output containing all three summary variations."""

    model_config = ConfigDict(extra="ignore")

    summaries: list[SummaryVariation] = Field(..., min_length=1, max_length=3)
    clarification_questions: list[str] = Field(default_factory=list)


class TailoredExperienceItem(BaseModel):
    model_config = ConfigDict(extra="ignore")

    job_title: str
    company: str | None = None
    duration: str | None = None
    bullets: list[str] = Field(default_factory=list)


class TailoredProjectItem(BaseModel):
    model_config = ConfigDict(extra="ignore")

    project_name: str
    description: str
    technologies: list[str] = Field(default_factory=list)
    bullets: list[str] = Field(default_factory=list)


class TailoredResumeDraft(BaseModel):
    """Structured ATS-friendly tailored resume draft grounded only in verified data."""

    model_config = ConfigDict(extra="ignore")

    summary: str = Field(..., min_length=1)
    verified_skills_highlighted: list[str] = Field(default_factory=list)
    experience: list[TailoredExperienceItem] = Field(default_factory=list)
    projects: list[TailoredProjectItem] = Field(default_factory=list)
    education: list[str] = Field(default_factory=list)
    certifications: list[str] = Field(default_factory=list)
    targeted_suggestions: list[str] = Field(default_factory=list)
    missing_requirements_note: list[str] = Field(default_factory=list)
    clarification_questions: list[str] = Field(default_factory=list)


class CoverLetterDraft(BaseModel):
    """Gemini structured output for a grounded, tone-controlled cover letter."""

    model_config = ConfigDict(extra="ignore")

    tone: CoverLetterTone
    subject_line: str = Field(..., min_length=1)
    greeting: str = Field(default="Dear Hiring Team,")
    body_paragraphs: list[str] = Field(..., min_length=1)
    closing: str = Field(default="Sincerely,")
    facts_used: list[str] = Field(default_factory=list)
    missing_information: list[str] = Field(default_factory=list)
