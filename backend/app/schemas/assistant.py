"""Pydantic schemas for the Agentic AI Career Assistant APIs."""

from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class AssistantChatRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    conversation_id: str | None = Field(default=None, max_length=36)
    message: str = Field(..., min_length=1, max_length=4000)


class ToolExecutionSummary(BaseModel):
    tool_name: str
    status: str


class AssistantChatResponse(BaseModel):
    conversation_id: str
    response: str
    tools_used: list[ToolExecutionSummary] = Field(default_factory=list)
    iteration_count: int


class ConversationMessageResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    role: str
    content: str
    tool_name: str | None = None
    created_at: datetime


class ConversationSummaryResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    title: str
    created_at: datetime
    updated_at: datetime


class PaginatedConversationsResponse(BaseModel):
    items: list[ConversationSummaryResponse]
    total: int
    page: int
    page_size: int


class ConversationDetailResponse(BaseModel):
    conversation: ConversationSummaryResponse
    messages: list[ConversationMessageResponse]
    total_messages: int
    page: int
    page_size: int


class CareerContextUpdateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    target_role: str | None = Field(default=None, max_length=200)
    career_interests: list[str] | None = None
    preferred_location: str | None = Field(default=None, max_length=200)
    preferred_employment_type: str | None = Field(default=None, max_length=60)
    learning_goals: list[str] | None = None
    experience_level: str | None = Field(default=None, max_length=60)


class CareerContextResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    target_role: str | None = None
    career_interests: list[str] = Field(default_factory=list)
    preferred_location: str | None = None
    preferred_employment_type: str | None = None
    learning_goals: list[str] = Field(default_factory=list)
    experience_level: str | None = None
    updated_at: datetime


class AssistantHealthResponse(BaseModel):
    status: str
    agent_framework: str
    provider_name: str = "groq"
    model_name: str
    prompt_version: str
    registered_tools: list[str]
    groq_configured: bool = False
    gemini_configured: bool
    max_iterations: int
