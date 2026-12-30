"""Comprehensive Pytest suite for Step 9 AI Interview Preparation & Mock Interview Agent."""

import hashlib
from pathlib import Path
from unittest.mock import MagicMock

import pymupdf
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.ai.agents.career_agent import CareerAgent
from app.ai.agents.nodes import TOOL_REGISTRY, AgentModelTurn, AgentToolCall
from app.ai.client import GeminiClient
from app.ai.interview.coding_safety import analyze_code_statically
from app.ai.interview.evaluation.interview_evaluation_runner import (
    run_interview_evaluation,
)
from app.ai.interview.schemas import (
    AnswerEvaluationDraft,
    CodingEvaluationDraft,
    GeneratedInterviewQuestion,
    NextQuestionDraft,
    PersonalizedQuestionsOutput,
    ReportNarrativeDraft,
)
from app.ai.utils.token_counter import TokenUsage
from app.models.document import Document, DocumentChunk
from app.models.job import Job
from app.models.resume_analysis import ResumeAnalysis
from app.models.user import User
from app.services.interview_service import (
    complete_interview_session,
    create_interview_session,
    evaluate_standalone_coding_answer,
    generate_next_session_question,
    generate_questions_for_user,
    submit_session_answer,
)
from tests.conftest import register_and_login


def _seed_user_resume_and_job(client: TestClient, db_session: Session, tmp_path: Path, email: str = "intuser@example.com"):
    user_json, token = register_and_login(client, email=email)
    user = db_session.get(User, user_json["id"])
    assert user is not None

    pdf_path = tmp_path / f"{email.split('@')[0]}.pdf"
    doc = pymupdf.open()
    page = doc.new_page()
    page.insert_text((72, 72), "Python FastAPI engineer building REST APIs with PostgreSQL.")
    doc.save(str(pdf_path))
    doc.close()

    up = client.post(
        "/api/v1/resumes/upload",
        headers={"Authorization": f"Bearer {token}"},
        files={"file": ("resume.pdf", pdf_path.read_bytes(), "application/pdf")},
    )
    assert up.status_code == 201
    resume_id = up.json()["id"]

    db_session.add(
        ResumeAnalysis(
            resume_id=resume_id,
            user_id=user.id,
            overall_score=82,
            category_scores={"skills": 21, "experience": 16, "projects": 17, "education": 9, "achievements": 11, "clarity": 8},
            extracted_resume_data={
                "personal_information": {"full_name": "Sam Candidate", "email": email},
                "skills": {"programming_languages": ["Python"], "frameworks": ["FastAPI"]},
                "projects": [{"project_name": "Job Matcher", "description": "Semantic matching API", "technologies": ["Python", "FastAPI"]}],
            },
            analysis_result={"summary": "Strong FastAPI skills."},
            model_name="gemini-2.5-flash",
            prompt_version="test-v1",
            processing_status="completed",
        )
    )
    job = Job(
        title="Backend Engineer [Synthetic]",
        company_name="Northstar Synth",
        location="Remote",
        employment_type="Full-time",
        description="Build FastAPI APIs and Dockerized microservices.",
        responsibilities=["API architecture"],
        required_skills=["Python", "FastAPI", "Docker"],
        preferred_skills=["Kubernetes"],
        source="synthetic_sample",
        is_active=True,
    )
    db_session.add(job)
    db_session.commit()
    db_session.refresh(job)
    return user, token, resume_id, job


