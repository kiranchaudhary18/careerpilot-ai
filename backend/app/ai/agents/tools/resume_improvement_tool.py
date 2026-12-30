"""LangGraph tools for safe AI resume improvement drafts and comparisons.

All generated revisions are saved strictly with `approval_status='pending'` and
`is_active=False`. NO auto-approval, rejection, or overwrite tools are exposed.
"""

from pydantic import BaseModel, ConfigDict, Field

from app.ai.agents.tools import ToolContext, ToolDefinition
from app.ai.improvement.schemas import CoverLetterTone, ResumeSectionName
from app.services.resume_improvement_service import (
    compare_user_sections,
    create_cover_letter_version,
    create_section_improvement,
    create_summary_versions,
    create_tailored_resume_version,
)


class ImproveResumeSectionArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")

    resume_id: str = Field(..., min_length=1, max_length=36)
    section_name: ResumeSectionName
    original_content: str = Field(..., min_length=1, max_length=12000)
    target_role: str | None = Field(default=None, max_length=200)


class GenerateResumeSummaryArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")

    resume_id: str = Field(..., min_length=1, max_length=36)
    target_role: str | None = Field(default=None, max_length=200)
    job_id: str | None = Field(default=None, max_length=36)


class TailorResumeForJobArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")

    resume_id: str = Field(..., min_length=1, max_length=36)
    job_id: str | None = Field(default=None, max_length=36)
    job_title: str | None = Field(default=None, max_length=200)
    job_description: str | None = Field(default=None, max_length=12000)


class GenerateCoverLetterArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")

    resume_id: str = Field(..., min_length=1, max_length=36)
    job_id: str | None = Field(default=None, max_length=36)
    job_title: str | None = Field(default=None, max_length=200)
    company_name: str | None = Field(default=None, max_length=200)
    job_description: str | None = Field(default=None, max_length=12000)
    tone: CoverLetterTone = "professional"


class CompareResumeVersionsArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")

    resume_id: str | None = Field(default=None, max_length=36)
    original_section: str = Field(..., min_length=1, max_length=15000)
    improved_section: str = Field(..., min_length=1, max_length=15000)
    explanation_of_changes: str = Field(
        default="Comparison requested by career assistant.",
        max_length=1000,
    )


def _version_summary(v) -> dict:
    return {
        "version_id": v.id,
        "resume_id": v.resume_id,
        "version_number": v.version_number,
        "version_type": v.version_type,
        "approval_status": v.approval_status,
        "is_active": v.is_active,
        "generated_content": v.generated_content,
        "change_summary": v.change_summary,
        "notice": "Saved as a pending draft. Explicit user approval is required before activation or export.",
    }


def _handle_improve_section(ctx: ToolContext, args: ImproveResumeSectionArgs) -> dict:
    version = create_section_improvement(
        ctx.db,
        ctx.user,
        resume_id=args.resume_id,
        section_name=args.section_name,
        original_content=args.original_content,
        target_role=args.target_role,
        gemini_client=ctx.gemini_client,
    )
    return _version_summary(version)


def _handle_generate_summary(ctx: ToolContext, args: GenerateResumeSummaryArgs) -> dict:
    version = create_summary_versions(
        ctx.db,
        ctx.user,
        resume_id=args.resume_id,
        target_role=args.target_role,
        job_id=args.job_id,
        gemini_client=ctx.gemini_client,
    )
    return _version_summary(version)


def _handle_tailor_resume(ctx: ToolContext, args: TailorResumeForJobArgs) -> dict:
    version = create_tailored_resume_version(
        ctx.db,
        ctx.user,
        resume_id=args.resume_id,
        job_id=args.job_id,
        job_title=args.job_title,
        job_description=args.job_description,
        gemini_client=ctx.gemini_client,
    )
    return _version_summary(version)


