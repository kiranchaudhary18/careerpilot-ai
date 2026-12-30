"""Tool 3: Compare candidate resume skills against a specific stored job."""

from pydantic import BaseModel, ConfigDict, Field

from app.ai.agents.tools import ToolContext, ToolDefinition
from app.services.matching_service import get_skill_gaps_for_job


class AnalyzeSkillGapsArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")

    resume_id: str = Field(..., min_length=1)
    job_id: str = Field(..., min_length=1)


def _run_analyze_skill_gaps(ctx: ToolContext, args: AnalyzeSkillGapsArgs) -> dict:
    resume, job, report = get_skill_gaps_for_job(
        ctx.db,
        ctx.user,
        args.job_id,
        resume_id=args.resume_id,
    )
    return {
        "resume_id": resume.id,
        "job_id": job.id,
        "job_title": job.title,
        "company_name": job.company_name,
        "existing_matching_skills": report.matching_skills,
        "required_skills": list(job.required_skills or []),
        "missing_required_skills": report.missing_required_skills,
        "missing_preferred_skills": report.missing_preferred_skills,
        "prioritized_gaps": [item.model_dump() for item in report.skill_gaps],
        "coverage_ratio": report.coverage_ratio,
    }


ANALYZE_SKILL_GAPS_TOOL = ToolDefinition(
    name="analyze_skill_gaps",
    description=(
        "Compare a candidate's resume skills against a stored job's required and preferred skills, "
        "returning prioritized gaps and learning recommendations."
    ),
    args_schema=AnalyzeSkillGapsArgs,
    handler=_run_analyze_skill_gaps,
    parameters_json_schema={
        "type": "OBJECT",
        "properties": {
            "resume_id": {"type": "STRING"},
            "job_id": {"type": "STRING"},
        },
        "required": ["resume_id", "job_id"],
    },
)
