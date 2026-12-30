"""Live Youth4work job search, resume-based matching, details, and bookmark routes."""

from typing import Annotated, Any

from fastapi import APIRouter, Depends, Query, status
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.dependencies.auth import get_current_user, get_optional_current_user
from app.core.exceptions import NotFoundError
from app.db.session import get_db
from app.jobs.matching import (
    compute_live_job_match,
    generate_queries_from_profile,
    profile_from_extracted,
)
from app.jobs.providers.youth4work_provider import (
    NormalizedJobDetail,
    NormalizedJobSummary,
    get_youth4work_provider,
)
from app.models.job import Job, SavedJob
from app.models.resume import Resume
from app.models.user import User
from app.schemas.job import JobResponse, SavedJobResponse
from app.services.resume_analysis_service import get_latest_completed_analysis

router = APIRouter(prefix="/jobs/live", tags=["Live Jobs (Youth4work)"])


class LiveJobMatchBreakdown(BaseModel):
    match_percentage: float
    matched_skills: list[str]
    missing_skills: list[str]
    experience_compatibility: str
    score_breakdown: dict[str, float]
    match_explanation: str


class LiveJobItem(BaseModel):
    job_id: int
    title: str
    company: str
    city: str | None = None
    job_type: str | None = None
    experience_years: str | None = None
    salary_display: str | None = None
    skills: list[str] = Field(default_factory=list)
    government: bool = False
    posted: str | None = None
    url: str | None = None
    source: str = "youth4work"
    saved: bool = False
    match: LiveJobMatchBreakdown | None = None


class LiveJobSearchResponse(BaseModel):
    query: str
    city: str | None = None
    job_type: str | None = None
    page: int
    page_size: int
    has_more: bool
    queries_used: list[str] = Field(default_factory=list)
    resume_id_used: str | None = None
    items: list[LiveJobItem] = Field(default_factory=list)
    browse_all_url: str | None = None


class LiveJobDetailResponse(LiveJobItem):
    state: str | None = None
    company_url: str | None = None
    company_about: str | None = None
    company_website: str | None = None
    courses: list[str] = Field(default_factory=list)
    summary: str | None = None
    description: str | None = None
    apply_url: str | None = None
    how_to_apply: str | None = None


def _get_user_resume_profile(
    db: Session,
    user: User | None,
    resume_id: str | None = None,
) -> tuple[str | None, Any | None]:
    if user is None:
        return None, None
    if resume_id:
        res = db.execute(
            select(Resume).where(Resume.id == resume_id, Resume.user_id == user.id)
        ).scalar_one_or_none()
        if res is None:
            raise NotFoundError("Selected resume not found")
        analysis = get_latest_completed_analysis(db, user, res.id)
        if analysis and analysis.extracted_resume_data:
            return res.id, profile_from_extracted(analysis.extracted_resume_data)
        return res.id, None

    resumes = list(
        db.execute(
            select(Resume)
            .where(Resume.user_id == user.id)
            .order_by(Resume.created_at.desc())
        )
        .scalars()
        .all()
    )
    for res in resumes:
        analysis = get_latest_completed_analysis(db, user, res.id)
        if analysis and analysis.extracted_resume_data:
            return res.id, profile_from_extracted(analysis.extracted_resume_data)
    return None, None


def _saved_urls_for_user(db: Session, user: User | None) -> set[str]:
    if user is None:
        return set()
    urls = (
        db.execute(
            select(Job.job_url)
            .join(SavedJob, SavedJob.job_id == Job.id)
            .where(SavedJob.user_id == user.id, Job.source == "youth4work")
        )
        .scalars()
        .all()
    )
    return {u for u in urls if u}


