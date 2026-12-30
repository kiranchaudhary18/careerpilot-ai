"""Provider-agnostic LLM exceptions built on CareerPilot AI domain exceptions."""

from app.core.exceptions import (
    AIServiceError,
    AIServiceUnavailableError,
    GatewayTimeoutError,
    RateLimitExceededError,
)


class ProviderConfigurationError(AIServiceUnavailableError):
    """Raised when the selected LLM provider is missing required configuration."""


class ProviderAuthenticationError(AIServiceError):
    """Raised when the upstream LLM provider rejects credentials (HTTP 401/403)."""

    def __init__(self, message: str = "LLM provider authentication failed."):
        super().__init__(message=message, status_code=502)


class MalformedStructuredOutputError(AIServiceError):
    """Raised when an LLM fails to produce schema-valid JSON after bounded retries."""

    def __init__(
        self,
        message: str = "AI provider returned malformed or invalid structured output.",
    ):
        super().__init__(message=message, status_code=502)


__all__ = [
    "AIServiceError",
    "AIServiceUnavailableError",
    "GatewayTimeoutError",
    "MalformedStructuredOutputError",
    "ProviderAuthenticationError",
    "ProviderConfigurationError",
    "RateLimitExceededError",
]
