"""Job management, embedding pipeline, semantic search, and saved jobs services."""

import logging

from sqlalchemy import func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.ai.services.candidate_profile import build_job_embedding_text
from app.ai.services.embedding_service import (
    GeminiEmbeddingService,
    compute_content_hash,
    cosine_similarity,
    get_embedding_config,
    normalize_embedding_text,
)
from app.core.exceptions import (
    AIServiceUnavailableError,
    BadRequestError,
    ConflictError,
    NotFoundError,
)
from app.models.embedding import JobEmbedding
from app.models.job import Job, SavedJob
from app.models.user import User
from app.schemas.job import (
    JobCreateRequest,
    JobUpdateRequest,
    SemanticJobResult,
)

logger = logging.getLogger(__name__)


def _apply_job_filters(
    stmt,
    *,
    search: str | None = None,
    location: str | None = None,
    employment_type: str | None = None,
    experience_years: float | None = None,
    active_only: bool = True,
):
    if active_only:
        stmt = stmt.where(Job.is_active.is_(True))
    if search and search.strip():
        pattern = f"%{search.strip()}%"
        stmt = stmt.where(
            or_(Job.title.ilike(pattern), Job.company_name.ilike(pattern))
        )
    if location and location.strip():
        stmt = stmt.where(Job.location.ilike(f"%{location.strip()}%"))
    if employment_type and employment_type.strip():
        stmt = stmt.where(func.lower(Job.employment_type) == employment_type.strip().lower())
    if experience_years is not None:
        stmt = stmt.where(
            or_(Job.experience_min.is_(None), Job.experience_min <= experience_years)
        )
    return stmt


def _matches_required_skills(job: Job, skills: list[str]) -> bool:
    if not skills:
        return True
    job_skills = {s.strip().lower() for s in (job.required_skills or [])}
    return all(req.strip().lower() in job_skills for req in skills if req.strip())


