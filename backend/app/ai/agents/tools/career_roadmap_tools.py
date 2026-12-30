"""LangGraph tools for Career Goals, Learning Plans, Progress Tracking, and Projects.

Preserves existing `generate_career_roadmap` (tool #5).
Guardrail: `update_learning_progress` refuses to mark tasks 'completed' automatically
without explicit user action through the API.
"""

from pydantic import BaseModel, ConfigDict, Field

from app.ai.agents.tools import ToolContext, ToolDefinition
from app.ai.roadmap.schemas import ProficiencyLevel, TaskStatus
from app.core.exceptions import AuthorizationError
from app.schemas.career_roadmap import CareerGoalCreate
from app.services.career_roadmap_service import (
    create_career_goal,
    get_project_recommendations_for_user,
    list_learning_schedule,
    list_verified_resources,
    run_and_store_progress_analysis,
    update_task_progress,
)


class CreateCareerGoalArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")

    target_role: str = Field(..., min_length=2, max_length=200)
    current_experience_level: ProficiencyLevel = "beginner"
    current_skills: list[str] = Field(default_factory=list)
    target_skills: list[str] = Field(default_factory=list)
    weekly_hours: float = Field(default=10.0, gt=0.0, le=80.0)


class GetLearningRecsArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")

    skills: list[str] = Field(default_factory=list)


class GetDailyPlanArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")

    roadmap_id: str | None = Field(default=None, max_length=36)


class UpdateLearningProgressArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")

    task_id: str = Field(..., min_length=1, max_length=36)
    status: TaskStatus
    actual_hours_spent: float | None = Field(default=None, ge=0.0, le=200.0)
    notes: str | None = Field(default=None, max_length=1000)


class AnalyzeProgressArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")

    roadmap_id: str | None = Field(default=None, max_length=36)


class RecommendProjectsArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")

    goal_id: str | None = Field(default=None, max_length=36)


def _handle_create_goal(ctx: ToolContext, args: CreateCareerGoalArgs) -> dict:
    goal = create_career_goal(
        ctx.db,
        ctx.user,
        CareerGoalCreate(
            target_role=args.target_role,
            current_experience_level=args.current_experience_level,
            current_skills=args.current_skills,
            target_skills=args.target_skills,
            weekly_hours=args.weekly_hours,
        ),
    )
    return {
        "goal_id": goal.id,
        "target_role": goal.target_role,
        "weekly_hours": goal.weekly_hours,
        "current_experience_level": goal.current_experience_level,
    }


def _handle_get_learning_recs(ctx: ToolContext, args: GetLearningRecsArgs) -> dict:
    items = list_verified_resources(ctx.db, ctx.user, skills=args.skills or None)
    return {"total": len(items), "resources": [r.model_dump() for r in items]}


def _handle_get_daily_plan(ctx: ToolContext, args: GetDailyPlanArgs) -> dict:
    slots = list_learning_schedule(ctx.db, ctx.user, roadmap_id=args.roadmap_id)
    return {
        "total": len(slots),
        "schedule": [
            {
                "schedule_id": s.id,
                "task_id": s.task_id,
                "scheduled_date": s.scheduled_date.isoformat(),
                "planned_hours": s.planned_hours,
                "priority": s.priority,
                "is_rest_day": s.is_rest_day,
                "status": s.status,
            }
            for s in slots[:21]
        ],
    }


def _handle_update_progress(ctx: ToolContext, args: UpdateLearningProgressArgs) -> dict:
    if args.status == "completed":
        raise AuthorizationError(
            "The assistant cannot mark roadmap tasks completed automatically. "
            "Please confirm completion explicitly via PATCH /api/v1/career/tasks/{task_id}/progress."
        )
    updated = update_task_progress(
        ctx.db,
        ctx.user,
        args.task_id,
        status=args.status,
        actual_hours_spent=args.actual_hours_spent,
        notes=args.notes,
    )
    return updated.model_dump()


