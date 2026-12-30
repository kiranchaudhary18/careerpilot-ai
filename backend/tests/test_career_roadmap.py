"""Comprehensive Pytest suite for Step 10 Career Roadmap, Planner, Progress & Mastery."""

from datetime import date, timedelta
from unittest.mock import MagicMock

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.ai.agents.career_agent import CareerAgent
from app.ai.agents.nodes import TOOL_REGISTRY, AgentModelTurn, AgentToolCall
from app.ai.client import GeminiClient
from app.ai.roadmap.evaluation.roadmap_evaluation_runner import run_roadmap_evaluation
from app.ai.roadmap.schemas import (
    GeneratedRoadmapDraft,
    ProgressAnalysisDraft,
    ProjectRecommendationItem,
    ProjectRecommendationsDraft,
    RoadmapPhaseDraft,
    RoadmapTaskDraft,
)
from app.ai.utils.token_counter import TokenUsage
from app.models.user import User
from app.services.career_roadmap_service import (
    generate_roadmap_for_goal,
    get_project_recommendations_for_user,
    run_and_store_progress_analysis,
)
from tests.conftest import register_and_login


def _fake_roadmap_gemini() -> GeminiClient:
    client = MagicMock(spec=GeminiClient)
    client.model_name = "gemini-2.5-flash"

    def _side_effect(*, system_instruction, prompt, response_schema):
        if response_schema is GeneratedRoadmapDraft:
            return (
                GeneratedRoadmapDraft(
                    title="AI Engineer 5-Phase Roadmap",
                    target_role="AI Engineer",
                    phases=[
                        RoadmapPhaseDraft(
                            phase_number=1,
                            title="Foundation",
                            description="Core Python and SQL",
                            learning_objectives=["Master Python typing and SQL basics"],
                            tasks=[
                                RoadmapTaskDraft(
                                    title="Python Typing & Async",
                                    description="Learn typing, dataclasses, and asyncio.",
                                    estimated_hours=4.0,
                                    related_skills=["Python"],
                                )
                            ],
                        ),
                        RoadmapPhaseDraft(
                            phase_number=2,
                            title="Core Skills",
                            description="APIs and Databases",
                            tasks=[
                                RoadmapTaskDraft(
                                    title="FastAPI & PostgreSQL",
                                    description="Build REST APIs backed by PostgreSQL.",
                                    estimated_hours=6.0,
                                    related_skills=["FastAPI", "PostgreSQL"],
                                )
                            ],
                        ),
                        RoadmapPhaseDraft(
                            phase_number=3,
                            title="Advanced Skills",
                            description="RAG and Agents",
                            tasks=[
                                RoadmapTaskDraft(
                                    title="LangGraph Workflows",
                                    description="Design stateful tool-calling agents.",
                                    estimated_hours=6.0,
                                    related_skills=["LangGraph"],
                                )
                            ],
                        ),
                        RoadmapPhaseDraft(
                            phase_number=4,
                            title="Projects",
                            description="Portfolio Projects",
                            tasks=[
                                RoadmapTaskDraft(
                                    title="RAG Resume Assistant",
                                    description="Ship a cited RAG project.",
                                    estimated_hours=8.0,
                                    related_skills=["FastAPI", "LangGraph"],
                                    suggested_project="Document Q&A API with citations",
                                )
                            ],
                        ),
                        RoadmapPhaseDraft(
                            phase_number=5,
                            title="Interview Preparation",
                            description="DSA and System Design",
                            tasks=[
                                RoadmapTaskDraft(
                                    title="Mock Backend Interviews",
                                    description="Practice technical and project deep dives.",
                                    estimated_hours=4.0,
                                    related_skills=["Python", "FastAPI"],
                                )
                            ],
                        ),
                    ],
                    assumptions=["Focused on Python backend track."],
                ),
                TokenUsage(input_tokens=220, output_tokens=300),
            )
        if response_schema is ProgressAnalysisDraft:
            return (
                ProgressAnalysisDraft(
                    progress_summary="Steady early progress; 1 of 5 tasks completed.",
                    strong_learning_areas=["Python fundamentals"],
                    weak_learning_areas=["LangGraph workflows"],
                    suggested_next_steps=["Start FastAPI & PostgreSQL task"],
                    topics_needing_revision=["Async error handling"],
                    recommended_roadmap_changes=["Allocate extra practice hours for PostgreSQL"],
                ),
                TokenUsage(input_tokens=160, output_tokens=140),
            )
        return (
            ProjectRecommendationsDraft(
                target_role="AI Engineer",
                projects=[
                    ProjectRecommendationItem(
                        project_name="Cited RAG Career Assistant",
                        problem_statement="Ground Q&A strictly in user documents with citations.",
                        technologies=["Python", "FastAPI", "PostgreSQL", "pgvector"],
                        features=["Hybrid RRF retrieval", "Citation verification"],
                        learning_objectives=["Vector search", "Prompt-injection defense"],
                        difficulty="intermediate",
                        estimated_completion_hours=24.0,
                        portfolio_value="Demonstrates production RAG and backend API design.",
                        skills_demonstrated=["FastAPI", "PostgreSQL", "RAG"],
                    )
                ],
            ),
            TokenUsage(input_tokens=150, output_tokens=180),
        )

    client.generate_structured.side_effect = _side_effect
    return client


