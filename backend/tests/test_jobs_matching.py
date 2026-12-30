"""Comprehensive Pytest tests for jobs, embeddings, semantic search, hybrid matching, and saved jobs."""

from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock

import fitz
import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.ai.evaluations.matching_evaluation_runner import run_matching_evaluation
from app.ai.services.candidate_profile import build_candidate_profile
from app.ai.services.embedding_service import (
    EmbeddingConfig,
    EmbeddingResult,
    GeminiEmbeddingService,
    cosine_similarity,
    validate_vector_dimensions,
)
from app.ai.services.job_matching_service import (
    CandidatePreferences,
    analyze_skill_gaps,
    compute_hybrid_match,
)
from app.core.exceptions import AIServiceError
from app.models.embedding import JobEmbedding, ResumeEmbedding
from app.models.job_match import JobMatch
from app.models.resume_analysis import ResumeAnalysis
from app.models.user import User
from app.services.job_service import (
    ensure_job_embedding,
    semantic_search_jobs,
)
from app.services.matching_service import (
    ensure_resume_embedding,
    generate_matches_for_resume,
)
from tests.conftest import register_and_login


def _make_admin_and_token(client: TestClient, db_session: Session, email: str = "admin@example.com") -> str:
    user_json, token = register_and_login(client, full_name="Admin User", email=email)
    user = db_session.get(User, user_json["id"])
    assert user is not None
    user.is_admin = True
    db_session.commit()
    return token


def _make_fake_embedding_service(vector: list[float], dim: int | None = None) -> GeminiEmbeddingService:
    actual_dim = dim if dim is not None else len(vector)
    cfg = EmbeddingConfig(
        api_key="mocked-key",
        model_name="gemini-embedding-001",
        dimensions=actual_dim,
        task_type="RETRIEVAL_DOCUMENT",
        batch_size=10,
        timeout_seconds=30,
        version="v1.0",
    )
    svc = MagicMock(spec=GeminiEmbeddingService)
    svc.config = cfg

    def _embed(text: str, *, task_type=None, title=None):
        import hashlib

        return EmbeddingResult(
            vector=list(vector),
            model_name=cfg.model_name,
            dimensions=actual_dim,
            task_type=task_type or cfg.task_type,
            content_hash=hashlib.sha256(text.encode("utf-8")).hexdigest(),
            embedding_version=cfg.version,
        )

    svc.embed_text.side_effect = _embed
    return svc


def _create_sample_job_payload(
    title: str = "Backend Engineer",
    company: str = "SynthCo",
    location: str = "Remote, US",
    employment_type: str = "Full-time",
    exp_min: float = 2.0,
    exp_max: float = 5.0,
    required_skills: list[str] | None = None,
    preferred_skills: list[str] | None = None,
) -> dict:
    return {
        "title": title,
        "company_name": company,
        "location": location,
        "employment_type": employment_type,
        "experience_min": exp_min,
        "experience_max": exp_max,
        "salary_min": 120000,
        "salary_max": 160000,
        "description": "Build scalable APIs and services for our cloud SaaS platform.",
        "responsibilities": ["Design APIs", "Maintain PostgreSQL schemas"],
        "required_skills": required_skills or ["Python", "FastAPI", "PostgreSQL"],
        "preferred_skills": preferred_skills or ["Docker", "Redis"],
        "education_requirements": "Bachelor's degree in Computer Science",
        "source": "synthetic_sample",
        "is_active": True,
    }