def _fake_interview_gemini(cited_chunk_id: str | None = None) -> GeminiClient:
    client = MagicMock(spec=GeminiClient)
    client.model_name = "gemini-2.5-flash"

    def _side_effect(*, system_instruction, prompt, response_schema):
        if response_schema is PersonalizedQuestionsOutput:
            return (
                PersonalizedQuestionsOutput(
                    target_role="Backend Engineer",
                    difficulty_level="intermediate",
                    questions=[
                        GeneratedInterviewQuestion(
                            question="Explain how FastAPI dependency injection works with database sessions.",
                            category="technical",
                            difficulty="medium",
                            relevant_skill="FastAPI",
                            why_asked="Matches candidate's verified FastAPI experience.",
                            expected_answer_points=["Generator yield pattern", "Per-request lifecycle cleanup"],
                            suggested_prep_topics=["FastAPI Dependencies", "SQLAlchemy Sessions"],
                        )
                    ],
                ),
                TokenUsage(input_tokens=180, output_tokens=140),
            )
        if response_schema is NextQuestionDraft:
            is_fu = "FOLLOW-UP MODE: TRUE" in prompt
            return (
                NextQuestionDraft(
                    question=(
                        "Follow-up: How do you handle rollback if an exception occurs mid-request?"
                        if is_fu
                        else "Walk me through the architecture of your Job Matcher project."
                    ),
                    category="technical" if is_fu else "project",
                    difficulty="medium",
                    relevant_skill="FastAPI",
                    why_asked="Test deeper understanding of verified project.",
                    expected_answer_points=["try/except rollback", "finally close session"],
                    suggested_prep_topics=["Transactions"],
                    is_follow_up=is_fu,
                ),
                TokenUsage(input_tokens=150, output_tokens=90),
            )
        if response_schema is AnswerEvaluationDraft:
            return (
                AnswerEvaluationDraft(
                    score=6.5,
                    technical_accuracy=7.0,
                    completeness=5.5,
                    clarity=7.0,
                    relevance=8.0,
                    communication_quality=7.5,
                    missing_important_points=["Mention transaction rollback on errors"],
                    incorrect_concepts=[],
                    fabricated_claims=[],
                    correct_points=["Described yield cleanup accurately"],
                    improvement_points=["Discuss error paths explicitly"],
                    suggested_ideal_answer="Use yield in a FastAPI dependency and roll back on exceptions in except blocks.",
                    answer_source="knowledge_base" if cited_chunk_id else "general_model_knowledge",
                    used_chunk_ids=[cited_chunk_id, "fake-chunk-999"] if cited_chunk_id else ["fake-chunk-999"],
                ),
                TokenUsage(input_tokens=200, output_tokens=140),
            )
        if response_schema is CodingEvaluationDraft:
            return (
                CodingEvaluationDraft(
                    score=8.0,
                    logical_correctness="Hash map approach finds indices correctly in one pass.",
                    edge_cases_assessment=["Handles duplicate values and empty lists cleanly"],
                    time_complexity="O(n)",
                    space_complexity="O(n)",
                    readability_feedback="Clear variable naming and concise loop.",
                    potential_bugs=[],
                    improvement_suggestions=["Add type hints for clarity"],
                ),
                TokenUsage(input_tokens=190, output_tokens=120),
            )
        return (
            ReportNarrativeDraft(
                strong_areas=["Clear explanation of FastAPI dependency lifecycles"],
                weak_areas=["Transaction error handling depth"],
                concepts_to_revise=["SQLAlchemy rollback semantics"],
                recommended_learning_topics=["Database Transactions", "Docker Basics"],
                personalized_preparation_plan=["Practice 2 backend error-handling scenarios this week"],
            ),
            TokenUsage(input_tokens=210, output_tokens=140),
        )

    client.generate_structured.side_effect = _side_effect
    return client