def test_full_career_goal_roadmap_schedule_progress_mastery_and_ownership(
    client: TestClient,
    db_session: Session,
) -> None:
    user_json, token = register_and_login(client, email="roaduser@example.com")
    _other_json, other_token = register_and_login(client, email="otherroad@example.com")
    user = db_session.get(User, user_json["id"])
    assert user is not None
    headers = {"Authorization": f"Bearer {token}"}
    other_headers = {"Authorization": f"Bearer {other_token}"}

    # 1. Create, list, patch goal
    goal_resp = client.post(
        "/api/v1/career/goals",
        headers=headers,
        json={
            "target_role": "AI Engineer",
            "current_experience_level": "beginner",
            "current_skills": ["Python"],
            "target_skills": ["FastAPI", "PostgreSQL", "LangGraph"],
            "weekly_hours": 10.0,
            "target_completion_date": (date.today() + timedelta(days=45)).isoformat(),
            "preferred_language": "Python",
        },
    )
    assert goal_resp.status_code == 201
    goal_id = goal_resp.json()["id"]

    # Cross-user isolation on goals
    assert client.get(f"/api/v1/career/goals/{goal_id}", headers=other_headers).status_code == 404
    assert client.delete(f"/api/v1/career/goals/{goal_id}", headers=other_headers).status_code == 404

    patch_goal = client.patch(
        f"/api/v1/career/goals/{goal_id}",
        headers=headers,
        json={"weekly_hours": 8.0},
    )
    assert patch_goal.status_code == 200
    assert patch_goal.json()["weekly_hours"] == 8.0

    # 2. Generate 5-phase roadmap & verify persistence + ownership
    fake_gemini = _fake_roadmap_gemini()
    rm = generate_roadmap_for_goal(db_session, user, goal_id=goal_id, gemini_client=fake_gemini)
    assert len(rm.phases) == 5
    assert rm.total_estimated_hours == 28.0
    assert rm.estimated_weeks == 4  # ceil(28 * 1.1 / 8) = ceil(3.85) = 4
    assert client.get(f"/api/v1/career/roadmaps/{rm.id}", headers=other_headers).status_code == 404

    # 3. Generate weekly schedule & verify weekly cap respected + manual reschedule
    sched_resp = client.post(
        "/api/v1/career/learning/schedule/generate",
        headers=headers,
        json={"roadmap_id": rm.id, "start_date": "2026-12-28", "rest_weekdays": [6]},
    )
    assert sched_resp.status_code == 201
    slots = sched_resp.json()
    by_wk: dict[tuple[int, int], float] = {}
    for s in slots:
        wk = date.fromisoformat(s["scheduled_date"]).isocalendar()[:2]
        by_wk[wk] = round(by_wk.get(wk, 0.0) + s["planned_hours"], 2)
    assert all(hrs <= 8.0 + 1e-6 for hrs in by_wk.values())

    first_slot_id = next(s["id"] for s in slots if not s["is_rest_day"])
    resch = client.patch(
        f"/api/v1/career/learning/schedule/{first_slot_id}",
        headers=headers,
        json={"scheduled_date": "2027-01-15"},
    )
    assert resch.status_code == 200
    assert resch.json()["status"] == "rescheduled"

    # 4. Update task progress & verify deterministic metrics + no auto-mastery to 'advanced'
    tasks = client.get(f"/api/v1/career/roadmaps/{rm.id}/tasks", headers=headers).json()
    task1 = tasks[0]
    upd = client.patch(
        f"/api/v1/career/tasks/{task1['id']}/progress",
        headers=headers,
        json={"status": "completed", "actual_hours_spent": 4.5, "notes": "Finished exercises"},
    )
    assert upd.status_code == 200
    assert upd.json()["status"] == "completed"
    assert upd.json()["actual_hours_spent"] == 4.5

    prog = client.get(f"/api/v1/career/progress?roadmap_id={rm.id}", headers=headers)
    assert prog.status_code == 200
    metrics = prog.json()["metrics"]
    assert metrics["completed_task_count"] == 1
    assert metrics["overall_completion_percentage"] == 20.0
    assert metrics["total_actual_hours_spent"] == 4.5

    # Skill progress separates self-reported from AI evidence; never auto-marks 'advanced'
    skills = client.get("/api/v1/career/progress/skills", headers=headers).json()
    py_skill = next(s for s in skills if s["skill_name"] == "Python")
    assert py_skill["ai_assessed_level"] is None
    assert py_skill["self_reported_proficiency"] != "advanced"
    assert len(py_skill["ai_evidence"]) == 1

    upd_skill = client.patch(
        "/api/v1/career/progress/skills/Python",
        headers=headers,
        json={"self_reported_proficiency": "intermediate"},
    )
    assert upd_skill.status_code == 200
    assert upd_skill.json()["self_reported_proficiency"] == "intermediate"

    # 5. AI progress analysis & project recommendations
    report = run_and_store_progress_analysis(
        db_session, user, roadmap_id=rm.id, gemini_client=fake_gemini
    )
    assert report.snapshot_metrics["completed_task_count"] == 1
    assert "Steady early progress" in report.ai_analysis["progress_summary"]

    proj_recs = get_project_recommendations_for_user(
        db_session, user, goal_id=goal_id, gemini_client=fake_gemini
    )
    assert len(proj_recs.projects) == 1

    # 6. Verified resources (official docs + reject fake URLs)
    res_list = client.get("/api/v1/career/recommendations/resources?skill=Python&skill=FastAPI", headers=headers)
    assert res_list.status_code == 200
    assert res_list.json()["total"] >= 2

    bad_res = client.post(
        "/api/v1/career/recommendations/resources",
        headers=headers,
        json={
            "title": "Fake Course",
            "resource_type": "course",
            "url": "https://example.com/fake",
            "provider": "Unknown",
        },
    )
    assert bad_res.status_code == 400

    # Delete owned goal cascades roadmap
    assert client.delete(f"/api/v1/career/goals/{goal_id}", headers=headers).status_code == 200
    assert client.get(f"/api/v1/career/roadmaps/{rm.id}", headers=headers).status_code == 404


