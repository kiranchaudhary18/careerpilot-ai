"""Persistence and concurrency-safe orchestration for resume AI analysis."""

from collections import OrderedDict
import logging
from pathlib import Path
import threading
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.ai.config import get_ai_config
from app.ai.providers import get_llm_provider
from app.ai.services.resume_analyzer import (
    COMBINED_PROMPT_VERSION,
    ResumeIntelligenceOutput,
    run_resume_intelligence_pipeline,
)
from app.ai.services.resume_parser import compute_text_sha256, extract_resume_text
from app.core.config import get_settings
from app.core.exceptions import (
    AppException,
    ConflictError,
    NotFoundError,
)
from app.db.session import SessionLocal
from app.models.resume_analysis import ResumeAnalysis
from app.models.user import User
from app.services.resume_service import get_user_resume_by_id

logger = logging.getLogger(__name__)

# In-process concurrency guard preventing simultaneous double-click requests for the same resume
_IN_FLIGHT_LOCK = threading.Lock()
_IN_FLIGHT_KEYS: set[tuple[str, str]] = set()

# User-scoped content-hash cache: (user_id, sha256(resume_text), model_name, prompt_version)
# Strictly scoped by user_id so cached analyses can never leak across accounts.
_ANALYSIS_CACHE_MAX = 128
_ANALYSIS_CACHE_LOCK = threading.Lock()
_ANALYSIS_CACHE: OrderedDict[tuple[str, str, str, str], ResumeIntelligenceOutput] = OrderedDict()


def clear_analysis_cache() -> None:
    with _ANALYSIS_CACHE_LOCK:
        _ANALYSIS_CACHE.clear()


def _get_cached_analysis(
    user_id: str,
    text_hash: str,
    model_name: str,
    prompt_version: str,
) -> ResumeIntelligenceOutput | None:
    key = (user_id, text_hash, model_name, prompt_version)
    with _ANALYSIS_CACHE_LOCK:
        hit = _ANALYSIS_CACHE.get(key)
        if hit is not None:
            _ANALYSIS_CACHE.move_to_end(key)
        return hit


def _store_cached_analysis(
    user_id: str,
    text_hash: str,
    output: ResumeIntelligenceOutput,
) -> None:
    key = (user_id, text_hash, output.model_name, output.prompt_version)
    with _ANALYSIS_CACHE_LOCK:
        _ANALYSIS_CACHE[key] = output
        _ANALYSIS_CACHE.move_to_end(key)
        while len(_ANALYSIS_CACHE) > _ANALYSIS_CACHE_MAX:
            _ANALYSIS_CACHE.popitem(last=False)


def _has_active_processing_job(db: Session, resume_id: str, user_id: str) -> bool:
    stmt = (
        select(ResumeAnalysis.id)
        .where(
            ResumeAnalysis.resume_id == resume_id,
            ResumeAnalysis.user_id == user_id,
            ResumeAnalysis.processing_status == "processing",
        )
        .limit(1)
    )
    return db.execute(stmt).scalar_one_or_none() is not None


def get_latest_completed_analysis(
    db: Session,
    user: User,
    resume_id: str,
) -> ResumeAnalysis | None:
    """Return the most recent completed analysis owned by the user for a resume."""
    stmt = (
        select(ResumeAnalysis)
        .where(
            ResumeAnalysis.resume_id == resume_id,
            ResumeAnalysis.user_id == user.id,
            ResumeAnalysis.processing_status == "completed",
        )
        .order_by(ResumeAnalysis.created_at.desc())
        .limit(1)
    )
    return db.execute(stmt).scalar_one_or_none()


def require_latest_completed_analysis(
    db: Session,
    user: User,
    resume_id: str,
) -> ResumeAnalysis:
    """Verify resume ownership and return latest successful analysis or 404."""
    get_user_resume_by_id(db, user, resume_id)
    analysis = get_latest_completed_analysis(db, user, resume_id)
    if analysis is None:
        raise NotFoundError("No completed analysis found for this resume")
    return analysis


