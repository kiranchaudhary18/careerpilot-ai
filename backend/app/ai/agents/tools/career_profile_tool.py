"""Tool 6: Read-only authenticated user profile, career context, and resume IDs."""

from pydantic import BaseModel, ConfigDict

from app.ai.agents.memory import get_or_create_career_context, serialize_career_context
from app.ai.agents.tools import ToolContext, ToolDefinition
from app.services.resume_service import list_user_resumes


class GetCareerProfileArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")


def _run_get_career_profile(ctx: ToolContext, _args: GetCareerProfileArgs) -> dict:
    context = get_or_create_career_context(ctx.db, ctx.user)
    resumes = list_user_resumes(ctx.db, ctx.user)
    return {
        "user": {
            "id": ctx.user.id,
            "full_name": ctx.user.full_name,
            "email": ctx.user.email,
        },
        "career_preferences": serialize_career_context(context),
        "resumes": [
            {
                "resume_id": r.id,
                "original_filename": r.original_filename,
                "file_type": r.file_type,
                "upload_status": r.upload_status,
            }
            for r in resumes
        ],
    }


GET_CAREER_PROFILE_TOOL = ToolDefinition(
    name="get_career_profile",
    description=(
        "Retrieve the authenticated user's profile, explicit career preferences, "
        "and list of uploaded resume IDs (read-only)."
    ),
    args_schema=GetCareerProfileArgs,
    handler=_run_get_career_profile,
    parameters_json_schema={
        "type": "OBJECT",
        "properties": {},
    },
)
