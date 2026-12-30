"""End-to-end cross-module integration & strict tenant-isolation test (Steps 3-14)."""

from datetime import date, timedelta
from pathlib import Path
from unittest.mock import MagicMock

import pymupdf
import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.ai.agents.career_agent import CareerAgent
from app.ai.agents.nodes import AgentModelTurn, AgentToolCall
from app.ai.client import GeminiClient
from app.ai.improvement.schemas import CoverLetterDraft, TailoredExperienceItem, TailoredResumeDraft
from app.ai.intelligence.schemas import WeeklyReviewNarrativeDraft
from app.ai.interview.schemas import AnswerEvaluationDraft, NextQuestionDraft, ReportNarrativeDraft
from app.ai.roadmap.schemas import GeneratedRoadmapDraft, RoadmapPhaseDraft, RoadmapTaskDraft
from app.ai.utils.token_counter import TokenUsage
from app.models.job import Job
from app.models.resume_analysis import ResumeAnalysis
from app.models.user import User
from app.services.career_intelligence_service import create_weekly_career_review
from app.services.career_roadmap_service import generate_roadmap_for_goal
from app.services.interview_service import (
    complete_interview_session,
    create_interview_session,
    submit_session_answer,
)
from app.services.resume_improvement_service import (
    create_cover_letter_version,
    create_tailored_resume_version,
)
from tests.conftest import register_and_login


def _e2e_gemini_mock() -> GeminiClient:
    client = MagicMock(spec=GeminiClient)
    client.model_name = "gemini-2.5-flash"

    def _dispatch(*, system_instruction, prompt, response_schema):
        if response_schema is TailoredResumeDraft:
            return (
                TailoredResumeDraft(
                    summary="Backend Engineer with verified Python and FastAPI experience.",
                    verified_skills_highlighted=["Python", "FastAPI"],
                    experience=[TailoredExperienceItem(job_title="Intern", company="Lab", bullets=["Built FastAPI APIs."])],
                    missing_requirements_note=["Docker is missing."],
                ),
                TokenUsage(input_tokens=100, output_tokens=80),
            )
        if response_schema is CoverLetterDraft:
            return (
                CoverLetterDraft(
                    tone="professional",
                    subject_line="Application for Backend Engineer",
                    body_paragraphs=["Applying with verified Python and FastAPI experience."],
                ),
                TokenUsage(input_tokens=90, output_tokens=70),
            )
        if response_schema is NextQuestionDraft:
            return (
                NextQuestionDraft(
                    question="How do FastAPI dependencies manage database sessions?",
                    category="technical",
                    difficulty="medium",
                    expected_answer_points=["yield cleanup"],
                ),
                TokenUsage(input_tokens=80, output_tokens=50),
            )
        if response_schema is AnswerEvaluationDraft:
            return (
                AnswerEvaluationDraft(
                    score=8.0, technical_accuracy=8.0, completeness=8.0,
                    clarity=8.0, relevance=8.0, communication_quality=8.0,
                    suggested_ideal_answer="Use yield in FastAPI dependencies.",
                ),
                TokenUsage(input_tokens=90, output_tokens=60),
            )
        if response_schema is ReportNarrativeDraft:
            return (
                ReportNarrativeDraft(strong_areas=["FastAPI"], weak_areas=["Docker"]),
                TokenUsage(input_tokens=90, output_tokens=60),
            )
        if response_schema is GeneratedRoadmapDraft:
            return (
                GeneratedRoadmapDraft(
                    title="Backend Roadmap",
                    target_role="Backend Engineer",
                    phases=[
                        RoadmapPhaseDraft(
                            phase_number=1, title="Foundation",
                            tasks=[RoadmapTaskDraft(title="Docker Basics", description="Containers", estimated_hours=5.0, related_skills=["Docker"])],
                        )
                    ],
                ),
                TokenUsage(input_tokens=100, output_tokens=100),
            )
        return (
            WeeklyReviewNarrativeDraft(
                weekly_progress_summary="Great end-to-end progress.",
                achievements=["Completed mock interview"],
            ),
            TokenUsage(input_tokens=80, output_tokens=50),
        )

    client.generate_structured.side_effect = _dispatch
    return client


