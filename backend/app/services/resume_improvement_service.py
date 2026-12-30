"""Persistence, approval workflow, ownership, and export orchestration for ResumeVersions."""

import logging
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from app.ai.improvement.claim_checker import compare_resume_sections
from app.ai.improvement.engine import (
    ImprovementEngineOutput,
    generate_ats_bullets,
    generate_cover_letter,
    generate_professional_summaries,
    improve_resume_section,
    tailor_resume_for_job,
)
from app.ai.improvement.exporter import export_version_to_docx, export_version_to_pdf
from app.ai.improvement.schemas import ComparisonResult, CoverLetterTone, ResumeSectionName
from app.ai.rag.services.retrieval_service import search_user_knowledge
from app.ai.services.candidate_profile import build_candidate_profile
from app.ai.services.resume_parser import extract_resume_text
from app.core.config import get_settings
from app.core.exceptions import (
    AuthorizationError,
    BadRequestError,
    NotFoundError,
)
from app.models.job import Job
from app.models.resume_version import ResumeVersion
from app.models.user import User
from app.services.resume_analysis_service import get_latest_completed_analysis
from app.services.resume_service import get_user_resume_by_id

logger = logging.getLogger(__name__)


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


def _next_version_number(db: Session, resume_id: str) -> int:
    current_max = db.execute(
        select(func.max(ResumeVersion.version_number)).where(ResumeVersion.resume_id == resume_id)
    ).scalar_one_or_none()
    return (current_max or 0) + 1


def _load_verified_resume_context(
    db: Session,
    user: User,
    resume_id: str,
) -> tuple[dict[str, Any], str]:
    """Verify ownership and retrieve Step 4 extracted data + safe raw text if available."""
    resume = get_user_resume_by_id(db, user, resume_id)
    analysis = get_latest_completed_analysis(db, user, resume.id)
    extracted_data: dict[str, Any] = {}
    if analysis and analysis.extracted_resume_data:
        extracted_data = dict(analysis.extracted_resume_data)

    raw_text = ""
    settings = get_settings()
    file_path = (settings.resolved_storage_dir / Path(resume.stored_filename).name).resolve()
    if file_path.exists() and file_path.is_relative_to(settings.resolved_storage_dir):
        try:
            raw_text = extract_resume_text(file_path, resume.file_type)
        except Exception:
            raw_text = ""
    return extracted_data, raw_text


def _load_optional_rag_excerpts(
    db: Session,
    user: User,
    query: str,
    enabled: bool,
) -> list[str] | None:
    if not enabled or not query.strip():
        return None
    try:
        chunks = search_user_knowledge(db, user, query=query, mode="hybrid", top_k=3)
        return [c.content for c in chunks] if chunks else None
    except Exception:
        logger.warning("Optional RAG context lookup skipped due to retrieval failure")
        return None


def _resolve_job(
    db: Session,
    *,
    job_id: str | None,
    job_title: str | None = None,
    company_name: str | None = None,
    job_description: str | None = None,
) -> tuple[Job | None, str, str | None, str]:
    if job_id:
        job = db.execute(select(Job).where(Job.id == job_id, Job.is_active.is_(True))).scalar_one_or_none()
        if job is None:
            raise NotFoundError("Target job not found")
        return job, job.title, job.company_name, job.description
    if not job_description or not job_description.strip():
        raise BadRequestError("Provide either a valid job_id or a job_description")
    return None, (job_title or "Target Role"), company_name, job_description


