"""Persistent conversation memory and explicit long-term career context helpers."""

from langchain_core.messages import AIMessage, BaseMessage, HumanMessage
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.exceptions import NotFoundError
from app.models.conversation import CareerContext, Conversation, ConversationMessage
from app.models.user import User


def create_conversation(db: Session, user: User, title: str = "New conversation") -> Conversation:
    conv = Conversation(user_id=user.id, title=title[:200])
    db.add(conv)
    db.commit()
    db.refresh(conv)
    return conv


def get_user_conversation(db: Session, user: User, conversation_id: str) -> Conversation:
    stmt = select(Conversation).where(
        Conversation.id == conversation_id,
        Conversation.user_id == user.id,
    )
    conv = db.execute(stmt).scalar_one_or_none()
    if conv is None:
        raise NotFoundError("Conversation not found")
    return conv


def list_user_conversations(
    db: Session,
    user: User,
    *,
    page: int = 1,
    page_size: int = 20,
) -> tuple[list[Conversation], int]:
    stmt = (
        select(Conversation)
        .where(Conversation.user_id == user.id)
        .order_by(Conversation.updated_at.desc())
    )
    all_rows = list(db.execute(stmt).scalars().all())
    total = len(all_rows)
    start = (page - 1) * page_size
    return all_rows[start : start + page_size], total


def save_conversation_message(
    db: Session,
    conversation: Conversation,
    *,
    role: str,
    content: str,
    tool_name: str | None = None,
    tool_metadata: dict | None = None,
) -> ConversationMessage:
    msg = ConversationMessage(
        conversation_id=conversation.id,
        role=role,
        content=content,
        tool_name=tool_name,
        tool_metadata=tool_metadata,
    )
    db.add(msg)
    # Touch conversation updated_at ordering
    if conversation.title == "New conversation" and role == "user" and content.strip():
        conversation.title = content.strip()[:80]
        db.add(conversation)
    db.commit()
    db.refresh(msg)
    return msg


def load_recent_messages(
    db: Session,
    conversation_id: str,
    *,
    max_messages: int | None = None,
) -> list[ConversationMessage]:
    """Load bounded recent history to prevent exceeding LLM context windows."""
    limit = max_messages or get_settings().agent_max_history_messages
    stmt = (
        select(ConversationMessage)
        .where(
            ConversationMessage.conversation_id == conversation_id,
            ConversationMessage.role.in_(["user", "assistant"]),
        )
        .order_by(ConversationMessage.created_at.desc())
        .limit(limit)
    )
    rows = list(db.execute(stmt).scalars().all())
    rows.reverse()
    return rows


def to_langchain_messages(rows: list[ConversationMessage]) -> list[BaseMessage]:
    messages: list[BaseMessage] = []
    for row in rows:
        if row.role == "user":
            messages.append(HumanMessage(content=row.content))
        elif row.role == "assistant":
            messages.append(AIMessage(content=row.content))
    return messages


def list_conversation_messages_paginated(
    db: Session,
    user: User,
    conversation_id: str,
    *,
    page: int = 1,
    page_size: int = 50,
) -> tuple[Conversation, list[ConversationMessage], int]:
    conv = get_user_conversation(db, user, conversation_id)
    stmt = (
        select(ConversationMessage)
        .where(ConversationMessage.conversation_id == conv.id)
        .order_by(ConversationMessage.created_at.asc())
    )
    all_rows = list(db.execute(stmt).scalars().all())
    total = len(all_rows)
    start = (page - 1) * page_size
    return conv, all_rows[start : start + page_size], total


def clear_conversation_messages(db: Session, user: User, conversation_id: str) -> None:
    conv = get_user_conversation(db, user, conversation_id)
    db.execute(delete(ConversationMessage).where(ConversationMessage.conversation_id == conv.id))
    db.commit()


def delete_conversation(db: Session, user: User, conversation_id: str) -> None:
    conv = get_user_conversation(db, user, conversation_id)
    db.delete(conv)
    db.commit()


def get_or_create_career_context(db: Session, user: User) -> CareerContext:
    stmt = select(CareerContext).where(CareerContext.user_id == user.id)
    ctx = db.execute(stmt).scalar_one_or_none()
    if ctx is None:
        ctx = CareerContext(user_id=user.id)
        db.add(ctx)
        db.commit()
        db.refresh(ctx)
    return ctx


def serialize_career_context(ctx: CareerContext) -> dict:
    return {
        "target_role": ctx.target_role,
        "career_interests": list(ctx.career_interests or []),
        "preferred_location": ctx.preferred_location,
        "preferred_employment_type": ctx.preferred_employment_type,
        "learning_goals": list(ctx.learning_goals or []),
        "experience_level": ctx.experience_level,
    }