def test_langgraph_roadmap_tools_and_no_auto_complete(
    client: TestClient,
    db_session: Session,
) -> None:
    user_json, _token = register_and_login(client, email="rmagent@example.com")
    user = db_session.get(User, user_json["id"])
    assert user is not None

    for name in (
        "create_career_goal",
        "generate_career_roadmap",
        "get_learning_recommendations",
        "get_daily_learning_plan",
        "update_learning_progress",
        "analyze_career_progress",
        "recommend_career_projects",
    ):
        assert name in TOOL_REGISTRY

    class ScriptedCareerLLM:
        def __init__(self):
            self.step = 0

        def invoke(self, *, system_instruction, messages, tools):
            self.step += 1
            if self.step == 1:
                return AgentModelTurn(
                    tool_calls=[
                        AgentToolCall(
                            id="g1",
                            name="create_career_goal",
                            args={"target_role": "Backend Developer", "weekly_hours": 8.0},
                        ),
                        AgentToolCall(
                            id="r1",
                            name="get_learning_recommendations",
                            args={"skills": ["FastAPI"]},
                        ),
                        AgentToolCall(
                            id="p1",
                            name="update_learning_progress",
                            args={"task_id": "any-task", "status": "completed"},
                        ),
                    ]
                )
            return AgentModelTurn(text="Created goal and fetched official FastAPI docs. Task completion requires your confirmation.")

    agent = CareerAgent(db=db_session, user=user, llm_client=ScriptedCareerLLM())
    res = agent.run(conversation_id="conv-rm", user_query="Set my goal", history_messages=[])
    statuses = {tr["tool_name"]: tr["status"] for tr in res.tool_results}
    assert statuses["create_career_goal"] == "success"
    assert statuses["get_learning_recommendations"] == "success"
    # Guardrail blocks agent from auto-completing a task!
    assert statuses["update_learning_progress"] == "error"


def test_offline_roadmap_evaluation_15_cases() -> None:
    report = run_roadmap_evaluation(mode="offline")
    assert report.total_cases == 15
    assert report.passed_cases == 15
    assert report.failed_cases == 0
    assert report.timeline_feasibility_accuracy == 100.0
    assert report.url_validation_accuracy == 100.0
    assert report.schedule_constraint_accuracy == 100.0
    assert report.progress_calculation_accuracy == 100.0
