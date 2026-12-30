"""Resume embedding pipeline, hybrid job matching persistence, and skill gap service."""

import logging

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.ai.schemas.job_matching import SkillGapReport
from app.ai.services.candidate_profile import (
    build_candidate_profile,
    build_resume_embedding_text,
)
from app.ai.services.embedding_service import (
    GeminiEmbeddingService,
    compute_content_hash,
    cosine_similarity,
    get_embedding_config,
    normalize_embedding_text,
)
from app.ai.services.job_matching_service import (
    CandidatePreferences,
    analyze_skill_gaps,
    compute_hybrid_match,
)
from app.core.config import get_settings
from app.core.exceptions import NotFoundError
from app.models.embedding import JobEmbedding, ResumeEmbedding
from app.models.job import Job
from app.models.job_match import JobMatch
from app.models.resume import Resume
from app.models.user import User
from app.services.job_service import get_job_by_id
from app.services.resume_analysis_service import require_latest_completed_analysis
from app.services.resume_service import get_user_resume_by_id

logger = logging.getLogger(__name__)


def _get_resume_profile_and_data(db: Session, user: User, resume_id: str):
    resume = get_user_resume_by_id(db, user, resume_id)
    analysis = require_latest_completed_analysis(db, user, resume.id)
    profile = build_candidate_profile(analysis.extracted_resume_data or {})
    return resume, analysis, profile


def ensure_resume_embedding(
    db: Session,
    user: User,
    resume_id: str,
    *,
    embedding_service: GeminiEmbeddingService | None = None,
) -> tuple[ResumeEmbedding | None, str]:
    """Reuse an existing valid ResumeEmbedding or generate one when content changed."""
    resume, _analysis, profile = _get_resume_profile_and_data(db, user, resume_id)
    config = embedding_service.config if embedding_service else get_embedding_config("resume")
    normalized = normalize_embedding_text(build_resume_embedding_text(profile))
    if not normalized:
        return None, config.model_name

    content_hash = compute_content_hash(normalized)
    existing = db.execute(
        select(ResumeEmbedding).where(ResumeEmbedding.resume_id == resume.id)
    ).scalar_one_or_none()

    if (
        existing is not None
        and existing.content_hash == content_hash
        and existing.embedding_model == config.model_name
        and existing.embedding_dimensions == config.dimensions
        and existing.embedding_version == config.version
    ):
        return existing, existing.embedding_model

    if embedding_service is None and not config.is_configured:
        return None, config.model_name

    service = embedding_service or GeminiEmbeddingService(config=config)
    result = service.embed_text(normalized, task_type=config.task_type)

    if existing is None:
        record = ResumeEmbedding(
            resume_id=resume.id,
            user_id=user.id,
            embedding=result.vector,
            embedding_model=result.model_name,
            embedding_dimensions=result.dimensions,
            task_type=result.task_type,
            content_hash=result.content_hash,
            embedding_version=result.embedding_version,
        )
        db.add(record)
    else:
        existing.embedding = result.vector
        existing.embedding_model = result.model_name
        existing.embedding_dimensions = result.dimensions
        existing.task_type = result.task_type
        existing.content_hash = result.content_hash
        existing.embedding_version = result.embedding_version
        record = existing
        db.add(record)

    db.commit()
    db.refresh(record)
    return record, record.embedding_model


def _compute_raw_cosine(
    resume_emb: ResumeEmbedding | None,
    job_emb: JobEmbedding | None,
) -> float | None:
    if resume_emb is None or job_emb is None:
        return None
    r_vec = list(resume_emb.embedding)
    j_vec = list(job_emb.embedding)
    if len(r_vec) != len(j_vec):
        return None
    return cosine_similarity(r_vec, j_vec)


def generate_matches_for_resume(
    db: Session,
    user: User,
    resume_id: str,
    *,
    preferences: CandidatePreferences | None = None,
    limit: int = 20,
    embedding_service: GeminiEmbeddingService | None = None,
) -> list[tuple[JobMatch, Job]]:
    """Compute and persist historical hybrid JobMatch rows for active jobs."""
    settings = get_settings()
    resume, _analysis, profile = _get_resume_profile_and_data(db, user, resume_id)

    resume_emb, model_name = ensure_resume_embedding(
        db,
        user,
        resume.id,
        embedding_service=embedding_service,
    )

    jobs = list(
        db.execute(select(Job).where(Job.is_active.is_(True))).scalars().all()
    )
    job_embs = {
        emb.job_id: emb
        for emb in db.execute(select(JobEmbedding)).scalars().all()
    }

    scored_pairs: list[tuple[JobMatch, Job]] = []
    for job in jobs:
        raw_sim = _compute_raw_cosine(resume_emb, job_embs.get(job.id))
        explanation, gap_report = compute_hybrid_match(
            profile=profile,
            job=job,
            raw_cosine_similarity=raw_sim,
            preferences=preferences,
        )
        match_row = JobMatch(
            user_id=user.id,
            resume_id=resume.id,
            job_id=job.id,
            overall_score=explanation.overall_score,
            semantic_score=explanation.semantic_score,
            skill_score=explanation.skill_score,
            experience_score=explanation.experience_score,
            education_score=explanation.education_score,
            preference_score=explanation.preference_score,
            matching_skills=gap_report.matching_skills,
            missing_skills={
                "required": gap_report.missing_required_skills,
                "preferred": gap_report.missing_preferred_skills,
            },
            explanation=explanation.model_dump(),
            embedding_model=model_name,
            scoring_version=settings.match_scoring_version,
        )
        scored_pairs.append((match_row, job))

    scored_pairs.sort(key=lambda pair: pair[0].overall_score, reverse=True)
    top_pairs = scored_pairs[:limit]

    for match_row, _job in top_pairs:
        db.add(match_row)
    db.commit()
    for match_row, _job in top_pairs:
        db.refresh(match_row)

    return top_pairs