def _save_version(
    db: Session,
    *,
    user: User,
    resume_id: str,
    version_type: str,
    title: str,
    output: ImprovementEngineOutput,
    original_content: dict[str, Any] | None = None,
    target_job_id: str | None = None,
    section_name: str | None = None,
    parent_version_id: str | None = None,
) -> ResumeVersion:
    if parent_version_id:
        get_user_resume_version(db, user, parent_version_id)

    version = ResumeVersion(
        resume_id=resume_id,
        user_id=user.id,
        parent_version_id=parent_version_id,
        version_number=_next_version_number(db, resume_id),
        version_type=version_type,
        target_job_id=target_job_id,
        section_name=section_name,
        title=title[:200],
        original_content=original_content,
        generated_content=output.generated_content,
        change_summary=output.change_summary,
        approval_status="pending",
        is_active=False,
        model_name=output.model_name,
        prompt_version=output.prompt_version,
        input_token_count=output.token_usage.input_tokens,
        output_token_count=output.token_usage.output_tokens,
    )
    db.add(version)
    db.commit()
    db.refresh(version)
    return version


def create_section_improvement(
    db: Session,
    user: User,
    *,
    resume_id: str,
    section_name: ResumeSectionName,
    original_content: str,
    target_role: str | None = None,
    additional_context: str | None = None,
    parent_version_id: str | None = None,
    use_knowledge_base: bool = False,
    gemini_client: Any = None,
) -> ResumeVersion:
    extracted, _raw = _load_verified_resume_context(db, user, resume_id)
    rag_excerpts = _load_optional_rag_excerpts(
        db, user, f"{section_name} {target_role or ''}", use_knowledge_base
    )
    output = improve_resume_section(
        section_name=section_name,
        original_content=original_content,
        verified_extracted_data=extracted,
        target_role=target_role,
        additional_context=additional_context,
        rag_excerpts=rag_excerpts,
        client=gemini_client,
    )
    return _save_version(
        db,
        user=user,
        resume_id=resume_id,
        version_type="section_improvement",
        section_name=section_name,
        title=f"Improved {section_name.title()} section",
        output=output,
        original_content={"section_name": section_name, "content": original_content},
        parent_version_id=parent_version_id,
    )


def create_bullet_improvements(
    db: Session,
    user: User,
    *,
    resume_id: str,
    original_lines: list[str],
    target_role: str | None = None,
    parent_version_id: str | None = None,
    gemini_client: Any = None,
) -> ResumeVersion:
    extracted, _raw = _load_verified_resume_context(db, user, resume_id)
    output = generate_ats_bullets(
        original_lines=original_lines,
        verified_extracted_data=extracted,
        target_role=target_role,
        client=gemini_client,
    )
    return _save_version(
        db,
        user=user,
        resume_id=resume_id,
        version_type="bullet_points",
        section_name="experience",
        title="ATS-friendly bullet improvements",
        output=output,
        original_content={"lines": original_lines},
        parent_version_id=parent_version_id,
    )


def create_summary_versions(
    db: Session,
    user: User,
    *,
    resume_id: str,
    target_role: str | None = None,
    job_id: str | None = None,
    job_description: str | None = None,
    parent_version_id: str | None = None,
    use_knowledge_base: bool = False,
    gemini_client: Any = None,
) -> ResumeVersion:
    extracted, _raw = _load_verified_resume_context(db, user, resume_id)
    effective_jd = job_description
    effective_role = target_role
    if job_id:
        job = db.execute(select(Job).where(Job.id == job_id, Job.is_active.is_(True))).scalar_one_or_none()
        if job is None:
            raise NotFoundError("Target job not found")
        effective_jd = job.description
        effective_role = effective_role or job.title

    rag_excerpts = _load_optional_rag_excerpts(
        db, user, f"professional summary {effective_role or ''}", use_knowledge_base
    )
    output = generate_professional_summaries(
        verified_extracted_data=extracted,
        target_role=effective_role,
        job_description=effective_jd,
        rag_excerpts=rag_excerpts,
        client=gemini_client,
    )
    return _save_version(
        db,
        user=user,
        resume_id=resume_id,
        version_type="summary",
        section_name="summary",
        title=f"Professional summaries ({effective_role or 'General'})",
        output=output,
        original_content={"target_role": effective_role},
        target_job_id=job_id,
        parent_version_id=parent_version_id,
    )