def analyze_resume(
    db: Session,
    user: User,
    resume_id: str,
    *,
    force_new: bool = False,
    gemini_client: Any = None,
    llm_client: Any = None,
) -> ResumeAnalysis:
    """Run extraction and analysis for an owned resume and persist a new report.

    - Prevents accidental duplicate analyses on `/analyze` (returns ConflictError or
      prevents simultaneous processing runs).
    - When `force_new=True` (`/re-analyze`), preserves all previous historical rows
      and inserts a brand new analysis record.
    - Tracks processing status (`processing` -> `completed` / `failed`).
    - Never logs resume content.
    """
    settings = get_settings()
    ai_config = get_ai_config()
    resume = get_user_resume_by_id(db, user, resume_id)
    inflight_key = (user.id, resume.id)

    with _IN_FLIGHT_LOCK:
        if inflight_key in _IN_FLIGHT_KEYS:
            raise ConflictError(
                "An analysis is already running for this resume. Please wait for it to finish."
            )
        _IN_FLIGHT_KEYS.add(inflight_key)

    try:
        if _has_active_processing_job(db, resume.id, user.id):
            raise ConflictError(
                "An analysis is already in progress for this resume. Please wait."
            )

        if not force_new:
            existing = get_latest_completed_analysis(db, user, resume.id)
            if existing is not None:
                raise ConflictError(
                    "This resume has already been analyzed. Use /re-analyze to create a new report."
                )

        file_path = (settings.resolved_storage_dir / Path(resume.stored_filename).name).resolve()
        if not file_path.is_relative_to(settings.resolved_storage_dir):
            raise AppException("Invalid stored resume path", status_code=400)

        # Extract and validate document text before opening an LLM call or DB lock row.
        resume_text = extract_resume_text(file_path, resume.file_type)
        text_hash = compute_text_sha256(resume_text)

        # Fail fast before writing a processing row when API key is not configured.
        injected_client = llm_client if llm_client is not None else gemini_client
        client = injected_client or get_llm_provider()
        if injected_client is None and not ai_config.is_configured:
            from app.core.exceptions import AIServiceUnavailableError

            env_hint = "GROQ_API_KEY" if ai_config.provider_name == "groq" else "GEMINI_API_KEY"
            raise AIServiceUnavailableError(
                f"{ai_config.provider_name.title()} API key is not configured. Set {env_hint} in backend/.env."
            )

        # Reuse user-scoped cached analysis when identical resume text, model, and prompt version match.
        cached_output = (
            _get_cached_analysis(user.id, text_hash, client.model_name, COMBINED_PROMPT_VERSION)
            if not force_new
            else None
        )

        record = ResumeAnalysis(
            resume_id=resume.id,
            user_id=user.id,
            model_name=client.model_name,
            prompt_version=COMBINED_PROMPT_VERSION,
            processing_status="processing",
        )
        db.add(record)
        db.commit()
        db.refresh(record)

        try:
            if cached_output is not None:
                output = cached_output
            else:
                output = run_resume_intelligence_pipeline(resume_text, client=client)
                _store_cached_analysis(user.id, text_hash, output)
        except AppException as exc:
            record.processing_status = "failed"
            record.error_message = exc.message
            db.add(record)
            db.commit()
            raise
        except Exception:
            logger.exception("Unexpected error during resume analysis pipeline")
            record.processing_status = "failed"
            record.error_message = "Unexpected analysis processing failure"
            db.add(record)
            db.commit()
            raise AppException("Resume analysis failed unexpectedly", status_code=500)

        record.overall_score = output.analysis_result.overall_score
        record.category_scores = output.analysis_result.category_scores.model_dump()
        record.extracted_resume_data = output.extracted_resume.model_dump()
        record.analysis_result = output.analysis_result.model_dump()
        record.model_name = output.model_name
        record.prompt_version = output.prompt_version
        record.input_token_count = 0 if cached_output is not None else output.token_usage.input_tokens
        record.output_token_count = 0 if cached_output is not None else output.token_usage.output_tokens
        record.processing_status = "completed"
        record.error_message = None

        db.add(record)
        db.commit()
        db.refresh(record)
        return record
    finally:
        with _IN_FLIGHT_LOCK:
            _IN_FLIGHT_KEYS.discard(inflight_key)


