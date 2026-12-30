"""Agentic AI Career Assistant API endpoints."""

from typing import Annotated

from fastapi import APIRouter, Depends, Query
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session

from app.ai.agents.memory import (
    clear_conversation_messages,
    delete_conversation,
    get_or_create_career_context,
    list_conversation_messages_paginated,
    list_user_conversations,
)
from app.ai.agents.nodes import ALL_AGENT_TOOLS
from app.ai.agents.prompts import CAREER_AGENT_PROMPT_VERSION
from app.ai.config import get_ai_config
from app.api.dependencies.auth import get_current_user
from app.core.config import get_settings
from app.db.session import get_db
from app.models.user import User
from app.schemas.assistant import (
    AssistantChatRequest,
    AssistantChatResponse,
    AssistantHealthResponse,
    CareerContextResponse,
    CareerContextUpdateRequest,
    ConversationDetailResponse,
    ConversationMessageResponse,
    ConversationSummaryResponse,
    PaginatedConversationsResponse,
    ToolExecutionSummary,
)
from app.schemas.auth import MessageResponse
from app.services.assistant_service import (
    handle_assistant_chat,
    stream_assistant_chat,
    update_user_career_context,
)

router = APIRouter(prefix="/assistant", tags=["AI Career Assistant"])


@router.get(
    "/health",
    response_model=AssistantHealthResponse,
    summary="Check LangGraph career assistant health",
)
def assistant_health() -> AssistantHealthResponse:
    """Return agent readiness metadata without exposing secrets or prompts."""
    ai_cfg = get_ai_config()
    settings = get_settings()
    return AssistantHealthResponse(
        status="success",
        agent_framework="LangGraph StateGraph",
        provider_name=ai_cfg.provider_name,
        model_name=ai_cfg.model_name,
        prompt_version=CAREER_AGENT_PROMPT_VERSION,
        registered_tools=[tool.name for tool in ALL_AGENT_TOOLS],
        groq_configured=settings.is_groq_configured,
        gemini_configured=settings.is_gemini_configured,
        max_iterations=settings.agent_max_iterations,
    )


@router.post(
    "/chat",
    response_model=AssistantChatResponse,
    summary="Send a message to the LangGraph Career Assistant",
)
def chat_endpoint(
    payload: AssistantChatRequest,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> AssistantChatResponse:
    """Execute the LangGraph agent workflow and persist conversation memory."""
    conversation, result = handle_assistant_chat(
        db,
        current_user,
        message=payload.message,
        conversation_id=payload.conversation_id,
    )
    return AssistantChatResponse(
        conversation_id=conversation.id,
        response=result.final_response,
        tools_used=[
            ToolExecutionSummary(tool_name=t["tool_name"], status=t["status"])
            for t in result.tool_results
        ],
        iteration_count=result.iteration_count,
    )


@router.post(
    "/chat/stream",
    summary="Stream assistant response using Server-Sent Events (SSE)",
)
def chat_stream_endpoint(
    payload: AssistantChatRequest,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> StreamingResponse:
    """Stream safe status events and final user-facing text chunks via SSE."""
    return StreamingResponse(
        stream_assistant_chat(
            db,
            current_user,
            message=payload.message,
            conversation_id=payload.conversation_id,
        ),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


@router.get(
    "/conversations",
    response_model=PaginatedConversationsResponse,
    summary="List authenticated user's conversations",
)
def list_conversations_endpoint(
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
) -> PaginatedConversationsResponse:
    rows, total = list_user_conversations(db, current_user, page=page, page_size=page_size)
    return PaginatedConversationsResponse(
        items=[ConversationSummaryResponse.model_validate(r) for r in rows],
        total=total,
        page=page,
        page_size=page_size,
    )


@router.get(
    "/conversations/{conversation_id}",
    response_model=ConversationDetailResponse,
    summary="Get conversation details and paginated messages",
)
def get_conversation_endpoint(
    conversation_id: str,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=50, ge=1, le=200),
) -> ConversationDetailResponse:
    conv, messages, total = list_conversation_messages_paginated(
        db, current_user, conversation_id, page=page, page_size=page_size
    )
    return ConversationDetailResponse(
        conversation=ConversationSummaryResponse.model_validate(conv),
        messages=[ConversationMessageResponse.model_validate(m) for m in messages],
        total_messages=total,
        page=page,
        page_size=page_size,
    )


@router.delete(
    "/conversations/{conversation_id}",
    response_model=MessageResponse,
    summary="Delete an owned conversation and its history",
)
def delete_conversation_endpoint(
    conversation_id: str,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> MessageResponse:
    delete_conversation(db, current_user, conversation_id)
    return MessageResponse(status="success", message="Conversation deleted successfully")


@router.post(
    "/conversations/{conversation_id}/clear",
    response_model=MessageResponse,
    summary="Clear messages from an owned conversation",
)
def clear_conversation_endpoint(
    conversation_id: str,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> MessageResponse:
    clear_conversation_messages(db, current_user, conversation_id)
    return MessageResponse(status="success", message="Conversation history cleared")


@router.get(
    "/context",
    response_model=CareerContextResponse,
    summary="Get explicit long-term career context",
)
def get_career_context_endpoint(
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> CareerContextResponse:
    return CareerContextResponse.model_validate(get_or_create_career_context(db, current_user))


@router.patch(
    "/context",
    response_model=CareerContextResponse,
    summary="Update explicit long-term career preferences",
)
def update_career_context_endpoint(
    payload: CareerContextUpdateRequest,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> CareerContextResponse:
    return CareerContextResponse.model_validate(
        update_user_career_context(db, current_user, payload)
    )
