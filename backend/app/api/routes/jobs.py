"""Job management, semantic search, and saved jobs API endpoints."""

from typing import Annotated

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.api.dependencies.auth import get_current_user, require_admin_user
from app.db.session import get_db
from app.models.job import Job
from app.models.user import User
from app.schemas.auth import MessageResponse
from app.schemas.job import (
    JobCreateRequest,
    JobResponse,
    JobUpdateRequest,
    PaginatedJobsResponse,
    SavedJobResponse,
    SemanticSearchResponse,
)
from app.services.job_service import (
    create_job,
    delete_job,
    get_job_by_id,
    list_jobs,
    list_saved_jobs,
    remove_saved_job,
    save_job_for_user,
    semantic_search_jobs,
    update_job,
)

router = APIRouter(prefix="/jobs", tags=["Jobs"])


# IMPORTANT: Static routes MUST be registered before /{job_id} to avoid path shadowing.
@router.get(
    "/semantic-search",
    response_model=SemanticSearchResponse,
    summary="Semantic job search using Gemini embeddings and pgvector",
)
def semantic_search_endpoint(
    db: Annotated[Session, Depends(get_db)],
    q: str = Query(..., min_length=1, max_length=500, description="Natural-language search query."),
    location: str | None = Query(default=None),
    employment_type: str | None = Query(default=None),
    experience_years: float | None = Query(default=None, ge=0),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=10, ge=1, le=50),
) -> SemanticSearchResponse:
    """Rank active job listings by cosine similarity against a natural-language query."""
    items, total, model_name = semantic_search_jobs(
        db,
        query=q,
        location=location,
        employment_type=employment_type,
        experience_years=experience_years,
        page=page,
        page_size=page_size,
    )
    return SemanticSearchResponse(
        query=q.strip(),
        embedding_model=model_name,
        items=items,
        total=total,
        page=page,
        page_size=page_size,
    )


@router.get(
    "/saved",
    response_model=list[SavedJobResponse],
    summary="List jobs saved by the authenticated user",
)
def get_saved_jobs_endpoint(
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> list[SavedJobResponse]:
    """Return all job bookmarks owned by the authenticated user."""
    pairs = list_saved_jobs(db, current_user)
    return [
        SavedJobResponse(
            id=saved.id,
            job_id=saved.job_id,
            created_at=saved.created_at,
            job=JobResponse.model_validate(job),
        )
        for saved, job in pairs
    ]


@router.post(
    "/",
    response_model=JobResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a new job listing (Admin only)",
)
def create_job_endpoint(
    payload: JobCreateRequest,
    _admin: Annotated[User, Depends(require_admin_user)],
    db: Annotated[Session, Depends(get_db)],
) -> Job:
    """Create a job listing and generate its pgvector embedding when Gemini is configured."""
    return create_job(db, payload)


@router.get(
    "/",
    response_model=PaginatedJobsResponse,
    summary="List active job listings with search, filters, and pagination",
)
def list_jobs_endpoint(
    db: Annotated[Session, Depends(get_db)],
    search: str | None = Query(default=None, max_length=200),
    location: str | None = Query(default=None, max_length=200),
    employment_type: str | None = Query(default=None, max_length=60),
    experience_years: float | None = Query(default=None, ge=0),
    required_skills: str | None = Query(
        default=None,
        description="Comma-separated required skill names.",
    ),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
) -> PaginatedJobsResponse:
    """List active jobs supporting title/company search, filters, and pagination."""
    skills_list = (
        [s.strip() for s in required_skills.split(",") if s.strip()]
        if required_skills
        else None
    )
    items, total = list_jobs(
        db,
        search=search,
        location=location,
        employment_type=employment_type,
        experience_years=experience_years,
        required_skills=skills_list,
        page=page,
        page_size=page_size,
    )
    return PaginatedJobsResponse(
        items=[JobResponse.model_validate(item) for item in items],
        total=total,
        page=page,
        page_size=page_size,
    )


@router.get(
    "/{job_id}",
    response_model=JobResponse,
    summary="Get details for an active job listing",
)
def get_job_endpoint(
    job_id: str,
    db: Annotated[Session, Depends(get_db)],
) -> Job:
    """Return full metadata for a single active job listing."""
    return get_job_by_id(db, job_id, include_inactive=False)


@router.patch(
    "/{job_id}",
    response_model=JobResponse,
    summary="Update a job listing (Admin only)",
)
def update_job_endpoint(
    job_id: str,
    payload: JobUpdateRequest,
    _admin: Annotated[User, Depends(require_admin_user)],
    db: Annotated[Session, Depends(get_db)],
) -> Job:
    """Update a job and refresh its embedding only if matching content changed."""
    return update_job(db, job_id, payload)


@router.delete(
    "/{job_id}",
    response_model=MessageResponse,
    summary="Delete a job listing (Admin only)",
)
def delete_job_endpoint(
    job_id: str,
    _admin: Annotated[User, Depends(require_admin_user)],
    db: Annotated[Session, Depends(get_db)],
) -> MessageResponse:
    """Delete a job listing and cascade-remove associated embeddings and bookmarks."""
    delete_job(db, job_id)
    return MessageResponse(status="success", message="Job deleted successfully")


@router.post(
    "/{job_id}/save",
    response_model=SavedJobResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Save a job to the authenticated user's bookmarks",
)
def save_job_endpoint(
    job_id: str,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> SavedJobResponse:
    """Bookmark an active job listing once per user."""
    saved = save_job_for_user(db, current_user, job_id)
    job = get_job_by_id(db, job_id, include_inactive=False)
    return SavedJobResponse(
        id=saved.id,
        job_id=saved.job_id,
        created_at=saved.created_at,
        job=JobResponse.model_validate(job),
    )


@router.delete(
    "/{job_id}/save",
    response_model=MessageResponse,
    summary="Remove a job from the authenticated user's bookmarks",
)
def unsave_job_endpoint(
    job_id: str,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> MessageResponse:
    """Delete a saved job bookmark owned by the authenticated user."""
    remove_saved_job(db, current_user, job_id)
    return MessageResponse(status="success", message="Job removed from saved list")
