"""Service orchestrating persistent memory, LangGraph execution, and SSE streaming."""

import json
from collections.abc import Generator
from typing import Any

from sqlalchemy.orm import Session

from app.ai.agents.career_agent import CareerAgent, CareerAgentRunResult
from app.ai.agents.memory import (
    create_conversation,
    get_or_create_career_context,
    get_user_conversation,
    load_recent_messages,
    save_conversation_message,
    to_langchain_messages,
)
from app.ai.agents.nodes import AgentLLMClient
from app.models.conversation import CareerContext, Conversation
from app.models.user import User
from app.schemas.assistant import CareerContextUpdateRequest


def handle_assistant_chat(
    db: Session,
    user: User,
    *,
    message: str,
    conversation_id: str | None = None,
    llm_client: AgentLLMClient | None = None,
    gemini_client: Any = None,
) -> tuple[Conversation, CareerAgentRunResult]:
    """Create/load conversation, execute LangGraph workflow, and persist messages."""
    if conversation_id:
        conversation = get_user_conversation(db, user, conversation_id)
    else:
        conversation = create_conversation(db, user, title="New conversation")

    # Load bounded context window prior to saving the new user message.
    recent_rows = load_recent_messages(db, conversation.id)
    history = to_langchain_messages(recent_rows)

    save_conversation_message(db, conversation, role="user", content=message.strip())

    agent = CareerAgent(
        db=db,
        user=user,
        llm_client=llm_client,
        gemini_client=gemini_client,
    )
    run_result = agent.run(
        conversation_id=conversation.id,
        user_query=message.strip(),
        history_messages=history,
    )

    for tr in run_result.tool_results:
        save_conversation_message(
            db,
            conversation,
            role="tool",
            content=f"Executed {tr['tool_name']} ({tr['status']})",
            tool_name=tr["tool_name"],
            tool_metadata={"status": tr["status"]},
        )

    save_conversation_message(
        db,
        conversation,
        role="assistant",
        content=run_result.final_response,
    )
    return conversation, run_result


def stream_assistant_chat(
    db: Session,
    user: User,
    *,
    message: str,
    conversation_id: str | None = None,
    llm_client: AgentLLMClient | None = None,
    gemini_client: Any = None,
) -> Generator[str, None, None]:
    """Emit safe Server-Sent Events (progress + user-facing response chunks only).

    Never exposes hidden chain-of-thought or internal prompts.
    """
    yield f"data: {json.dumps({'event': 'status', 'message': 'Processing request'})}\n\n"
    try:
        conversation, result = handle_assistant_chat(
            db,
            user,
            message=message,
            conversation_id=conversation_id,
            llm_client=llm_client,
            gemini_client=gemini_client,
        )
    except Exception as exc:
        yield f"data: {json.dumps({'event': 'error', 'message': str(getattr(exc, 'message', 'Request failed'))})}\n\n"
        return

    for tr in result.tool_results:
        yield f"data: {json.dumps({'event': 'tool', 'tool_name': tr['tool_name'], 'status': tr['status']})}\n\n"

    # Stream final user-facing text in clean bounded chunks.
    text = result.final_response
    chunk_size = 80
    for idx in range(0, len(text), chunk_size):
        yield f"data: {json.dumps({'event': 'delta', 'content': text[idx : idx + chunk_size]})}\n\n"

    yield f"data: {json.dumps({'event': 'done', 'conversation_id': conversation.id})}\n\n"


def update_user_career_context(
    db: Session,
    user: User,
    payload: CareerContextUpdateRequest,
) -> CareerContext:
    ctx = get_or_create_career_context(db, user)
    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(ctx, field, value)
    db.add(ctx)
    db.commit()
    db.refresh(ctx)
    return ctx
