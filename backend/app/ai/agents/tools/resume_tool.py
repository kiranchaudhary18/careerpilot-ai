"""Tool 1: Retrieve or execute Step 4 resume analysis for an owned resume."""

from pydantic import BaseModel, ConfigDict, Field

from app.ai.agents.tools import ToolContext, ToolDefinition
from app.services.resume_analysis_service import (
    analyze_resume,
    get_latest_completed_analysis,
)
from app.services.resume_service import get_user_resume_by_id


class AnalyzeResumeArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")

    resume_id: str = Field(..., min_length=1, description="UUID of the user's uploaded resume.")


def _run_analyze_resume(ctx: ToolContext, args: AnalyzeResumeArgs) -> dict:
    resume = get_user_resume_by_id(ctx.db, ctx.user, args.resume_id)
    analysis = get_latest_completed_analysis(ctx.db, ctx.user, resume.id)
    if analysis is None:
        analysis = analyze_resume(
            ctx.db,
            ctx.user,
            resume.id,
            force_new=False,
            gemini_client=ctx.gemini_client,
        )
    result = analysis.analysis_result or {}
    return {
        "resume_id": resume.id,
        "analysis_id": analysis.id,
        "overall_score": analysis.overall_score,
        "category_scores": analysis.category_scores,
        "summary": result.get("summary"),
        "strengths": result.get("strengths", []),
        "weaknesses": result.get("weaknesses", []),
        "ats_suggestions": result.get("ats_suggestions", []),
        "recommended_actions": result.get("recommended_actions", []),
    }


ANALYZE_RESUME_TOOL = ToolDefinition(
    name="analyze_resume",
    description=(
        "Retrieve or run resume analysis for an authenticated user's uploaded resume_id. "
        "Returns overall score, category scores, strengths, weaknesses, ATS suggestions, and actions."
    ),
    args_schema=AnalyzeResumeArgs,
    handler=_run_analyze_resume,
    parameters_json_schema={
        "type": "OBJECT",
        "properties": {
            "resume_id": {
                "type": "STRING",
                "description": "UUID of the authenticated user's resume.",
            }
        },
        "required": ["resume_id"],
    },
)