def ensure_job_embedding(
    db: Session,
    job: Job,
    *,
    embedding_service: GeminiEmbeddingService | None = None,
) -> JobEmbedding:
    """Create or update a JobEmbedding only when normalized content or config changed."""
    config = embedding_service.config if embedding_service else get_embedding_config("job")
    normalized = normalize_embedding_text(build_job_embedding_text(job))
    content_hash = compute_content_hash(normalized)

    existing = db.execute(
        select(JobEmbedding).where(JobEmbedding.job_id == job.id)
    ).scalar_one_or_none()
    if (
        existing is not None
        and existing.content_hash == content_hash
        and existing.embedding_model == config.model_name
        and existing.embedding_dimensions == config.dimensions
        and existing.embedding_version == config.version
    ):
        return existing

    service = embedding_service or GeminiEmbeddingService(config=config)
    result = service.embed_text(normalized, task_type=config.task_type, title=job.title)

    if existing is None:
        record = JobEmbedding(
            job_id=job.id,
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
    return record


def create_job(
    db: Session,
    payload: JobCreateRequest,
    *,
    embedding_service: GeminiEmbeddingService | None = None,
) -> Job:
    """Create a job listing and generate its embedding when credentials are available."""
    job = Job(**payload.model_dump())
    db.add(job)
    db.commit()
    db.refresh(job)

    config = embedding_service.config if embedding_service else get_embedding_config("job")
    if embedding_service is not None or config.is_configured:
        try:
            ensure_job_embedding(db, job, embedding_service=embedding_service)
        except Exception as exc:
            logger.warning("Job created without embedding (reason=%s)", type(exc).__name__)
    return job


def get_job_by_id(db: Session, job_id: str, *, include_inactive: bool = False) -> Job:
    stmt = select(Job).where(Job.id == job_id)
    if not include_inactive:
        stmt = stmt.where(Job.is_active.is_(True))
    job = db.execute(stmt).scalar_one_or_none()
    if job is None:
        raise NotFoundError("Job not found")
    return job


def update_job(
    db: Session,
    job_id: str,
    payload: JobUpdateRequest,
    *,
    embedding_service: GeminiEmbeddingService | None = None,
) -> Job:
    """Update a job and regenerate its embedding only if relevant content changed."""
    job = get_job_by_id(db, job_id, include_inactive=True)
    before_hash = compute_content_hash(normalize_embedding_text(build_job_embedding_text(job)))

    updates = payload.model_dump(exclude_unset=True)
    exp_min = updates.get("experience_min", job.experience_min)
    exp_max = updates.get("experience_max", job.experience_max)
    sal_min = updates.get("salary_min", job.salary_min)
    sal_max = updates.get("salary_max", job.salary_max)
    if exp_min is not None and exp_max is not None and exp_max < exp_min:
        raise BadRequestError("experience_max must be >= experience_min")
    if sal_min is not None and sal_max is not None and sal_max < sal_min:
        raise BadRequestError("salary_max must be >= salary_min")

    for field, value in updates.items():
        setattr(job, field, value)

    db.add(job)
    db.commit()
    db.refresh(job)

    after_hash = compute_content_hash(normalize_embedding_text(build_job_embedding_text(job)))
    if after_hash != before_hash:
        config = embedding_service.config if embedding_service else get_embedding_config("job")
        if embedding_service is not None or config.is_configured:
            try:
                ensure_job_embedding(db, job, embedding_service=embedding_service)
            except Exception as exc:
                logger.warning("Job updated without refreshing embedding (reason=%s)", type(exc).__name__)
    return job


def delete_job(db: Session, job_id: str) -> None:
    job = get_job_by_id(db, job_id, include_inactive=True)
    db.delete(job)
    db.commit()


def list_jobs(
    db: Session,
    *,
    search: str | None = None,
    location: str | None = None,
    employment_type: str | None = None,
    experience_years: float | None = None,
    required_skills: list[str] | None = None,
    page: int = 1,
    page_size: int = 20,
) -> tuple[list[Job], int]:
    """List active jobs with filtering, skill matching, and pagination."""
    stmt = _apply_job_filters(
        select(Job),
        search=search,
        location=location,
        employment_type=employment_type,
        experience_years=experience_years,
        active_only=True,
    ).order_by(Job.created_at.desc())

    all_matching = list(db.execute(stmt).scalars().all())
    if required_skills:
        all_matching = [j for j in all_matching if _matches_required_skills(j, required_skills)]

    total = len(all_matching)
    start = (page - 1) * page_size
    end = start + page_size
    return all_matching[start:end], total


def semantic_search_jobs(
    db: Session,
    *,
    query: str,
    location: str | None = None,
    employment_type: str | None = None,
    experience_years: float | None = None,
    page: int = 1,
    page_size: int = 10,
    embedding_service: GeminiEmbeddingService | None = None,
) -> tuple[list[SemanticJobResult], int, str]:
    """Rank active jobs by cosine similarity against a natural-language query embedding.

    Uses native pgvector `<=>` cosine distance on PostgreSQL.
    On SQLite (isolated unit tests only), computes exact cosine similarity in Python.
    """
    cleaned_query = query.strip()
    if not cleaned_query:
        raise BadRequestError("Search query cannot be empty")

    config = embedding_service.config if embedding_service else get_embedding_config("query")
    if embedding_service is None and not config.is_configured:
        raise AIServiceUnavailableError(
            "Gemini API key is not configured for semantic search. Set GEMINI_API_KEY in backend/.env."
        )

    service = embedding_service or GeminiEmbeddingService(config=config)
    query_emb = service.embed_text(cleaned_query, task_type=config.task_type)
    query_vec = query_emb.vector

    dialect_name = db.get_bind().dialect.name
    base_stmt = _apply_job_filters(
        select(Job, JobEmbedding).join(JobEmbedding, JobEmbedding.job_id == Job.id),
        location=location,
        employment_type=employment_type,
        experience_years=experience_years,
        active_only=True,
    )

    if dialect_name == "postgresql":
        distance_expr = JobEmbedding.embedding.cosine_distance(query_vec).label("distance")
        ranked_stmt = (
            base_stmt.add_columns(distance_expr)
            .where(JobEmbedding.embedding_dimensions == query_emb.dimensions)
            .order_by(distance_expr.asc())
        )
        all_rows = db.execute(ranked_stmt).all()
        total = len(all_rows)
        page_rows = all_rows[(page - 1) * page_size : page * page_size]
        results = [
            SemanticJobResult(
                job=job,
                similarity_score=round(max(-1.0, min(1.0, 1.0 - float(dist))), 4),
                calibrated_score=round(max(0.0, min(1.0, 1.0 - float(dist))) * 100.0, 2),
            )
            for job, _emb, dist in page_rows
        ]
        return results, total, query_emb.model_name

    # Isolated SQLite test fallback (never runs on PostgreSQL).
    rows = db.execute(base_stmt).all()
    scored: list[tuple[Job, float]] = []
    for job, job_emb in rows:
        vec = list(job_emb.embedding)
        if len(vec) != len(query_vec):
            continue
        sim = cosine_similarity(query_vec, vec)
        scored.append((job, sim))
    scored.sort(key=lambda pair: pair[1], reverse=True)
    total = len(scored)
    page_slice = scored[(page - 1) * page_size : page * page_size]
    results = [
        SemanticJobResult(
            job=job,
            similarity_score=round(sim, 4),
            calibrated_score=round(max(0.0, min(1.0, sim)) * 100.0, 2),
        )
        for job, sim in page_slice
    ]
    return results, total, query_emb.model_name


def save_job_for_user(db: Session, user: User, job_id: str) -> SavedJob:
    get_job_by_id(db, job_id, include_inactive=False)
    existing = db.execute(
        select(SavedJob).where(SavedJob.user_id == user.id, SavedJob.job_id == job_id)
    ).scalar_one_or_none()
    if existing is not None:
        raise ConflictError("Job is already saved")

    saved = SavedJob(user_id=user.id, job_id=job_id)
    db.add(saved)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise ConflictError("Job is already saved") from exc
    db.refresh(saved)
    return saved


def remove_saved_job(db: Session, user: User, job_id: str) -> None:
    saved = db.execute(
        select(SavedJob).where(SavedJob.user_id == user.id, SavedJob.job_id == job_id)
    ).scalar_one_or_none()
    if saved is None:
        raise NotFoundError("Saved job not found")
    db.delete(saved)
    db.commit()


def list_saved_jobs(db: Session, user: User) -> list[tuple[SavedJob, Job]]:
    stmt = (
        select(SavedJob, Job)
        .join(Job, Job.id == SavedJob.job_id)
        .where(SavedJob.user_id == user.id)
        .order_by(SavedJob.created_at.desc())
    )
    return list(db.execute(stmt).all())
