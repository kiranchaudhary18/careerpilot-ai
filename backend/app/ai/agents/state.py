"""Strongly typed LangGraph state definition for the CareerPilot AI assistant."""

from typing import Annotated, Any
from typing_extensions import TypedDict

from langchain_core.messages import BaseMessage
from langgraph.graph.message import add_messages


class CareerAgentState(TypedDict):
    """User-scoped state flowing across the LangGraph StateGraph."""

    user_id: str
    conversation_id: str
    messages: Annotated[list[BaseMessage], add_messages]
    current_user_query: str
    retrieved_context: dict[str, Any]
    selected_tools: list[dict[str, Any]]
    tool_results: list[dict[str, Any]]
    iteration_count: int
    max_iterations: int
    final_response: str
    error_status: str | None
