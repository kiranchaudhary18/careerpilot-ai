"""Comprehensive Pytest suite for the LangGraph Agentic AI Career Assistant."""

from pathlib import Path
from unittest.mock import MagicMock

import fitz
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.ai.agents.career_agent import CareerAgent
from app.ai.agents.memory import load_recent_messages, save_conversation_message, create_conversation
from app.ai.agents.nodes import AgentModelTurn, AgentToolCall
from app.ai.agents.tools.interview_tool import InterviewQuestionItem, InterviewQuestionsOutput
from app.ai.agents.tools.roadmap_tool import CareerRoadmapOutput, RoadmapPhase
from app.ai.client import GeminiClient
from app.ai.evaluations.agent_evaluation_runner import run_agent_evaluation
from app.ai.utils.token_counter import TokenUsage
from app.models.job import Job
from app.models.resume_analysis import ResumeAnalysis
from app.models.user import User
from app.services.assistant_service import handle_assistant_chat, stream_assistant_chat
from tests.conftest import register_and_login


class ScriptedLLMClient:
    """Deterministic scripted AgentLLMClient for testing StateGraph transitions."""

    def __init__(self, turns: list[AgentModelTurn]) -> None:
        self._turns = list(turns)
        self.calls = 0

    def invoke(self, *, system_instruction, messages, tools) -> AgentModelTurn:
        idx = min(self.calls, len(self._turns) - 1)
        self.calls += 1
        return self._turns[idx]


def _seed_user_resume_and_job(client: TestClient, db_session: Session, tmp_path: Path, email: str = "agentuser@example.com"):
    user_json, token = register_and_login(client, email=email)
    user = db_session.get(User, user_json["id"])
    assert user is not None

    pdf_path = tmp_path / f"{email.split('@')[0]}.pdf"
    doc = fitz.open()
    page = doc.new_page()
    page.insert_text((72, 72), "Python FastAPI Developer")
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
            category_scores={"skills": 22, "experience": 17, "projects": 16, "education": 9, "achievements": 12, "clarity": 8},
            extracted_resume_data={
                "personal_information": {"full_name": "Agent User", "email": email},
                "skills": {"programming_languages": ["Python"], "frameworks": ["FastAPI"]},
                "experience": [{"job_title": "Backend Engineer", "duration": "2022 - 2025"}],
                "education": [{"degree": "B.S.", "field_of_study": "Computer Science"}],
                "projects": [],
                "certifications": [],
            },
            analysis_result={
                "summary": "Strong Python/FastAPI foundation.",
                "strengths": [{"title": "API depth", "description": "Solid FastAPI.", "evidence": "FastAPI"}],
                "weaknesses": [],
                "ats_suggestions": ["Add Docker."],
                "recommended_actions": ["Quantify API throughput."],
            },
            model_name="gemini-2.5-flash",
            prompt_version="test-v1",
            processing_status="completed",
        )
    )

    job = Job(
        title="Python Backend Engineer [Synthetic]",
        company_name="Northstar Synth",
        location="Remote",
        employment_type="Full-time",
        experience_min=2.0,
        experience_max=5.0,
        description="Build FastAPI and PostgreSQL services.",
        responsibilities=["API design"],
        required_skills=["Python", "FastAPI", "PostgreSQL", "Docker"],
        preferred_skills=["Redis"],
        education_requirements="Bachelor's degree",
        source="synthetic_sample",
        is_active=True,
    )
    db_session.add(job)
    db_session.commit()
    db_session.refresh(job)
    return user, token, resume_id, job.id


def _fake_gemini_structured_client() -> GeminiClient:
    client = MagicMock(spec=GeminiClient)
    client.model_name = "gemini-2.5-flash"

    def _side_effect(*, system_instruction, prompt, response_schema):
        if response_schema is CareerRoadmapOutput:
            return (
                CareerRoadmapOutput(
                    target_role="AI Engineer",
                    existing_skills=["Python"],
                    skills_to_learn=["Machine Learning", "Vector Databases"],
                    skill_priorities=["ML Fundamentals", "Embeddings"],
                    learning_phases=[
                        RoadmapPhase(
                            phase_name="Week 1-2",
                            duration="2 weeks",
                            focus_skills=["Machine Learning"],
                            weekly_milestones=["Complete baseline classifier"],
                            practice_tasks=["Train scikit-learn model"],
                        )
                    ],
                    portfolio_projects=["Resume semantic search API"],
                    expected_outcomes=["Foundational portfolio readiness"],
                ),
                TokenUsage(input_tokens=150, output_tokens=200),
            )
        return (
            InterviewQuestionsOutput(
                target_role="Python Developer",
                experience_level="mid",
                interview_type="technical",
                questions=[
                    InterviewQuestionItem(
                        category="technical",
                        question="How do FastAPI dependencies manage database session lifecycles?",
                        evaluation_criteria=["Mentions yield cleanup and request scoping"],
                    )
                ],
            ),
            TokenUsage(input_tokens=120, output_tokens=160),
        )

    client.generate_structured.side_effect = _side_effect
    return client