def create_async_analysis_task(
    db: Session,
    user: User,
    resume_id: str,
    *,
    force_new: bool = False,
) -> tuple[ResumeAnalysis, str]:
    """Validate ownership, persist a 'processing' DB record, and return (record, resume_text)."""
    settings = get_settings()
    ai_config = get_ai_config()
    resume = get_user_resume_by_id(db, user, resume_id)

    if _has_active_processing_job(db, resume.id, user.id):
        raise ConflictError(
            "An analysis is already in progress for this resume. Please wait."
        )
    if not force_new:
        existing = get_latest_completed_analysis(db, user, resume.id)
        if existing is not None:
            raise ConflictError(
                "This resume has already been analyzed. Use /re-analyze to create a new report."
            )

    if not ai_config.is_configured:
        from app.core.exceptions import AIServiceUnavailableError

        env_hint = "GROQ_API_KEY" if ai_config.provider_name == "groq" else "GEMINI_API_KEY"
        raise AIServiceUnavailableError(
            f"{ai_config.provider_name.title()} API key is not configured. Set {env_hint} in backend/.env."
        )

    file_path = (settings.resolved_storage_dir / Path(resume.stored_filename).name).resolve()
    if not file_path.is_relative_to(settings.resolved_storage_dir):
        raise AppException("Invalid stored resume path", status_code=400)

    resume_text = extract_resume_text(file_path, resume.file_type)
    client = get_llm_provider()

    record = ResumeAnalysis(
        resume_id=resume.id,
        user_id=user.id,
        model_name=client.model_name,
        prompt_version=COMBINED_PROMPT_VERSION,
        processing_status="processing",
    )
    db.add(record)
    db.commit()
    db.refresh(record)
    return record, resume_text


def execute_async_analysis_task(
    analysis_id: str,
    user_id: str,
    resume_id: str,
    resume_text: str,
    *,
    force_new: bool = False,
) -> None:
    """Run LLM analysis inside FastAPI BackgroundTasks with an isolated DB session."""
    inflight_key = (user_id, resume_id)
    with _IN_FLIGHT_LOCK:
        _IN_FLIGHT_KEYS.add(inflight_key)

    db = SessionLocal()
    try:
        record = db.execute(
            select(ResumeAnalysis).where(
                ResumeAnalysis.id == analysis_id,
                ResumeAnalysis.user_id == user_id,
            )
        ).scalar_one_or_none()
        if record is None:
            return

        client = get_llm_provider()
        text_hash = compute_text_sha256(resume_text)
        cached = (
            _get_cached_analysis(user_id, text_hash, client.model_name, COMBINED_PROMPT_VERSION)
            if not force_new
            else None
        )
        if cached is not None:
            output = cached
        else:
            output = run_resume_intelligence_pipeline(resume_text, client=client)
            _store_cached_analysis(user_id, text_hash, output)

        record.overall_score = output.analysis_result.overall_score
        record.category_scores = output.analysis_result.category_scores.model_dump()
        record.extracted_resume_data = output.extracted_resume.model_dump()
        record.analysis_result = output.analysis_result.model_dump()
        record.model_name = output.model_name
        record.prompt_version = output.prompt_version
        record.input_token_count = 0 if cached is not None else output.token_usage.input_tokens
        record.output_token_count = 0 if cached is not None else output.token_usage.output_tokens
        record.processing_status = "completed"
        record.error_message = None
        db.add(record)
        db.commit()
    except AppException as exc:
        db.rollback()
        rec = db.get(ResumeAnalysis, analysis_id)
        if rec is not None:
            rec.processing_status = "failed"
            rec.error_message = exc.message
            db.commit()
    except Exception:
        logger.exception("Background resume analysis failed for %s", analysis_id)
        db.rollback()
        rec = db.get(ResumeAnalysis, analysis_id)
        if rec is not None:
            rec.processing_status = "failed"
            rec.error_message = "Unexpected background analysis failure"
            db.commit()
    finally:
        db.close()
        with _IN_FLIGHT_LOCK:
            _IN_FLIGHT_KEYS.discard(inflight_key)


def get_analysis_status_for_user(
    db: Session,
    user: User,
    resume_id: str,
    analysis_id: str,
) -> ResumeAnalysis:
    """Return an owned analysis task record for status polling."""
    get_user_resume_by_id(db, user, resume_id)
    rec = db.execute(
        select(ResumeAnalysis).where(
            ResumeAnalysis.id == analysis_id,
            ResumeAnalysis.resume_id == resume_id,
            ResumeAnalysis.user_id == user.id,
        )
    ).scalar_one_or_none()
    if rec is None:
        raise NotFoundError("Analysis task not found")
    return rec