def _to_live_item(
    job: NormalizedJobSummary,
    *,
    profile: Any | None,
    preferred_city: str | None,
    preferred_type: str | None,
    saved_urls: set[str],
) -> LiveJobItem:
    match_obj = None
    if profile is not None:
        m = compute_live_job_match(
            profile,
            job,
            preferred_city=preferred_city,
            preferred_type=preferred_type,
        )
        match_obj = LiveJobMatchBreakdown(**m.__dict__)
    return LiveJobItem(
        job_id=job.job_id,
        title=job.title,
        company=job.company,
        city=job.city,
        job_type=job.job_type,
        experience_years=job.experience_years,
        salary_display=job.salary_display,
        skills=job.skills,
        government=job.government,
        posted=job.posted,
        url=job.url,
        source=job.source,
        saved=bool(job.url and job.url in saved_urls),
        match=match_obj,
    )


@router.get("/search", response_model=LiveJobSearchResponse)
async def search_live_jobs_endpoint(
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User | None, Depends(get_optional_current_user)],
    query: str = Query(..., min_length=1, max_length=120),
    city: str | None = Query(default=None, max_length=100),
    job_type: str | None = Query(default=None, alias="type", max_length=40),
    skills: str | None = Query(default=None, max_length=300),
    min_match_score: float = Query(default=0.0, ge=0.0, le=100.0),
    resume_id: str | None = Query(default=None, max_length=36),
    page: int = Query(default=1, ge=1, le=50),
) -> LiveJobSearchResponse:
    provider = get_youth4work_provider()
    page_data = await provider.search_jobs(
        query=query,
        city=city,
        job_type=job_type,
        page=page,
    )
    used_resume_id, profile = _get_user_resume_profile(db, current_user, resume_id=resume_id)
    saved_urls = _saved_urls_for_user(db, current_user)

    skill_filters = [s.strip().lower() for s in (skills or "").split(",") if s.strip()]
    items: list[LiveJobItem] = []
    for raw_job in page_data.results:
        item = _to_live_item(
            raw_job,
            profile=profile,
            preferred_city=city,
            preferred_type=job_type,
            saved_urls=saved_urls,
        )
        if skill_filters:
            hay = " ".join(item.skills).lower()
            if not all(sf in hay for sf in skill_filters):
                continue
        if min_match_score > 0 and (item.match is None or item.match.match_percentage < min_match_score):
            continue
        items.append(item)

    if profile is not None:
        items.sort(key=lambda x: x.match.match_percentage if x.match else 0.0, reverse=True)

    return LiveJobSearchResponse(
        query=page_data.query,
        city=page_data.city,
        job_type=page_data.job_type,
        page=page_data.page,
        page_size=page_data.page_size,
        has_more=page_data.has_more,
        queries_used=[page_data.query],
        resume_id_used=used_resume_id,
        items=items,
        browse_all_url=page_data.browse_all_url,
    )


@router.get("/recommended", response_model=LiveJobSearchResponse)
async def recommended_live_jobs_endpoint(
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
    city: str | None = Query(default=None, max_length=100),
    job_type: str | None = Query(default=None, alias="type", max_length=40),
    min_match_score: float = Query(default=0.0, ge=0.0, le=100.0),
    resume_id: str | None = Query(default=None, max_length=36),
    page: int = Query(default=1, ge=1, le=50),
) -> LiveJobSearchResponse:
    used_resume_id, profile = _get_user_resume_profile(db, current_user, resume_id=resume_id)
    if profile is None:
        raise NotFoundError(
            "No completed resume analysis found. Upload and analyze a resume first for personalized live matching."
        )

    queries = generate_queries_from_profile(profile, max_queries=3)
    provider = get_youth4work_provider()
    saved_urls = _saved_urls_for_user(db, current_user)

    seen_ids: set[int] = set()
    combined: list[LiveJobItem] = []
    any_more = False
    browse_all_url: str | None = None

    for q in queries:
        page_data = await provider.search_jobs(
            query=q,
            city=city,
            job_type=job_type,
            page=page,
        )
        if page_data.has_more:
            any_more = True
        if not browse_all_url and page_data.browse_all_url:
            browse_all_url = page_data.browse_all_url
        for raw_job in page_data.results:
            if raw_job.job_id in seen_ids:
                continue
            seen_ids.add(raw_job.job_id)
            item = _to_live_item(
                raw_job,
                profile=profile,
                preferred_city=city,
                preferred_type=job_type,
                saved_urls=saved_urls,
            )
            if min_match_score > 0 and (item.match is None or item.match.match_percentage < min_match_score):
                continue
            combined.append(item)

    combined.sort(key=lambda x: x.match.match_percentage if x.match else 0.0, reverse=True)
    return LiveJobSearchResponse(
        query=", ".join(queries),
        city=city,
        job_type=job_type,
        page=page,
        page_size=20,
        has_more=any_more,
        queries_used=queries,
        resume_id_used=used_resume_id,
        items=combined,
        browse_all_url=browse_all_url,
    )