def _upload_resume_with_analysis(
    client: TestClient,
    db_session: Session,
    tmp_path: Path,
    email: str = "cand@example.com",
    skills: list[str] | None = None,
    experience: list[dict] | None = None,
) -> tuple[str, str, User]:
    user_json, token = register_and_login(client, email=email)
    user = db_session.get(User, user_json["id"])
    assert user is not None

    pdf_path = tmp_path / f"{email.split('@')[0]}.pdf"
    doc = fitz.open()
    page = doc.new_page()
    page.insert_text((72, 72), "Synthetic Candidate Resume\nPython FastAPI React")
    doc.save(str(pdf_path))
    doc.close()

    upload = client.post(
        "/api/v1/resumes/upload",
        headers={"Authorization": f"Bearer {token}"},
        files={"file": ("resume.pdf", pdf_path.read_bytes(), "application/pdf")},
    )
    assert upload.status_code == 201
    resume_id = upload.json()["id"]

    analysis = ResumeAnalysis(
        resume_id=resume_id,
        user_id=user.id,
        overall_score=78,
        category_scores={"skills": 20, "experience": 15, "projects": 15, "education": 8, "achievements": 12, "clarity": 8},
        extracted_resume_data={
            "personal_information": {"full_name": "Test Candidate", "email": email},
            "education": [{"degree": "B.S.", "field_of_study": "Computer Science"}],
            "experience": experience
            if experience is not None
            else [
                {
                    "company": "SynthTech",
                    "job_title": "Software Engineer",
                    "duration": "2022 - 2025",
                    "responsibilities": ["Built FastAPI services"],
                    "achievements": ["Improved speed by 30%"],
                    "technologies_used": skills or ["Python", "FastAPI"],
                }
            ],
            "projects": [{"project_name": "DemoApp", "description": "Sample app", "technologies": ["React"]}],
            "skills": {
                "programming_languages": skills or ["Python", "JavaScript"],
                "frameworks": ["FastAPI", "React"],
                "databases": ["MongoDB"],
            },
            "certifications": [],
        },
        analysis_result={"overall_score": 78},
        model_name="gemini-2.5-flash",
        prompt_version="test-v1",
        processing_status="completed",
    )
    db_session.add(analysis)
    db_session.commit()
    return token, resume_id, user


def test_job_crud_authorization_and_filtering(client: TestClient, db_session: Session) -> None:
    _, user_token = register_and_login(client, email="normal@example.com")
    admin_token = _make_admin_and_token(client, db_session)

    user_headers = {"Authorization": f"Bearer {user_token}"}
    admin_headers = {"Authorization": f"Bearer {admin_token}"}

    # Ordinary user cannot create jobs
    forbidden = client.post(
        "/api/v1/jobs/",
        headers=user_headers,
        json=_create_sample_job_payload(),
    )
    assert forbidden.status_code == 403

    # Admin creates two jobs
    r1 = client.post(
        "/api/v1/jobs/",
        headers=admin_headers,
        json=_create_sample_job_payload(
            title="Python Backend Engineer",
            company="Northstar",
            location="Remote, US",
            employment_type="Full-time",
            required_skills=["Python", "FastAPI", "PostgreSQL"],
        ),
    )
    assert r1.status_code == 201
    job1_id = r1.json()["id"]

    r2 = client.post(
        "/api/v1/jobs/",
        headers=admin_headers,
        json=_create_sample_job_payload(
            title="Frontend Intern",
            company="Veridian",
            location="Austin, TX",
            employment_type="Internship",
            exp_min=0,
            exp_max=1,
            required_skills=["React", "TypeScript"],
        ),
    )
    assert r2.status_code == 201

    # Ordinary user cannot modify or delete
    assert client.patch(f"/api/v1/jobs/{job1_id}", headers=user_headers, json={"title": "Hacked"}).status_code == 403
    assert client.delete(f"/api/v1/jobs/{job1_id}", headers=user_headers).status_code == 403

    # Filtering by skill and location
    filtered = client.get("/api/v1/jobs/", params={"required_skills": "FastAPI", "location": "Remote"})
    assert filtered.status_code == 200
    assert filtered.json()["total"] == 1
    assert filtered.json()["items"][0]["id"] == job1_id

    # Admin updates & deletes
    upd = client.patch(f"/api/v1/jobs/{job1_id}", headers=admin_headers, json={"title": "Senior Python Engineer"})
    assert upd.status_code == 200
    assert upd.json()["title"] == "Senior Python Engineer"

    delete_resp = client.delete(f"/api/v1/jobs/{job1_id}", headers=admin_headers)
    assert delete_resp.status_code == 200
    assert client.get(f"/api/v1/jobs/{job1_id}").status_code == 404