def create_tailored_resume_version(
    db: Session,
    user: User,
    *,
    resume_id: str,
    job_id: str | None = None,
    job_title: str | None = None,
    company_name: str | None = None,
    job_description: str | None = None,
    required_skills: list[str] | None = None,
    preferred_skills: list[str] | None = None,
    parent_version_id: str | None = None,
    use_knowledge_base: bool = False,
    gemini_client: Any = None,
) -> ResumeVersion:
    extracted, raw_text = _load_verified_resume_context(db, user, resume_id)
    job, eff_title, eff_company, eff_desc = _resolve_job(
        db,
        job_id=job_id,
        job_title=job_title,
        company_name=company_name,
        job_description=job_description,
    )
    rag_excerpts = _load_optional_rag_excerpts(
        db, user, f"{eff_title} {eff_company or ''}", use_knowledge_base
    )
    output = tailor_resume_for_job(
        verified_extracted_data=extracted,
        job=job,
        job_title=eff_title,
        company_name=eff_company,
        job_description=eff_desc,
        required_skills=required_skills,
        preferred_skills=preferred_skills,
        raw_resume_text=raw_text,
        rag_excerpts=rag_excerpts,
        client=gemini_client,
    )
    return _save_version(
        db,
        user=user,
        resume_id=resume_id,
        version_type="tailored_resume",
        title=f"Tailored resume — {eff_title}",
        output=output,
        original_content={"job_title": eff_title, "company_name": eff_company},
        target_job_id=job.id if job else None,
        parent_version_id=parent_version_id,
    )


def create_cover_letter_version(
    db: Session,
    user: User,
    *,
    resume_id: str,
    job_id: str | None = None,
    job_title: str | None = None,
    company_name: str | None = None,
    job_description: str | None = None,
    tone: CoverLetterTone = "professional",
    parent_version_id: str | None = None,
    use_knowledge_base: bool = False,
    gemini_client: Any = None,
) -> ResumeVersion:
    extracted, _raw = _load_verified_resume_context(db, user, resume_id)
    job, eff_title, eff_company, eff_desc = _resolve_job(
        db,
        job_id=job_id,
        job_title=job_title,
        company_name=company_name,
        job_description=job_description,
    )
    rag_excerpts = _load_optional_rag_excerpts(
        db, user, f"cover letter {eff_title} {eff_company or ''}", use_knowledge_base
    )
    output = generate_cover_letter(
        verified_extracted_data=extracted,
        job_title=eff_title,
        job_description=eff_desc,
        company_name=eff_company,
        tone=tone,
        rag_excerpts=rag_excerpts,
        client=gemini_client,
    )
    return _save_version(
        db,
        user=user,
        resume_id=resume_id,
        version_type="cover_letter",
        title=f"Cover letter ({tone}) — {eff_title}",
        output=output,
        original_content={"job_title": eff_title, "company_name": eff_company, "tone": tone},
        target_job_id=job.id if job else None,
        parent_version_id=parent_version_id,
    )


def compare_user_sections(
    db: Session,
    user: User,
    *,
    original_section: str,
    improved_section: str,
    explanation_of_changes: str,
    resume_id: str | None = None,
    disallowed_skills: list[str] | None = None,
) -> ComparisonResult:
    verified_skills: list[str] | None = None
    source_text = original_section
    if resume_id:
        extracted, raw_text = _load_verified_resume_context(db, user, resume_id)
        if extracted:
            profile = build_candidate_profile(extracted)
            verified_skills = profile.technical_skills + profile.soft_skills
        if raw_text:
            source_text = f"{original_section}\n{raw_text}"
    return compare_resume_sections(
        original_section=original_section,
        improved_section=improved_section,
        explanation_of_changes=explanation_of_changes,
        verified_skills=verified_skills,
        source_text=source_text,
        disallowed_skills=disallowed_skills,
    )


