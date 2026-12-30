"""AI resume analysis and extracted data API endpoints."""

from typing import Annotated

from fastapi import APIRouter, BackgroundTasks, Depends, Query, status
from sqlalchemy.orm import Session

from app.api.dependencies.auth import get_current_user
from app.db.session import get_db
from app.models.resume_analysis import ResumeAnalysis
from app.models.user import User
from app.schemas.resume_analysis import (
    ExtractedResumeResponse,
    ResumeAnalysisResponse,
)
from app.services.resume_analysis_service import (
    analyze_resume,
    create_async_analysis_task,
    execute_async_analysis_task,
    get_analysis_status_for_user,
    require_latest_completed_analysis,
)

router = APIRouter(prefix="/resumes", tags=["Resume Intelligence"])


@router.post(
    "/{resume_id}/analyze",
    response_model=ResumeAnalysisResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Extract and analyze an uploaded resume using Gemini",
)
def analyze_resume_endpoint(
    resume_id: str,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> ResumeAnalysis:
    """Run extraction and weighted rubric analysis, storing a new report."""
    return analyze_resume(db, current_user, resume_id, force_new=False)


@router.get(
    "/{resume_id}/analysis",
    response_model=ResumeAnalysisResponse,
    summary="Get the latest completed analysis for a resume",
)
def get_resume_analysis_endpoint(
    resume_id: str,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> ResumeAnalysis:
    """Return the latest successful AI analysis report owned by the user."""
    return require_latest_completed_analysis(db, current_user, resume_id)


@router.post(
    "/{resume_id}/re-analyze",
    response_model=ResumeAnalysisResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Run a new analysis while preserving previous reports",
)
def reanalyze_resume_endpoint(
    resume_id: str,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> ResumeAnalysis:
    """Generate and persist a new analysis report without overwriting history."""
    return analyze_resume(db, current_user, resume_id, force_new=True)


@router.post(
    "/{resume_id}/analyze-async",
    response_model=ResumeAnalysisResponse,
    status_code=status.HTTP_202_ACCEPTED,
    summary="Start resume analysis in the background and return a trackable task ID",
)
def analyze_resume_async_endpoint(
    resume_id: str,
    background_tasks: BackgroundTasks,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
    force_new: bool = Query(default=False),
) -> ResumeAnalysis:
    """Queue an in-process background task backed by real DB processing status."""
    record, resume_text = create_async_analysis_task(
        db,
        current_user,
        resume_id,
        force_new=force_new,
    )
    background_tasks.add_task(
        execute_async_analysis_task,
        record.id,
        current_user.id,
        resume_id,
        resume_text,
        force_new=force_new,
    )
    return record


@router.get(
    "/{resume_id}/analysis-status/{analysis_id}",
    response_model=ResumeAnalysisResponse,
    summary="Check status of an owned resume analysis task",
)
def get_resume_analysis_status_endpoint(
    resume_id: str,
    analysis_id: str,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> ResumeAnalysis:
    """Return current processing status and result when completed."""
    return get_analysis_status_for_user(db, current_user, resume_id, analysis_id)


@router.get(
    "/{resume_id}/extracted-data",
    response_model=ExtractedResumeResponse,
    summary="Get structured resume data extracted from the latest analysis",
)
def get_extracted_resume_data_endpoint(
    resume_id: str,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> ExtractedResumeResponse:
    """Return structured extracted resume information for the authenticated owner."""
    analysis = require_latest_completed_analysis(db, current_user, resume_id)
    return ExtractedResumeResponse(
        analysis_id=analysis.id,
        resume_id=analysis.resume_id,
        model_name=analysis.model_name,
        prompt_version=analysis.prompt_version,
        extracted_resume_data=analysis.extracted_resume_data or {},
        created_at=analysis.created_at,
    )
