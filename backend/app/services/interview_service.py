"""Service orchestration for personalized questions, adaptive mock interviews, and coding review."""

import logging
from datetime import datetime, timezone
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.ai.interview.difficulty import (
    adapt_difficulty,
    initial_difficulty_for_level,
    should_ask_follow_up,
)
from app.ai.interview.engine import (
    build_final_interview_report,
    evaluate_coding_submission,
    evaluate_interview_answer,
    generate_next_interview_question,
    generate_personalized_questions,
)
from app.ai.interview.schemas import (
    AnswerEvaluationOutput,
    CodingEvaluationOutput,
    FinalInterviewReport,
    InterviewCategory,
    InterviewLevel,
    PersonalizedQuestionsOutput,
)
from app.ai.rag.schemas.retrieval import RetrievedChunk
from app.ai.rag.services.retrieval_service import search_user_knowledge
from app.core.exceptions import BadRequestError, ConflictError, NotFoundError
from app.models.interview import InterviewAnswer, InterviewQuestion, InterviewSession
from app.models.job import Job
from app.models.user import User
from app.schemas.interview import InterviewQuestionPublic, InterviewSessionDetail
from app.services.resume_analysis_service import get_latest_completed_analysis
from app.services.resume_service import get_user_resume_by_id

logger = logging.getLogger(__name__)


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


def _load_resume_and_job_context(
    db: Session,
    user: User,
    resume_id: str | None,
    job_id: str | None,
) -> tuple[dict[str, Any], Job | None]:
    extracted: dict[str, Any] = {}
    if resume_id:
        get_user_resume_by_id(db, user, resume_id)
        analysis = get_latest_completed_analysis(db, user, resume_id)
        if analysis and analysis.extracted_resume_data:
            extracted = dict(analysis.extracted_resume_data)

    job: Job | None = None
    if job_id:
        job = db.execute(select(Job).where(Job.id == job_id, Job.is_active.is_(True))).scalar_one_or_none()
        if job is None:
            raise NotFoundError("Selected job not found")
    return extracted, job


def _load_rag_chunks(
    db: Session,
    user: User,
    query: str,
    enabled: bool,
) -> list[RetrievedChunk]:
    if not enabled or not query.strip():
        return []
    try:
        return search_user_knowledge(db, user, query=query, mode="hybrid", top_k=3)
    except Exception:
        logger.warning("Optional RAG retrieval skipped during interview evaluation")
        return []


def _to_public_question(q: InterviewQuestion) -> InterviewQuestionPublic:
    """Serialize a question, HIDING expected_answer_points until user has answered."""
    ans = q.answer
    is_skipped = bool(ans is not None and isinstance(ans.evaluation, dict) and ans.evaluation.get("skipped") is True)
    return InterviewQuestionPublic(
        id=q.id,
        parent_question_id=q.parent_question_id,
        question_order=q.question_order,
        follow_up_depth=q.follow_up_depth,
        is_follow_up=q.is_follow_up,
        category=q.category,
        difficulty=q.difficulty,
        question_text=q.question_text,
        relevant_skill=q.relevant_skill,
        why_asked=q.why_asked,
        suggested_prep_topics=list(q.suggested_prep_topics or []),
        coding_metadata=q.coding_metadata,
        expected_answer_points=list(q.expected_answer_points or []) if ans is not None else None,
        answered=ans is not None,
        skipped=is_skipped,
        answer_score=ans.score if ans is not None else None,
        answer_text=ans.answer_text if ans is not None else None,
        evaluation=ans.evaluation if ans is not None else None,
        created_at=q.created_at,
    )


def get_owned_session(db: Session, user: User, session_id: str) -> InterviewSession:
    session = db.execute(
        select(InterviewSession).where(
            InterviewSession.id == session_id,
            InterviewSession.user_id == user.id,
        )
    ).scalar_one_or_none()
    if session is None:
        raise NotFoundError("Interview session not found")
    return session


def get_session_detail(db: Session, user: User, session_id: str) -> InterviewSessionDetail:
    session = get_owned_session(db, user, session_id)
    return InterviewSessionDetail(
        id=session.id,
        resume_id=session.resume_id,
        job_id=session.job_id,
        target_role=session.target_role,
        company_name=session.company_name,
        interview_type=session.interview_type,
        difficulty=session.difficulty,
        current_difficulty=session.current_difficulty,
        status=session.status,
        max_questions=session.max_questions,
        max_follow_up_depth=session.max_follow_up_depth,
        total_score=session.total_score,
        created_at=session.created_at,
        updated_at=session.updated_at,
        completed_at=session.completed_at,
        questions=[_to_public_question(q) for q in session.questions],
        has_report=session.final_report is not None,
    )


