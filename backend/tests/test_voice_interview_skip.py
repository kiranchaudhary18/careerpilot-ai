"""Deterministic tests for voice interview skip, duplicate prevention, counts, and isolation."""

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.models.interview import InterviewQuestion, InterviewSession
from app.models.user import User
from tests.conftest import register_and_login


def _seed_active_session(db: Session, user_id: str) -> tuple[InterviewSession, InterviewQuestion]:
    sess = InterviewSession(
        user_id=user_id,
        target_role="Frontend Developer",
        interview_type="frontend",
        difficulty="intermediate",
        current_difficulty="medium",
        status="active",
        max_questions=5,
        max_follow_up_depth=2,
    )
    db.add(sess)
    db.flush()
    q = InterviewQuestion(
        session_id=sess.id,
        user_id=user_id,
        question_order=1,
        follow_up_depth=0,
        is_follow_up=False,
        category="technical",
        difficulty="medium",
        question_text="What is the difference between useState and useEffect in React?",
        relevant_skill="React",
        why_asked="Assess core React hooks understanding.",
        expected_answer_points=["useState manages component state", "useEffect handles side effects"],
        suggested_prep_topics=["React Hooks"],
    )
    db.add(q)
    db.commit()
    db.refresh(sess)
    db.refresh(q)
    return sess, q


def test_skip_question_records_safely_prevents_duplicates_and_isolates_users(
    client: TestClient,
    db_session: Session,
) -> None:
    user_a_json, token_a = register_and_login(client, email="voice_a@example.com")
    _user_b_json, token_b = register_and_login(client, email="voice_b@example.com")
    user_a = db_session.get(User, user_a_json["id"])
    assert user_a is not None

    sess, q = _seed_active_session(db_session, user_a.id)
    headers_a = {"Authorization": f"Bearer {token_a}"}
    headers_b = {"Authorization": f"Bearer {token_b}"}

    # Cross-user skip forbidden (404)
    cross = client.post(
        f"/api/v1/interviews/sessions/{sess.id}/skip",
        json={"question_id": q.id, "reason": "silence_timeout"},
        headers=headers_b,
    )
    assert cross.status_code == 404

    # First skip succeeds without calling LLM
    r1 = client.post(
        f"/api/v1/interviews/sessions/{sess.id}/skip",
        json={"question_id": q.id, "reason": "silence_timeout"},
        headers=headers_a,
    )
    assert r1.status_code == 200, r1.text
    body = r1.json()
    assert body["answered"] is True
    assert body["skipped"] is True
    assert body["answer_score"] == 0.0

    # Duplicate skip rejected (409)
    r2 = client.post(
        f"/api/v1/interviews/sessions/{sess.id}/skip",
        json={"question_id": q.id, "reason": "silence_timeout"},
        headers=headers_a,
    )
    assert r2.status_code == 409

    # Session detail reflects skipped flag and adapts difficulty down from medium -> easy
    detail = client.get(f"/api/v1/interviews/sessions/{sess.id}", headers=headers_a)
    assert detail.status_code == 200
    assert detail.json()["current_difficulty"] == "easy"
    assert detail.json()["questions"][0]["skipped"] is True
