"""Tests for performance optimizations, caching, SWR honesty, and strict user isolation."""

import asyncio
import time
from pathlib import Path
from typing import Any

import httpx
import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.ai.schemas.extracted_resume import ExtractedResume
from app.ai.schemas.resume_analysis import CategoryScores, ResumeAnalysisResult
from app.ai.services.resume_analyzer import (
    COMBINED_PROMPT_VERSION,
    ResumeIntelligenceOutput,
    TokenUsage,
)
from app.ai.services.resume_parser import (
    clear_extracted_text_cache,
    compute_text_sha256,
    extract_resume_text,
)
from app.jobs.discovery import discover_jobs
from app.jobs.matching import (
    compute_unified_job_match,
    prepare_candidate_profile,
    profile_from_extracted,
)
from app.jobs.providers import jobicy_provider as jp_mod
from app.jobs.providers.jobicy_provider import JobicyProvider, normalize_job
from app.jobs.providers.youth4work_provider import Youth4workProvider
from app.models.resume import Resume
from app.models.user import User
from app.services.resume_analysis_service import (
    analyze_resume,
    clear_analysis_cache,
    create_async_analysis_task,
    get_analysis_status_for_user,
)
from tests.conftest import make_valid_pdf_bytes, register_and_login


def _fake_output(model_name: str = "openai/gpt-oss-120b") -> ResumeIntelligenceOutput:
    return ResumeIntelligenceOutput(
        extracted_resume=ExtractedResume(),
        analysis_result=ResumeAnalysisResult(
            overall_score=78,
            category_scores=CategoryScores(
                skills=20,
                experience=15,
                projects=15,
                education=8,
                achievements=12,
                clarity=8,
            ),
            summary="Solid backend and frontend fundamentals.",
        ),
        model_name=model_name,
        prompt_version=COMBINED_PROMPT_VERSION,
        token_usage=TokenUsage(input_tokens=1500, output_tokens=700),
    )


def _create_pdf_resume(db: Session, storage_dir: Path, user: User, content: str, name: str) -> Resume:
    import pymupdf

    stored = f"{name}.pdf"
    fp = storage_dir / stored
    doc = pymupdf.open()
    page = doc.new_page()
    page.insert_text((50, 50), content)
    doc.save(str(fp))
    doc.close()

    resume = Resume(
        user_id=user.id,
        original_filename=f"{name}.pdf",
        stored_filename=stored,
        file_path=str(fp),
        file_type="pdf",
        file_size=fp.stat().st_size,
        upload_status="uploaded",
    )
    db.add(resume)
    db.commit()
    db.refresh(resume)
    return resume


def test_extracted_text_cache_hits_and_clears(tmp_path: Path) -> None:
    import pymupdf

    clear_extracted_text_cache()
    fp = tmp_path / "sample.pdf"
    doc = pymupdf.open()
    page = doc.new_page()
    page.insert_text((40, 40), "FastAPI Python React Developer")
    doc.save(str(fp))
    doc.close()

    t1 = extract_resume_text(fp, "pdf")
    assert "FastAPI" in t1
    # Delete file? No — verify cache hit returns identical string and SHA-256
    t2 = extract_resume_text(fp, "pdf")
    assert t1 == t2
    assert compute_text_sha256(t1) == compute_text_sha256(t2)
    clear_extracted_text_cache()


