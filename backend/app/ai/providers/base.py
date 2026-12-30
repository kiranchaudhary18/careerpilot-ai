"""Abstract base class and normalized data types for centralized LLM providers."""

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any, TypeVar

from langchain_core.messages import BaseMessage
from pydantic import BaseModel

from app.ai.utils.token_counter import TokenUsage

SchemaT = TypeVar("SchemaT", bound=BaseModel)


@dataclass(frozen=True)
class ProviderToolCall:
    """Normalized tool/function call emitted by an LLM provider."""

    id: str
    name: str
    args: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class ProviderAgentTurn:
    """Normalized single turn from an agentic tool-calling model."""

    text: str = ""
    tool_calls: list[ProviderToolCall] = field(default_factory=list)
    usage: TokenUsage = field(default_factory=lambda: TokenUsage(input_tokens=None, output_tokens=None))


@dataclass(frozen=True)
class LLMTextResult:
    """Normalized plain-text completion paired with usage metadata."""

    text: str
    model_name: str
    provider_name: str
    usage: TokenUsage


@dataclass(frozen=True)
class ProviderHealthSnapshot:
    """Safe, secret-free readiness snapshot for an LLM provider."""

    provider_name: str
    configured: bool
    model_name: str
    connection_status: str
    last_success_at: str | None = None
    last_request_status: str | None = None


class BaseLLMProvider(ABC):
    """Common interface implemented by CareerPilot AI LLM providers."""

    @property
    @abstractmethod
    def provider_name(self) -> str:
        """Short identifier such as 'groq' or 'gemini'."""

    @property
    @abstractmethod
    def model_name(self) -> str:
        """Active model ID configured for this provider."""

    @property
    @abstractmethod
    def is_configured(self) -> bool:
        """Return True when non-placeholder credentials are present."""

    @abstractmethod
    def generate_text(
        self,
        *,
        system_instruction: str,
        prompt: str,
    ) -> LLMTextResult:
        """Generate a plain-text completion."""

    @abstractmethod
    def generate_structured(
        self,
        *,
        system_instruction: str,
        prompt: str,
        response_schema: type[SchemaT],
    ) -> tuple[SchemaT, TokenUsage]:
        """Generate strictly validated JSON matching `response_schema`."""

    @abstractmethod
    def invoke_with_tools(
        self,
        *,
        system_instruction: str,
        messages: list[BaseMessage],
        tools: list[Any],
    ) -> ProviderAgentTurn:
        """Execute a tool-calling turn using normalized LangChain messages."""

    @abstractmethod
    def health_check(self) -> ProviderHealthSnapshot:
        """Return safe configuration/status metadata without calling the LLM API."""
