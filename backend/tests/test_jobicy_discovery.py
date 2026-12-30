"""Offline unit and API route tests for Jobicy provider and multi-provider discovery."""

import asyncio
import json
from typing import Any

import httpx
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.exceptions import (
    AppException,
    BadRequestError,
    GatewayTimeoutError,
    NotFoundError,
    RateLimitExceededError,
)
from app.jobs.discovery import deduplicate_unified_jobs
from app.jobs.matching import (
    compute_unified_job_match,
    generate_jobicy_tags_from_profile,
    profile_from_extracted,
)
from app.jobs.providers.jobicy_provider import (
    JobicyProvider,
    clean_html_text,
    extract_skills_from_text,
    normalize_job,
)
from app.jobs.providers.youth4work_provider import Youth4workProvider
from app.jobs.schemas import make_qualified_id, parse_qualified_id
from app.models.job import Job, SavedJob
from app.models.resume import Resume
from app.models.resume_analysis import ResumeAnalysis
from tests.conftest import register_and_login


def _sample_jobicy_raw(
    job_id: int = 173319,
    *,
    title: str = "Senior Python &amp; React Engineer",
    company: str = "EverAI",
    geo: str = "Netherlands,  Portugal",
    salary_min: int | None = 75000,
    salary_max: int | None = 125000,
    currency: str | None = "EUR",
    expiry_date: str | None = "2027-01-29T23:59:59+00:00",
    description: str = "<p>Build APIs with <b>Python</b>, FastAPI, React, and PostgreSQL.</p>",
) -> dict[str, Any]:
    return {
        "id": job_id,
        "url": f"https://jobicy.com/jobs/{job_id}-sample",
        "jobSlug": f"{job_id}-sample",
        "jobTitle": title,
        "companyName": company,
        "companyLogo": "https://jobicy.com/logo.png",
        "jobIndustry": ["Software Engineering"],
        "jobType": ["Full-Time"],
        "jobTypeSlugs": ["full-time"],
        "jobLevelSlugs": ["senior"],
        "jobGeo": geo,
        "jobLevel": "Senior",
        "jobExcerpt": "Build remote AI &amp; web products.",
        "jobDescription": description,
        "pubDate": "2026-12-30T02:20:24+00:00",
        "expiryDate": expiry_date,
        "salaryMin": salary_min,
        "salaryMax": salary_max,
        "salaryCurrency": currency,
        "salaryPeriod": "yearly",
    }


def _sample_y4w_payload() -> dict[str, Any]:
    return {
        "page": 1,
        "pageSize": 20,
        "hasMore": False,
        "results": [
            {
                "id": 250466,
                "title": "React Developer",
                "company": "Bharat Tech Labs",
                "city": "Ahmedabad",
                "type": "full-time",
                "experienceYears": "0 - 2",
                "salaryLakhsPerYear": "4-8",
                "skills": "JavaScript, ReactJS, ReactJS, Node Dot Js",
                "government": False,
                "posted": "2026-12-22",
                "url": "https://www.cos.youth4work.com/jobs/250466",
            }
        ],
    }


def _sample_y4w_detail(job_id: int = 250466) -> dict[str, Any]:
    return {
        **_sample_y4w_payload()["results"][0],
        "id": job_id,
        "state": "Gujarat",
        "skills": ["JavaScript", "ReactJS", "Node Dot Js"],
        "description": "Build modern React applications.",
        "applyUrl": f"https://www.cos.youth4work.com/apply/{job_id}",
        "courses": ["B.Tech"],
    }


def _seed_resume(db: Session, user_id: str, extracted: dict[str, Any]) -> Resume:
    resume = Resume(
        user_id=user_id,
        original_filename="resume.pdf",
        stored_filename="stored.pdf",
        file_path="storage/resumes/stored.pdf",
        file_type="pdf",
        file_size=512,
        upload_status="uploaded",
    )
    db.add(resume)
    db.flush()
    db.add(
        ResumeAnalysis(
            resume_id=resume.id,
            user_id=user_id,
            overall_score=84,
            category_scores={"skills": 88},
            extracted_resume_data=extracted,
            analysis_result={"summary": "Strong developer"},
            model_name="openai/gpt-oss-120b",
            prompt_version="v2",
            processing_status="completed",
        )
    )
    db.commit()
    return resume


