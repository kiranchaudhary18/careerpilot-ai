"""LangGraph tools for adaptive mock interviews, answer evaluation, safe coding review, and reports."""

from pydantic import BaseModel, ConfigDict, Field

from app.ai.agents.tools import ToolContext, ToolDefinition
from app.ai.interview.schemas import CodeLanguage, InterviewLevel
from app.services.interview_service import (
    complete_interview_session,
    create_interview_session,
    evaluate_standalone_coding_answer,
    generate_next_session_question,
    submit_session_answer,
)


class StartMockInterviewArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")

    target_role: str = Field(..., min_length=2, max_length=200)
    resume_id: str | None = Field(default=None, max_length=36)
    job_id: str | None = Field(default=None, max_length=36)
    interview_type: str = Field(default="mixed", max_length=40)
    difficulty: InterviewLevel = "intermediate"
    max_questions: int = Field(default=6, ge=1, le=20)


class EvaluateInterviewAnswerArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")

    session_id: str = Field(..., min_length=1, max_length=36)
    question_id: str = Field(..., min_length=1, max_length=36)
    answer_text: str = Field(..., min_length=1, max_length=12000)
    use_knowledge_base: bool = False


class GenerateFollowUpArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")

    session_id: str = Field(..., min_length=1, max_length=36)
    force_follow_up: bool | None = None


class EvaluateCodingAnswerArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")

    problem_statement: str = Field(..., min_length=10, max_length=8000)
    code: str = Field(..., min_length=1, max_length=20000)
    language: CodeLanguage = "python"


class GenerateInterviewReportArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")

    session_id: str = Field(..., min_length=1, max_length=36)


def _handle_start_mock(ctx: ToolContext, args: StartMockInterviewArgs) -> dict:
    detail = create_interview_session(
        ctx.db,
        ctx.user,
        target_role=args.target_role,
        resume_id=args.resume_id,
        job_id=args.job_id,
        interview_type=args.interview_type,
        difficulty=args.difficulty,
        max_questions=args.max_questions,
        gemini_client=ctx.gemini_client,
    )
    return detail.model_dump()


def _handle_eval_answer(ctx: ToolContext, args: EvaluateInterviewAnswerArgs) -> dict:
    session, eval_result, rec_fu, reason = submit_session_answer(
        ctx.db,
        ctx.user,
        session_id=args.session_id,
        question_id=args.question_id,
        answer_text=args.answer_text,
        use_knowledge_base=args.use_knowledge_base,
        gemini_client=ctx.gemini_client,
    )
    return {
        "session_id": session.id,
        "question_id": args.question_id,
        "score": eval_result.score,
        "current_difficulty": session.current_difficulty,
        "recommend_follow_up": rec_fu,
        "follow_up_reason": reason,
        "evaluation": eval_result.model_dump(),
    }


def _handle_follow_up(ctx: ToolContext, args: GenerateFollowUpArgs) -> dict:
    question = generate_next_session_question(
        ctx.db,
        ctx.user,
        session_id=args.session_id,
        force_follow_up=args.force_follow_up,
        gemini_client=ctx.gemini_client,
    )
    return question.model_dump()


def _handle_eval_coding(ctx: ToolContext, args: EvaluateCodingAnswerArgs) -> dict:
    result = evaluate_standalone_coding_answer(
        problem_statement=args.problem_statement,
        code=args.code,
        language=args.language,
        gemini_client=ctx.gemini_client,
    )
    return result.model_dump()


def _handle_report(ctx: ToolContext, args: GenerateInterviewReportArgs) -> dict:
    report = complete_interview_session(
        ctx.db,
        ctx.user,
        session_id=args.session_id,
        gemini_client=ctx.gemini_client,
    )
    return {"session_id": args.session_id, **report.model_dump()}


START_MOCK_INTERVIEW_TOOL = ToolDefinition(
    name="start_mock_interview",
    description=(
        "Start a new adaptive mock interview session scoped to the authenticated user "
        "and return the opening question without exposing expected answers."
    ),
    args_schema=StartMockInterviewArgs,
    handler=_handle_start_mock,
    parameters_json_schema={
        "type": "OBJECT",
        "properties": {
            "target_role": {"type": "STRING"},
            "resume_id": {"type": "STRING"},
            "job_id": {"type": "STRING"},
            "interview_type": {"type": "STRING"},
            "difficulty": {"type": "STRING"},
            "max_questions": {"type": "INTEGER"},
        },
        "required": ["target_role"],
    },
)

EVALUATE_INTERVIEW_ANSWER_TOOL = ToolDefinition(
    name="evaluate_interview_answer",
    description=(
        "Evaluate the user's answer to a mock interview question (score /10, accuracy, "
        "completeness, missing points, incorrect concepts, optional RAG citations)."
    ),
    args_schema=EvaluateInterviewAnswerArgs,
    handler=_handle_eval_answer,
    parameters_json_schema={
        "type": "OBJECT",
        "properties": {
            "session_id": {"type": "STRING"},
            "question_id": {"type": "STRING"},
            "answer_text": {"type": "STRING"},
            "use_knowledge_base": {"type": "BOOLEAN"},
        },
        "required": ["session_id", "question_id", "answer_text"],
    },
)

GENERATE_FOLLOW_UP_QUESTION_TOOL = ToolDefinition(
    name="generate_follow_up_question",
    description=(
        "Generate the next non-repeating or adaptive follow-up question in an active "
        "mock interview session respecting follow-up depth limits."
    ),
    args_schema=GenerateFollowUpArgs,
    handler=_handle_follow_up,
    parameters_json_schema={
        "type": "OBJECT",
        "properties": {
            "session_id": {"type": "STRING"},
            "force_follow_up": {"type": "BOOLEAN"},
        },
        "required": ["session_id"],
    },
)

EVALUATE_CODING_ANSWER_TOOL = ToolDefinition(
    name="evaluate_coding_answer",
    description=(
        "Safely review a coding interview submission using static analysis and AI reasoning "
        "(correctness, edge cases, Big-O complexity, bugs). NEVER executes user code."
    ),
    args_schema=EvaluateCodingAnswerArgs,
    handler=_handle_eval_coding,
    parameters_json_schema={
        "type": "OBJECT",
        "properties": {
            "problem_statement": {"type": "STRING"},
            "code": {"type": "STRING"},
            "language": {"type": "STRING"},
        },
        "required": ["problem_statement", "code"],
    },
)

GENERATE_INTERVIEW_REPORT_TOOL = ToolDefinition(
    name="generate_interview_report",
    description=(
        "Complete an active mock interview session and generate a scored final report "
        "with strong/weak areas, revision concepts, and preparation plan."
    ),
    args_schema=GenerateInterviewReportArgs,
    handler=_handle_report,
    parameters_json_schema={
        "type": "OBJECT",
        "properties": {
            "session_id": {"type": "STRING"},
        },
        "required": ["session_id"],
    },
)