def _handle_cover_letter(ctx: ToolContext, args: GenerateCoverLetterArgs) -> dict:
    version = create_cover_letter_version(
        ctx.db,
        ctx.user,
        resume_id=args.resume_id,
        job_id=args.job_id,
        job_title=args.job_title,
        company_name=args.company_name,
        job_description=args.job_description,
        tone=args.tone,
        gemini_client=ctx.gemini_client,
    )
    return _version_summary(version)


def _handle_compare(ctx: ToolContext, args: CompareResumeVersionsArgs) -> dict:
    result = compare_user_sections(
        ctx.db,
        ctx.user,
        resume_id=args.resume_id,
        original_section=args.original_section,
        improved_section=args.improved_section,
        explanation_of_changes=args.explanation_of_changes,
    )
    return result.model_dump()


IMPROVE_RESUME_SECTION_TOOL = ToolDefinition(
    name="improve_resume_section",
    description=(
        "Improve a specific section (summary, skills, experience, projects, achievements, education) "
        "of an owned resume without fabricating metrics or skills. Saved as a pending draft."
    ),
    args_schema=ImproveResumeSectionArgs,
    handler=_handle_improve_section,
    parameters_json_schema={
        "type": "OBJECT",
        "properties": {
            "resume_id": {"type": "STRING"},
            "section_name": {"type": "STRING"},
            "original_content": {"type": "STRING"},
            "target_role": {"type": "STRING"},
        },
        "required": ["resume_id", "section_name", "original_content"],
    },
)

GENERATE_RESUME_SUMMARY_TOOL = ToolDefinition(
    name="generate_resume_summary",
    description=(
        "Generate concise, technical, and job-specific professional summary drafts grounded "
        "strictly in the owned resume's verified facts. Saved as pending."
    ),
    args_schema=GenerateResumeSummaryArgs,
    handler=_handle_generate_summary,
    parameters_json_schema={
        "type": "OBJECT",
        "properties": {
            "resume_id": {"type": "STRING"},
            "target_role": {"type": "STRING"},
            "job_id": {"type": "STRING"},
        },
        "required": ["resume_id"],
    },
)

TAILOR_RESUME_FOR_JOB_TOOL = ToolDefinition(
    name="tailor_resume_for_job",
    description=(
        "Create a pending job-specific tailored resume draft using verified skills and Step 5 "
        "job matching, listing missing skills separately without inserting them."
    ),
    args_schema=TailorResumeForJobArgs,
    handler=_handle_tailor_resume,
    parameters_json_schema={
        "type": "OBJECT",
        "properties": {
            "resume_id": {"type": "STRING"},
            "job_id": {"type": "STRING"},
            "job_title": {"type": "STRING"},
            "job_description": {"type": "STRING"},
        },
        "required": ["resume_id"],
    },
)

GENERATE_COVER_LETTER_TOOL = ToolDefinition(
    name="generate_cover_letter",
    description=(
        "Generate a pending, tone-controlled cover letter grounded strictly in the owned "
        "resume and supplied job description without inventing company research."
    ),
    args_schema=GenerateCoverLetterArgs,
    handler=_handle_cover_letter,
    parameters_json_schema={
        "type": "OBJECT",
        "properties": {
            "resume_id": {"type": "STRING"},
            "job_id": {"type": "STRING"},
            "job_title": {"type": "STRING"},
            "company_name": {"type": "STRING"},
            "job_description": {"type": "STRING"},
            "tone": {"type": "STRING"},
        },
        "required": ["resume_id"],
    },
)

COMPARE_RESUME_VERSIONS_TOOL = ToolDefinition(
    name="compare_resume_versions",
    description=(
        "Compare an original and improved resume section, surfacing keywords added/removed "
        "and flagging any unsupported claims or unverified metrics."
    ),
    args_schema=CompareResumeVersionsArgs,
    handler=_handle_compare,
    parameters_json_schema={
        "type": "OBJECT",
        "properties": {
            "resume_id": {"type": "STRING"},
            "original_section": {"type": "STRING"},
            "improved_section": {"type": "STRING"},
            "explanation_of_changes": {"type": "STRING"},
        },
        "required": ["original_section", "improved_section"],
    },
)
