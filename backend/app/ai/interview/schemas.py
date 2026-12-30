"""Pydantic v2 schemas for interview questions, mock sessions, evaluations, coding, and reports."""

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

InterviewCategory = Literal[
    "technical",
    "dsa",
    "project",
    "hr",
    "behavioral",
    "system_design",
    "ai_ml",
    "company_specific",
    "coding",
]

InterviewLevel = Literal["beginner", "intermediate", "advanced"]
QuestionDifficulty = Literal["easy", "medium", "hard"]
CodeLanguage = Literal["python", "javascript", "java", "sql", "other"]


class CodingTestCase(BaseModel):
    model_config = ConfigDict(extra="ignore")

    input_example: str
    expected_output: str
    explanation: str | None = None


class CodingProblemSpec(BaseModel):
    model_config = ConfigDict(extra="ignore")

    problem_statement: str
    examples: list[CodingTestCase] = Field(default_factory=list)
    constraints: list[str] = Field(default_factory=list)
    topic: str = "general"
    expected_approach: str = ""
    test_cases: list[CodingTestCase] = Field(default_factory=list)


class GeneratedInterviewQuestion(BaseModel):
    model_config = ConfigDict(extra="ignore")

    question: str = Field(..., min_length=5)
    category: InterviewCategory = "technical"
    difficulty: QuestionDifficulty = "medium"
    relevant_skill: str | None = None
    why_asked: str = ""
    expected_answer_points: list[str] = Field(default_factory=list)
    suggested_prep_topics: list[str] = Field(default_factory=list)
    coding_metadata: CodingProblemSpec | None = None


class PersonalizedQuestionsOutput(BaseModel):
    model_config = ConfigDict(extra="ignore")

    target_role: str
    difficulty_level: InterviewLevel
    questions: list[GeneratedInterviewQuestion] = Field(default_factory=list)
    disclaimer: str = (
        "Personalized practice questions — not leaked or proprietary company interview questions."
    )


class NextQuestionDraft(BaseModel):
    """Gemini structured output for a single next or adaptive follow-up question."""

    model_config = ConfigDict(extra="ignore")

    question: str = Field(..., min_length=5)
    category: InterviewCategory = "technical"
    difficulty: QuestionDifficulty = "medium"
    relevant_skill: str | None = None
    why_asked: str = ""
    expected_answer_points: list[str] = Field(default_factory=list)
    suggested_prep_topics: list[str] = Field(default_factory=list)
    is_follow_up: bool = False
    coding_metadata: CodingProblemSpec | None = None


class RAGCitationRef(BaseModel):
    document_id: str
    filename: str
    chunk_id: str
    page_number: int | None = None


class AnswerEvaluationDraft(BaseModel):
    """Schema requested directly from Gemini for evaluating a user's interview answer."""

    model_config = ConfigDict(extra="ignore")

    score: float = Field(..., ge=0.0, le=10.0)
    technical_accuracy: float = Field(..., ge=0.0, le=10.0)
    completeness: float = Field(..., ge=0.0, le=10.0)
    clarity: float = Field(..., ge=0.0, le=10.0)
    relevance: float = Field(..., ge=0.0, le=10.0)
    communication_quality: float = Field(..., ge=0.0, le=10.0)
    missing_important_points: list[str] = Field(default_factory=list)
    incorrect_concepts: list[str] = Field(default_factory=list)
    fabricated_claims: list[str] = Field(default_factory=list)
    correct_points: list[str] = Field(default_factory=list)
    improvement_points: list[str] = Field(default_factory=list)
    suggested_ideal_answer: str = Field(..., min_length=1)
    answer_source: Literal["general_model_knowledge", "knowledge_base", "hybrid"] = (
        "general_model_knowledge"
    )
    used_chunk_ids: list[str] = Field(default_factory=list)


class AnswerEvaluationOutput(BaseModel):
    """Final validated evaluation persisted with RAG provenance verified."""

    score: float = Field(..., ge=0.0, le=10.0)
    technical_accuracy: float = Field(..., ge=0.0, le=10.0)
    completeness: float = Field(..., ge=0.0, le=10.0)
    clarity: float = Field(..., ge=0.0, le=10.0)
    relevance: float = Field(..., ge=0.0, le=10.0)
    communication_quality: float = Field(..., ge=0.0, le=10.0)
    missing_important_points: list[str] = Field(default_factory=list)
    incorrect_concepts: list[str] = Field(default_factory=list)
    fabricated_claims: list[str] = Field(default_factory=list)
    correct_points: list[str] = Field(default_factory=list)
    improvement_points: list[str] = Field(default_factory=list)
    suggested_ideal_answer: str
    answer_source: Literal["general_model_knowledge", "knowledge_base", "hybrid"] = (
        "general_model_knowledge"
    )
    rag_citations: list[RAGCitationRef] = Field(default_factory=list)


class StaticCodeCheckResult(BaseModel):
    language: str
    syntax_valid: bool | None = None
    syntax_error: str | None = None
    unsafe_patterns_detected: list[str] = Field(default_factory=list)
    line_count: int = 0
    executed: bool = False
    sandbox_notice: str = (
        "Static analysis and AI reasoning only — user code is NEVER executed on the backend server. "
        "Connect an isolated external sandbox runner (e.g., container/Judge0) for live test-case execution."
    )


class CodingEvaluationDraft(BaseModel):
    model_config = ConfigDict(extra="ignore")

    score: float = Field(..., ge=0.0, le=10.0)
    logical_correctness: str
    edge_cases_assessment: list[str] = Field(default_factory=list)
    time_complexity: str
    space_complexity: str
    readability_feedback: str
    potential_bugs: list[str] = Field(default_factory=list)
    improvement_suggestions: list[str] = Field(default_factory=list)


class CodingEvaluationOutput(CodingEvaluationDraft):
    language: str
    static_check: StaticCodeCheckResult


class ReportNarrativeDraft(BaseModel):
    """Gemini qualitative summary attached to deterministic scores."""

    model_config = ConfigDict(extra="ignore")

    strong_areas: list[str] = Field(default_factory=list)
    weak_areas: list[str] = Field(default_factory=list)
    concepts_to_revise: list[str] = Field(default_factory=list)
    recommended_learning_topics: list[str] = Field(default_factory=list)
    personalized_preparation_plan: list[str] = Field(default_factory=list)


class FinalInterviewReport(BaseModel):
    overall_score: float = Field(..., ge=0.0, le=100.0)
    technical_knowledge_score: float = Field(..., ge=0.0, le=100.0)
    problem_solving_score: float = Field(..., ge=0.0, le=100.0)
    communication_score: float = Field(..., ge=0.0, le=100.0)
    project_explanation_score: float = Field(..., ge=0.0, le=100.0)
    strong_areas: list[str] = Field(default_factory=list)
    weak_areas: list[str] = Field(default_factory=list)
    questions_answered_incorrectly: list[dict] = Field(default_factory=list)
    concepts_to_revise: list[str] = Field(default_factory=list)
    recommended_learning_topics: list[str] = Field(default_factory=list)
    personalized_preparation_plan: list[str] = Field(default_factory=list)
    scoring_explanation: str
    disclaimer: str = (
        "AI-generated practice scores are indicative study aids and do not guarantee hiring or interview outcomes."
    )
