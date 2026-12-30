"""Offline unit and API route tests for Youth4work live job integration."""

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
from app.jobs.matching import (
    canonical_skill,
    compute_live_job_match,
    generate_queries_from_profile,
    profile_from_extracted,
)
from app.jobs.providers.youth4work_provider import (
    Youth4workProvider,
    dedupe_skills,
    format_salary_lpa,
    parse_experience_range,
)
from app.models.job import Job, SavedJob
from app.models.resume import Resume
from app.models.resume_analysis import ResumeAnalysis
from tests.conftest import register_and_login


def _sample_search_payload(
    *,
    page: int = 1,
    has_more: bool = False,
    results: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    if results is None:
        results = [
            {
                "id": 250318,
                "title": "React Developer",
                "company": "Acme Web Labs",
                "city": "Ahmedabad",
                "type": "full-time",
                "experienceYears": "0 - 2",
                "salaryLakhsPerYear": "3-6",
                "skills": "JavaScript, ReactJS, ReactJS, Node Dot Js, REST API",
                "government": False,
                "posted": "2026-01-10",
                "url": "https://www.cos.youth4work.com/jobs/250318",
            },
            {
                "id": 250465,
                "title": "Java Backend Engineer",
                "company": "Enterprise Corp",
                "city": "Mumbai",
                "type": "full-time",
                "experienceYears": "5 - 8",
                "skills": ["Java", "Spring Boot", "Microservices"],
                "government": False,
                "posted": "2026-01-12",
                "url": "https://www.cos.youth4work.com/jobs/250465",
            },
        ]
    return {
        "page": page,
        "pageSize": 20,
        "hasMore": has_more,
        "browseAll": "https://www.cos.youth4work.com/jobs",
        "results": results,
    }


def _sample_detail_payload(job_id: int = 250318) -> dict[str, Any]:
    return {
        "id": job_id,
        "title": "React Developer",
        "company": "Acme Web Labs",
        "city": "Ahmedabad",
        "state": "Gujarat",
        "type": "full-time",
        "experienceYears": "0 - 2",
        "salaryLakhsPerYear": "3-6",
        "skills": ["JavaScript", "ReactJS", "ReactJS", "Node Dot Js", "TypeScript"],
        "government": False,
        "posted": "2026-01-10",
        "url": f"https://www.cos.youth4work.com/jobs/{job_id}",
        "applyUrl": f"https://www.cos.youth4work.com/apply/{job_id}",
        "howToApply": "Apply online through Youth4work.",
        "companyUrl": "https://www.cos.youth4work.com/company/acme",
        "companyAbout": "Builds modern web applications.",
        "companyWebsite": "https://acme.example",
        "courses": ["B.Tech", "BCA", "MCA"],
        "summary": "Frontend & Node.js role.",
        "description": "Develop React interfaces and integrate REST APIs.",
    }


def _seed_analyzed_resume(
    db: Session,
    user_id: str,
    extracted_data: dict[str, Any],
) -> Resume:
    resume = Resume(
        user_id=user_id,
        original_filename="test_resume.pdf",
        stored_filename="stored_test_resume.pdf",
        file_path="storage/resumes/stored_test_resume.pdf",
        file_type="pdf",
        file_size=1024,
        upload_status="uploaded",
    )
    db.add(resume)
    db.flush()
    analysis = ResumeAnalysis(
        resume_id=resume.id,
        user_id=user_id,
        overall_score=82,
        category_scores={"skills": 85},
        extracted_resume_data=extracted_data,
        analysis_result={"summary": "Strong React and Node.js profile."},
        model_name="openai/gpt-oss-120b",
        prompt_version="v2",
        processing_status="completed",
    )
    db.add(analysis)
    db.commit()
    return resume


# ---------------------------------------------------------------------------
# Provider normalization & error handling
# ---------------------------------------------------------------------------


def test_dedupe_skills_and_parsers() -> None:
    assert dedupe_skills("ReactJS, reactjs, Node Dot Js, , Python") == [
        "ReactJS",
        "Node Dot Js",
        "Python",
    ]
    assert dedupe_skills(["ReactJS", "JavaScript", "ReactJS", ""]) == [
        "ReactJS",
        "JavaScript",
    ]
    assert parse_experience_range("0 - 1") == (0.0, 1.0)
    assert parse_experience_range("10 to 13") == (10.0, 13.0)
    assert parse_experience_range("3") == (3.0, 3.0)
    assert parse_experience_range(None) == (None, None)

    assert format_salary_lpa("3-10") == ("₹3-10 LPA", 300000, 1000000)
    assert format_salary_lpa(None) == (None, None, None)
    assert format_salary_lpa("  ") == (None, None, None)


def test_provider_search_and_detail_normalization_and_pagination() -> None:
    seen_payloads: list[tuple[str, dict[str, Any]]] = []

    def handler(request: httpx.Request) -> httpx.Response:
        body = json.loads(request.content.decode("utf-8"))
        seen_payloads.append((request.url.path, body))
        if request.url.path.endswith("/search_jobs"):
            page = body.get("page", 1)
            return httpx.Response(
                200,
                json=_sample_search_payload(page=page, has_more=(page == 1)),
            )
        if request.url.path.endswith("/get_job"):
            return httpx.Response(200, json=_sample_detail_payload(body["job_id"]))
        return httpx.Response(404, json={"detail": "unknown"})

    provider = Youth4workProvider(transport=httpx.MockTransport(handler))

    async def _run() -> None:
        page1 = await provider.search_jobs(
            query="React Developer",
            city="Ahmedabad",
            job_type="full-time",
            page=1,
        )
        assert page1.page == 1
        assert page1.page_size == 20
        assert page1.has_more is True
        assert len(page1.results) == 2
        first = page1.results[0]
        assert first.skills == ["JavaScript", "ReactJS", "Node Dot Js", "REST API"]
        assert first.salary_display == "₹3-6 LPA"
        assert first.experience_min == 0.0 and first.experience_max == 2.0
        # Missing optional salary stays None (never fabricated)
        assert page1.results[1].salary_display is None

        # Cached repeat call hits cache instead of network
        page1_cached = await provider.search_jobs(
            query="React Developer",
            city="Ahmedabad",
            job_type="full-time",
            page=1,
        )
        assert page1_cached.results[0].job_id == 250318
        assert len(seen_payloads) == 1

        # Page 2 fetches fresh page
        page2 = await provider.search_jobs(
            query="React Developer",
            city="Ahmedabad",
            job_type="full-time",
            page=2,
        )
        assert page2.page == 2
        assert page2.has_more is False
        assert len(seen_payloads) == 2

        detail = await provider.get_job(250318)
        assert detail.apply_url == "https://www.cos.youth4work.com/apply/250318"
        assert detail.skills == ["JavaScript", "ReactJS", "Node Dot Js", "TypeScript"]
        assert detail.courses == ["B.Tech", "BCA", "MCA"]
        assert detail.company_about == "Builds modern web applications."

    asyncio.run(_run())


@pytest.mark.parametrize(
    ("status_code", "headers", "expected_exc"),
    [
        (400, {}, BadRequestError),
        (404, {}, NotFoundError),
        (429, {"Retry-After": "45"}, RateLimitExceededError),
        (503, {}, AppException),
    ],
)
def test_provider_http_error_mapping(
    status_code: int,
    headers: dict[str, str],
    expected_exc: type[Exception],
) -> None:
    def handler(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(status_code, headers=headers, json={"error": "boom"})

    provider = Youth4workProvider(transport=httpx.MockTransport(handler))

    with pytest.raises(expected_exc) as exc_info:
        asyncio.run(provider.search_jobs(query="Python"))
    if expected_exc is RateLimitExceededError:
        assert exc_info.value.retry_after_seconds == 45  # type: ignore[attr-defined]


def test_provider_timeout_and_network_errors() -> None:
    def timeout_handler(_request: httpx.Request) -> httpx.Response:
        raise httpx.ReadTimeout("timed out")

    def net_handler(_request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("connection refused")

    with pytest.raises(GatewayTimeoutError):
        asyncio.run(
            Youth4workProvider(transport=httpx.MockTransport(timeout_handler)).search_jobs(
                query="Python"
            )
        )
    with pytest.raises(AppException) as exc_info:
        asyncio.run(
            Youth4workProvider(transport=httpx.MockTransport(net_handler)).get_job(123)
        )
    assert exc_info.value.status_code == 503


def test_provider_rejects_invalid_inputs() -> None:
    provider = Youth4workProvider(transport=httpx.MockTransport(lambda _r: httpx.Response(200, json={})))
    with pytest.raises(BadRequestError):
        asyncio.run(provider.search_jobs(query="   "))
    with pytest.raises(BadRequestError):
        asyncio.run(provider.search_jobs(query="Python", job_type="contract"))
    with pytest.raises(BadRequestError):
        asyncio.run(provider.get_job(0))


def test_provider_empty_results_returns_empty_not_fake() -> None:
    def handler(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={"page": 1, "pageSize": 20, "hasMore": False, "results": []})

    provider = Youth4workProvider(transport=httpx.MockTransport(handler))
    res = asyncio.run(provider.search_jobs(query="NonExistentSkillXYZ", city="NowhereCity"))
    assert res.results == []
    assert res.has_more is False


# ---------------------------------------------------------------------------
# PII-free query generation & deterministic 45/20/15/5/15 scoring
# ---------------------------------------------------------------------------


def test_generate_queries_excludes_pii() -> None:
    profile = profile_from_extracted(
        {
            "personal_information": {
                "full_name": "Priya Sharma",
                "email": "priya.sharma@secret.example",
                "phone": "+91-9876543210",
            },
            "skills": {
                "programming_languages": ["JavaScript", "Python"],
                "frameworks": ["React", "Node.js"],
            },
            "experience": [],
        }
    )
    queries = generate_queries_from_profile(profile, max_queries=3)
    assert len(queries) == 3
    joined = " ".join(queries).lower()
    assert "priya" not in joined
    assert "sharma" not in joined
    assert "secret.example" not in joined
    assert "9876543210" not in joined
    assert "full stack developer" in joined
    assert "react developer" in joined


def test_matching_weights_and_skill_aliases() -> None:
    assert canonical_skill("ReactJS") == "react"
    assert canonical_skill("Node Dot Js") == "nodejs"
    assert canonical_skill("ASP Dot Net") == "asp.net"

    profile = profile_from_extracted(
        {
            "skills": {
                "programming_languages": ["JavaScript"],
                "frameworks": ["React", "Node.js"],
            },
            "experience": [{"job_title": "React Frontend Developer", "duration": "2024 - 2025"}],
            "education": [{"degree": "B.Tech", "field_of_study": "Computer Science"}],
        }
    )

    from app.jobs.providers.youth4work_provider import normalize_job_detail

    detail = normalize_job_detail(_sample_detail_payload(250318))
    # Job skills: JavaScript, ReactJS, Node Dot Js, TypeScript -> 3/4 matched (75.0%)
    match = compute_live_job_match(
        profile,
        detail,
        preferred_city="Ahmedabad",
        preferred_type="full-time",
    )
    assert match.matched_skills == ["JavaScript", "ReactJS", "Node Dot Js"]
    assert match.missing_skills == ["TypeScript"]
    assert match.score_breakdown["skills"] == 75.0
    assert match.score_breakdown["experience"] == 100.0
    assert match.score_breakdown["education"] == 100.0
    assert match.score_breakdown["preferences"] == 100.0
    expected_total = round(
        match.score_breakdown["skills"] * 0.45
        + match.score_breakdown["role"] * 0.20
        + match.score_breakdown["experience"] * 0.15
        + match.score_breakdown["education"] * 0.05
        + match.score_breakdown["preferences"] * 0.15,
        1,
    )
    assert match.match_percentage == expected_total


# ---------------------------------------------------------------------------
# FastAPI routes: search, recommended, detail, save deduplication & auth
# ---------------------------------------------------------------------------


def test_live_job_routes_end_to_end_and_save_deduplication(
    client: TestClient,
    db_session: Session,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        body = json.loads(request.content.decode("utf-8"))
        if request.url.path.endswith("/search_jobs"):
            return httpx.Response(200, json=_sample_search_payload(page=body.get("page", 1), has_more=True))
        if request.url.path.endswith("/get_job"):
            if body["job_id"] == 999999:
                return httpx.Response(404, json={"error": "expired"})
            return httpx.Response(200, json=_sample_detail_payload(body["job_id"]))
        return httpx.Response(404, json={})

    fake_provider = Youth4workProvider(transport=httpx.MockTransport(handler))
    monkeypatch.setattr("app.api.routes.youth4work.get_youth4work_provider", lambda: fake_provider)

    # 1. Public search works without auth
    pub = client.get("/api/v1/jobs/live/search", params={"query": "React Developer", "page": 1})
    assert pub.status_code == 200, pub.text
    pub_json = pub.json()
    assert pub_json["has_more"] is True
    assert len(pub_json["items"]) == 2
    assert pub_json["items"][0]["match"] is None

    # 2. Skill filter narrows results
    filtered = client.get(
        "/api/v1/jobs/live/search",
        params={"query": "React Developer", "skills": "Spring Boot"},
    )
    assert filtered.status_code == 200
    assert [i["job_id"] for i in filtered.json()["items"]] == [250465]

    # 3. Recommended & save require authentication
    assert client.get("/api/v1/jobs/live/recommended").status_code == 401
    assert client.post("/api/v1/jobs/live/250318/save").status_code == 401

    # 4. Authenticated user without resume gets 404 on /recommended
    user, token = register_and_login(client, email="y4w@example.com")
    headers = {"Authorization": f"Bearer {token}"}
    missing_resume = client.get("/api/v1/jobs/live/recommended", headers=headers)
    assert missing_resume.status_code == 404

    # 5. Seed analyzed resume -> /recommended ranks React job above Java job
    _seed_analyzed_resume(
        db_session,
        user["id"],
        {
            "personal_information": {"full_name": "Secret Person", "email": "s@example.com"},
            "skills": {"programming_languages": ["JavaScript"], "frameworks": ["React", "Node.js"]},
            "experience": [{"job_title": "React Developer", "duration": "2024 - 2025"}],
            "education": [{"degree": "B.Tech"}],
        },
    )
    rec = client.get("/api/v1/jobs/live/recommended", headers=headers)
    assert rec.status_code == 200, rec.text
    rec_json = rec.json()
    assert rec_json["items"][0]["job_id"] == 250318
    assert rec_json["items"][0]["match"]["match_percentage"] > rec_json["items"][1]["match"]["match_percentage"]
    for q in rec_json["queries_used"]:
        assert "secret" not in q.lower()
        assert "s@example.com" not in q.lower()

    # 6. Full job detail works with match breakdown & expired job returns 404
    det = client.get("/api/v1/jobs/live/250318", headers=headers)
    assert det.status_code == 200, det.text
    assert det.json()["apply_url"] == "https://www.cos.youth4work.com/apply/250318"
    assert det.json()["match"] is not None
    assert client.get("/api/v1/jobs/live/999999", headers=headers).status_code == 404

    # 7. Saving twice is idempotent (1 Job row, 1 SavedJob row)
    save1 = client.post("/api/v1/jobs/live/250318/save", headers=headers)
    save2 = client.post("/api/v1/jobs/live/250318/save", headers=headers)
    assert save1.status_code == 201, save1.text
    assert save2.status_code == 201, save2.text
    assert save1.json()["id"] == save2.json()["id"]
    assert db_session.scalar(select(func.count(Job.id)).where(Job.source == "youth4work")) == 1
    assert db_session.scalar(select(func.count(SavedJob.id)).where(SavedJob.user_id == user["id"])) == 1

    # Saved flag reflected in search
    after_save = client.get("/api/v1/jobs/live/search", params={"query": "React Developer"}, headers=headers)
    by_id = {i["job_id"]: i for i in after_save.json()["items"]}
    assert by_id[250318]["saved"] is True
    assert by_id[250465]["saved"] is False