def test_embedding_dimension_validation_and_cosine() -> None:
    vec = validate_vector_dimensions([0.1, 0.2, 0.3], 3)
    assert len(vec) == 3
    with pytest.raises(AIServiceError, match="dimension mismatch"):
        validate_vector_dimensions([0.1, 0.2], 3)

    assert cosine_similarity([1.0, 0.0], [1.0, 0.0]) == pytest.approx(1.0)
    assert cosine_similarity([1.0, 0.0], [0.0, 1.0]) == pytest.approx(0.0)


def test_resume_and_job_embedding_reuse_when_unchanged(
    client: TestClient,
    db_session: Session,
    tmp_path: Path,
) -> None:
    admin_token = _make_admin_and_token(client, db_session, email="admin_emb@example.com")
    job_resp = client.post(
        "/api/v1/jobs/",
        headers={"Authorization": f"Bearer {admin_token}"},
        json=_create_sample_job_payload(),
    )
    job_id = job_resp.json()["id"]
    from app.models.job import Job

    job = db_session.get(Job, job_id)
    assert job is not None

    fake_job_svc = _make_fake_embedding_service([0.9, 0.1, 0.0, 0.0])
    emb1 = ensure_job_embedding(db_session, job, embedding_service=fake_job_svc)
    emb2 = ensure_job_embedding(db_session, job, embedding_service=fake_job_svc)
    assert emb1.id == emb2.id
    assert fake_job_svc.embed_text.call_count == 1  # Reused unchanged embedding!

    _, resume_id, user = _upload_resume_with_analysis(client, db_session, tmp_path, email="embcand@example.com")
    fake_res_svc = _make_fake_embedding_service([0.85, 0.15, 0.0, 0.0])
    remb1, _ = ensure_resume_embedding(db_session, user, resume_id, embedding_service=fake_res_svc)
    remb2, _ = ensure_resume_embedding(db_session, user, resume_id, embedding_service=fake_res_svc)
    assert remb1 is not None and remb2 is not None and remb1.id == remb2.id
    assert fake_res_svc.embed_text.call_count == 1


def test_semantic_search_ranks_by_cosine_similarity(
    client: TestClient,
    db_session: Session,
) -> None:
    admin_token = _make_admin_and_token(client, db_session, email="admin_sem@example.com")
    headers = {"Authorization": f"Bearer {admin_token}"}
    from app.models.job import Job

    j_py = client.post("/api/v1/jobs/", headers=headers, json=_create_sample_job_payload(title="Python API")).json()
    j_fe = client.post("/api/v1/jobs/", headers=headers, json=_create_sample_job_payload(title="Frontend UI")).json()

    ensure_job_embedding(db_session, db_session.get(Job, j_py["id"]), embedding_service=_make_fake_embedding_service([1.0, 0.0, 0.0]))
    ensure_job_embedding(db_session, db_session.get(Job, j_fe["id"]), embedding_service=_make_fake_embedding_service([0.0, 1.0, 0.0]))

    results, total, model = semantic_search_jobs(
        db_session,
        query="Python backend developer",
        embedding_service=_make_fake_embedding_service([0.95, 0.05, 0.0]),
    )
    assert total == 2
    assert model == "gemini-embedding-001"
    assert results[0].job.id == j_py["id"]
    assert results[0].similarity_score > results[1].similarity_score