# ---------------------------------------------------------------------------
# Normalization, HTML cleanup, skill extraction & qualified IDs
# ---------------------------------------------------------------------------


def test_qualified_id_helpers() -> None:
    qid = make_qualified_id("jobicy", 173319)
    assert qid == "jobicy:173319"
    assert parse_qualified_id(qid) == ("jobicy", "173319")
    assert parse_qualified_id("youth4work:250466") == ("youth4work", "250466")
    assert parse_qualified_id("raw-uuid-123") == (None, "raw-uuid-123")
    assert parse_qualified_id("unknown:123") == (None, "unknown:123")


def test_jobicy_normalization_html_and_missing_fields() -> None:
    assert clean_html_text("<p>Hello &amp; <b>world</b></p>") == "Hello & world"
    assert extract_skills_from_text("We use Python, FastAPI, React and PostgreSQL.") == [
        "Python",
        "React",
        "FastAPI",
        "PostgreSQL",
    ]
    # Regional geo is NOT falsely marked worldwide
    regional = normalize_job(_sample_jobicy_raw(geo="Netherlands,  Portugal"), job_status="active")
    assert regional.provider == "jobicy"
    assert regional.qualified_id == "jobicy:173319"
    assert regional.title == "Senior Python & React Engineer"
    assert regional.location == "Netherlands, Portugal"
    assert regional.remote_status == "remote_regional"
    assert regional.salary == "EUR 75,000 - 125,000 / yearly"
    assert regional.job_status == "active"
    assert "Python" in regional.skills and "FastAPI" in regional.skills

    # Worldwide geo
    ww = normalize_job(_sample_jobicy_raw(geo="Anywhere", salary_min=None, salary_max=None, currency=None))
    assert ww.remote_status == "remote_worldwide"
    assert ww.salary is None
    assert ww.job_status == "unknown"  # Unknown stays unknown, never assumed active

    # Past expiry conservatively marks closed
    expired = normalize_job(_sample_jobicy_raw(expiry_date="2020-01-01T00:00:00+00:00"))
    assert expired.job_status == "closed"


# ---------------------------------------------------------------------------
# Provider HTTP, batching, caching, timeout & 429 handling
# ---------------------------------------------------------------------------


def test_jobicy_fetch_detail_status_batching_and_cache() -> None:
    calls: list[tuple[str, dict[str, str]]] = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append((request.url.path, dict(request.url.params)))
        if request.url.path == "/api/jobs":
            if "jobId" in request.url.params:
                jid = request.url.params["jobId"]
                if jid == "999":
                    return httpx.Response(200, json={"jobs": [], "success": True})
                return httpx.Response(200, json={"jobs": [_sample_jobicy_raw(int(jid))], "success": True})
            return httpx.Response(
                200,
                json={"jobs": [_sample_jobicy_raw(101), _sample_jobicy_raw(102)], "success": True},
            )
        if request.url.path == "/api/jobs/status":
            ids = request.url.params["ids"].split(",")
            return httpx.Response(
                200,
                json={
                    "jobs": [
                        {"id": int(i), "status": "closed" if i == "102" else ("active" if i == "101" else "unknown")}
                        for i in ids
                    ]
                },
            )
        return httpx.Response(404)

    provider = JobicyProvider(transport=httpx.MockTransport(handler))

    async def _run() -> None:
        jobs = await provider.fetch_jobs(count=10, tag="python")
        assert len(jobs) == 2
        # Repeat hits cache
        jobs_cached = await provider.fetch_jobs(count=10, tag="python")
        assert len(jobs_cached) == 2
        assert sum(1 for p, _ in calls if p == "/api/jobs") == 1

        detail = await provider.get_job_details(101)
        assert detail.external_job_id == "101"
        assert detail.application_url == "https://jobicy.com/jobs/101-sample"

        with pytest.raises(NotFoundError):
            await provider.get_job_details(999)
        with pytest.raises(BadRequestError):
            await provider.get_job_details("abc")

        # Batch > 100 IDs splits into 2 status requests
        ids = list(range(1, 126))
        status_map = await provider.get_jobs_status(ids)
        assert status_map["101"] == "active"
        assert status_map["102"] == "closed"
        assert status_map["5"] == "unknown"
        assert sum(1 for p, _ in calls if p == "/api/jobs/status") == 2

        # Second check hits status cache (no extra requests)
        status_map_cached = await provider.get_jobs_status([101, 102])
        assert status_map_cached["101"] == "active"
        assert sum(1 for p, _ in calls if p == "/api/jobs/status") == 2

    asyncio.run(_run())