def test_full_mock_interview_lifecycle_masking_followup_and_ownership(
    client: TestClient,
    db_session: Session,
    tmp_path: Path,
) -> None:
    user, token, resume_id, job = _seed_user_resume_and_job(client, db_session, tmp_path)
    _other_user, other_token = register_and_login(client, email="otherint@example.com")
    headers = {"Authorization": f"Bearer {token}"}
    other_headers = {"Authorization": f"Bearer {other_token}"}
    fake_gemini = _fake_interview_gemini()

    # Personalized questions generator
    q_out = generate_questions_for_user(
        db_session, user, resume_id=resume_id, job_id=job.id,
        target_role=job.title, difficulty_level="intermediate",
        categories=["technical", "project"], question_count=3,
        gemini_client=fake_gemini,
    )
    assert len(q_out.questions) == 1
    assert q_out.questions[0].category == "technical"

    # Create mock interview session — expected_answer_points MUST be hidden initially!
    detail = create_interview_session(
        db_session, user, target_role=job.title, resume_id=resume_id, job_id=job.id,
        difficulty="intermediate", max_questions=3, max_follow_up_depth=1,
        gemini_client=fake_gemini,
    )
    assert detail.status == "active"
    assert len(detail.questions) == 1
    q1 = detail.questions[0]
    assert q1.expected_answer_points is None  # Strictly hidden before answering!

    # Cannot request next question before answering current one
    bad_next = client.post(f"/api/v1/interviews/sessions/{detail.id}/next-question", headers=headers)
    assert bad_next.status_code == 400

    # Cross-user isolation on GET and DELETE
    assert client.get(f"/api/v1/interviews/sessions/{detail.id}", headers=other_headers).status_code == 404
    assert client.delete(f"/api/v1/interviews/sessions/{detail.id}", headers=other_headers).status_code == 404

    # Submit answer (RAG fake chunk ID must be stripped!)
    _sess, eval_res, rec_fu, reason = submit_session_answer(
        db_session, user, session_id=detail.id, question_id=q1.id,
        answer_text="I use yield in FastAPI dependencies to close the session.",
        gemini_client=fake_gemini,
    )
    assert eval_res.score == 6.5
    assert eval_res.rag_citations == []
    assert eval_res.answer_source == "general_model_knowledge"
    assert rec_fu is True
    assert reason == "probe_missing_points"

    # Duplicate answer submission MUST be rejected (409 Conflict)
    dup_resp = client.post(
        f"/api/v1/interviews/sessions/{detail.id}/answer",
        headers=headers,
        json={"question_id": q1.id, "answer_text": "Trying to answer twice"},
    )
    assert dup_resp.status_code == 409

    # After answering, expected_answer_points are visible in session detail
    updated_detail = client.get(f"/api/v1/interviews/sessions/{detail.id}", headers=headers)
    assert updated_detail.status_code == 200
    assert updated_detail.json()["questions"][0]["expected_answer_points"] is not None

    # Generate adaptive follow-up question
    q2 = generate_next_session_question(db_session, user, session_id=detail.id, gemini_client=fake_gemini)
    assert q2.is_follow_up is True
    assert q2.parent_question_id == q1.id
    assert q2.follow_up_depth == 1

    # Complete session & fetch final report
    report = complete_interview_session(db_session, user, session_id=detail.id, gemini_client=fake_gemini)
    assert report.overall_score > 0
    assert "40% Technical Knowledge" in report.scoring_explanation

    get_rep = client.get(f"/api/v1/interviews/sessions/{detail.id}/report", headers=headers)
    assert get_rep.status_code == 200
    assert get_rep.json()["session_id"] == detail.id

    # Delete owned session
    assert client.delete(f"/api/v1/interviews/sessions/{detail.id}", headers=headers).status_code == 200
    assert client.get(f"/api/v1/interviews/sessions/{detail.id}", headers=headers).status_code == 404


