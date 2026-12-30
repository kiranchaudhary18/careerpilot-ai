"""Centralized factory and singleton lifecycle management for LLM providers."""

import threading

from app.ai.providers.base import BaseLLMProvider
from app.ai.providers.groq_provider import GroqConfig, GroqProvider
from app.core.config import get_settings

DEFAULT_GROQ_MODEL = "openai/gpt-oss-120b"

_lock = threading.Lock()
_cached_provider: BaseLLMProvider | None = None
_cached_signature: tuple | None = None


def build_groq_config() -> GroqConfig:
    """Construct immutable GroqConfig from central Pydantic Settings."""
    settings = get_settings()
    model = (settings.groq_model or "").strip() or DEFAULT_GROQ_MODEL
    return GroqConfig(
        api_key=settings.groq_api_key,
        model_name=model,
        temperature=settings.groq_temperature,
        max_tokens=settings.groq_max_tokens,
        timeout_seconds=settings.groq_timeout,
        max_retries=settings.groq_max_retries,
    )


def get_llm_provider() -> BaseLLMProvider:
    """Return a shared, lazily initialized LLM provider instance.

    Rebuilds automatically only when relevant configuration values change
    (e.g., during tests using monkeypatch/env overrides).
    """
    global _cached_provider, _cached_signature

    settings = get_settings()
    provider_name = (settings.llm_provider or "groq").strip().lower()
    if provider_name != "groq":
        raise ValueError(
            f"Unsupported LLM_PROVIDER '{provider_name}'. Currently supported: 'groq'."
        )

    cfg = build_groq_config()
    signature = (
        provider_name,
        cfg.api_key,
        cfg.model_name,
        cfg.temperature,
        cfg.max_tokens,
        cfg.timeout_seconds,
        cfg.max_retries,
    )

    with _lock:
        if _cached_provider is None or _cached_signature != signature:
            _cached_provider = GroqProvider(config=cfg)
            _cached_signature = signature
        return _cached_provider


def reset_provider_cache() -> None:
    """Clear the cached singleton provider (useful for tests or rotation)."""
    global _cached_provider, _cached_signature
    with _lock:
        _cached_provider = None
        _cached_signature = None
