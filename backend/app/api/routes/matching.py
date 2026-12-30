"""Hybrid job matching and skill gap analysis API endpoints."""

from typing import Annotated

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.ai.services.job_matching_service import CandidatePreferences
from app.api.dependencies.auth import get_current_user
from app.db.session import get_db
from app.models.user import User
from app.schemas.job import JobResponse
from app.schemas.matching import (
    JobMatchResponse,
    PaginatedJobMatchesResponse,
    SkillGapApiResponse,
)
from app.services.matching_service import (
    generate_matches_for_resume,
    get_job_compatibility,
    get_skill_gaps_for_job,
    list_matches_for_resume,
)

router = APIRouter(prefix="/matching", tags=["Job Matching"])


def _to_match_response(match_row, job) -> JobMatchResponse:
    return JobMatchResponse(
        id=match_row.id,
        resume_id=match_row.resume_id,
        job_id=match_row.job_id,
        overall_score=match_row.overall_score,
        semantic_score=match_row.semantic_score,
        skill_score=match_row.skill_score,
        experience_score=match_row.experience_score,
        education_score=match_row.education_score,
        preference_score=match_row.preference_score,
        matching_skills=match_row.matching_skills,
        missing_skills=match_row.missing_skills,
        explanation=match_row.explanation,
        embedding_model=match_row.embedding_model,
        scoring_version=match_row.scoring_version,
        created_at=match_row.created_at,
        job=JobResponse.model_validate(job) if job is not None else None,
    )


@router.post(
    "/resume/{resume_id}",
    response_model=PaginatedJobMatchesResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Generate hybrid job matches for a specific resume",
)
def generate_resume_matches_endpoint(
    resume_id: str,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
    preferred_location: str | None = Query(default=None),
    preferred_employment_type: str | None = Query(default=None),
    min_salary: int | None = Query(default=None, ge=0),
    limit: int = Query(default=20, ge=1, le=50),
) -> PaginatedJobMatchesResponse:
    """Compute explainable hybrid matches and persist historical JobMatch records."""
    prefs = CandidatePreferences(
        preferred_location=preferred_location,
        preferred_employment_type=preferred_employment_type,
        min_salary_expectation=min_salary,
    )
    pairs = generate_matches_for_resume(
        db,
        current_user,
        resume_id,
        preferences=prefs,
        limit=limit,
    )
    items = [_to_match_response(match_row, job) for match_row, job in pairs]
    return PaginatedJobMatchesResponse(
        items=items,
        total=len(items),
        page=1,
        page_size=limit,
    )


@router.get(
    "/resume/{resume_id}",
    response_model=PaginatedJobMatchesResponse,
    summary="Retrieve historical job matches for a resume",
)
def list_resume_matches_endpoint(
    resume_id: str,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=50),
) -> PaginatedJobMatchesResponse:
    """Return previously persisted hybrid matches owned by the authenticated user."""
    pairs, total = list_matches_for_resume(
        db,
        current_user,
        resume_id,
        page=page,
        page_size=page_size,
    )
    items = [_to_match_response(match_row, job) for match_row, job in pairs]
    return PaginatedJobMatchesResponse(
        items=items,
        total=total,
        page=page,
        page_size=page_size,
    )


@router.get(
    "/jobs/{job_id}",
    response_model=JobMatchResponse,
    summary="Get candidate compatibility details for a specific job",
)
def get_job_compatibility_endpoint(
    job_id: str,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
    resume_id: str | None = Query(default=None),
    preferred_location: str | None = Query(default=None),
    preferred_employment_type: str | None = Query(default=None),
    min_salary: int | None = Query(default=None, ge=0),
) -> JobMatchResponse:
    """Evaluate and record compatibility for the user's resume against a job."""
    prefs = CandidatePreferences(
        preferred_location=preferred_location,
        preferred_employment_type=preferred_employment_type,
        min_salary_expectation=min_salary,
    )
    match_row, job = get_job_compatibility(
        db,
        current_user,
        job_id,
        resume_id=resume_id,
        preferences=prefs,
    )
    return _to_match_response(match_row, job)


@router.post(
    "/refresh/{resume_id}",
    response_model=PaginatedJobMatchesResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Regenerate matches while preserving history",
)
def refresh_resume_matches_endpoint(
    resume_id: str,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
    preferred_location: str | None = Query(default=None),
    preferred_employment_type: str | None = Query(default=None),
    min_salary: int | None = Query(default=None, ge=0),
    limit: int = Query(default=20, ge=1, le=50),
) -> PaginatedJobMatchesResponse:
    """Recompute hybrid scores after resume or job updates, appending new history rows."""
    prefs = CandidatePreferences(
        preferred_location=preferred_location,
        preferred_employment_type=preferred_employment_type,
        min_salary_expectation=min_salary,
    )
    pairs = generate_matches_for_resume(
        db,
        current_user,
        resume_id,
        preferences=prefs,
        limit=limit,
    )
    items = [_to_match_response(match_row, job) for match_row, job in pairs]
    return PaginatedJobMatchesResponse(
        items=items,
        total=len(items),
        page=1,
        page_size=limit,
    )


@router.get(
    "/skill-gaps/{job_id}",
    response_model=SkillGapApiResponse,
    summary="Retrieve skill gap analysis for the authenticated user's resume",
)
def get_skill_gaps_endpoint(
    job_id: str,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
    resume_id: str | None = Query(default=None),
) -> SkillGapApiResponse:
    """Compare candidate skills against job requirements and prioritize learning gaps."""
    resume, job, report = get_skill_gaps_for_job(
        db,
        current_user,
        job_id,
        resume_id=resume_id,
    )
    return SkillGapApiResponse(
        resume_id=resume.id,
        job_id=job.id,
        job_title=job.title,
        company_name=job.company_name,
        report=report,
    )