@router.get("/{job_id}", response_model=LiveJobDetailResponse)
async def get_live_job_detail_endpoint(
    job_id: int,
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User | None, Depends(get_optional_current_user)],
    resume_id: str | None = Query(default=None, max_length=36),
) -> LiveJobDetailResponse:
    provider = get_youth4work_provider()
    detail: NormalizedJobDetail = await provider.get_job(job_id)
    _used_rid, profile = _get_user_resume_profile(db, current_user, resume_id=resume_id)
    saved_urls = _saved_urls_for_user(db, current_user)

    match_obj = None
    if profile is not None:
        m = compute_live_job_match(profile, detail)
        match_obj = LiveJobMatchBreakdown(**m.__dict__)

    return LiveJobDetailResponse(
        job_id=detail.job_id,
        title=detail.title,
        company=detail.company,
        city=detail.city,
        state=detail.state,
        job_type=detail.job_type,
        experience_years=detail.experience_years,
        salary_display=detail.salary_display,
        skills=detail.skills,
        government=detail.government,
        posted=detail.posted,
        url=detail.url,
        apply_url=detail.apply_url,
        how_to_apply=detail.how_to_apply,
        company_url=detail.company_url,
        company_about=detail.company_about,
        company_website=detail.company_website,
        courses=detail.courses,
        summary=detail.summary,
        description=detail.description,
        source=detail.source,
        saved=bool((detail.url and detail.url in saved_urls) or (detail.apply_url and detail.apply_url in saved_urls)),
        match=match_obj,
    )


@router.post("/{job_id}/save", response_model=SavedJobResponse, status_code=status.HTTP_201_CREATED)
async def save_live_job_endpoint(
    job_id: int,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> SavedJobResponse:
    """Cache the real Youth4work job into `jobs` (deduped by URL) and bookmark in `saved_jobs`."""
    provider = get_youth4work_provider()
    detail = await provider.get_job(job_id)
    canonical_url = (detail.url or detail.apply_url or f"https://www.cos.youth4work.com/jobs/{detail.job_id}")[:500]

    job_row = db.execute(
        select(Job).where(Job.job_url == canonical_url, Job.source == "youth4work")
    ).scalar_one_or_none()

    if job_row is None:
        job_row = Job(
            title=detail.title[:200] or f"Youth4work Job {detail.job_id}",
            company_name=detail.company[:200] or "Unknown Company",
            company_description=detail.company_about,
            location=(detail.city or detail.state or "Not specified")[:200],
            employment_type=(detail.job_type or "full-time")[:60],
            experience_min=detail.experience_min,
            experience_max=detail.experience_max,
            salary_min=detail.salary_min,
            salary_max=detail.salary_max,
            description=detail.description or detail.summary or "See original Youth4work posting.",
            responsibilities=[],
            required_skills=detail.skills,
            preferred_skills=[],
            education_requirements=", ".join(detail.courses) if detail.courses else None,
            job_url=canonical_url,
            source="youth4work",
            is_active=True,
        )
        db.add(job_row)
        db.flush()

    saved = db.execute(
        select(SavedJob).where(SavedJob.user_id == current_user.id, SavedJob.job_id == job_row.id)
    ).scalar_one_or_none()
    if saved is None:
        saved = SavedJob(user_id=current_user.id, job_id=job_row.id)
        db.add(saved)
    db.commit()
    db.refresh(saved)
    db.refresh(job_row)

    return SavedJobResponse(
        id=saved.id,
        job_id=saved.job_id,
        created_at=saved.created_at,
        job=JobResponse.model_validate(job_row),
    )
