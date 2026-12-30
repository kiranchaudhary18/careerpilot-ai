"""LangGraph nodes and Gemini native function-calling adapter for CareerPilot AI."""

import json
import logging
from concurrent.futures import ThreadPoolExecutor, TimeoutError as FutureTimeoutError
from dataclasses import dataclass, field
from typing import Any, Protocol

from langchain_core.messages import AIMessage, BaseMessage, HumanMessage, ToolMessage
from pydantic import ValidationError

from app.ai.agents.prompts import (
    CAREER_AGENT_SYSTEM_PROMPT,
    build_agent_context_block,
)
from app.ai.agents.state import CareerAgentState
from app.ai.agents.tools import ToolContext, ToolDefinition
from app.ai.agents.tools.career_intelligence_tools import (
    ASSESS_CAREER_READINESS_TOOL,
    COMPARE_CAREER_PATHS_TOOL,
    GENERATE_WEEKLY_CAREER_REVIEW_TOOL,
    GET_PERSONALIZED_CAREER_RECOMMENDATIONS_TOOL,
    GET_PROACTIVE_CAREER_RECOMMENDATIONS_TOOL,
    GET_UNIFIED_CAREER_PROFILE_TOOL,
    MANAGE_CAREER_MILESTONES_TOOL,
)
from app.ai.agents.tools.career_profile_tool import GET_CAREER_PROFILE_TOOL
from app.ai.agents.tools.career_roadmap_tools import (
    ANALYZE_CAREER_PROGRESS_TOOL,
    CREATE_CAREER_GOAL_TOOL,
    GET_DAILY_LEARNING_PLAN_TOOL,
    GET_LEARNING_RECOMMENDATIONS_TOOL,
    RECOMMEND_CAREER_PROJECTS_TOOL,
    UPDATE_LEARNING_PROGRESS_TOOL,
)
from app.ai.agents.tools.interview_tool import GENERATE_INTERVIEW_QUESTIONS_TOOL
from app.ai.agents.tools.job_search_tool import SEARCH_MATCHING_JOBS_TOOL
from app.ai.agents.tools.mock_interview_tool import (
    EVALUATE_CODING_ANSWER_TOOL,
    EVALUATE_INTERVIEW_ANSWER_TOOL,
    GENERATE_FOLLOW_UP_QUESTION_TOOL,
    GENERATE_INTERVIEW_REPORT_TOOL,
    START_MOCK_INTERVIEW_TOOL,
)
from app.ai.agents.tools.rag_tool import (
    QUERY_USER_KNOWLEDGE_TOOL,
    SEARCH_KNOWLEDGE_BASE_TOOL,
)
from app.ai.agents.tools.resume_improvement_tool import (
    COMPARE_RESUME_VERSIONS_TOOL,
    GENERATE_COVER_LETTER_TOOL,
    GENERATE_RESUME_SUMMARY_TOOL,
    IMPROVE_RESUME_SECTION_TOOL,
    TAILOR_RESUME_FOR_JOB_TOOL,
)
from app.ai.agents.tools.resume_tool import ANALYZE_RESUME_TOOL
from app.ai.agents.tools.roadmap_tool import GENERATE_CAREER_ROADMAP_TOOL
from app.ai.agents.tools.skill_gap_tool import ANALYZE_SKILL_GAPS_TOOL
from app.ai.config import get_ai_config
from app.ai.providers import BaseLLMProvider, get_llm_provider
from app.core.config import get_settings
from app.core.exceptions import (
    AIServiceError,
    AIServiceUnavailableError,
    AppException,
)

logger = logging.getLogger(__name__)

