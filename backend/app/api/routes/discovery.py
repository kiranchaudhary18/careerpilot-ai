"""Unified multi-provider job discovery, match details, and provider status routes."""

from datetime import datetime, timezone
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.api.dependencies.auth import get_current_user, get_optional_current_user
from app.api.routes.youth4work import _get_user_resume_profile
from app.core.exceptions import AppException, NotFoundError
from app.db.session import get_db
from app.jobs.discovery import (
    discover_jobs,
    get_unified_job_detail,
    internal_job_to_unified,
    require_existing_job,
    save_unified_job,
)
from app.jobs.matching import compute_unified_job_match
from app.jobs.providers.jobicy_provider import get_jobicy_provider
from app.jobs.providers.youth4work_provider import get_youth4work_provider
from app.jobs.schemas import (
    MatchDetailsResponse,
    ProviderStatusItem,
    UnifiedDiscoveryResponse,
    UnifiedJobRecord,
    parse_qualified_id,
)
from app.models.user import User
from app.schemas.job import JobResponse, SavedJobResponse

router = APIRouter(prefix="/jobs", tags=["Unified Job Discovery"])


@router.get(
    "/discover",
    response_model=UnifiedDiscoveryResponse,
    summary="Discover live jobs across Youth4work and Jobicy with unified ranking",
)
async def discover_jobs_endpoint(
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User | None, Depends(get_optional_current_user)],
    query: str | None = Query(default=None, max_length=120),
    location: str | None = Query(default=None, max_length=100),
    job_type: str | None = Query(default=None, alias="type", max_length=40),
    provider: str | None = Query(default="all", max_length=30),
    skills: str | None = Query(default=None, max_length=300),
    remote_only: bool = Query(default=False),
    min_match_score: float = Query(default=0.0, ge=0.0, le=100.0),
    scope: Literal["all", "india", "remote"] = Query(default="all"),
    use_resume_queries: bool = Query(default=False),
    resume_id: str | None = Query(default=None, max_length=36),
    page: int = Query(default=1, ge=1, le=50),
    page_size: int = Query(default=20, ge=1, le=50),
) -> UnifiedDiscoveryResponse:
    used_resume_id, profile = _get_user_resume_profile(db, current_user, resume_id=resume_id)
    if use_resume_queries and profile is None:
        raise NotFoundError(
            "No completed resume analysis found. Upload and analyze a resume first for personalized multi-provider matching."
        )
    return await discover_jobs(
        db=db,
        current_user=current_user,
        profile=profile,
        resume_id_used=used_resume_id,
        query=query,
        location=location,
        job_type=job_type,
        provider_filter=provider,
        skills=skills,
        remote_only=remote_only,
        min_match_score=min_match_score,
        scope=scope,
        use_resume_queries=use_resume_queries,
        page=page,
        page_size=page_size,
    )


@router.get(
    "/providers/status",
    response_model=list[ProviderStatusItem],
    summary="Check live operational status of Youth4work and Jobicy providers",
)
async def providers_status_endpoint() -> list[ProviderStatusItem]:
    now = datetime.now(timezone.utc)
    items: list[ProviderStatusItem] = []

    try:
        y_res = await get_youth4work_provider().search_jobs(query="Software Developer", page=1)
        items.append(
            ProviderStatusItem(
                provider="youth4work",
                display_name="Youth4work",
                status="operational",
                auth_required=False,
                count_returned=len(y_res.results),
                checked_at=now,
                attribution_url="https://www.cos.youth4work.com/jobs",
            )
        )
    except AppException as exc:
        items.append(
            ProviderStatusItem(
                provider="youth4work",
                display_name="Youth4work",
                status="unavailable",
                auth_required=False,
                error_message=exc.message,
                checked_at=now,
                attribution_url="https://www.cos.youth4work.com/jobs",
            )
        )

    try:
        j_res = await get_jobicy_provider().fetch_jobs(count=5)
        items.append(
            ProviderStatusItem(
                provider="jobicy",
                display_name="Jobicy",
                status="operational",
                auth_required=False,
                count_returned=len(j_res),
                checked_at=now,
                attribution_url="https://jobicy.com",
            )
        )
    except AppException as exc:
        items.append(
            ProviderStatusItem(
                provider="jobicy",
                display_name="Jobicy",
                status="unavailable",
                auth_required=False,
                error_message=exc.message,
                checked_at=now,
                attribution_url="https://jobicy.com",
            )
        )

    return items


@router.get(
    "/discover/{qualified_id}",
    response_model=UnifiedJobRecord,
    summary="Get full live details for a provider-qualified job ('jobicy:<id>' or 'youth4work:<id>')",
)
async def get_discovered_job_detail_endpoint(
    qualified_id: str,
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User | None, Depends(get_optional_current_user)],
    resume_id: str | None = Query(default=None, max_length=36),
) -> UnifiedJobRecord:
    record = await get_unified_job_detail(qualified_id, db=db, current_user=current_user)
    _used_rid, profile = _get_user_resume_profile(db, current_user, resume_id=resume_id)
    if profile is not None:
        record = record.model_copy(update={"match": compute_unified_job_match(profile, record)})
    return record


@router.post(
    "/discover/{qualified_id}/save",
    response_model=SavedJobResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Cache and bookmark a provider-qualified external job",
)
async def save_discovered_job_endpoint(
    qualified_id: str,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> SavedJobResponse:
    saved, job_row = await save_unified_job(
        qualified_id,
        db=db,
        current_user=current_user,
    )
    return SavedJobResponse(
        id=saved.id,
        job_id=saved.job_id,
        created_at=saved.created_at,
        job=JobResponse.model_validate(job_row),
    )


@router.get(
    "/{job_id}/match-details",
    response_model=MatchDetailsResponse,
    summary="Get deterministic resume match breakdown for a provider-qualified or stored job",
)
async def job_match_details_endpoint(
    job_id: str,
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User | None, Depends(get_optional_current_user)],
    resume_id: str | None = Query(default=None, max_length=36),
) -> MatchDetailsResponse:
    prov, _ext = parse_qualified_id(job_id)
    if prov is not None:
        record = await get_unified_job_detail(job_id, db=db, current_user=current_user)
    else:
        job_row = require_existing_job(db, job_id)
        record = internal_job_to_unified(job_row)

    used_rid, profile = _get_user_resume_profile(db, current_user, resume_id=resume_id)
    match_obj = compute_unified_job_match(profile, record) if profile is not None else None
    msg = (
        None
        if profile is not None
        else "Upload and analyze your resume to compute deterministic match percentages."
    )
    return MatchDetailsResponse(
        qualified_id=record.qualified_id,
        provider=record.provider,
        title=record.title,
        company=record.company,
        job_status=record.job_status,
        job_url=record.job_url,
        application_url=record.application_url,
        resume_id_used=used_rid,
        match=match_obj,
        message=msg,
    )
