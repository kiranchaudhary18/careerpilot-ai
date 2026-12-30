"""LangGraph tools for Unified Career Profile, Readiness, Comparisons, Reviews & Milestones.

Guardrail: `manage_career_milestones` allows listing or creating pending milestones only;
it NEVER completes, overwrites, or deletes milestones without explicit user REST action.
"""

from datetime import date
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from app.ai.agents.tools import ToolContext, ToolDefinition
from app.core.exceptions import AuthorizationError
from app.services.career_intelligence_service import (
    assess_user_readiness,
    build_unified_career_profile,
    compare_user_career_paths,
    create_milestone,
    create_weekly_career_review,
    generate_proactive_recommendations,
    list_milestones,
    list_user_recommendations,
)


class EmptyArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")


class AssessReadinessArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")

    target_role: str = Field(..., min_length=2, max_length=200)
    resume_id: str | None = Field(default=None, max_length=36)
    job_id: str | None = Field(default=None, max_length=36)
    required_skills: list[str] = Field(default_factory=list)


class ComparePathsArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")

    path_a_name: str = Field(..., min_length=2, max_length=120)
    path_a_skills: list[str] = Field(default_factory=list)
    path_b_name: str = Field(..., min_length=2, max_length=120)
    path_b_skills: list[str] = Field(default_factory=list)


class WeeklyReviewArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")

    period_start: str | None = None
    period_end: str | None = None


class ManageMilestonesArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")

    action: Literal["list", "create"] = "list"
    title: str | None = Field(default=None, max_length=200)
    description: str = Field(default="", max_length=1000)


def _handle_unified_profile(ctx: ToolContext, _args: EmptyArgs) -> dict:
    return build_unified_career_profile(ctx.db, ctx.user).model_dump()


def _handle_readiness(ctx: ToolContext, args: AssessReadinessArgs) -> dict:
    return assess_user_readiness(
        ctx.db,
        ctx.user,
        target_role=args.target_role,
        resume_id=args.resume_id,
        job_id=args.job_id,
        required_skills=args.required_skills,
    ).model_dump()


def _handle_personalized_recs(ctx: ToolContext, _args: EmptyArgs) -> dict:
    rows = list_user_recommendations(ctx.db, ctx.user)
    return {
        "total": len(rows),
        "recommendations": [
            {
                "id": r.id,
                "title": r.title,
                "category": r.category,
                "priority": r.priority,
                "reason": r.reason,
                "suggested_action": r.suggested_action,
                "status": r.status,
            }
            for r in rows
        ],
    }


def _handle_compare_paths(ctx: ToolContext, args: ComparePathsArgs) -> dict:
    return compare_user_career_paths(
        ctx.db,
        ctx.user,
        path_a_name=args.path_a_name,
        path_a_skills=args.path_a_skills,
        path_b_name=args.path_b_name,
        path_b_skills=args.path_b_skills,
    ).model_dump()


def _handle_weekly_review(ctx: ToolContext, args: WeeklyReviewArgs) -> dict:
    start = date.fromisoformat(args.period_start) if args.period_start else None
    end = date.fromisoformat(args.period_end) if args.period_end else None
    review = create_weekly_career_review(
        ctx.db, ctx.user, period_start=start, period_end=end, gemini_client=ctx.gemini_client
    )
    return {
        "review_id": review.id,
        "period_start": review.period_start.isoformat(),
        "period_end": review.period_end.isoformat(),
        "metrics_snapshot": review.metrics_snapshot,
        "ai_summary": review.ai_summary,
    }


def _handle_milestones(ctx: ToolContext, args: ManageMilestonesArgs) -> dict:
    if args.action == "list":
        rows = list_milestones(ctx.db, ctx.user)
        return {
            "total": len(rows),
            "milestones": [
                {"id": m.id, "title": m.title, "status": m.status, "category": m.category}
                for m in rows
            ],
        }
    if args.action == "create":
        if not args.title or not args.title.strip():
            raise AuthorizationError("Milestone title is required to create a pending milestone")
        ms = create_milestone(ctx.db, ctx.user, title=args.title, description=args.description)
        return {
            "id": ms.id,
            "title": ms.title,
            "status": ms.status,
            "notice": "Created as pending. Explicit user confirmation is required to mark complete.",
        }
    raise AuthorizationError("Only 'list' and 'create' are permitted via assistant tool.")