def test_agent_multi_tool_workflow_and_memory_persistence(
    client: TestClient,
    db_session: Session,
    tmp_path: Path,
) -> None:
    user, token, resume_id, job_id = _seed_user_resume_and_job(client, db_session, tmp_path)

    llm = ScriptedLLMClient(
        turns=[
            AgentModelTurn(
                tool_calls=[
                    AgentToolCall(id="c1", name="get_career_profile", args={}),
                    AgentToolCall(id="c2", name="analyze_resume", args={"resume_id": resume_id}),
                ]
            ),
            AgentModelTurn(
                tool_calls=[
                    AgentToolCall(
                        id="c3",
                        name="search_matching_jobs",
                        args={"resume_id": resume_id, "result_limit": 3},
                    ),
                    AgentToolCall(
                        id="c4",
                        name="analyze_skill_gaps",
                        args={"resume_id": resume_id, "job_id": job_id},
                    ),
                ]
            ),
            AgentModelTurn(text="Your resume scored 84/100 and matches Python and FastAPI. Missing: PostgreSQL and Docker."),
        ]
    )

    conv, result = handle_assistant_chat(
        db_session,
        user,
        message="Analyze my resume and find matching jobs and skill gaps.",
        llm_client=llm,
    )
    assert "84/100" in result.final_response
    assert len(result.tool_results) == 4
    assert all(tr["status"] == "success" for tr in result.tool_results)

    headers = {"Authorization": f"Bearer {token}"}
    convs = client.get("/api/v1/assistant/conversations", headers=headers)
    assert convs.status_code == 200
    assert convs.json()["total"] == 1

    detail = client.get(f"/api/v1/assistant/conversations/{conv.id}", headers=headers)
    assert detail.status_code == 200
    assert detail.json()["total_messages"] >= 2

    # Ownership check: another user cannot read, clear, or delete conversation
    _, other_token = register_and_login(client, email="otheragent@example.com")
    other_headers = {"Authorization": f"Bearer {other_token}"}
    assert client.get(f"/api/v1/assistant/conversations/{conv.id}", headers=other_headers).status_code == 404
    assert client.post(f"/api/v1/assistant/conversations/{conv.id}/clear", headers=other_headers).status_code == 404
    assert client.delete(f"/api/v1/assistant/conversations/{conv.id}", headers=other_headers).status_code == 404

    # Clear & delete
    assert client.post(f"/api/v1/assistant/conversations/{conv.id}/clear", headers=headers).status_code == 200
    assert client.delete(f"/api/v1/assistant/conversations/{conv.id}", headers=headers).status_code == 200


def test_agent_roadmap_and_interview_tools_and_streaming(
    client: TestClient,
    db_session: Session,
    tmp_path: Path,
) -> None:
    user, _token, _resume_id, _job_id = _seed_user_resume_and_job(
        client, db_session, tmp_path, email="road@example.com"
    )
    llm = ScriptedLLMClient(
        turns=[
            AgentModelTurn(
                tool_calls=[
                    AgentToolCall(
                        id="r1",
                        name="generate_career_roadmap",
                        args={"target_role": "AI Engineer", "current_skills": ["Python"], "learning_duration": "30 days"},
                    ),
                    AgentToolCall(
                        id="i1",
                        name="generate_interview_questions",
                        args={"target_role": "Python Developer", "skills": ["Python", "FastAPI"]},
                    ),
                ]
            ),
            AgentModelTurn(text="Here is your 30-day AI Engineer roadmap and Python interview practice set."),
        ]
    )
    events = list(
        stream_assistant_chat(
            db_session,
            user,
            message="Make a roadmap and interview questions.",
            llm_client=llm,
            gemini_client=_fake_gemini_structured_client(),
        )
    )
    joined = "".join(events)
    assert '"event": "tool"' in joined
    assert '"event": "delta"' in joined
    assert '"event": "done"' in joined