def list_user_sessions(
    db: Session,
    user: User,
    *,
    page: int = 1,
    page_size: int = 20,
) -> tuple[list[InterviewSession], int]:
    stmt = (
        select(InterviewSession)
        .where(InterviewSession.user_id == user.id)
        .order_by(InterviewSession.created_at.desc())
    )
    rows = list(db.execute(stmt).scalars().all())
    total = len(rows)
    start = (page - 1) * page_size
    return rows[start : start + page_size], total


def generate_questions_for_user(
    db: Session,
    user: User,
    *,
    resume_id: str | None = None,
    job_id: str | None = None,
    target_role: str,
    difficulty_level: InterviewLevel = "intermediate",
    categories: list[InterviewCategory] | None = None,
    question_count: int = 6,
    job_description: str | None = None,
    company_name: str | None = None,
    company_info: str | None = None,
    gemini_client: Any = None,
) -> PersonalizedQuestionsOutput:
    extracted, job = _load_resume_and_job_context(db, user, resume_id, job_id)
    return generate_personalized_questions(
        target_role=target_role or (job.title if job else "Software Engineer"),
        difficulty_level=difficulty_level,
        categories=categories or ["technical", "project", "behavioral", "dsa"],
        question_count=question_count,
        extracted_resume=extracted,
        job_description=job.description if job else job_description,
        job_required_skills=list(job.required_skills or []) if job else None,
        job_preferred_skills=list(job.preferred_skills or []) if job else None,
        company_name=job.company_name if job else company_name,
        company_info=company_info,
        client=gemini_client,
    )


def create_interview_session(
    db: Session,
    user: User,
    *,
    target_role: str,
    resume_id: str | None = None,
    job_id: str | None = None,
    company_name: str | None = None,
    interview_type: str = "mixed",
    difficulty: InterviewLevel = "intermediate",
    max_questions: int = 6,
    max_follow_up_depth: int = 2,
    gemini_client: Any = None,
) -> InterviewSessionDetail:
    extracted, job = _load_resume_and_job_context(db, user, resume_id, job_id)
    opening_diff = initial_difficulty_for_level(difficulty)

    first_q = generate_next_interview_question(
        target_role=target_role,
        interview_type=interview_type,
        target_difficulty=opening_diff,
        extracted_resume=extracted,
        job_description=job.description if job else None,
        job_required_skills=list(job.required_skills or []) if job else None,
        job_preferred_skills=list(job.preferred_skills or []) if job else None,
        is_follow_up=False,
        client=gemini_client,
    )

    session = InterviewSession(
        user_id=user.id,
        resume_id=resume_id,
        job_id=job.id if job else None,
        target_role=target_role,
        company_name=company_name or (job.company_name if job else None),
        interview_type=interview_type,
        difficulty=difficulty,
        current_difficulty=opening_diff,
        status="active",
        max_questions=max_questions,
        max_follow_up_depth=max_follow_up_depth,
    )
    db.add(session)
    db.flush()

    db.add(
        InterviewQuestion(
            session_id=session.id,
            user_id=user.id,
            parent_question_id=None,
            question_order=1,
            follow_up_depth=0,
            is_follow_up=False,
            category=first_q.category,
            difficulty=first_q.difficulty,
            question_text=first_q.question,
            relevant_skill=first_q.relevant_skill,
            why_asked=first_q.why_asked,
            expected_answer_points=first_q.expected_answer_points,
            suggested_prep_topics=first_q.suggested_prep_topics,
            coding_metadata=first_q.coding_metadata.model_dump() if first_q.coding_metadata else None,
        )
    )
    db.commit()
    db.refresh(session)
    return get_session_detail(db, user, session.id)


