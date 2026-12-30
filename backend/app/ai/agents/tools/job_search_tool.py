"""Tool 2: Search and rank stored jobs using Step 5 semantic and hybrid matching."""

from pydantic import BaseModel, ConfigDict, Field

from app.ai.agents.tools import ToolContext, ToolDefinition
from app.ai.services.job_matching_service import CandidatePreferences
from app.services.job_service import list_jobs
from app.services.matching_service import generate_matches_for_resume


class SearchMatchingJobsArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")

    resume_id: str = Field(..., min_length=1, description="UUID of the authenticated user's resume.")
    query: str | None = Field(default=None, max_length=300)
    location: str | None = Field(default=None, max_length=200)
    employment_type: str | None = Field(default=None, max_length=60)
    result_limit: int = Field(default=5, ge=1, le=20)


def _run_search_matching_jobs(ctx: ToolContext, args: SearchMatchingJobsArgs) -> dict:
    prefs = CandidatePreferences(
        preferred_location=args.location,
        preferred_employment_type=args.employment_type,
    )
    pairs = generate_matches_for_resume(
        ctx.db,
        ctx.user,
        args.resume_id,
        preferences=prefs,
        limit=args.result_limit,
    )
    items = []
    for match_row, job in pairs:
        if args.query and args.query.strip():
            q_lower = args.query.strip().lower()
            hay = f"{job.title} {job.company_name} {job.description} {' '.join(job.required_skills or [])}".lower()
            if not any(tok in hay for tok in q_lower.split() if len(tok) > 2):
                continue
        items.append(
            {
                "job_id": job.id,
                "title": job.title,
                "company_name": job.company_name,
                "location": job.location,
                "employment_type": job.employment_type,
                "match_score": match_row.overall_score,
                "matching_skills": match_row.matching_skills,
                "missing_skills": match_row.missing_skills,
                "job_url": job.job_url,
                "source": job.source,
            }
        )
    if not items and args.query:
        # Return unfiltered ranked real matches if keyword filter was overly narrow.
        items = [
            {
                "job_id": job.id,
                "title": job.title,
                "company_name": job.company_name,
                "location": job.location,
                "employment_type": job.employment_type,
                "match_score": match_row.overall_score,
                "matching_skills": match_row.matching_skills,
                "missing_skills": match_row.missing_skills,
                "job_url": job.job_url,
                "source": job.source,
            }
            for match_row, job in pairs[: args.result_limit]
        ]

    # Ensure we only ever report actual DB records
    return {
        "resume_id": args.resume_id,
        "count": len(items),
        "jobs": items,
    }


SEARCH_MATCHING_JOBS_TOOL = ToolDefinition(
    name="search_matching_jobs",
    description=(
        "Find and rank actual stored job listings matching the user's resume using the "
        "Step 5 hybrid matching engine. Supports optional query, location, employment_type, and result_limit."
    ),
    args_schema=SearchMatchingJobsArgs,
    handler=_run_search_matching_jobs,
    parameters_json_schema={
        "type": "OBJECT",
        "properties": {
            "resume_id": {"type": "STRING"},
            "query": {"type": "STRING"},
            "location": {"type": "STRING"},
            "employment_type": {"type": "STRING"},
            "result_limit": {"type": "INTEGER"},
        },
        "required": ["resume_id"],
    },
)