def get_user_resume_version(db: Session, user: User, version_id: str) -> ResumeVersion:
    version = db.execute(
        select(ResumeVersion).where(
            ResumeVersion.id == version_id,
            ResumeVersion.user_id == user.id,
        )
    ).scalar_one_or_none()
    if version is None:
        raise NotFoundError("Resume version not found")
    return version


def list_user_resume_versions(
    db: Session,
    user: User,
    *,
    resume_id: str | None = None,
    version_type: str | None = None,
    approval_status: str | None = None,
    page: int = 1,
    page_size: int = 20,
) -> tuple[list[ResumeVersion], int]:
    stmt = select(ResumeVersion).where(ResumeVersion.user_id == user.id)
    if resume_id:
        stmt = stmt.where(ResumeVersion.resume_id == resume_id)
    if version_type:
        stmt = stmt.where(ResumeVersion.version_type == version_type)
    if approval_status:
        stmt = stmt.where(ResumeVersion.approval_status == approval_status)
    stmt = stmt.order_by(ResumeVersion.created_at.desc(), ResumeVersion.version_number.desc())
    all_rows = list(db.execute(stmt).scalars().all())
    total = len(all_rows)
    start = (page - 1) * page_size
    return all_rows[start : start + page_size], total


def approve_resume_version(db: Session, user: User, version_id: str) -> ResumeVersion:
    """Explicitly approve a revision and mark it as the active improved version."""
    version = get_user_resume_version(db, user, version_id)
    if version.approval_status == "rejected":
        raise BadRequestError("Rejected versions cannot be approved; generate a new revision instead")

    # Deactivate previous active version for the same resume & version_type
    db.execute(
        update(ResumeVersion)
        .where(
            ResumeVersion.resume_id == version.resume_id,
            ResumeVersion.user_id == user.id,
            ResumeVersion.version_type == version.version_type,
            ResumeVersion.id != version.id,
        )
        .values(is_active=False)
    )
    version.approval_status = "approved"
    version.is_active = True
    version.approved_at = _utc_now()
    version.rejected_at = None
    version.rejection_reason = None
    db.add(version)
    db.commit()
    db.refresh(version)
    return version


def reject_resume_version(
    db: Session,
    user: User,
    version_id: str,
    *,
    reason: str | None = None,
) -> ResumeVersion:
    """Explicitly reject a revision and guarantee it cannot remain active."""
    version = get_user_resume_version(db, user, version_id)
    version.approval_status = "rejected"
    version.is_active = False
    version.rejected_at = _utc_now()
    version.rejection_reason = reason
    db.add(version)
    db.commit()
    db.refresh(version)
    return version


def export_approved_resume_version(
    db: Session,
    user: User,
    version_id: str,
    *,
    file_format: str = "docx",
) -> tuple[Path, str, str]:
    """Export an APPROVED ResumeVersion to ATS-friendly DOCX or PDF.

    Strictly forbids exporting pending or rejected revisions.
    Never modifies original uploaded resume files.
    """
    version = get_user_resume_version(db, user, version_id)
    if version.approval_status != "approved":
        raise AuthorizationError(
            "Only user-approved resume versions can be exported. Approve the version first."
        )

    fmt = file_format.strip().lower()
    if fmt not in {"docx", "pdf"}:
        raise BadRequestError("Export format must be 'docx' or 'pdf'")

    analysis = get_latest_completed_analysis(db, user, version.resume_id)
    candidate_name = None
    if analysis and analysis.extracted_resume_data:
        personal = analysis.extracted_resume_data.get("personal_information") or {}
        candidate_name = personal.get("full_name")
    if not candidate_name:
        candidate_name = user.full_name

    export_dir = get_settings().resolved_export_storage_dir
    if fmt == "docx":
        path = export_version_to_docx(version, export_dir, candidate_name=candidate_name)
        media_type = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
    else:
        path = export_version_to_pdf(version, export_dir, candidate_name=candidate_name)
        media_type = "application/pdf"

    download_name = f"careerpilot-resume-v{version.version_number}.{fmt}"
    return path, media_type, download_name