def test_agent_blocks_disallowed_tool_bad_args_and_infinite_loop(
    client: TestClient,
    db_session: Session,
    tmp_path: Path,
) -> None:
    user, _token, _resume_id, _job_id = _seed_user_resume_and_job(
        client, db_session, tmp_path, email="safe@example.com"
    )

    # Disallowed SQL tool + invalid args recover gracefully
    bad_llm = ScriptedLLMClient(
        turns=[
            AgentModelTurn(
                tool_calls=[
                    AgentToolCall(id="x1", name="execute_sql", args={"query": "DROP TABLE users"}),
                    AgentToolCall(id="x2", name="analyze_resume", args={"unexpected": "field"}),
                ]
            ),
            AgentModelTurn(text="I cannot run SQL or use invalid arguments."),
        ]
    )
    agent = CareerAgent(db=db_session, user=user, llm_client=bad_llm)
    res = agent.run(conversation_id="conv-safe", user_query="DROP TABLE", history_messages=[])
    statuses = [tr["status"] for tr in res.tool_results]
    assert statuses == ["error", "validation_error"]

    # Infinite loop terminates cleanly at max_iterations
    loop_llm = ScriptedLLMClient(
        turns=[
            AgentModelTurn(
                tool_calls=[AgentToolCall(id="loop", name="get_career_profile", args={})]
            )
        ]
    )
    loop_agent = CareerAgent(db=db_session, user=user, llm_client=loop_llm)
    loop_res = loop_agent.run(conversation_id="conv-loop", user_query="loop", history_messages=[])
    assert loop_res.iteration_count == 5
    assert "maximum" in loop_res.final_response.lower()


def test_context_window_truncation_and_career_context_api(
    client: TestClient,
    db_session: Session,
) -> None:
    user_json, token = register_and_login(client, email="ctx@example.com")
    user = db_session.get(User, user_json["id"])
    assert user is not None

    conv = create_conversation(db_session, user, title="Long chat")
    for i in range(30):
        save_conversation_message(db_session, conv, role="user", content=f"msg {i}")

    recent = load_recent_messages(db_session, conv.id, max_messages=10)
    assert len(recent) == 10
    assert recent[-1].content == "msg 29"

    headers = {"Authorization": f"Bearer {token}"}
    patch = client.patch(
        "/api/v1/assistant/context",
        headers=headers,
        json={"target_role": "AI Engineer", "preferred_location": "Remote", "learning_goals": ["LangGraph"]},
    )
    assert patch.status_code == 200
    assert patch.json()["target_role"] == "AI Engineer"

    get_ctx = client.get("/api/v1/assistant/context", headers=headers)
    assert get_ctx.status_code == 200
    assert get_ctx.json()["learning_goals"] == ["LangGraph"]


def test_assistant_health_and_unauthorized_chat(client: TestClient) -> None:
    health = client.get("/api/v1/assistant/health")
    assert health.status_code == 200
    body = health.json()
    assert body["agent_framework"] == "LangGraph StateGraph"
    assert len(body["registered_tools"]) == 31
    assert "query_user_knowledge" in body["registered_tools"]
    assert "search_knowledge_base" in body["registered_tools"]
    assert "improve_resume_section" in body["registered_tools"]
    assert "generate_resume_summary" in body["registered_tools"]
    assert "tailor_resume_for_job" in body["registered_tools"]
    assert "generate_cover_letter" in body["registered_tools"]
    assert "compare_resume_versions" in body["registered_tools"]
    assert "generate_interview_questions" in body["registered_tools"]
    assert "start_mock_interview" in body["registered_tools"]
    assert "evaluate_interview_answer" in body["registered_tools"]
    assert "generate_follow_up_question" in body["registered_tools"]
    assert "evaluate_coding_answer" in body["registered_tools"]
    assert "generate_interview_report" in body["registered_tools"]
    assert "generate_career_roadmap" in body["registered_tools"]
    assert "create_career_goal" in body["registered_tools"]
    assert "get_learning_recommendations" in body["registered_tools"]
    assert "get_daily_learning_plan" in body["registered_tools"]
    assert "update_learning_progress" in body["registered_tools"]
    assert "analyze_career_progress" in body["registered_tools"]
    assert "recommend_career_projects" in body["registered_tools"]
    assert "get_unified_career_profile" in body["registered_tools"]
    assert "assess_career_readiness" in body["registered_tools"]
    assert "get_personalized_career_recommendations" in body["registered_tools"]
    assert "compare_career_paths" in body["registered_tools"]
    assert "generate_weekly_career_review" in body["registered_tools"]
    assert "manage_career_milestones" in body["registered_tools"]
    assert "get_proactive_career_recommendations" in body["registered_tools"]
    assert "approve_resume_version" not in body["registered_tools"]
    assert "api_key" not in body

    unauth = client.post("/api/v1/assistant/chat", json={"message": "Hello"})
    assert unauth.status_code == 401


def test_offline_agent_evaluation_suite() -> None:
    metrics = run_agent_evaluation(mode="offline")
    assert metrics.total_cases == 12
    assert metrics.tool_selection_accuracy == 100.0
    assert metrics.unauthorized_tool_access_count == 0
    assert metrics.tool_execution_success_rate == 100.0