def _handle_proactive_recs(ctx: ToolContext, _args: EmptyArgs) -> dict:
    rows = generate_proactive_recommendations(ctx.db, ctx.user)
    return {
        "total": len(rows),
        "recommendations": [
            {
                "id": r.id,
                "title": r.title,
                "category": r.category,
                "priority": r.priority,
                "status": r.status,
                "reason": r.reason,
            }
            for r in rows
        ],
    }


GET_UNIFIED_CAREER_PROFILE_TOOL = ToolDefinition(
    name="get_unified_career_profile",
    description="Aggregate verified and user-reported career profile data across resumes, jobs, interviews, goals, and roadmap.",
    args_schema=EmptyArgs,
    handler=_handle_unified_profile,
    parameters_json_schema={"type": "OBJECT", "properties": {}},
)

ASSESS_CAREER_READINESS_TOOL = ToolDefinition(
    name="assess_career_readiness",
    description="Deterministically score readiness (0-100) for a target role across skills, resume, projects, interviews, experience, and education.",
    args_schema=AssessReadinessArgs,
    handler=_handle_readiness,
    parameters_json_schema={
        "type": "OBJECT",
        "properties": {
            "target_role": {"type": "STRING"},
            "resume_id": {"type": "STRING"},
            "job_id": {"type": "STRING"},
            "required_skills": {"type": "ARRAY", "items": {"type": "STRING"}},
        },
        "required": ["target_role"],
    },
)

GET_PERSONALIZED_CAREER_RECOMMENDATIONS_TOOL = ToolDefinition(
    name="get_personalized_career_recommendations",
    description="List stored evidence-backed career recommendations for the authenticated user.",
    args_schema=EmptyArgs,
    handler=_handle_personalized_recs,
    parameters_json_schema={"type": "OBJECT", "properties": {}},
)

COMPARE_CAREER_PATHS_TOOL = ToolDefinition(
    name="compare_career_paths",
    description="Compare two career paths using verified user skills, projects, and active DB job records.",
    args_schema=ComparePathsArgs,
    handler=_handle_compare_paths,
    parameters_json_schema={
        "type": "OBJECT",
        "properties": {
            "path_a_name": {"type": "STRING"},
            "path_a_skills": {"type": "ARRAY", "items": {"type": "STRING"}},
            "path_b_name": {"type": "STRING"},
            "path_b_skills": {"type": "ARRAY", "items": {"type": "STRING"}},
        },
        "required": ["path_a_name", "path_b_name"],
    },
)

GENERATE_WEEKLY_CAREER_REVIEW_TOOL = ToolDefinition(
    name="generate_weekly_career_review",
    description="Generate a duplicate-safe weekly career review combining exact DB totals with AI coaching.",
    args_schema=WeeklyReviewArgs,
    handler=_handle_weekly_review,
    parameters_json_schema={
        "type": "OBJECT",
        "properties": {
            "period_start": {"type": "STRING"},
            "period_end": {"type": "STRING"},
        },
    },
)

MANAGE_CAREER_MILESTONES_TOOL = ToolDefinition(
    name="manage_career_milestones",
    description="List or create pending career milestones. Cannot mark milestones complete or delete them automatically.",
    args_schema=ManageMilestonesArgs,
    handler=_handle_milestones,
    parameters_json_schema={
        "type": "OBJECT",
        "properties": {
            "action": {"type": "STRING"},
            "title": {"type": "STRING"},
            "description": {"type": "STRING"},
        },
    },
)

GET_PROACTIVE_CAREER_RECOMMENDATIONS_TOOL = ToolDefinition(
    name="get_proactive_career_recommendations",
    description="Run deterministic rules to generate deduplicated, evidence-backed proactive recommendations.",
    args_schema=EmptyArgs,
    handler=_handle_proactive_recs,
    parameters_json_schema={"type": "OBJECT", "properties": {}},
)