def list_matches_for_resume(
    db: Session,
    user: User,
    resume_id: str,
    *,
    page: int = 1,
    page_size: int = 20,
) -> tuple[list[tuple[JobMatch, Job]], int]:
    """Retrieve historical job match results for a user's resume, ranked highest first."""
    get_user_resume_by_id(db, user, resume_id)
    stmt = (
        select(JobMatch, Job)
        .join(Job, Job.id == JobMatch.job_id)
        .where(JobMatch.user_id == user.id, JobMatch.resume_id == resume_id)
        .order_by(JobMatch.created_at.desc(), JobMatch.overall_score.desc())
    )
    all_rows = list(db.execute(stmt).all())
    total = len(all_rows)
    start = (page - 1) * page_size
    return all_rows[start : start + page_size], total


def _resolve_user_resume(db: Session, user: User, resume_id: str | None) -> Resume:
    if resume_id:
        return get_user_resume_by_id(db, user, resume_id)
    stmt = (
        select(Resume)
        .where(Resume.user_id == user.id)
        .order_by(Resume.created_at.desc())
        .limit(1)
    )
    resume = db.execute(stmt).scalar_one_or_none()
    if resume is None:
        raise NotFoundError("No uploaded resume found for this account")
    return resume


def get_job_compatibility(
    db: Session,
    user: User,
    job_id: str,
    *,
    resume_id: str | None = None,
    preferences: CandidatePreferences | None = None,
    embedding_service: GeminiEmbeddingService | None = None,
) -> tuple[JobMatch, Job]:
    """Compute live compatibility details for a user's resume against one job."""
    settings = get_settings()
    job = get_job_by_id(db, job_id, include_inactive=False)
    resume = _resolve_user_resume(db, user, resume_id)
    _resume, _analysis, profile = _get_resume_profile_and_data(db, user, resume.id)

    resume_emb, model_name = ensure_resume_embedding(
        db, user, resume.id, embedding_service=embedding_service
    )
    job_emb = db.execute(
        select(JobEmbedding).where(JobEmbedding.job_id == job.id)
    ).scalar_one_or_none()

    raw_sim = _compute_raw_cosine(resume_emb, job_emb)
    explanation, gap_report = compute_hybrid_match(
        profile=profile,
        job=job,
        raw_cosine_similarity=raw_sim,
        preferences=preferences,
    )
    match_row = JobMatch(
        user_id=user.id,
        resume_id=resume.id,
        job_id=job.id,
        overall_score=explanation.overall_score,
        semantic_score=explanation.semantic_score,
        skill_score=explanation.skill_score,
        experience_score=explanation.experience_score,
        education_score=explanation.education_score,
        preference_score=explanation.preference_score,
        matching_skills=gap_report.matching_skills,
        missing_skills={
            "required": gap_report.missing_required_skills,
            "preferred": gap_report.missing_preferred_skills,
        },
        explanation=explanation.model_dump(),
        embedding_model=model_name,
        scoring_version=settings.match_scoring_version,
    )
    db.add(match_row)
    db.commit()
    db.refresh(match_row)
    return match_row, job


def get_skill_gaps_for_job(
    db: Session,
    user: User,
    job_id: str,
    *,
    resume_id: str | None = None,
) -> tuple[Resume, Job, SkillGapReport]:
    """Compute prioritized skill gaps comparing a user's resume against a target job."""
    job = get_job_by_id(db, job_id, include_inactive=False)
    resume = _resolve_user_resume(db, user, resume_id)
    _resume, _analysis, profile = _get_resume_profile_and_data(db, user, resume.id)

    report = analyze_skill_gaps(
        candidate_skills=profile.technical_skills + profile.soft_skills,
        required_skills=list(job.required_skills or []),
        preferred_skills=list(job.preferred_skills or []),
        job_title=job.title,
    )
    return resume, job, report
