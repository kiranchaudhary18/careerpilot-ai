"""Comprehensive Pytest suite for Step 11 Career Intelligence & Personalized Growth Mentor."""

from datetime import date, timedelta
from pathlib import Path
from unittest.mock import MagicMock

import pymupdf
import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.ai.agents.career_agent import CareerAgent
from app.ai.agents.nodes import TOOL_REGISTRY, AgentModelTurn, AgentToolCall
from app.ai.client import GeminiClient
from app.ai.intelligence.evaluation.intelligence_evaluation_runner import (
    run_intelligence_evaluation,
)
from app.ai.intelligence.schemas import WeeklyReviewNarrativeDraft
from app.ai.utils.token_counter import TokenUsage
from app.core.exceptions import ConflictError
from app.models.career_roadmap import CareerGoal
from app.models.interview import InterviewSession
from app.models.job import Job
from app.models.resume_analysis import ResumeAnalysis
from app.models.user import User
from app.services.career_intelligence_service import create_weekly_career_review
from tests.conftest import register_and_login


def _fake_review_gemini() -> GeminiClient:
    client = MagicMock(spec=GeminiClient)
    client.model_name = "gemini-2.5-flash"
    client.generate_structured.return_value = (
        WeeklyReviewNarrativeDraft(
            weekly_progress_summary="Good progress with completed interview practice and goal setup.",
            achievements=["Completed 1 mock interview"],
            areas_needing_improvement=["Docker containerization"],
            next_week_priorities=["Build a Dockerized FastAPI mini-project"],
            suggested_schedule_adjustments=["Reserve 2 focused hours for Docker labs"],
        ),
        TokenUsage(input_tokens=150, output_tokens=110),
    )
    return client


def _seed_full_user_data(client: TestClient, db_session: Session, tmp_path: Path, email: str = "ciuser@example.com"):
    user_json, token = register_and_login(client, email=email)
    user = db_session.get(User, user_json["id"])
    assert user is not None

    pdf_path = tmp_path / f"{email.split('@')[0]}.pdf"
    doc = pymupdf.open()
    page = doc.new_page()
    page.insert_text((72, 72), "Python FastAPI engineer building backend REST APIs.")
    doc.save(str(pdf_path))
    doc.close()

    up = client.post(
        "/api/v1/resumes/upload",
        headers={"Authorization": f"Bearer {token}"},
        files={"file": ("resume.pdf", pdf_path.read_bytes(), "application/pdf")},
    )
    resume_id = up.json()["id"]

    db_session.add(
        ResumeAnalysis(
            resume_id=resume_id,
            user_id=user.id,
            overall_score=84,
            category_scores={"skills": 22, "experience": 17, "projects": 17, "education": 9, "achievements": 11, "clarity": 8},
            extracted_resume_data={
                "personal_information": {"full_name": "Jordan Intel", "email": email},
                "skills": {"programming_languages": ["Python"], "frameworks": ["FastAPI"]},
                "projects": [{"project_name": "API Hub", "description": "FastAPI backend", "technologies": ["Python", "FastAPI"]}],
                "education": [{"degree": "B.S.", "field_of_study": "Computer Science"}],
            },
            analysis_result={"summary": "Solid Python backend profile."},
            model_name="gemini-2.5-flash",
            prompt_version="test-v1",
            processing_status="completed",
        )
    )
    db_session.add(
        CareerGoal(
            user_id=user.id,
            target_role="Backend Developer",
            current_experience_level="intermediate",
            current_skills=["Python", "FastAPI"],
            target_skills=["Python", "FastAPI", "Docker"],
            weekly_hours=10.0,
        )
    )
    db_session.add(
        InterviewSession(
            user_id=user.id,
            resume_id=resume_id,
            target_role="Backend Developer",
            interview_type="technical",
            difficulty="intermediate",
            current_difficulty="medium",
            status="completed",
            max_questions=4,
            max_follow_up_depth=2,
            total_score=76.0,
            final_report={"weak_areas": ["Docker networking"]},
        )
    )
    job = Job(
        title="Backend Developer [Synthetic]",
        company_name="Northstar Synth",
        location="Remote",
        employment_type="Full-time",
        description="Build FastAPI and Docker services.",
        responsibilities=["APIs"],
        required_skills=["Python", "FastAPI", "Docker"],
        preferred_skills=["Kubernetes"],
        source="synthetic_sample",
        is_active=True,
    )
    db_session.add(job)
    db_session.commit()
    db_session.refresh(job)
    return user, token, resume_id, job