def submit_session_answer(
    db: Session,
    user: User,
    *,
    session_id: str,
    question_id: str,
    answer_text: str,
    code_language: str | None = None,
    use_knowledge_base: bool = False,
    gemini_client: Any = None,
) -> tuple[InterviewSession, AnswerEvaluationOutput, bool, str]:
    session = get_owned_session(db, user, session_id)
    if session.status != "active":
        raise BadRequestError("Cannot submit answers to a completed or closed interview session")

    question = db.execute(
        select(InterviewQuestion).where(
            InterviewQuestion.id == question_id,
            InterviewQuestion.session_id == session.id,
            InterviewQuestion.user_id == user.id,
        )
    ).scalar_one_or_none()
    if question is None:
        raise NotFoundError("Interview question not found in this session")

    if question.answer is not None:
        raise ConflictError("An answer has already been submitted for this question")

    rag_chunks = _load_rag_chunks(db, user, question.question_text, use_knowledge_base)
    eval_result = evaluate_interview_answer(
        question_text=question.question_text,
        category=question.category,
        difficulty=question.difficulty,
        expected_answer_points=list(question.expected_answer_points or []),
        user_answer=answer_text,
        rag_chunks=rag_chunks,
        client=gemini_client,
    )

    db.add(
        InterviewAnswer(
            session_id=session.id,
            question_id=question.id,
            user_id=user.id,
            answer_text=answer_text,
            code_language=code_language,
            score=eval_result.score,
            evaluation=eval_result.model_dump(),
        )
    )

    new_diff = adapt_difficulty(session.current_difficulty, eval_result.score)
    session.current_difficulty = new_diff
    db.add(session)
    db.commit()
    db.refresh(session)

    rec_follow_up, reason = should_ask_follow_up(
        last_score=eval_result.score,
        current_follow_up_depth=question.follow_up_depth,
        max_follow_up_depth=session.max_follow_up_depth,
        missing_points=eval_result.missing_important_points,
        incorrect_concepts=eval_result.incorrect_concepts,
        last_category=question.category,
    )
    return session, eval_result, rec_follow_up, reason


def skip_session_question(
    db: Session,
    user: User,
    *,
    session_id: str,
    question_id: str,
    reason: str = "silence_timeout",
) -> tuple[InterviewSession, InterviewQuestionPublic]:
    """Record an unanswered/skipped question without invoking the LLM or duplicating submissions."""
    session = get_owned_session(db, user, session_id)
    if session.status != "active":
        raise BadRequestError("Cannot skip questions in a completed or closed interview session")

    question = db.execute(
        select(InterviewQuestion).where(
            InterviewQuestion.id == question_id,
            InterviewQuestion.session_id == session.id,
            InterviewQuestion.user_id == user.id,
        )
    ).scalar_one_or_none()
    if question is None:
        raise NotFoundError("Interview question not found in this session")

    if question.answer is not None:
        raise ConflictError("This question has already been answered or skipped")

    label = (
        "[SKIPPED — No spoken response detected within 10 seconds]"
        if reason == "silence_timeout"
        else "[SKIPPED — User moved to next question]"
    )
    eval_payload: dict[str, Any] = {
        "skipped": True,
        "skip_reason": reason,
        "score": 0.0,
        "technical_accuracy": 0.0,
        "completeness": 0.0,
        "clarity": 0.0,
        "relevance": 0.0,
        "communication_quality": 0.0,
        "missing_important_points": list(question.expected_answer_points or []),
        "incorrect_concepts": [],
        "what_was_correct": [],
        "what_needs_improvement": [
            "No response was captured for this question."
            if reason == "silence_timeout"
            else "Question was skipped before answering."
        ],
        "beginner_friendly_feedback": (
            "No problem—this question was marked skipped so you can stay on pace. "
            "Review the suggested topics when you finish the interview."
        ),
        "suggested_ideal_answer": "; ".join(question.expected_answer_points or []) or "See preparation topics.",
    }
    db.add(
        InterviewAnswer(
            session_id=session.id,
            question_id=question.id,
            user_id=user.id,
            answer_text=label,
            code_language=None,
            score=0.0,
            evaluation=eval_payload,
        )
    )
    session.current_difficulty = adapt_difficulty(session.current_difficulty, 0.0)
    db.add(session)
    db.commit()
    db.refresh(question)
    db.refresh(session)
    return session, _to_public_question(question)


def get_session_question_counts(db: Session, user: User, session_id: str) -> tuple[int, int]:
    """Return (questions_answered_non_skipped, questions_skipped) for an owned session."""
    session = get_owned_session(db, user, session_id)
    skipped = 0
    answered = 0
    for q in session.questions:
        if q.answer is None:
            continue
        if isinstance(q.answer.evaluation, dict) and q.answer.evaluation.get("skipped") is True:
            skipped += 1
        else:
            answered += 1
    return answered, skipped


