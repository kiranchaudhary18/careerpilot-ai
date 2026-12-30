"""Structured grounded RAG answer and validated citation schemas."""

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class SourceCitation(BaseModel):
    """Citation pointing strictly to an actual retrieved chunk."""

    model_config = ConfigDict(extra="ignore")

    document_id: str
    filename: str
    page_number: int | None = None
    chunk_id: str
    relevance_score: float = Field(..., ge=0.0, le=1.0)
    supporting_text: str


class GeneratedAnswerDraft(BaseModel):
    """Schema requested directly from Gemini structured output."""

    model_config = ConfigDict(extra="ignore")

    answer: str = Field(..., min_length=1)
    confidence: Literal["low", "medium", "high"] = "medium"
    cited_chunk_ids: list[str] = Field(default_factory=list)
    insufficient_context: bool = False


class RAGAnswerResponse(BaseModel):
    """Final validated RAG answer returned by /api/v1/knowledge/ask and agent tool."""

    answer: str
    confidence: Literal["low", "medium", "high"]
    sources: list[SourceCitation] = Field(default_factory=list)
    insufficient_context: bool = False


class KnowledgeAskRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    question: str = Field(..., min_length=1, max_length=2000)
    document_ids: list[str] | None = None
    document_type: str | None = None
    conversation_id: str | None = Field(default=None, max_length=36)
    top_k: int = Field(default=5, ge=1, le=20)


class KnowledgeChatSource(BaseModel):
    """Citation schema matching /api/v1/knowledge/chat contract."""

    document_id: str
    filename: str
    chunk_id: str
    page_number: int | None = None
    relevance_score: float = Field(..., ge=0.0, le=1.0)
    supporting_excerpt: str


class KnowledgeChatRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    question: str = Field(..., min_length=1, max_length=2000)
    document_ids: list[str] = Field(default_factory=list)


class KnowledgeChatResponse(BaseModel):
    """Grounded answer response matching /api/v1/knowledge/chat contract."""

    answer: str
    has_sufficient_context: bool
    sources: list[KnowledgeChatSource] = Field(default_factory=list)
    limitations: list[str] = Field(default_factory=list)