def test_jobicy_429_and_timeout_handling() -> None:
    def rate_handler(_req: httpx.Request) -> httpx.Response:
        return httpx.Response(429, headers={"Retry-After": "30"}, json={"error": "rate limit"})

    def timeout_handler(_req: httpx.Request) -> httpx.Response:
        raise httpx.ReadTimeout("timeout")

    with pytest.raises(RateLimitExceededError) as exc_429:
        asyncio.run(JobicyProvider(transport=httpx.MockTransport(rate_handler)).fetch_jobs(count=5))
    assert exc_429.value.retry_after_seconds == 30

    with pytest.raises(GatewayTimeoutError):
        asyncio.run(
            JobicyProvider(transport=httpx.MockTransport(timeout_handler)).fetch_jobs(count=5)
        )


def test_deduplication_and_matching_no_unverified_experience() -> None:
    a = normalize_job(_sample_jobicy_raw(1, title="React Engineer", company="Acme Corp"))
    b = normalize_job(_sample_jobicy_raw(2, title="React Engineer", company="Acme Corp"))
    unique, removed = deduplicate_unified_jobs([a, b])
    assert len(unique) == 1
    assert removed == 1

    # Candidate with NO experience entries does NOT receive 100% experience points
    no_exp_profile = profile_from_extracted(
        {
            "personal_information": {"full_name": "Test User", "email": "test@secret.com"},
            "skills": {"programming_languages": ["Python"], "frameworks": ["React"]},
            "experience": [],
            "education": [],
        }
    )
    tags = generate_jobicy_tags_from_profile(no_exp_profile)
    assert "python" in tags
    assert all("@" not in t and "secret" not in t for t in tags)

    m = compute_unified_job_match(no_exp_profile, a, preferred_city="Berlin")
    assert m.score_breakdown["experience"] <= 50.0  # No verified resume experience
    assert "restricted to Netherlands" in m.location_compatibility


# ---------------------------------------------------------------------------
# Unified discovery API routes: combined, partial failure, save, match-details
# ---------------------------------------------------------------------------