ALL_AGENT_TOOLS: list[ToolDefinition] = [
    GET_CAREER_PROFILE_TOOL,
    ANALYZE_RESUME_TOOL,
    SEARCH_MATCHING_JOBS_TOOL,
    ANALYZE_SKILL_GAPS_TOOL,
    GENERATE_CAREER_ROADMAP_TOOL,
    GENERATE_INTERVIEW_QUESTIONS_TOOL,
    QUERY_USER_KNOWLEDGE_TOOL,
    SEARCH_KNOWLEDGE_BASE_TOOL,
    IMPROVE_RESUME_SECTION_TOOL,
    GENERATE_RESUME_SUMMARY_TOOL,
    TAILOR_RESUME_FOR_JOB_TOOL,
    GENERATE_COVER_LETTER_TOOL,
    COMPARE_RESUME_VERSIONS_TOOL,
    START_MOCK_INTERVIEW_TOOL,
    EVALUATE_INTERVIEW_ANSWER_TOOL,
    GENERATE_FOLLOW_UP_QUESTION_TOOL,
    EVALUATE_CODING_ANSWER_TOOL,
    GENERATE_INTERVIEW_REPORT_TOOL,
    CREATE_CAREER_GOAL_TOOL,
    GET_LEARNING_RECOMMENDATIONS_TOOL,
    GET_DAILY_LEARNING_PLAN_TOOL,
    UPDATE_LEARNING_PROGRESS_TOOL,
    ANALYZE_CAREER_PROGRESS_TOOL,
    RECOMMEND_CAREER_PROJECTS_TOOL,
    GET_UNIFIED_CAREER_PROFILE_TOOL,
    ASSESS_CAREER_READINESS_TOOL,
    GET_PERSONALIZED_CAREER_RECOMMENDATIONS_TOOL,
    COMPARE_CAREER_PATHS_TOOL,
    GENERATE_WEEKLY_CAREER_REVIEW_TOOL,
    MANAGE_CAREER_MILESTONES_TOOL,
    GET_PROACTIVE_CAREER_RECOMMENDATIONS_TOOL,
]

TOOL_REGISTRY: dict[str, ToolDefinition] = {tool.name: tool for tool in ALL_AGENT_TOOLS}


@dataclass(frozen=True)
class AgentToolCall:
    id: str
    name: str
    args: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class AgentModelTurn:
    """Normalized turn result from Gemini (either tool calls or final text)."""

    text: str = ""
    tool_calls: list[AgentToolCall] = field(default_factory=list)


class AgentLLMClient(Protocol):
    """Protocol allowing real Gemini function calling and deterministic mocks in tests."""

    def invoke(
        self,
        *,
        system_instruction: str,
        messages: list[BaseMessage],
        tools: list[ToolDefinition],
    ) -> AgentModelTurn: ...


class GroqAgentLLMClient:
    """Default LangGraph adapter delegating tool calling to the centralized GroqProvider."""

    def __init__(self, provider: BaseLLMProvider | None = None) -> None:
        self._provider = provider

    def invoke(
        self,
        *,
        system_instruction: str,
        messages: list[BaseMessage],
        tools: list[ToolDefinition],
    ) -> AgentModelTurn:
        provider = self._provider or get_llm_provider()
        turn = provider.invoke_with_tools(
            system_instruction=system_instruction,
            messages=messages,
            tools=tools,
        )
        return AgentModelTurn(
            text=turn.text,
            tool_calls=[
                AgentToolCall(id=tc.id, name=tc.name, args=tc.args)
                for tc in turn.tool_calls
            ],
        )