def test_complete_end_to_end_user_workflow_and_isolation(
    client: TestClient,
    db_session: Session,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    rag_dir = tmp_path / "e2e_rag"
    rag_dir.mkdir(parents=True, exist_ok=True)
    from app.core.config import get_settings

    settings = get_settings()
    monkeypatch.setattr(settings.__class__, "resolved_rag_storage_dir", property(lambda self: rag_dir))

    # 1. Register & Login User A and User B
    user_a_json, token_a = register_and_login(client, full_name="Alice E2E", email="alice.e2e@example.com")
    _user_b_json, token_b = register_and_login(client, full_name="Bob E2E", email="bob.e2e@example.com")
    user_a = db_session.get(User, user_a_json["id"])
    assert user_a is not None
    ha = {"Authorization": f"Bearer {token_a}"}
    hb = {"Authorization": f"Bearer {token_b}"}
    mock_gemini = _e2e_gemini_mock()

    # 2. Upload PDF resume & attach Step 4 analysis record
    pdf = tmp_path / "alice_resume.pdf"
    doc = pymupdf.open()
    page = doc.new_page()
    page.insert_text((72, 72), "Alice E2E. Python FastAPI developer.")
    doc.save(str(pdf))
    doc.close()

    up = client.post(
        "/api/v1/resumes/upload",
        headers=ha,
        files={"file": ("alice_resume.pdf", pdf.read_bytes(), "application/pdf")},
    )
    assert up.status_code == 201
    resume_id = up.json()["id"]
    assert client.get(f"/api/v1/resumes/{resume_id}", headers=hb).status_code == 404

    db_session.add(
        ResumeAnalysis(
            resume_id=resume_id, user_id=user_a.id, overall_score=82,
            category_scores={"skills": 21, "experience": 16, "projects": 17, "education": 9, "achievements": 11, "clarity": 8},
            extracted_resume_data={
                "personal_information": {"full_name": "Alice E2E", "email": "alice.e2e@example.com"},
                "skills": {"programming_languages": ["Python"], "frameworks": ["FastAPI"]},
                "projects": [{"project_name": "FastAPI Hub", "description": "API backend", "technologies": ["Python", "FastAPI"]}],
            },
            analysis_result={"summary": "Strong Python/FastAPI base."},
            model_name="gemini-2.5-flash", prompt_version="test-v1", processing_status="completed",
        )
    )
    job = Job(
        title="Backend Engineer [E2E]", company_name="Synth Corp", location="Remote",
        employment_type="Full-time", description="Build FastAPI and Docker services.",
        responsibilities=["APIs"], required_skills=["Python", "FastAPI", "Docker"],
        preferred_skills=[], source="synthetic_sample", is_active=True,
    )
    db_session.add(job)
    db_session.commit()
    db_session.refresh(job)

    # 3. Job listing & RAG knowledge upload + search
    assert client.get("/api/v1/jobs/", headers=ha).status_code == 200
    kb_up = client.post(
        "/api/v1/knowledge/documents/upload",
        headers=ha,
        files={"file": ("study_notes.txt", b"FastAPI uses dependency injection with yield.", "text/plain")},
        data={"document_type": "interview_prep"},
    )
    assert kb_up.status_code == 201
    doc_id = kb_up.json()["id"]
    assert client.get(f"/api/v1/knowledge/documents/{doc_id}", headers=hb).status_code == 404

    # 4. LangGraph agent orchestrates career profile & readiness check
    class E2ELlm:
        def __init__(self):
            self.step = 0

        def invoke(self, *, system_instruction, messages, tools):
            self.step += 1
            if self.step == 1:
                return AgentModelTurn(tool_calls=[AgentToolCall(id="e1", name="get_unified_career_profile", args={})])
            return AgentModelTurn(text="Loaded your unified verified career profile.")

    agent_res = CareerAgent(db=db_session, user=user_a, llm_client=E2ELlm()).run(
        conversation_id="e2e-conv", user_query="Show my profile", history_messages=[]
    )
    assert agent_res.tool_results[0]["status"] == "success"

    # 5. Resume tailoring, cover letter, approval & DOCX export
    tailored = create_tailored_resume_version(db_session, user_a, resume_id=resume_id, job_id=job.id, gemini_client=mock_gemini)
    _cl = create_cover_letter_version(db_session, user_a, resume_id=resume_id, job_id=job.id, gemini_client=mock_gemini)
    assert client.post(f"/api/v1/resume-improvement/versions/{tailored.id}/approve", headers=hb).status_code == 404
    assert client.post(f"/api/v1/resume-improvement/versions/{tailored.id}/approve", headers=ha).status_code == 200
    assert client.get(f"/api/v1/resume-improvement/versions/{tailored.id}/export?format=docx", headers=ha).status_code == 200

    # 6. Mock interview, evaluation & report
    sess = create_interview_session(db_session, user_a, target_role=job.title, resume_id=resume_id, job_id=job.id, gemini_client=mock_gemini)
    submit_session_answer(db_session, user_a, session_id=sess.id, question_id=sess.questions[0].id, answer_text="Use yield.", gemini_client=mock_gemini)
    report = complete_interview_session(db_session, user_a, session_id=sess.id, gemini_client=mock_gemini)
    assert report.overall_score == 80.0
    assert client.get(f"/api/v1/interviews/sessions/{sess.id}/report", headers=hb).status_code == 404

    # 7. Career goal, roadmap & task progress
    goal = client.post(
        "/api/v1/career/goals", headers=ha,
        json={"target_role": "Backend Engineer", "current_skills": ["Python"], "target_skills": ["Docker"], "weekly_hours": 10.0},
    ).json()
    rm = generate_roadmap_for_goal(db_session, user_a, goal_id=goal["id"], resume_id=resume_id, job_id=job.id, gemini_client=mock_gemini)
    task_id = rm.phases[0].tasks[0].id
    assert client.patch(f"/api/v1/career/tasks/{task_id}/progress", headers=ha, json={"status": "completed", "actual_hours_spent": 5.0}).status_code == 200
    assert client.get(f"/api/v1/career/roadmaps/{rm.id}", headers=hb).status_code == 404

    # 8. Career Intelligence profile, readiness, recommendations & weekly review
    uni = client.get("/api/v1/career/intelligence/profile", headers=ha).json()
    assert uni["verified_data"]["completed_mock_interviews"] == 1
    assert uni["verified_data"]["roadmap_completed_tasks"] == 1

    ready = client.post("/api/v1/career/intelligence/readiness", headers=ha, json={"target_role": job.title, "resume_id": resume_id, "job_id": job.id})
    assert ready.status_code == 200

    recs = client.post("/api/v1/career/intelligence/recommendations/generate", headers=ha)
    assert recs.status_code == 200

    end = date.today()
    review = create_weekly_career_review(db_session, user_a, period_start=end - timedelta(days=6), period_end=end, gemini_client=mock_gemini)
    assert review.metrics_snapshot["completed_roadmap_tasks"] == 1
    assert review.metrics_snapshot["completed_mock_interviews"] == 1