def test_unified_discovery_routes_partial_failure_and_save(
    client: TestClient,
    db_session: Session,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def jobicy_handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/api/jobs":
            if "jobId" in request.url.params:
                return httpx.Response(200, json={"jobs": [_sample_jobicy_raw(173319, geo="Anywhere")]})
            return httpx.Response(
                200,
                json={
                    "jobs": [
                        _sample_jobicy_raw(173319, geo="Anywhere"),
                        _sample_jobicy_raw(173320, title="Closed Role", geo="Anywhere"),
                    ]
                },
            )
        if request.url.path == "/api/jobs/status":
            return httpx.Response(
                200,
                json={"jobs": [{"id": 173319, "status": "active"}, {"id": 173320, "status": "closed"}]},
            )
        return httpx.Response(404)

    def y4w_handler(request: httpx.Request) -> httpx.Response:
        if request.url.path.endswith("/search_jobs"):
            return httpx.Response(200, json=_sample_y4w_payload())
        if request.url.path.endswith("/get_job"):
            return httpx.Response(200, json=_sample_y4w_detail(250466))
        return httpx.Response(404)

    j_prov = JobicyProvider(transport=httpx.MockTransport(jobicy_handler))
    y_prov = Youth4workProvider(transport=httpx.MockTransport(y4w_handler))
    monkeypatch.setattr("app.jobs.discovery.get_jobicy_provider", lambda: j_prov)
    monkeypatch.setattr("app.jobs.discovery.get_youth4work_provider", lambda: y_prov)
    monkeypatch.setattr("app.api.routes.discovery.get_jobicy_provider", lambda: j_prov)
    monkeypatch.setattr("app.api.routes.discovery.get_youth4work_provider", lambda: y_prov)

    # 1. Combined discovery merges both providers and filters closed Jobicy listing
    disc = client.get("/api/v1/jobs/discover", params={"query": "React"})
    assert disc.status_code == 200, disc.text
    body = disc.json()
    qids = {i["qualified_id"] for i in body["items"]}
    assert "youth4work:250466" in qids
    assert "jobicy:173319" in qids
    assert "jobicy:173320" not in qids  # Closed job hidden!
    assert body["closed_filtered"] == 1
    assert body["partial_failure"] is False

    # 2. Providers status endpoint
    pstat = client.get("/api/v1/jobs/providers/status")
    assert pstat.status_code == 200
    assert {p["provider"]: p["status"] for p in pstat.json()} == {
        "youth4work": "operational",
        "jobicy": "operational",
    }

    # 3. Authenticated user with resume gets match-details & idempotent save across providers
    assert client.post("/api/v1/jobs/discover/jobicy:173319/save").status_code == 401
    user, token = register_and_login(client, email="multi@example.com")
    headers = {"Authorization": f"Bearer {token}"}
    _seed_resume(
        db_session,
        user["id"],
        {
            "skills": {"programming_languages": ["Python", "JavaScript"], "frameworks": ["React", "FastAPI"]},
            "experience": [{"job_title": "Full Stack Engineer", "duration": "2023 - 2025"}],
            "education": [{"degree": "B.Tech"}],
        },
    )

    md = client.get("/api/v1/jobs/jobicy:173319/match-details", headers=headers)
    assert md.status_code == 200, md.text
    assert md.json()["match"]["match_percentage"] > 0
    assert md.json()["application_url"] == "https://jobicy.com/jobs/173319-sample"

    s1 = client.post("/api/v1/jobs/discover/jobicy:173319/save", headers=headers)
    s2 = client.post("/api/v1/jobs/discover/jobicy:173319/save", headers=headers)
    assert s1.status_code == 201 and s2.status_code == 201
    assert s1.json()["id"] == s2.json()["id"]
    assert db_session.scalar(select(func.count(Job.id)).where(Job.source == "jobicy")) == 1
    assert db_session.scalar(select(func.count(SavedJob.id)).where(SavedJob.user_id == user["id"])) == 1

    # 4. Partial failure: Youth4work down -> Jobicy still succeeds
    def failing_y4w(_req: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("down")

    broken_y4w = Youth4workProvider(transport=httpx.MockTransport(failing_y4w))
    monkeypatch.setattr("app.jobs.discovery.get_youth4work_provider", lambda: broken_y4w)
    partial = client.get("/api/v1/jobs/discover", params={"query": "React"})
    assert partial.status_code == 200, partial.text
    assert partial.json()["partial_failure"] is True
    assert all(i["provider"] == "jobicy" for i in partial.json()["items"])

    # 5. Both providers down -> clean 503, zero dummy jobs
    def failing_jobicy(_req: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("down")

    broken_jobicy = JobicyProvider(transport=httpx.MockTransport(failing_jobicy))
    monkeypatch.setattr("app.jobs.discovery.get_jobicy_provider", lambda: broken_jobicy)
    both_down = client.get("/api/v1/jobs/discover", params={"query": "React"})
    assert both_down.status_code == 503
