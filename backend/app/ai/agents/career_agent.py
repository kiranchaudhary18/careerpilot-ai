"""High-level CareerPilot AI Agent runner orchestrating state, tools, and persistence."""

from dataclasses import dataclass
from typing import Any

from langchain_core.messages import BaseMessage, HumanMessage
from sqlalchemy.orm import Session

from app.ai.agents.graph import build_career_agent_graph
from app.ai.agents.memory import (
    get_or_create_career_context,
    serialize_career_context,
)
from app.ai.agents.nodes import AgentLLMClient, GroqAgentLLMClient
from app.ai.agents.tools import ToolContext
from app.core.config import get_settings
from app.models.user import User


@dataclass(frozen=True)
class CareerAgentRunResult:
    """User-safe execution summary returned by CareerAgent.run()."""

    final_response: str
    tool_results: list[dict[str, Any]]
    iteration_count: int
    error_status: str | None


class CareerAgent:
    """Entry point running the compiled LangGraph career assistant workflow."""

    def __init__(
        self,
        *,
        db: Session,
        user: User,
        llm_client: AgentLLMClient | None = None,
        gemini_client: Any = None,
        provider_client: Any = None,
    ) -> None:
        self._db = db
        self._user = user
        self._llm_client = llm_client or GroqAgentLLMClient()
        injected_structured = provider_client if provider_client is not None else gemini_client
        self._tool_ctx = ToolContext(
            db=db,
            user=user,
            gemini_client=injected_structured,
            llm_client=injected_structured,
        )
        self._graph = build_career_agent_graph(
            llm_client=self._llm_client,
            tool_ctx=self._tool_ctx,
        )

    def run(
        self,
        *,
        conversation_id: str,
        user_query: str,
        history_messages: list[BaseMessage],
    ) -> CareerAgentRunResult:
        settings = get_settings()
        career_ctx = get_or_create_career_context(self._db, self._user)
        retrieved_context = {
            "user_name": self._user.full_name,
            "career_preferences": serialize_career_context(career_ctx),
        }

        initial_state = {
            "user_id": self._user.id,
            "conversation_id": conversation_id,
            "messages": [*history_messages, HumanMessage(content=user_query)],
            "current_user_query": user_query,
            "retrieved_context": retrieved_context,
            "selected_tools": [],
            "tool_results": [],
            "iteration_count": 0,
            "max_iterations": settings.agent_max_iterations,
            "final_response": "",
            "error_status": None,
        }

        final_state = self._graph.invoke(initial_state)
        return CareerAgentRunResult(
            final_response=final_state.get("final_response", ""),
            tool_results=list(final_state.get("tool_results") or []),
            iteration_count=int(final_state.get("iteration_count", 0)),
            error_status=final_state.get("error_status"),
        )
