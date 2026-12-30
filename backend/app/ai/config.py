"""AI module configuration and scoring weight constants."""

from dataclasses import dataclass

from app.core.config import get_settings

# Application-defined resume scoring rubric weights (total = 100).
# Note: These are CareerPilot AI evaluation weights, not an official ATS standard.
SCORE_WEIGHTS: dict[str, int] = {
    "skills": 25,
    "experience": 20,
    "projects": 20,
    "education": 10,
    "achievements": 15,
    "clarity": 10,
}

# Retry policy defaults for transient AI provider API failures
MAX_RETRY_ATTEMPTS = 3
INITIAL_RETRY_BACKOFF_SECONDS = 1.0
MAX_RETRY_BACKOFF_SECONDS = 8.0


@dataclass(frozen=True)
class AIConfig:
    """Immutable snapshot of active LLM runtime settings."""

    api_key: str | None
    model_name: str
    temperature: float
    max_output_tokens: int
    timeout_seconds: int
    max_input_chars: int
    max_pdf_pages: int
    provider_name: str = "groq"
    max_retries: int = 3

    @property
    def is_configured(self) -> bool:
        if not self.api_key:
            return False
        cleaned = self.api_key.strip().lower()
        return bool(cleaned) and cleaned not in {
            "your_groq_api_key",
            "replace_with_groq_api_key",
            "gsk_your_key_here",
            "your_gemini_api_key",
        }


def get_ai_config() -> AIConfig:
    """Build AIConfig dynamically from central Pydantic Settings for the active LLM provider."""
    settings = get_settings()
    provider = (settings.llm_provider or "groq").strip().lower()
    if provider == "groq":
        model = (settings.groq_model or "").strip() or "openai/gpt-oss-120b"
        return AIConfig(
            api_key=settings.groq_api_key,
            model_name=model,
            temperature=settings.groq_temperature,
            max_output_tokens=settings.groq_max_tokens,
            timeout_seconds=settings.groq_timeout,
            max_input_chars=settings.max_resume_text_chars,
            max_pdf_pages=settings.max_resume_pdf_pages,
            provider_name="groq",
            max_retries=settings.groq_max_retries,
        )

    model = settings.gemini_model.strip()
    if not model or model == "your_supported_gemini_model":
        model = "gemini-2.5-flash"

    return AIConfig(
        api_key=settings.gemini_api_key,
        model_name=model,
        temperature=settings.gemini_temperature,
        max_output_tokens=settings.gemini_max_output_tokens,
        timeout_seconds=settings.ai_request_timeout,
        max_input_chars=settings.max_resume_text_chars,
        max_pdf_pages=settings.max_resume_pdf_pages,
        provider_name="gemini",
        max_retries=MAX_RETRY_ATTEMPTS,
    )