def test_rag_citation_verification_in_interview_evaluation(
    client: TestClient,
    db_session: Session,
    tmp_path: Path,
) -> None:
    user, _token, resume_id, job = _seed_user_resume_and_job(
        client, db_session, tmp_path, email="intrag@example.com"
    )
    doc = Document(
        user_id=user.id,
        filename="fastapi_notes.txt",
        stored_filename="fastapi_notes.txt",
        document_type="interview_prep",
        file_path="storage/knowledge/fastapi_notes.txt",
        file_hash=hashlib.sha256(b"FastAPI dependency yield rollback").hexdigest(),
        processing_status="completed",
        total_chunks=1,
    )
    db_session.add(doc)
    db_session.flush()
    chunk = DocumentChunk(
        document_id=doc.id,
        user_id=user.id,
        chunk_index=0,
        page_number=1,
        content="Job Matcher project architecture uses FastAPI dependency injection and yield for database session cleanup.",
        chunk_metadata={},
    )
    db_session.add(chunk)
    db_session.commit()
    db_session.refresh(chunk)

    fake_gemini = _fake_interview_gemini(cited_chunk_id=chunk.id)
    detail = create_interview_session(
        db_session, user, target_role=job.title, resume_id=resume_id, job_id=job.id,
        gemini_client=fake_gemini,
    )
    _sess, eval_res, _rec, _reason = submit_session_answer(
        db_session, user, session_id=detail.id, question_id=detail.questions[0].id,
        answer_text="FastAPI dependency yield cleanup.",
        use_knowledge_base=True,
        gemini_client=fake_gemini,
    )
    # Only the REAL owned chunk ID survives citation validation; fake-chunk-999 dropped!
    assert [c.chunk_id for c in eval_res.rag_citations] == [chunk.id]
    assert eval_res.answer_source == "knowledge_base"


def test_coding_evaluation_static_safety_never_executes() -> None:
    unsafe = analyze_code_statically("import os\nos.system('echo danger')\neval('2+2')\n", language="python")
    assert unsafe.executed is False
    assert len(unsafe.unsafe_patterns_detected) >= 2

    bad_syntax = analyze_code_statically("def bad(:\n  pass", language="python")
    assert bad_syntax.syntax_valid is False
    assert bad_syntax.executed is False

    res = evaluate_standalone_coding_answer(
        problem_statement="Given an array of ints and target, return indices summing to target.",
        code="def two_sum(nums, target):\n    seen = {}\n    for i, n in enumerate(nums):\n        if target - n in seen:\n            return [seen[target - n], i]\n        seen[n] = i\n    return []\n",
        language="python",
        gemini_client=_fake_interview_gemini(),
    )
    assert res.static_check.executed is False
    assert res.static_check.syntax_valid is True
    assert res.time_complexity == "O(n)"


def test_langgraph_mock_interview_tools_registered_and_run(
    client: TestClient,
    db_session: Session,
    tmp_path: Path,
) -> None:
    user, _token, resume_id, job = _seed_user_resume_and_job(
        client, db_session, tmp_path, email="intagent@example.com"
    )
    for name in (
        "generate_interview_questions",
        "start_mock_interview",
        "evaluate_interview_answer",
        "generate_follow_up_question",
        "evaluate_coding_answer",
        "generate_interview_report",
    ):
        assert name in TOOL_REGISTRY

    class ScriptedAgentLLM:
        def __init__(self):
            self.step = 0

        def invoke(self, *, system_instruction, messages, tools):
            self.step += 1
            if self.step == 1:
                return AgentModelTurn(
                    tool_calls=[
                        AgentToolCall(
                            id="m1",
                            name="start_mock_interview",
                            args={"target_role": job.title, "resume_id": resume_id, "job_id": job.id},
                        ),
                        AgentToolCall(
                            id="c1",
                            name="evaluate_coding_answer",
                            args={
                                "problem_statement": "Return indices of two numbers adding to target.",
                                "code": "def f(a, t): return []",
                                "language": "python",
                            },
                        ),
                    ]
                )
            return AgentModelTurn(text="Mock interview started and code reviewed statically without execution.")

    agent = CareerAgent(
        db=db_session,
        user=user,
        llm_client=ScriptedAgentLLM(),
        gemini_client=_fake_interview_gemini(),
    )
    res = agent.run(conversation_id="conv-int", user_query="Start mock interview", history_messages=[])
    assert all(tr["status"] == "success" for tr in res.tool_results)


def test_offline_interview_evaluation_15_cases() -> None:
    report = run_interview_evaluation(mode="offline")
    assert report.total_cases == 15
    assert report.passed_cases == 15
    assert report.failed_cases == 0
    assert report.difficulty_adaptation_accuracy == 100.0
    assert report.follow_up_policy_accuracy == 100.0
    assert report.coding_safety_accuracy == 100.0
    assert report.report_scoring_accuracy == 100.0