class GeminiAgentLLMClient:
    """Legacy Google GenAI SDK adapter kept for optional fallback/compatibility."""

    def __init__(self) -> None:
        self._config = get_ai_config()
        self._sdk_client = None

    def _ensure_client(self):
        if not self._config.is_configured:
            raise AIServiceUnavailableError(
                "Gemini API key is not configured. Set GEMINI_API_KEY in backend/.env."
            )
        if self._sdk_client is None:
            from google import genai
            from google.genai import types

            self._sdk_client = genai.Client(
                api_key=self._config.api_key,
                http_options=types.HttpOptions(
                    timeout=self._config.timeout_seconds * 1000
                ),
            )
        return self._sdk_client

    def invoke(
        self,
        *,
        system_instruction: str,
        messages: list[BaseMessage],
        tools: list[ToolDefinition],
    ) -> AgentModelTurn:
        from google.genai import errors as genai_errors
        from google.genai import types

        client = self._ensure_client()

        func_declarations = [
            types.FunctionDeclaration(
                name=t.name,
                description=t.description,
                parameters=t.parameters_json_schema,
            )
            for t in tools
        ]
        contents: list[types.Content] = []
        for msg in messages:
            if isinstance(msg, HumanMessage):
                contents.append(
                    types.Content(
                        role="user",
                        parts=[types.Part.from_text(text=str(msg.content))],
                    )
                )
            elif isinstance(msg, AIMessage):
                parts = []
                if msg.content:
                    parts.append(types.Part.from_text(text=str(msg.content)))
                for tc in getattr(msg, "tool_calls", []) or []:
                    parts.append(
                        types.Part.from_function_call(
                            name=tc["name"],
                            args=tc.get("args") or {},
                        )
                    )
                if parts:
                    contents.append(types.Content(role="model", parts=parts))
            elif isinstance(msg, ToolMessage):
                try:
                    parsed = json.loads(str(msg.content))
                    payload = parsed if isinstance(parsed, dict) else {"result": parsed}
                except json.JSONDecodeError:
                    payload = {"result": str(msg.content)}
                contents.append(
                    types.Content(
                        role="user",
                        parts=[
                            types.Part.from_function_response(
                                name=msg.name or "tool",
                                response=payload,
                            )
                        ],
                    )
                )

        gen_config = types.GenerateContentConfig(
            system_instruction=system_instruction,
            temperature=self._config.temperature,
            max_output_tokens=self._config.max_output_tokens,
            tools=[types.Tool(function_declarations=func_declarations)],
        )

        try:
            response = client.models.generate_content(
                model=self._config.model_name,
                contents=contents,
                config=gen_config,
            )
        except genai_errors.APIError as exc:
            logger.warning("Gemini agent call failed (status=%s)", getattr(exc, "code", None))
            raise AIServiceError("AI assistant failed to generate a response") from exc

        tool_calls: list[AgentToolCall] = []
        raw_calls = getattr(response, "function_calls", None) or []
        for idx, fc in enumerate(raw_calls, start=1):
            fc_name = getattr(fc, "name", "")
            fc_args = dict(getattr(fc, "args", None) or {})
            if fc_name:
                tool_calls.append(
                    AgentToolCall(id=f"call-{len(messages)}-{idx}", name=fc_name, args=fc_args)
                )

        text = ""
        if not tool_calls:
            text = (getattr(response, "text", None) or "").strip()

        return AgentModelTurn(text=text, tool_calls=tool_calls)


def make_agent_node(llm_client: AgentLLMClient):
    """Create the LangGraph reasoning/tool-selection node."""

    def agent_node(state: CareerAgentState) -> dict[str, Any]:
        context_block = build_agent_context_block(state.get("retrieved_context") or {})
        system_prompt = (
            f"{CAREER_AGENT_SYSTEM_PROMPT}\n\n{context_block}".strip()
            if context_block
            else CAREER_AGENT_SYSTEM_PROMPT
        )

        try:
            turn = llm_client.invoke(
                system_instruction=system_prompt,
                messages=list(state["messages"]),
                tools=ALL_AGENT_TOOLS,
            )
        except AppException as exc:
            return {
                "error_status": exc.message,
                "final_response": (
                    "I could not complete that request right now: "
                    f"{exc.message}"
                ),
            }

        if turn.tool_calls:
            ai_msg = AIMessage(
                content=turn.text or "",
                tool_calls=[
                    {"id": tc.id, "name": tc.name, "args": tc.args}
                    for tc in turn.tool_calls
                ],
            )
            return {
                "messages": [ai_msg],
                "selected_tools": [
                    {"id": tc.id, "name": tc.name, "args": tc.args}
                    for tc in turn.tool_calls
                ],
            }

        reply = (
            turn.text
            or "I am ready to help with your resume, job matches, skill gaps, roadmap, or interview prep. What would you like to focus on?"
        )
        return {
            "messages": [AIMessage(content=reply)],
            "selected_tools": [],
            "final_response": reply,
        }

    return agent_node


