"""Resume upload and metadata management API endpoints."""

from typing import Annotated

from fastapi import APIRouter, Depends, File, UploadFile, status
from sqlalchemy.orm import Session

from app.api.dependencies.auth import get_current_user
from app.db.session import get_db
from app.models.resume import Resume
from app.models.user import User
from app.schemas.auth import MessageResponse
from app.schemas.resume import ResumeResponse
from app.services.resume_service import (
    delete_user_resume,
    get_user_resume_by_id,
    list_user_resumes,
    upload_resume_file,
)

router = APIRouter(prefix="/resumes", tags=["Resumes"])


@router.post(
    "/upload",
    response_model=ResumeResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Upload a PDF or DOCX resume",
)
async def upload_resume(
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
    file: UploadFile = File(..., description="PDF or DOCX resume file (max 5 MB)."),
) -> Resume:
    """Securely validate, store, and record metadata for an uploaded resume."""
    return await upload_resume_file(db, current_user, file)


@router.get(
    "/",
    response_model=list[ResumeResponse],
    summary="List resumes belonging to the authenticated user",
)
def list_resumes(
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> list[Resume]:
    """Return all resume metadata records owned by the current user."""
    return list_user_resumes(db, current_user)


@router.get(
    "/{resume_id}",
    response_model=ResumeResponse,
    summary="Get metadata for a single resume",
)
def get_resume(
    resume_id: str,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> Resume:
    """Return metadata for a resume owned by the authenticated user."""
    return get_user_resume_by_id(db, current_user, resume_id)


@router.delete(
    "/{resume_id}",
    response_model=MessageResponse,
    summary="Delete a resume and its stored file",
)
def delete_resume(
    resume_id: str,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> MessageResponse:
    """Delete a resume record owned by the current user and remove its file."""
    delete_user_resume(db, current_user, resume_id)
    return MessageResponse(
        status="success",
        message="Resume deleted successfully",
    )