def test_unified_profile_readiness_comparison_recommendations_reviews_milestones(
    client: TestClient,
    db_session: Session,
    tmp_path: Path,
) -> None:
    user, token, resume_id, job = _seed_full_user_data(client, db_session, tmp_path)
    _other, other_token = register_and_login(client, email="otherci@example.com")
    headers = {"Authorization": f"Bearer {token}"}
    other_headers = {"Authorization": f"Bearer {other_token}"}

    # 1. Unified profile separates verified vs user-reported
    prof = client.get("/api/v1/career/intelligence/profile", headers=headers)
    assert prof.status_code == 200
    body = prof.json()
    assert body["verified_data"]["resume_overall_score"] == 84
    assert body["verified_data"]["completed_mock_interviews"] == 1
    assert len(body["user_reported_data"]["career_goals"]) == 1

    # 2. Readiness assessment deterministic scoring
    ready = client.post(
        "/api/v1/career/intelligence/readiness",
        headers=headers,
        json={"target_role": job.title, "resume_id": resume_id, "job_id": job.id},
    )
    assert ready.status_code == 200
    assert ready.json()["resume_readiness"] == 84.0
    assert ready.json()["interview_readiness"] == 76.0
    assert "Docker" in ready.json()["missing_requirements"]
    assert "do not guarantee" in ready.json()["disclaimer"].lower()

    # 3. Career path comparison grounded in DB jobs
    cmp_resp = client.post(
        "/api/v1/career/intelligence/compare-paths",
        headers=headers,
        json={
            "path_a_name": "Backend Developer",
            "path_a_skills": ["Python", "FastAPI", "Docker"],
            "path_b_name": "DevOps Engineer",
            "path_b_skills": ["Kubernetes", "Terraform", "AWS"],
            "resume_id": resume_id,
        },
    )
    assert cmp_resp.status_code == 200
    assert cmp_resp.json()["path_a"]["matching_jobs_in_db"] >= 1
    assert cmp_resp.json()["path_b"]["matching_jobs_in_db"] == 0
    assert cmp_resp.json()["path_a"]["skill_alignment_percentage"] > cmp_resp.json()["path_b"]["skill_alignment_percentage"]

    # 4. Proactive recommendations generated & deduplicated on second run
    recs1 = client.post("/api/v1/career/intelligence/recommendations/generate", headers=headers)
    assert recs1.status_code == 200
    count1 = len(recs1.json())
    assert count1 >= 2
    recs2 = client.post("/api/v1/career/intelligence/recommendations/generate", headers=headers)
    assert len(recs2.json()) == count1

    rec_id = recs1.json()[0]["id"]
    upd_rec = client.patch(
        f"/api/v1/career/intelligence/recommendations/{rec_id}",
        headers=headers,
        json={"status": "accepted"},
    )
    assert upd_rec.status_code == 200
    assert upd_rec.json()["status"] == "accepted"
    assert client.patch(
        f"/api/v1/career/intelligence/recommendations/{rec_id}",
        headers=other_headers,
        json={"status": "dismissed"},
    ).status_code == 404

    # 5. Weekly career review prevents duplicate reports for same period
    end = date.today()
    start = end - timedelta(days=6)
    review = create_weekly_career_review(
        db_session, user, period_start=start, period_end=end, gemini_client=_fake_review_gemini()
    )
    assert review.metrics_snapshot["completed_mock_interviews"] == 1
    with pytest.raises(ConflictError):
        create_weekly_career_review(
            db_session, user, period_start=start, period_end=end, gemini_client=_fake_review_gemini()
        )
    listed_reviews = client.get("/api/v1/career/intelligence/weekly-reviews", headers=headers)
    assert listed_reviews.status_code == 200
    assert len(listed_reviews.json()) == 1

    # 6. Milestones CRUD + ownership isolation
    ms = client.post(
        "/api/v1/career/milestones",
        headers=headers,
        json={"title": "Complete Docker mini-project", "category": "project"},
    )
    assert ms.status_code == 201
    ms_id = ms.json()["id"]
    assert ms.json()["status"] == "pending"

    assert client.patch(
        f"/api/v1/career/milestones/{ms_id}",
        headers=other_headers,
        json={"status": "completed"},
    ).status_code == 404
    assert client.delete(f"/api/v1/career/milestones/{ms_id}", headers=other_headers).status_code == 404

    done_ms = client.patch(
        f"/api/v1/career/milestones/{ms_id}",
        headers=headers,
        json={"status": "completed", "evidence": ["Pushed Dockerfile to portfolio"]},
    )
    assert done_ms.status_code == 200
    assert done_ms.json()["completed_at"] is not None

    assert client.delete(f"/api/v1/career/milestones/{ms_id}", headers=headers).status_code == 200


def test_missing_data_user_profile_and_langgraph_intelligence_tools(
    client: TestClient,
    db_session: Session,
) -> None:
    user_json, token = register_and_login(client, email="newbie@example.com")
    user = db_session.get(User, user_json["id"])
    assert user is not None
    headers = {"Authorization": f"Bearer {token}"}

    # Graceful empty state for brand-new user
    prof = client.get("/api/v1/career/intelligence/profile", headers=headers)
    assert prof.status_code == 200
    assert len(prof.json()["data_completeness_notes"]) >= 3

    for name in (
        "get_unified_career_profile",
        "assess_career_readiness",
        "get_personalized_career_recommendations",
        "compare_career_paths",
        "generate_weekly_career_review",
        "manage_career_milestones",
        "get_proactive_career_recommendations",
    ):
        assert name in TOOL_REGISTRY

    class ScriptedMentorLLM:
        def __init__(self):
            self.step = 0

        def invoke(self, *, system_instruction, messages, tools):
            self.step += 1
            if self.step == 1:
                return AgentModelTurn(
                    tool_calls=[
                        AgentToolCall(id="u1", name="get_unified_career_profile", args={}),
                        AgentToolCall(
                            id="r1",
                            name="assess_career_readiness",
                            args={"target_role": "AI Engineer", "required_skills": ["Python", "ML"]},
                        ),
                        AgentToolCall(
                            id="m1",
                            name="manage_career_milestones",
                            args={"action": "create", "title": "Build first AI project"},
                        ),
                    ]
                )
            return AgentModelTurn(text="Checked your profile, estimated readiness, and created a pending milestone.")

    agent = CareerAgent(db=db_session, user=user, llm_client=ScriptedMentorLLM())
    res = agent.run(conversation_id="conv-ci", user_query="Assess my readiness", history_messages=[])
    assert all(tr["status"] == "success" for tr in res.tool_results)


def test_offline_intelligence_evaluation_15_cases() -> None:
    report = run_intelligence_evaluation(mode="offline")
    assert report.total_cases == 15
    assert report.passed_cases == 15
    assert report.failed_cases == 0
    assert report.readiness_accuracy == 100.0
    assert report.path_comparison_accuracy == 100.0
    assert report.proactive_rules_accuracy == 100.0
