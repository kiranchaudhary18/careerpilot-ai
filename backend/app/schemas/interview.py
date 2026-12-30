"""API request and response schemas for AI Interview Preparation & Mock Interviews."""

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

from app.ai.interview.schemas import (
    AnswerEvaluationOutput,
    CodeLanguage,
    CodingEvaluationOutput,
    FinalInterviewReport,
    InterviewCategory,
    InterviewLevel,
    PersonalizedQuestionsOutput,
)


class GenerateQuestionsRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    resume_id: str | None = Field(default=None, max_length=36)
    job_id: str | None = Field(default=None, max_length=36)
    target_role: str = Field(..., min_length=2, max_length=200)
    difficulty_level: InterviewLevel = "intermediate"
    categories: list[InterviewCategory] = Field(
        default_factory=lambda: ["technical", "project", "behavioral", "dsa"]
    )
    question_count: int = Field(default=6, ge=1, le=15)
    job_description: str | None = Field(default=None, max_length=10000)
    company_name: str | None = Field(default=None, max_length=200)
    company_info: str | None = Field(default=None, max_length=3000)


class CreateSessionRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    resume_id: str | None = Field(default=None, max_length=36)
    job_id: str | None = Field(default=None, max_length=36)
    target_role: str = Field(..., min_length=2, max_length=200)
    company_name: str | None = Field(default=None, max_length=200)
    interview_type: str = Field(default="mixed", max_length=40)
    difficulty: InterviewLevel = "intermediate"
    max_questions: int = Field(default=6, ge=1, le=20)
    max_follow_up_depth: int = Field(default=2, ge=0, le=5)


class SubmitAnswerRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    question_id: str = Field(..., min_length=1, max_length=36)
    answer_text: str = Field(..., min_length=1, max_length=12000)
    code_language: CodeLanguage | None = None
    use_knowledge_base: bool = False


class SkipQuestionRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    question_id: str = Field(..., min_length=1, max_length=36)
    reason: Literal["silence_timeout", "user_skipped"] = "silence_timeout"


class CodingEvaluateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    problem_statement: str = Field(..., min_length=10, max_length=8000)
    code: str = Field(..., min_length=1, max_length=20000)
    language: CodeLanguage = "python"
    constraints: list[str] = Field(default_factory=list)
    test_cases: list[dict[str, Any]] = Field(default_factory=list)


class InterviewQuestionPublic(BaseModel):
    """Question view masking expected_answer_points until an answer is submitted."""

    id: str
    parent_question_id: str | None = None
    question_order: int
    follow_up_depth: int
    is_follow_up: bool
    category: str
    difficulty: str
    question_text: str
    relevant_skill: str | None = None
    why_asked: str
    suggested_prep_topics: list[str] = Field(default_factory=list)
    coding_metadata: dict[str, Any] | None = None
    expected_answer_points: list[str] | None = None
    answered: bool = False
    skipped: bool = False
    answer_score: float | None = None
    answer_text: str | None = None
    evaluation: dict[str, Any] | None = None
    created_at: datetime


class InterviewSessionSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    resume_id: str | None = None
    job_id: str | None = None
    target_role: str
    company_name: str | None = None
    interview_type: str
    difficulty: str
    current_difficulty: str
    status: Literal["active", "completed", "abandoned"]
    max_questions: int
    max_follow_up_depth: int
    total_score: float | None = None
    created_at: datetime
    updated_at: datetime
    completed_at: datetime | None = None


class InterviewSessionDetail(InterviewSessionSummary):
    questions: list[InterviewQuestionPublic] = Field(default_factory=list)
    has_report: bool = False


class PaginatedInterviewSessions(BaseModel):
    items: list[InterviewSessionSummary]
    total: int
    page: int
    page_size: int


class SubmitAnswerResponse(BaseModel):
    session_id: str
    question_id: str
    score: float
    current_difficulty: str
    recommend_follow_up: bool
    follow_up_reason: str
    evaluation: AnswerEvaluationOutput


class GenerateQuestionsResponse(PersonalizedQuestionsOutput):
    pass


class ReportResponse(FinalInterviewReport):
    session_id: str
    questions_answered: int = 0
    questions_skipped: int = 0


class CodingEvaluateResponse(CodingEvaluationOutput):
    pass
