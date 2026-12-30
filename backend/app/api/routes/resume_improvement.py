"""API routes for AI Resume Improvement, Tailoring, Versioning, Approval, and Export."""

from typing import Annotated

from fastapi import APIRouter, BackgroundTasks, Depends, Query, status
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from app.api.dependencies.auth import get_current_user
from app.db.session import get_db
from app.models.resume_version import ResumeVersion
from app.models.user import User
from app.schemas.resume_improvement import (
    CompareResponse,
    CompareVersionsRequest,
    CoverLetterRequest,
    GenerateBulletsRequest,
    GenerateSummaryRequest,
    ImproveSectionRequest,
    PaginatedResumeVersionsResponse,
    RejectVersionRequest,
    ResumeVersionResponse,
    TailorResumeRequest,
)
from app.services.resume_improvement_service import (
    approve_resume_version,
    compare_user_sections,
    create_bullet_improvements,
    create_cover_letter_version,
    create_section_improvement,
    create_summary_versions,
    create_tailored_resume_version,
    export_approved_resume_version,
    get_user_resume_version,
    list_user_resume_versions,
    reject_resume_version,
)

router = APIRouter(prefix="/resume-improvement", tags=["Resume Improvement"])


def _safe_unlink(path) -> None:
    try:
        if path.exists():
            path.unlink()
    except OSError:
        pass


@router.post(
    "/improve-section",
    response_model=ResumeVersionResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Improve a specific resume section without fabricating claims (saved as pending version)",
)
def improve_section_endpoint(
    payload: ImproveSectionRequest,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> ResumeVersion:
    return create_section_improvement(
        db,
        current_user,
        resume_id=payload.resume_id,
        section_name=payload.section_name,
        original_content=payload.original_content,
        target_role=payload.target_role,
        additional_context=payload.additional_context,
        parent_version_id=payload.parent_version_id,
        use_knowledge_base=payload.use_knowledge_base,
    )


@router.post(
    "/generate-bullets",
    response_model=ResumeVersionResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Convert resume lines into ATS-friendly bullet points without fabricated metrics",
)
def generate_bullets_endpoint(
    payload: GenerateBulletsRequest,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> ResumeVersion:
    return create_bullet_improvements(
        db,
        current_user,
        resume_id=payload.resume_id,
        original_lines=payload.original_lines,
        target_role=payload.target_role,
        parent_version_id=payload.parent_version_id,
    )


@router.post(
    "/generate-summary",
    response_model=ResumeVersionResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Generate concise, technical, and job-specific summaries grounded in verified facts",
)
def generate_summary_endpoint(
    payload: GenerateSummaryRequest,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> ResumeVersion:
    return create_summary_versions(
        db,
        current_user,
        resume_id=payload.resume_id,
        target_role=payload.target_role,
        job_id=payload.job_id,
        job_description=payload.job_description,
        parent_version_id=payload.parent_version_id,
        use_knowledge_base=payload.use_knowledge_base,
    )


@router.post(
    "/tailor",
    response_model=ResumeVersionResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Generate a job-specific tailored resume draft reusing Step 5 job matching",
)
def tailor_resume_endpoint(
    payload: TailorResumeRequest,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> ResumeVersion:
    return create_tailored_resume_version(
        db,
        current_user,
        resume_id=payload.resume_id,
        job_id=payload.job_id,
        job_title=payload.job_title,
        company_name=payload.company_name,
        job_description=payload.job_description,
        required_skills=payload.required_skills,
        preferred_skills=payload.preferred_skills,
        parent_version_id=payload.parent_version_id,
        use_knowledge_base=payload.use_knowledge_base,
    )


@router.post(
    "/cover-letter",
    response_model=ResumeVersionResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Generate a grounded, tone-controlled cover letter for a job",
)
def cover_letter_endpoint(
    payload: CoverLetterRequest,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> ResumeVersion:
    return create_cover_letter_version(
        db,
        current_user,
        resume_id=payload.resume_id,
        job_id=payload.job_id,
        job_title=payload.job_title,
        company_name=payload.company_name,
        job_description=payload.job_description,
        tone=payload.tone,
        parent_version_id=payload.parent_version_id,
        use_knowledge_base=payload.use_knowledge_base,
    )


@router.post(
    "/compare",
    response_model=CompareResponse,
    summary="Compare original and improved resume sections with unsupported-claim checks",
)
def compare_sections_endpoint(
    payload: CompareVersionsRequest,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> CompareResponse:
    result = compare_user_sections(
        db,
        current_user,
        original_section=payload.original_section,
        improved_section=payload.improved_section,
        explanation_of_changes=payload.explanation_of_changes,
        resume_id=payload.resume_id,
        disallowed_skills=payload.disallowed_skills,
    )
    return CompareResponse(**result.model_dump())


@router.get(
    "/versions",
    response_model=PaginatedResumeVersionsResponse,
    summary="List authenticated user's resume improvement versions",
)
def list_versions_endpoint(
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
    resume_id: str | None = Query(default=None),
    version_type: str | None = Query(default=None),
    approval_status: str | None = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
) -> PaginatedResumeVersionsResponse:
    rows, total = list_user_resume_versions(
        db,
        current_user,
        resume_id=resume_id,
        version_type=version_type,
        approval_status=approval_status,
        page=page,
        page_size=page_size,
    )
    return PaginatedResumeVersionsResponse(
        items=[ResumeVersionResponse.model_validate(r) for r in rows],
        total=total,
        page=page,
        page_size=page_size,
    )


@router.get(
    "/versions/{version_id}",
    response_model=ResumeVersionResponse,
    summary="Get a single owned resume version",
)
def get_version_endpoint(
    version_id: str,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> ResumeVersion:
    return get_user_resume_version(db, current_user, version_id)


@router.post(
    "/versions/{version_id}/approve",
    response_model=ResumeVersionResponse,
    summary="Explicitly approve a resume version and mark it active",
)
def approve_version_endpoint(
    version_id: str,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> ResumeVersion:
    return approve_resume_version(db, current_user, version_id)


@router.post(
    "/versions/{version_id}/reject",
    response_model=ResumeVersionResponse,
    summary="Explicitly reject a generated resume version",
)
def reject_version_endpoint(
    version_id: str,
    payload: RejectVersionRequest,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> ResumeVersion:
    return reject_resume_version(db, current_user, version_id, reason=payload.reason)


@router.get(
    "/versions/{version_id}/export",
    summary="Export an approved resume version as ATS-friendly DOCX or PDF",
)
def export_version_endpoint(
    version_id: str,
    background_tasks: BackgroundTasks,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
    format: str = Query(default="docx", pattern="^(docx|pdf)$"),
) -> FileResponse:
    out_path, media_type, download_name = export_approved_resume_version(
        db,
        current_user,
        version_id,
        file_format=format,
    )
    background_tasks.add_task(_safe_unlink, out_path)
    return FileResponse(
        path=str(out_path),
        media_type=media_type,
        filename=download_name,
    )
