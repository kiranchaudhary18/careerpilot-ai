"""Legacy Google GenAI SDK wrapper retained for optional fallback/compatibility.

Primary LLM generation in CareerPilot AI now routes through `app.ai.providers.GroqProvider`
(via `get_llm_provider()`). Embeddings continue to use `app.ai.services.embedding_service`.
"""

import logging
import random
import time
from typing import TypeVar

from pydantic import BaseModel

from app.ai.config import (
    AIConfig,
    INITIAL_RETRY_BACKOFF_SECONDS,
    MAX_RETRY_ATTEMPTS,
    MAX_RETRY_BACKOFF_SECONDS,
    get_ai_config,
)
from app.ai.utils.response_validator import parse_and_validate_json
from app.ai.utils.token_counter import TokenUsage, extract_usage_from_response
from app.core.exceptions import (
    AIServiceError,
    AIServiceUnavailableError,
    GatewayTimeoutError,
    RateLimitExceededError,
)
from app.core.observability import get_request_id, metrics

logger = logging.getLogger(__name__)

SchemaT = TypeVar("SchemaT", bound=BaseModel)


class GeminiClient:
    """Thin, testable client around the official `google-genai` SDK."""

    def __init__(self, config: AIConfig | None = None) -> None:
        self._config = config or get_ai_config()
        self._sdk_client = None

    @property
    def model_name(self) -> str:
        return self._config.model_name

    def _ensure_sdk_client(self):
        """Lazily initialize the official google-genai Client when credentials exist."""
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

    def generate_structured(
        self,
        *,
        system_instruction: str,
        prompt: str,
        response_schema: type[SchemaT],
    ) -> tuple[SchemaT, TokenUsage]:
        """Call Gemini requesting strict JSON matching `response_schema`.

        Retries transient failures (429 / 5xx / temporary network errors) with
        limited exponential backoff. Permanent auth/configuration errors fail immediately.
        Never logs user prompt contents or API keys.
        """
        from google.genai import errors as genai_errors
        from google.genai import types

        client = self._ensure_sdk_client()
        gen_config = types.GenerateContentConfig(
            system_instruction=system_instruction,
            temperature=self._config.temperature,
            max_output_tokens=self._config.max_output_tokens,
            response_mime_type="application/json",
            response_schema=response_schema,
        )

        last_exc: Exception | None = None
        for attempt in range(1, MAX_RETRY_ATTEMPTS + 1):
            try:
                response = client.models.generate_content(
                    model=self._config.model_name,
                    contents=prompt,
                    config=gen_config,
                )
                usage = extract_usage_from_response(response)
                validated = parse_and_validate_json(
                    getattr(response, "text", None),
                    response_schema,
                )
                metrics.record_gemini_call(
                    success=True,
                    input_tokens=usage.input_tokens or 0,
                    output_tokens=usage.output_tokens or 0,
                )
                return validated, usage

            except AIServiceError:
                metrics.record_gemini_call(success=False)
                raise
            except genai_errors.APIError as exc:
                status_code = getattr(exc, "code", None)
                last_exc = exc

                # Permanent authentication / authorization / invalid argument errors: DO NOT retry.
                if status_code in {400, 401, 403, 404}:
                    metrics.record_gemini_call(success=False)
                    logger.warning(
                        "Gemini permanent API error (req_id=%s, status=%s, model=%s)",
                        get_request_id(),
                        status_code,
                        self._config.model_name,
                    )
                    if status_code in {401, 403}:
                        raise AIServiceError(
                            "Gemini API authentication failed. Verify GEMINI_API_KEY configuration.",
                            status_code=502,
                        ) from exc
                    raise AIServiceError(
                        "AI request was rejected by the provider configuration.",
                        status_code=502,
                    ) from exc

                # Transient rate-limit or server errors: exponential backoff + bounded jitter.
                if status_code in {429, 500, 502, 503, 504}:
                    if attempt < MAX_RETRY_ATTEMPTS:
                        base_delay = min(
                            INITIAL_RETRY_BACKOFF_SECONDS * (2 ** (attempt - 1)),
                            MAX_RETRY_BACKOFF_SECONDS,
                        )
                        delay = base_delay + random.uniform(0.0, base_delay * 0.25)
                        logger.warning(
                            "Gemini transient error (req_id=%s, status=%s, attempt=%s/%s); retrying in %.2fs",
                            get_request_id(),
                            status_code,
                            attempt,
                            MAX_RETRY_ATTEMPTS,
                            delay,
                        )
                        time.sleep(delay)
                        continue
                    metrics.record_gemini_call(success=False)
                    if status_code == 429:
                        raise RateLimitExceededError() from exc
                    if status_code == 504:
                        raise GatewayTimeoutError() from exc
                    raise AIServiceUnavailableError(
                        "Gemini AI service is temporarily unavailable."
                    ) from exc

                metrics.record_gemini_call(success=False)
                raise AIServiceError("Upstream AI provider error") from exc

            except TimeoutError as exc:
                last_exc = exc
                if attempt < MAX_RETRY_ATTEMPTS:
                    base_delay = min(
                        INITIAL_RETRY_BACKOFF_SECONDS * (2 ** (attempt - 1)),
                        MAX_RETRY_BACKOFF_SECONDS,
                    )
                    time.sleep(base_delay + random.uniform(0.0, base_delay * 0.25))
                    continue
                metrics.record_gemini_call(success=False)
                raise GatewayTimeoutError() from exc

            except Exception as exc:  # pragma: no cover - defensive fallback
                metrics.record_gemini_call(success=False)
                logger.warning(
                    "Unexpected Gemini client failure (req_id=%s, type=%s)",
                    get_request_id(),
                    type(exc).__name__,
                )
                raise AIServiceError("Failed to communicate with AI service") from exc

        raise AIServiceUnavailableError(
            "AI service failed after multiple retry attempts"
        ) from last_exc