def test_skill_gaps_and_experience_separation() -> None:
    gap = analyze_skill_gaps(
        candidate_skills=["Python", "React", "JavaScript", "MongoDB"],
        required_skills=["Python", "FastAPI", "PostgreSQL", "Docker", "React"],
        preferred_skills=["Redis"],
        job_title="Full-Stack Engineer",
    )
    assert sorted(gap.matching_skills) == ["Python", "React"]
    assert sorted(gap.missing_required_skills) == ["Docker", "FastAPI", "PostgreSQL"]
    assert gap.missing_preferred_skills == ["Redis"]

    # Projects must NOT be classified as professional full-time experience
    fresher_profile = build_candidate_profile(
        {
            "skills": {"programming_languages": ["Python"]},
            "experience": [],
            "projects": [{"project_name": "Big Project", "technologies": ["Python"]}],
            "education": [{"degree": "B.S."}],
        }
    )
    assert fresher_profile.estimated_professional_years is None
    assert fresher_profile.has_project_experience is True

    senior_job = SimpleNamespace(
        title="Senior Engineer",
        company_name="Synth",
        location="Remote",
        employment_type="Full-time",
        experience_min=5.0,
        experience_max=8.0,
        salary_min=150000,
        salary_max=180000,
        required_skills=["Python", "FastAPI"],
        preferred_skills=[],
        education_requirements="Bachelor's degree",
    )
    payload, _ = compute_hybrid_match(
        profile=fresher_profile,
        job=senior_job,
        raw_cosine_similarity=0.8,
        preferences=CandidatePreferences(preferred_location="Remote", preferred_employment_type="Full-time"),
    )
    assert payload.experience_score <= 40.0
    assert payload.overall_score > 0


def test_matching_history_saved_jobs_and_skill_gap_endpoints(
    client: TestClient,
    db_session: Session,
    tmp_path: Path,
) -> None:
    admin_token = _make_admin_and_token(client, db_session, email="admin_m@example.com")
    j_resp = client.post(
        "/api/v1/jobs/",
        headers={"Authorization": f"Bearer {admin_token}"},
        json=_create_sample_job_payload(
            title="Full-Stack Python & React",
            required_skills=["Python", "FastAPI", "PostgreSQL", "Docker", "React"],
        ),
    )
    job_id = j_resp.json()["id"]

    user_token, resume_id, _user = _upload_resume_with_analysis(
        client, db_session, tmp_path, email="matchuser@example.com"
    )
    headers = {"Authorization": f"Bearer {user_token}"}

    # Generate matches twice -> history preserved
    m1 = client.post(f"/api/v1/matching/resume/{resume_id}", headers=headers)
    assert m1.status_code == 201
    assert m1.json()["total"] == 1

    m2 = client.post(f"/api/v1/matching/refresh/{resume_id}", headers=headers)
    assert m2.status_code == 201
    rows = db_session.query(JobMatch).filter_by(resume_id=resume_id).all()
    assert len(rows) == 2

    hist = client.get(f"/api/v1/matching/resume/{resume_id}", headers=headers)
    assert hist.status_code == 200
    assert hist.json()["total"] == 2

    # Skill gaps endpoint
    gaps = client.get(f"/api/v1/matching/skill-gaps/{job_id}", headers=headers)
    assert gaps.status_code == 200
    missing_req = gaps.json()["report"]["missing_required_skills"]
    assert "PostgreSQL" in missing_req
    assert "Docker" in missing_req

    # Save / duplicate save / list / unsave
    assert client.post(f"/api/v1/jobs/{job_id}/save", headers=headers).status_code == 201
    assert client.post(f"/api/v1/jobs/{job_id}/save", headers=headers).status_code == 409
    saved_list = client.get("/api/v1/jobs/saved", headers=headers)
    assert saved_list.status_code == 200
    assert len(saved_list.json()) == 1
    assert client.delete(f"/api/v1/jobs/{job_id}/save", headers=headers).status_code == 200

    # Other user cannot access match history
    _, other_token = register_and_login(client, email="intruder@example.com")
    assert client.get(
        f"/api/v1/matching/resume/{resume_id}",
        headers={"Authorization": f"Bearer {other_token}"},
    ).status_code == 404


def test_offline_matching_evaluation_metrics() -> None:
    report = run_matching_evaluation(mode="offline")
    assert report.total_candidates == 3
    assert report.mrr == 1.0
    assert report.mean_ndcg_at_5 >= 0.9
    assert report.mean_skill_accuracy == 100.0