def generate_next_session_question(
    db: Session,
    user: User,
    *,
    session_id: str,
    force_follow_up: bool | None = None,
    gemini_client: Any = None,
) -> InterviewQuestionPublic:
    session = get_owned_session(db, user, session_id)
    if session.status != "active":
        raise BadRequestError("Cannot add questions to a completed or closed interview session")

    if len(session.questions) >= session.max_questions:
        raise BadRequestError(
            "Maximum question count reached for this session. Complete the session to generate the report."
        )

    last_q = session.questions[-1] if session.questions else None
    if last_q is not None and last_q.answer is None:
        raise BadRequestError("Submit an answer to the current question before requesting the next question")

    extracted, job = _load_resume_and_job_context(db, user, session.resume_id, session.job_id)

    is_follow_up = False
    follow_up_reason = "advance_new_topic"
    follow_up_depth = 0
    parent_id = None
    prev_q_text = None
    prev_a_text = None

    if last_q is not None and last_q.answer is not None:
        auto_fu, reason = should_ask_follow_up(
            last_score=last_q.answer.score,
            current_follow_up_depth=last_q.follow_up_depth,
            max_follow_up_depth=session.max_follow_up_depth,
            missing_points=list(last_q.answer.evaluation.get("missing_important_points") or []),
            incorrect_concepts=list(last_q.answer.evaluation.get("incorrect_concepts") or []),
            last_category=last_q.category,
        )
        if force_follow_up is True:
            if last_q.follow_up_depth >= session.max_follow_up_depth:
                is_follow_up = False
                follow_up_reason = "max_follow_up_depth_reached"
            else:
                is_follow_up = True
                follow_up_reason = "explicit_follow_up"
        elif force_follow_up is False:
            is_follow_up = False
        else:
            is_follow_up = auto_fu
            follow_up_reason = reason

        if is_follow_up:
            follow_up_depth = last_q.follow_up_depth + 1
            parent_id = last_q.id
            prev_q_text = last_q.question_text
            prev_a_text = last_q.answer.answer_text

    asked_texts = [q.question_text for q in session.questions]
    draft = generate_next_interview_question(
        target_role=session.target_role,
        interview_type=session.interview_type,
        target_difficulty=session.current_difficulty,
        extracted_resume=extracted,
        job_description=job.description if job else None,
        job_required_skills=list(job.required_skills or []) if job else None,
        job_preferred_skills=list(job.preferred_skills or []) if job else None,
        asked_questions=asked_texts,
        is_follow_up=is_follow_up,
        follow_up_reason=follow_up_reason,
        previous_question=prev_q_text,
        previous_answer=prev_a_text,
        client=gemini_client,
    )

    new_q = InterviewQuestion(
        session_id=session.id,
        user_id=user.id,
        parent_question_id=parent_id,
        question_order=len(session.questions) + 1,
        follow_up_depth=follow_up_depth,
        is_follow_up=is_follow_up,
        category=draft.category,
        difficulty=draft.difficulty,
        question_text=draft.question,
        relevant_skill=draft.relevant_skill,
        why_asked=draft.why_asked,
        expected_answer_points=draft.expected_answer_points,
        suggested_prep_topics=draft.suggested_prep_topics,
        coding_metadata=draft.coding_metadata.model_dump() if draft.coding_metadata else None,
    )
    db.add(new_q)
    db.commit()
    db.refresh(new_q)
    return _to_public_question(new_q)


def complete_interview_session(
    db: Session,
    user: User,
    *,
    session_id: str,
    gemini_client: Any = None,
) -> FinalInterviewReport:
    session = get_owned_session(db, user, session_id)
    if session.status == "completed" and session.final_report:
        return FinalInterviewReport.model_validate(session.final_report)

    answered_records = [
        {
            "question_id": q.id,
            "question_text": q.question_text,
            "category": q.category,
            "difficulty": q.difficulty,
            "score": q.answer.score,
            "evaluation": q.answer.evaluation or {},
        }
        for q in session.questions
        if q.answer is not None
    ]
    if not answered_records:
        raise BadRequestError("Answer at least one question before completing the interview session")

    report = build_final_interview_report(
        target_role=session.target_role,
        difficulty=session.difficulty,
        answered_records=answered_records,
        client=gemini_client,
    )
    session.status = "completed"
    session.total_score = report.overall_score
    session.final_report = report.model_dump()
    session.completed_at = _utc_now()
    db.add(session)
    db.commit()
    db.refresh(session)
    return report


def get_session_report(db: Session, user: User, session_id: str) -> FinalInterviewReport:
    session = get_owned_session(db, user, session_id)
    if session.final_report is None:
        raise NotFoundError("Interview report not generated yet. Complete the session first.")
    return FinalInterviewReport.model_validate(session.final_report)


def delete_interview_session(db: Session, user: User, session_id: str) -> None:
    session = get_owned_session(db, user, session_id)
    db.delete(session)
    db.commit()


def evaluate_standalone_coding_answer(
    *,
    problem_statement: str,
    code: str,
    language: str,
    constraints: list[str] | None = None,
    test_cases: list[dict[str, Any]] | None = None,
    gemini_client: Any = None,
) -> CodingEvaluationOutput:
    return evaluate_coding_submission(
        problem_statement=problem_statement,
        code=code,
        language=language,
        constraints=constraints,
        test_cases=test_cases,
        client=gemini_client,
    )