def _handle_analyze_progress(ctx: ToolContext, args: AnalyzeProgressArgs) -> dict:
    report = run_and_store_progress_analysis(
        ctx.db, ctx.user, roadmap_id=args.roadmap_id, gemini_client=ctx.gemini_client
    )
    return {
        "report_id": report.id,
        "snapshot_metrics": report.snapshot_metrics,
        "ai_analysis": report.ai_analysis,
    }


def _handle_recommend_projects(ctx: ToolContext, args: RecommendProjectsArgs) -> dict:
    recs = get_project_recommendations_for_user(
        ctx.db, ctx.user, goal_id=args.goal_id, gemini_client=ctx.gemini_client
    )
    return recs.model_dump()


CREATE_CAREER_GOAL_TOOL = ToolDefinition(
    name="create_career_goal",
    description="Create a user-owned career goal (target role, experience level, skills, weekly study hours).",
    args_schema=CreateCareerGoalArgs,
    handler=_handle_create_goal,
    parameters_json_schema={
        "type": "OBJECT",
        "properties": {
            "target_role": {"type": "STRING"},
            "current_experience_level": {"type": "STRING"},
            "current_skills": {"type": "ARRAY", "items": {"type": "STRING"}},
            "target_skills": {"type": "ARRAY", "items": {"type": "STRING"}},
            "weekly_hours": {"type": "NUMBER"},
        },
        "required": ["target_role"],
    },
)

GET_LEARNING_RECOMMENDATIONS_TOOL = ToolDefinition(
    name="get_learning_recommendations",
    description="Return verified official documentation and validated learning resources for requested skills.",
    args_schema=GetLearningRecsArgs,
    handler=_handle_get_learning_recs,
    parameters_json_schema={
        "type": "OBJECT",
        "properties": {"skills": {"type": "ARRAY", "items": {"type": "STRING"}}},
    },
)

GET_DAILY_LEARNING_PLAN_TOOL = ToolDefinition(
    name="get_daily_learning_plan",
    description="Retrieve the user's scheduled daily/weekly study plan respecting available weekly hours.",
    args_schema=GetDailyPlanArgs,
    handler=_handle_get_daily_plan,
    parameters_json_schema={
        "type": "OBJECT",
        "properties": {"roadmap_id": {"type": "STRING"}},
    },
)

UPDATE_LEARNING_PROGRESS_TOOL = ToolDefinition(
    name="update_learning_progress",
    description=(
        "Log notes, study hours, or in_progress status on an owned roadmap task. "
        "Cannot mark tasks completed without explicit user action."
    ),
    args_schema=UpdateLearningProgressArgs,
    handler=_handle_update_progress,
    parameters_json_schema={
        "type": "OBJECT",
        "properties": {
            "task_id": {"type": "STRING"},
            "status": {"type": "STRING"},
            "actual_hours_spent": {"type": "NUMBER"},
            "notes": {"type": "STRING"},
        },
        "required": ["task_id", "status"],
    },
)

ANALYZE_CAREER_PROGRESS_TOOL = ToolDefinition(
    name="analyze_career_progress",
    description="Analyze the user's deterministic roadmap progress, interview performance, and skill gaps.",
    args_schema=AnalyzeProgressArgs,
    handler=_handle_analyze_progress,
    parameters_json_schema={
        "type": "OBJECT",
        "properties": {"roadmap_id": {"type": "STRING"}},
    },
)

RECOMMEND_CAREER_PROJECTS_TOOL = ToolDefinition(
    name="recommend_career_projects",
    description="Recommend high-value portfolio projects targeting the user's actual skill gaps and interview weaknesses.",
    args_schema=RecommendProjectsArgs,
    handler=_handle_recommend_projects,
    parameters_json_schema={
        "type": "OBJECT",
        "properties": {"goal_id": {"type": "STRING"}},
    },
)