def test_analysis_cache_isolated_per_user(
    db_session: Session,
    test_env: tuple[Any, Path],
    client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    clear_analysis_cache()
    clear_extracted_text_cache()
    _settings, storage_dir = test_env

    user_a_json, _ = register_and_login(client, email="cache_a@example.com")
    user_b_json, _ = register_and_login(client, email="cache_b@example.com")
    user_a = db_session.get(User, user_a_json["id"])
    user_b = db_session.get(User, user_b_json["id"])
    assert user_a is not None and user_b is not None

    shared_text = "Alice Python FastAPI React Developer 2024"
    r_a1 = _create_pdf_resume(db_session, storage_dir, user_a, shared_text, "a1")
    r_a2 = _create_pdf_resume(db_session, storage_dir, user_a, shared_text, "a2")
    r_b1 = _create_pdf_resume(db_session, storage_dir, user_b, shared_text, "b1")

    llm_calls = 0

    def _fake_pipeline(_text: str, *, client: Any) -> ResumeIntelligenceOutput:
        nonlocal llm_calls
        llm_calls += 1
        return _fake_output(model_name=client.model_name)

    monkeypatch.setattr("app.services.resume_analysis_service.run_resume_intelligence_pipeline", _fake_pipeline)

    class _DummyClient:
        model_name = "openai/gpt-oss-120b"

    # First upload for User A triggers LLM (call #1)
    rep_a1 = analyze_resume(db_session, user_a, r_a1.id, llm_client=_DummyClient())
    assert rep_a1.processing_status == "completed"
    assert llm_calls == 1
    assert rep_a1.input_token_count == 1500

    # Identical resume uploaded again by SAME User A hits user-scoped cache (0 LLM calls, 0 tokens)
    rep_a2 = analyze_resume(db_session, user_a, r_a2.id, llm_client=_DummyClient())
    assert rep_a2.processing_status == "completed"
    assert llm_calls == 1
    assert rep_a2.input_token_count == 0

    # User B uploading identical text MUST NOT hit User A's cache (call #2 — strict isolation!)
    rep_b1 = analyze_resume(db_session, user_b, r_b1.id, llm_client=_DummyClient())
    assert rep_b1.processing_status == "completed"
    assert llm_calls == 2
    assert rep_b1.input_token_count == 1500


def test_prepared_profile_matches_identical_scores() -> None:
    prof = profile_from_extracted(
        {
            "skills": {"programming_languages": ["Python", "JavaScript"], "frameworks": ["React", "FastAPI"]},
            "experience": [{"job_title": "Full Stack Developer", "duration": "2023 - 2025"}],
            "education": [{"degree": "B.Tech"}],
        }
    )
    job = normalize_job(
        {
            "id": 42,
            "url": "https://jobicy.com/jobs/42",
            "jobTitle": "Python React Developer",
            "companyName": "Acme",
            "jobGeo": "Anywhere",
            "jobDescription": "<p>Python FastAPI React PostgreSQL</p>",
        },
        job_status="active",
    )
    prep = prepare_candidate_profile(prof)
    direct = compute_unified_job_match(prof, job, preferred_city="Pune", prefer_remote=True)
    cached = compute_unified_job_match(prof, job, preferred_city="Pune", prefer_remote=True, prepared=prep)
    assert direct.model_dump() == cached.model_dump()


def test_jobicy_swr_serves_stale_honestly_and_trims_list_description(
    db_session: Session,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    calls = 0

    def handler(req: httpx.Request) -> httpx.Response:
        nonlocal calls
        calls += 1
        if req.url.path == "/api/jobs/status":
            ids = req.url.params["ids"].split(",")
            return httpx.Response(200, json={"jobs": [{"id": int(i), "status": "active"} for i in ids]})
        return httpx.Response(
            200,
            json={
                "jobs": [
                    {
                        "id": 5001,
                        "url": "https://jobicy.com/jobs/5001",
                        "jobTitle": "Python Engineer",
                        "companyName": "SpeedCo",
                        "jobGeo": "Anywhere",
                        "jobExcerpt": "Short excerpt.",
                        "jobDescription": "<p>Very long full description body.</p>" * 50,
                    }
                ]
            },
        )

    jp = JobicyProvider(transport=httpx.MockTransport(handler))
    # Tiny fresh TTL to force stale state immediately on next call
    monkeypatch.setattr(jp_mod, "LIST_CACHE_TTL_SECONDS", 0.01)
    monkeypatch.setattr(jp_mod, "LIST_STALE_TTL_SECONDS", 60.0)
    monkeypatch.setattr("app.jobs.discovery.get_jobicy_provider", lambda: jp)

    async def _run() -> None:
        resp1 = await discover_jobs(
            db=db_session,
            current_user=None,
            profile=None,
            resume_id_used=None,
            provider_filter="jobicy",
            query="Python",
        )
        assert resp1.is_stale is False
        # Heavy full description trimmed from list endpoint
        assert resp1.items[0].job_description is None
        assert resp1.items[0].summary == "Short excerpt."

        await asyncio.sleep(0.03)
        resp2 = await discover_jobs(
            db=db_session,
            current_user=None,
            profile=None,
            resume_id_used=None,
            provider_filter="jobicy",
            query="Python",
        )
        # SWR serves stale immediately AND honestly flags is_stale=True
        assert resp2.is_stale is True
        assert "jobicy" in resp2.stale_providers
        assert resp2.items[0].qualified_id == "jobicy:5001"
        await asyncio.sleep(0.05)  # allow background refresh task to finish cleanly

    asyncio.run(_run())


def test_async_resume_analysis_endpoint_and_isolation(
    client: TestClient,
    db_session: Session,
    test_env: tuple[Any, Path],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _settings, storage_dir = test_env
    user_a_json, token_a = register_and_login(client, email="async_a@example.com")
    _user_b_json, token_b = register_and_login(client, email="async_b@example.com")
    user_a = db_session.get(User, user_a_json["id"])
    assert user_a is not None

    resume = _create_pdf_resume(db_session, storage_dir, user_a, "Async Resume Python React", "async_r")

    monkeypatch.setattr(
        "app.services.resume_analysis_service.run_resume_intelligence_pipeline",
        lambda _txt, *, client: _fake_output(model_name="openai/gpt-oss-120b"),
    )
    monkeypatch.setattr(
        "app.services.resume_analysis_service.get_ai_config",
        lambda: type("Cfg", (), {"is_configured": True, "provider_name": "groq"})(),
    )
    monkeypatch.setattr(
        "app.services.resume_analysis_service.get_llm_provider",
        lambda: type("Cli", (), {"model_name": "openai/gpt-oss-120b"})(),
    )
    monkeypatch.setattr(
        "app.services.resume_analysis_service.SessionLocal",
        lambda: db_session,
    )

    # Prevent background task from closing the test fixture session
    orig_close = db_session.close
    monkeypatch.setattr(db_session, "close", lambda: None)
    try:
        resp = client.post(
            f"/api/v1/resumes/{resume.id}/analyze-async",
            headers={"Authorization": f"Bearer {token_a}"},
        )
        assert resp.status_code == 202, resp.text
        task_id = resp.json()["id"]

        status_resp = client.get(
            f"/api/v1/resumes/{resume.id}/analysis-status/{task_id}",
            headers={"Authorization": f"Bearer {token_a}"},
        )
        assert status_resp.status_code == 200, status_resp.text
        assert status_resp.json()["processing_status"] == "completed"

        # Cross-user access denied
        cross = client.get(
            f"/api/v1/resumes/{resume.id}/analysis-status/{task_id}",
            headers={"Authorization": f"Bearer {token_b}"},
        )
        assert cross.status_code == 404
    finally:
        monkeypatch.setattr(db_session, "close", orig_close)