def make_tool_node(tool_ctx: ToolContext):
    """Create the LangGraph tool execution node with validation, dedup, and timeouts."""

    def tool_node(state: CareerAgentState) -> dict[str, Any]:
        timeout_sec = get_settings().agent_tool_timeout_seconds
        pending_calls = state.get("selected_tools") or []
        prior_results = list(state.get("tool_results") or [])
        seen_signatures = {
            (r.get("tool_name"), json.dumps(r.get("args", {}), sort_keys=True))
            for r in prior_results
        }

        new_messages: list[ToolMessage] = []
        new_results: list[dict[str, Any]] = []

        for call in pending_calls:
            tool_name = call.get("name", "")
            raw_args = call.get("args") or {}
            call_id = call.get("id") or f"call-{tool_name}"
            signature = (tool_name, json.dumps(raw_args, sort_keys=True))

            tool_def = TOOL_REGISTRY.get(tool_name)
            if tool_def is None:
                payload = {"error": f"Unknown or disallowed tool: {tool_name}"}
                status = "error"
            elif signature in seen_signatures:
                payload = {"notice": "Duplicate tool call skipped; reuse prior result."}
                status = "deduplicated"
            else:
                try:
                    validated_args = tool_def.args_schema.model_validate(raw_args)
                    with ThreadPoolExecutor(max_workers=1) as pool:
                        future = pool.submit(tool_def.handler, tool_ctx, validated_args)
                        payload = future.result(timeout=timeout_sec)
                    status = "success"
                    seen_signatures.add(signature)
                except ValidationError as exc:
                    payload = {
                        "error": f"Invalid arguments for {tool_name}: {exc.error_count()} validation issue(s)"
                    }
                    status = "validation_error"
                except FutureTimeoutError:
                    payload = {"error": f"Tool {tool_name} timed out after {timeout_sec}s"}
                    status = "timeout"
                except AppException as exc:
                    payload = {"error": exc.message}
                    status = "error"
                except Exception as exc:  # pragma: no cover - defensive guard
                    logger.warning("Tool %s unexpected failure (type=%s)", tool_name, type(exc).__name__)
                    payload = {"error": f"Tool {tool_name} failed to execute"}
                    status = "error"

            logger.info("Agent tool executed: tool=%s status=%s", tool_name, status)
            new_results.append(
                {
                    "tool_name": tool_name,
                    "args": raw_args,
                    "status": status,
                    "output": payload,
                }
            )
            new_messages.append(
                ToolMessage(
                    content=json.dumps(payload, default=str),
                    name=tool_name,
                    tool_call_id=call_id,
                )
            )

        return {
            "messages": new_messages,
            "tool_results": prior_results + new_results,
            "selected_tools": [],
            "iteration_count": state.get("iteration_count", 0) + 1,
        }

    return tool_node


def response_node(state: CareerAgentState) -> dict[str, Any]:
    """Finalize the user-facing response safely without exposing internal reasoning."""
    final_text = (state.get("final_response") or "").strip()
    if not final_text:
        if state.get("iteration_count", 0) >= state.get("max_iterations", 5):
            final_text = (
                "I reached the maximum tool execution steps for this turn. "
                "Please narrow your request or confirm the specific resume or job ID you want analyzed."
            )
        else:
            final_text = (
                "I finished processing your request. Please let me know if you need more detail."
            )
    return {"final_response": final_text}


def route_after_agent(state: CareerAgentState) -> str:
    """Conditional edge preventing infinite loops and routing tool calls."""
    if state.get("error_status"):
        return "respond"
    if state.get("selected_tools"):
        if state.get("iteration_count", 0) >= state.get("max_iterations", 5):
            return "respond"
        return "tools"
    return "respond"
