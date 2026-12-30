"""API routes for AI Interview Preparation, Mock Interviews, Reports, and Safe Coding Review."""

from typing import Annotated

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.api.dependencies.auth import get_current_user
from app.db.session import get_db
from app.models.user import User
from app.schemas.auth import MessageResponse
from app.schemas.interview import (
    CodingEvaluateRequest,
    CodingEvaluateResponse,
    CreateSessionRequest,
    GenerateQuestionsRequest,
    GenerateQuestionsResponse,
    InterviewQuestionPublic,
    InterviewSessionDetail,
    InterviewSessionSummary,
    PaginatedInterviewSessions,
    ReportResponse,
    SkipQuestionRequest,
    SubmitAnswerRequest,
    SubmitAnswerResponse,
)
from app.services.interview_service import (
    complete_interview_session,
    create_interview_session,
    delete_interview_session,
    evaluate_standalone_coding_answer,
    generate_next_session_question,
    generate_questions_for_user,
    get_session_detail,
    get_session_question_counts,
    get_session_report,
    list_user_sessions,
    skip_session_question,
    submit_session_answer,
)

router = APIRouter(prefix="/interviews", tags=["AI Interviews"])


@router.post(
    "/questions/generate",
    response_model=GenerateQuestionsResponse,
    summary="Generate personalized interview questions grounded in resume, job, and skill gaps",
)
def generate_questions_endpoint(
    payload: GenerateQuestionsRequest,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> GenerateQuestionsResponse:
    result = generate_questions_for_user(
        db,
        current_user,
        resume_id=payload.resume_id,
        job_id=payload.job_id,
        target_role=payload.target_role,
        difficulty_level=payload.difficulty_level,
        categories=payload.categories,
        question_count=payload.question_count,
        job_description=payload.job_description,
        company_name=payload.company_name,
        company_info=payload.company_info,
    )
    return GenerateQuestionsResponse(**result.model_dump())


@router.post(
    "/sessions",
    response_model=InterviewSessionDetail,
    status_code=status.HTTP_201_CREATED,
    summary="Start a new adaptive mock interview session with its opening question",
)
def create_session_endpoint(
    payload: CreateSessionRequest,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> InterviewSessionDetail:
    return create_interview_session(
        db,
        current_user,
        target_role=payload.target_role,
        resume_id=payload.resume_id,
        job_id=payload.job_id,
        company_name=payload.company_name,
        interview_type=payload.interview_type,
        difficulty=payload.difficulty,
        max_questions=payload.max_questions,
        max_follow_up_depth=payload.max_follow_up_depth,
    )


@router.get(
    "/sessions",
    response_model=PaginatedInterviewSessions,
    summary="List authenticated user's mock interview sessions",
)
def list_sessions_endpoint(
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
) -> PaginatedInterviewSessions:
    rows, total = list_user_sessions(db, current_user, page=page, page_size=page_size)
    return PaginatedInterviewSessions(
        items=[InterviewSessionSummary.model_validate(r) for r in rows],
        total=total,
        page=page,
        page_size=page_size,
    )


@router.get(
    "/sessions/{session_id}",
    response_model=InterviewSessionDetail,
    summary="Get mock interview session details (masks expected answers for unanswered questions)",
)
def get_session_endpoint(
    session_id: str,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> InterviewSessionDetail:
    return get_session_detail(db, current_user, session_id)


@router.post(
    "/sessions/{session_id}/answer",
    response_model=SubmitAnswerResponse,
    summary="Submit and evaluate an answer for a question (rejects duplicate submissions)",
)
def submit_answer_endpoint(
    session_id: str,
    payload: SubmitAnswerRequest,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> SubmitAnswerResponse:
    session, eval_result, rec_fu, reason = submit_session_answer(
        db,
        current_user,
        session_id=session_id,
        question_id=payload.question_id,
        answer_text=payload.answer_text,
        code_language=payload.code_language,
        use_knowledge_base=payload.use_knowledge_base,
    )
    return SubmitAnswerResponse(
        session_id=session.id,
        question_id=payload.question_id,
        score=eval_result.score,
        current_difficulty=session.current_difficulty,
        recommend_follow_up=rec_fu,
        follow_up_reason=reason,
        evaluation=eval_result,
    )


@router.post(
    "/sessions/{session_id}/next-question",
    response_model=InterviewQuestionPublic,
    summary="Generate the next non-repeating or adaptive follow-up question",
)
def next_question_endpoint(
    session_id: str,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> InterviewQuestionPublic:
    return generate_next_session_question(db, current_user, session_id=session_id)


@router.post(
    "/sessions/{session_id}/skip",
    response_model=InterviewQuestionPublic,
    summary="Mark the current question as skipped (e.g. after 10-second silence timeout)",
)
def skip_question_endpoint(
    session_id: str,
    payload: SkipQuestionRequest,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> InterviewQuestionPublic:
    _session, updated_q = skip_session_question(
        db,
        current_user,
        session_id=session_id,
        question_id=payload.question_id,
        reason=payload.reason,
    )
    return updated_q


@router.post(
    "/sessions/{session_id}/complete",
    response_model=ReportResponse,
    summary="Complete the mock interview session and generate the final scored report",
)
def complete_session_endpoint(
    session_id: str,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> ReportResponse:
    report = complete_interview_session(db, current_user, session_id=session_id)
    answered, skipped = get_session_question_counts(db, current_user, session_id)
    return ReportResponse(
        session_id=session_id,
        questions_answered=answered,
        questions_skipped=skipped,
        **report.model_dump(),
    )


@router.get(
    "/sessions/{session_id}/report",
    response_model=ReportResponse,
    summary="Retrieve the final report for a completed mock interview session",
)
def get_report_endpoint(
    session_id: str,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> ReportResponse:
    report = get_session_report(db, current_user, session_id)
    answered, skipped = get_session_question_counts(db, current_user, session_id)
    return ReportResponse(
        session_id=session_id,
        questions_answered=answered,
        questions_skipped=skipped,
        **report.model_dump(),
    )


@router.delete(
    "/sessions/{session_id}",
    response_model=MessageResponse,
    summary="Delete an owned mock interview session and its questions/answers",
)
def delete_session_endpoint(
    session_id: str,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> MessageResponse:
    delete_interview_session(db, current_user, session_id)
    return MessageResponse(status="success", message="Interview session deleted successfully")


@router.post(
    "/coding/evaluate",
    response_model=CodingEvaluateResponse,
    summary="Safely evaluate coding interview answer via static analysis and AI review (no code execution)",
)
def evaluate_coding_endpoint(
    payload: CodingEvaluateRequest,
    _current_user: Annotated[User, Depends(get_current_user)],
) -> CodingEvaluateResponse:
    result = evaluate_standalone_coding_answer(
        problem_statement=payload.problem_statement,
        code=payload.code,
        language=payload.language,
        constraints=payload.constraints,
        test_cases=payload.test_cases,
    )
    return CodingEvaluateResponse(**result.model_dump())
