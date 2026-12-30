"""Centralized Groq LLM provider built on the official `groq` Python SDK.

Features:
- Lazy singleton SDK client initialization (never one client per service call).
- Controlled exponential backoff + jitter on transient 429/5xx/timeout failures.
- Safe handling of malformed JSON with bounded Pydantic validation retries.
- Schema conversion from Gemini uppercase JSON types to OpenAI/Groq lowercase types.
- Native multi-tool function calling support.
- Real provider-reported token usage tracking (never fabricated).
- Strict secret/prompt/PII non-logging and <think> reasoning tag stripping.
"""

from dataclasses import dataclass
import json
import logging
import math
import random
import re
import threading
import time
from typing import Any, TypeVar

from langchain_core.messages import AIMessage, BaseMessage, HumanMessage, ToolMessage
from pydantic import BaseModel

from app.ai.providers.base import (
    BaseLLMProvider,
    LLMTextResult,
    ProviderAgentTurn,
    ProviderHealthSnapshot,
    ProviderToolCall,
)
from app.ai.providers.exceptions import (
    AIServiceError,
    AIServiceUnavailableError,
    GatewayTimeoutError,
    MalformedStructuredOutputError,
    ProviderAuthenticationError,
    ProviderConfigurationError,
    RateLimitExceededError,
)
from app.ai.providers.usage_tracker import ProviderUsageTracker, provider_usage_tracker
from app.ai.utils.response_validator import parse_and_validate_json
from app.ai.utils.token_counter import TokenUsage
from app.core.observability import get_request_id, metrics

logger = logging.getLogger(__name__)

SchemaT = TypeVar("SchemaT", bound=BaseModel)

INITIAL_RETRY_BACKOFF_SECONDS = 1.0
MAX_RETRY_BACKOFF_SECONDS = 8.0
MAX_WAIT_FOR_RETRY_AFTER_SECONDS = 15.0
MAX_STRUCTURED_REPAIR_RETRIES = 1
MAX_CONCURRENT_GROQ_CALLS = 2

_CONCURRENCY_SEMAPHORE = threading.BoundedSemaphore(MAX_CONCURRENT_GROQ_CALLS)
_RETRY_IN_SECONDS_RE = re.compile(r"try again in\s+(?:(\d+)m)?(?:(\d+(?:\.\d+)?)s)", re.IGNORECASE)
_RETRY_IN_MS_RE = re.compile(r"try again in\s+(\d+(?:\.\d+)?)ms", re.IGNORECASE)

_PLACEHOLDER_KEYS = {
    "",
    "your_groq_api_key",
    "replace_with_groq_api_key",
    "gsk_your_key_here",
}
_THINK_TAG_RE = re.compile(r"<think>.*?</think>", flags=re.DOTALL | re.IGNORECASE)
_CODE_FENCE_RE = re.compile(r"^```(?:json)?\s*|\s*```$", flags=re.IGNORECASE)

_GEMINI_TYPE_MAP = {
    "OBJECT": "object",
    "STRING": "string",
    "INTEGER": "integer",
    "NUMBER": "number",
    "BOOLEAN": "boolean",
    "ARRAY": "array",
    "NULL": "null",
}


@dataclass(frozen=True)
class GroqConfig:
    """Immutable snapshot of Groq runtime settings."""

    api_key: str | None
    model_name: str
    temperature: float = 0.2
    max_tokens: int = 4096
    timeout_seconds: int = 60
    max_retries: int = 3

    @property
    def is_configured(self) -> bool:
        if not self.api_key:
            return False
        cleaned = self.api_key.strip()
        return bool(cleaned) and cleaned.lower() not in _PLACEHOLDER_KEYS


def normalize_json_schema_for_groq(schema: Any) -> Any:
    """Recursively convert Gemini-style uppercase JSON schema types to standard lowercase."""
    if isinstance(schema, list):
        return [normalize_json_schema_for_groq(item) for item in schema]
    if not isinstance(schema, dict):
        return schema

    out: dict[str, Any] = {}
    for key, value in schema.items():
        if key == "type" and isinstance(value, str):
            out[key] = _GEMINI_TYPE_MAP.get(value.upper(), value.lower())
        elif key in {"properties", "definitions", "$defs"} and isinstance(value, dict):
            out[key] = {k: normalize_json_schema_for_groq(v) for k, v in value.items()}
        elif key in {"items", "additionalProperties"}:
            out[key] = normalize_json_schema_for_groq(value)
        elif key in {"anyOf", "oneOf", "allOf"} and isinstance(value, list):
            out[key] = [normalize_json_schema_for_groq(item) for item in value]
        else:
            out[key] = value
    return out


def strip_reasoning_and_fences(raw_text: str | None, *, strip_fences: bool = False) -> str:
    """Remove any internal <think> reasoning tags (and optional markdown JSON fences)."""
    if not raw_text:
        return ""
    cleaned = _THINK_TAG_RE.sub("", raw_text).strip()
    if strip_fences and cleaned.startswith("```"):
        cleaned = _CODE_FENCE_RE.sub("", cleaned).strip()
    return cleaned


def extract_groq_usage(response: Any) -> tuple[TokenUsage, int | None, str]:
    """Extract real token usage returned by Groq Chat Completions API.

    Never invents counts when usage metadata is missing.
    """
    usage = getattr(response, "usage", None)
    if usage is None:
        return (
            TokenUsage(input_tokens=None, output_tokens=None, estimated=False),
            None,
            "unavailable",
        )
    prompt_tokens = getattr(usage, "prompt_tokens", None)
    completion_tokens = getattr(usage, "completion_tokens", None)
    total_tokens = getattr(usage, "total_tokens", None)

    in_tok = int(prompt_tokens) if isinstance(prompt_tokens, int) else None
    out_tok = int(completion_tokens) if isinstance(completion_tokens, int) else None
    tot_tok = int(total_tokens) if isinstance(total_tokens, int) else (
        (in_tok or 0) + (out_tok or 0) if (in_tok is not None or out_tok is not None) else None
    )
    source = "provider_reported" if tot_tok is not None else "unavailable"
    return TokenUsage(input_tokens=in_tok, output_tokens=out_tok, estimated=False), tot_tok, source


def compact_json_schema_for_prompt(schema: Any) -> Any:
    """Recursively strip verbose Pydantic metadata (title/description/default) for smaller prompts.

    Preserves structural constraints (properties, required, type, enum, items, $defs, $ref, min/max).
    """
    if isinstance(schema, list):
        return [compact_json_schema_for_prompt(item) for item in schema]
    if not isinstance(schema, dict):
        return schema
    return {
        k: compact_json_schema_for_prompt(v)
        for k, v in schema.items()
        if k not in {"title", "description", "default"}
    }


def classify_groq_rate_limit(exc: Exception) -> tuple[str, int | None, bool]:
    """Classify a Groq 429 error into (quota_type, retry_after_seconds, should_retry).

    Returns daily quota ('tpd' / 'rpd') with should_retry=False so daily limits never waste retries.
    """
    msg = str(getattr(exc, "message", "") or exc).lower()
    retry_after: float | None = None

    response = getattr(exc, "response", None)
    headers = getattr(response, "headers", None)
    if headers:
        raw = headers.get("retry-after") or headers.get("Retry-After")
        if raw is not None:
            try:
                parsed = float(raw)
                if parsed > 0:
                    retry_after = parsed
            except (TypeError, ValueError):
                pass

    if retry_after is None:
        m = _RETRY_IN_SECONDS_RE.search(msg)
        if m:
            mins = int(m.group(1) or 0)
            secs = float(m.group(2) or 0)
            retry_after = mins * 60 + secs
        else:
            m_ms = _RETRY_IN_MS_RE.search(msg)
            if m_ms:
                retry_after = float(m_ms.group(1)) / 1000.0

    retry_after_int = max(1, math.ceil(retry_after)) if retry_after is not None else None

    if "tokens per day" in msg or "(tpd)" in msg or "tpd" in msg:
        return "tpd", retry_after_int, False
    if "requests per day" in msg or "(rpd)" in msg or "rpd" in msg:
        return "rpd", retry_after_int, False
    if "tokens per minute" in msg or "(tpm)" in msg or "tpm" in msg:
        should_retry = retry_after is None or retry_after <= MAX_WAIT_FOR_RETRY_AFTER_SECONDS
        return "tpm", retry_after_int, should_retry
    if "requests per minute" in msg or "(rpm)" in msg or "rpm" in msg:
        should_retry = retry_after is None or retry_after <= MAX_WAIT_FOR_RETRY_AFTER_SECONDS
        return "rpm", retry_after_int, should_retry

    should_retry = retry_after is None or retry_after <= MAX_WAIT_FOR_RETRY_AFTER_SECONDS
    return "unknown", retry_after_int, should_retry


def _build_rate_limit_message(quota_type: str, retry_after_seconds: int | None) -> str:
    if quota_type == "tpd":
        return "Groq daily token quota (TPD) exhausted. Please wait for the daily quota reset before retrying."
    if quota_type == "rpd":
        return "Groq daily request quota (RPD) exhausted. Please wait for the daily quota reset before retrying."
    label = "token rate limit (TPM)" if quota_type == "tpm" else (
        "request rate limit (RPM)" if quota_type == "rpm" else "rate limit"
    )
    if retry_after_seconds:
        return f"Groq {label} reached. Please retry in {retry_after_seconds} seconds."
    return f"Groq {label} exceeded. Please retry shortly."


def _parse_retry_after(exc: Exception) -> float | None:
    response = getattr(exc, "response", None)
    headers = getattr(response, "headers", None)
    if not headers:
        return None
    raw = headers.get("retry-after") or headers.get("Retry-After")
    if raw is None:
        return None
    try:
        parsed = float(raw)
        if 0 < parsed <= MAX_RETRY_BACKOFF_SECONDS * 2:
            return parsed
    except (TypeError, ValueError):
        return None
    return None


def _compute_backoff_delay(attempt: int, retry_after: float | None = None) -> float:
    if retry_after is not None:
        return min(retry_after, MAX_RETRY_BACKOFF_SECONDS * 2)
    base = min(
        INITIAL_RETRY_BACKOFF_SECONDS * (2 ** (attempt - 1)),
        MAX_RETRY_BACKOFF_SECONDS,
    )
    return base + random.uniform(0.0, base * 0.25)


def _convert_messages_for_groq(
    system_instruction: str,
    messages: list[BaseMessage],
) -> list[dict[str, Any]]:
    payload: list[dict[str, Any]] = []
    if system_instruction:
        payload.append({"role": "system", "content": system_instruction})

    for msg in messages:
        if isinstance(msg, HumanMessage):
            payload.append({"role": "user", "content": str(msg.content)})
        elif isinstance(msg, AIMessage):
            entry: dict[str, Any] = {
                "role": "assistant",
                "content": str(msg.content) if msg.content else None,
            }
            raw_calls = getattr(msg, "tool_calls", None) or []
            if raw_calls:
                entry["tool_calls"] = [
                    {
                        "id": str(tc.get("id") or f"call-{idx}"),
                        "type": "function",
                        "function": {
                            "name": str(tc["name"]),
                            "arguments": json.dumps(tc.get("args") or {}),
                        },
                    }
                    for idx, tc in enumerate(raw_calls, start=1)
                ]
            payload.append(entry)
        elif isinstance(msg, ToolMessage):
            payload.append(
                {
                    "role": "tool",
                    "tool_call_id": str(msg.tool_call_id or "tool-call"),
                    "name": str(msg.name or "tool"),
                    "content": str(msg.content),
                }
            )
    return payload


def _convert_tools_for_groq(tools: list[Any]) -> list[dict[str, Any]]:
    formatted: list[dict[str, Any]] = []
    for tool in tools:
        raw_schema = getattr(tool, "parameters_json_schema", None)
        if not raw_schema and hasattr(tool, "args_schema"):
            raw_schema = tool.args_schema.model_json_schema()
        params = normalize_json_schema_for_groq(raw_schema or {"type": "object", "properties": {}})
        formatted.append(
            {
                "type": "function",
                "function": {
                    "name": tool.name,
                    "description": tool.description,
                    "parameters": params,
                },
            }
        )
    return formatted


class GroqProvider(BaseLLMProvider):
    """Production Groq Chat Completions provider implementing BaseLLMProvider."""

    def __init__(
        self,
        config: GroqConfig,
        *,
        sdk_client: Any = None,
        tracker: ProviderUsageTracker | None = None,
    ) -> None:
        self._config = config
        self._sdk_client = sdk_client
        self._tracker = tracker or provider_usage_tracker

    @property
    def provider_name(self) -> str:
        return "groq"

    @property
    def model_name(self) -> str:
        return self._config.model_name

    @property
    def is_configured(self) -> bool:
        return self._config.is_configured

    def _ensure_sdk_client(self) -> Any:
        if self._sdk_client is not None:
            return self._sdk_client
        if not self._config.is_configured:
            raise ProviderConfigurationError(
                "Groq API key is not configured. Set GROQ_API_KEY in backend/.env."
            )
        from groq import Groq

        # Set SDK max_retries=0 so our retry loop owns backoff, jitter, and metrics.
        self._sdk_client = Groq(
            api_key=self._config.api_key,
            timeout=float(self._config.timeout_seconds),
            max_retries=0,
        )
        return self._sdk_client

    def _record_usage(
        self,
        *,
        usage: TokenUsage,
        total_tokens: int | None,
        usage_source: str,
        duration_ms: float,
        retry_count: int,
        success: bool,
        error_type: str | None = None,
    ) -> None:
        self._tracker.record(
            provider_name=self.provider_name,
            model_name=self._config.model_name,
            input_tokens=usage.input_tokens,
            output_tokens=usage.output_tokens,
            total_tokens=total_tokens,
            usage_source=usage_source,
            duration_ms=duration_ms,
            retry_count=retry_count,
            success=success,
            error_type=error_type,
        )
        metrics.record_llm_call(
            provider=self.provider_name,
            success=success,
            input_tokens=usage.input_tokens or 0,
            output_tokens=usage.output_tokens or 0,
        )

    def _create_completion_with_retry(self, request_kwargs: dict[str, Any]) -> tuple[Any, int, float]:
        """Execute `client.chat.completions.create` with bounded exponential backoff."""
        import groq

        client = self._ensure_sdk_client()
        max_attempts = max(1, self._config.max_retries + 1)
        start = time.perf_counter()
        last_exc: Exception | None = None

        for attempt in range(1, max_attempts + 1):
            retry_count = attempt - 1
            try:
                with _CONCURRENCY_SEMAPHORE:
                    response = client.chat.completions.create(**request_kwargs)
                duration_ms = (time.perf_counter() - start) * 1000.0
                return response, retry_count, duration_ms
            except groq.AuthenticationError as exc:
                duration_ms = (time.perf_counter() - start) * 1000.0
                self._record_usage(
                    usage=TokenUsage(None, None),
                    total_tokens=None,
                    usage_source="unavailable",
                    duration_ms=duration_ms,
                    retry_count=retry_count,
                    success=False,
                    error_type="auth_error",
                )
                logger.warning(
                    "Groq authentication error (req_id=%s, model=%s)",
                    get_request_id(),
                    self._config.model_name,
                )
                raise ProviderAuthenticationError(
                    "Groq API authentication failed. Verify GROQ_API_KEY configuration."
                ) from exc
            except (groq.BadRequestError, groq.NotFoundError, groq.PermissionDeniedError) as exc:
                status_code = getattr(exc, "status_code", None)
                duration_ms = (time.perf_counter() - start) * 1000.0
                self._record_usage(
                    usage=TokenUsage(None, None),
                    total_tokens=None,
                    usage_source="unavailable",
                    duration_ms=duration_ms,
                    retry_count=retry_count,
                    success=False,
                    error_type=f"http_{status_code or '4xx'}",
                )
                logger.warning(
                    "Groq permanent API error (req_id=%s, status=%s, model=%s)",
                    get_request_id(),
                    status_code,
                    self._config.model_name,
                )
                if status_code in {401, 403}:
                    raise ProviderAuthenticationError(
                        "Groq API authentication failed. Verify GROQ_API_KEY configuration."
                    ) from exc
                raise AIServiceError(
                    "AI request was rejected by the Groq provider configuration.",
                    status_code=502,
                ) from exc
            except groq.RateLimitError as exc:
                last_exc = exc
                quota_type, retry_after_sec, should_retry = classify_groq_rate_limit(exc)
                if should_retry and attempt < max_attempts:
                    raw_delay = (
                        float(retry_after_sec)
                        if retry_after_sec is not None
                        else _compute_backoff_delay(attempt)
                    )
                    delay = min(raw_delay, MAX_WAIT_FOR_RETRY_AFTER_SECONDS)
                    logger.warning(
                        "Groq rate limit hit (req_id=%s, quota=%s, attempt=%s/%s); retrying in %.2fs",
                        get_request_id(),
                        quota_type,
                        attempt,
                        max_attempts,
                        delay,
                    )
                    time.sleep(delay)
                    continue
                duration_ms = (time.perf_counter() - start) * 1000.0
                self._record_usage(
                    usage=TokenUsage(None, None),
                    total_tokens=None,
                    usage_source="unavailable",
                    duration_ms=duration_ms,
                    retry_count=retry_count,
                    success=False,
                    error_type=f"rate_limit_{quota_type}",
                )
                logger.warning(
                    "Groq rate limit exhausted (req_id=%s, quota=%s, retry_after=%s, attempts=%s)",
                    get_request_id(),
                    quota_type,
                    retry_after_sec,
                    attempt,
                )
                raise RateLimitExceededError(
                    _build_rate_limit_message(quota_type, retry_after_sec),
                    retry_after_seconds=retry_after_sec,
                    quota_type=quota_type,
                ) from exc
            except (groq.APITimeoutError, TimeoutError) as exc:
                last_exc = exc
                if attempt < max_attempts:
                    delay = _compute_backoff_delay(attempt)
                    logger.warning(
                        "Groq request timeout (req_id=%s, attempt=%s/%s); retrying in %.2fs",
                        get_request_id(),
                        attempt,
                        max_attempts,
                        delay,
                    )
                    time.sleep(delay)
                    continue
                duration_ms = (time.perf_counter() - start) * 1000.0
                self._record_usage(
                    usage=TokenUsage(None, None),
                    total_tokens=None,
                    usage_source="unavailable",
                    duration_ms=duration_ms,
                    retry_count=retry_count,
                    success=False,
                    error_type="timeout",
                )
                raise GatewayTimeoutError(
                    "Groq AI request timed out. Please try again."
                ) from exc
            except (groq.APIConnectionError, groq.InternalServerError, groq.APIStatusError) as exc:
                status_code = getattr(exc, "status_code", None)
                if status_code is not None and status_code in {400, 401, 403, 404}:
                    duration_ms = (time.perf_counter() - start) * 1000.0
                    self._record_usage(
                        usage=TokenUsage(None, None),
                        total_tokens=None,
                        usage_source="unavailable",
                        duration_ms=duration_ms,
                        retry_count=retry_count,
                        success=False,
                        error_type=f"http_{status_code}",
                    )
                    raise AIServiceError(
                        "AI request was rejected by the Groq provider configuration.",
                        status_code=502,
                    ) from exc
                last_exc = exc
                if attempt < max_attempts:
                    delay = _compute_backoff_delay(attempt, _parse_retry_after(exc))
                    logger.warning(
                        "Groq transient error (req_id=%s, status=%s, attempt=%s/%s); retrying in %.2fs",
                        get_request_id(),
                        status_code,
                        attempt,
                        max_attempts,
                        delay,
                    )
                    time.sleep(delay)
                    continue
                duration_ms = (time.perf_counter() - start) * 1000.0
                self._record_usage(
                    usage=TokenUsage(None, None),
                    total_tokens=None,
                    usage_source="unavailable",
                    duration_ms=duration_ms,
                    retry_count=retry_count,
                    success=False,
                    error_type="service_unavailable",
                )
                raise AIServiceUnavailableError(
                    "Groq AI service is temporarily unavailable."
                ) from exc
            except AIServiceError:
                raise
            except Exception as exc:
                duration_ms = (time.perf_counter() - start) * 1000.0
                self._record_usage(
                    usage=TokenUsage(None, None),
                    total_tokens=None,
                    usage_source="unavailable",
                    duration_ms=duration_ms,
                    retry_count=retry_count,
                    success=False,
                    error_type=type(exc).__name__,
                )
                logger.warning(
                    "Unexpected Groq provider failure (req_id=%s, type=%s)",
                    get_request_id(),
                    type(exc).__name__,
                )
                raise AIServiceError("Failed to communicate with Groq AI service.") from exc

        raise AIServiceUnavailableError(
            "Groq AI service failed after multiple retry attempts."
        ) from last_exc

    def _apply_model_efficiency_defaults(self, request_kwargs: dict[str, Any]) -> None:
        """Keep reasoning overhead compact on gpt-oss models for lower latency & TPM usage."""
        if "gpt-oss" in self._config.model_name.lower():
            request_kwargs.setdefault("reasoning_effort", "low")

    def generate_text(
        self,
        *,
        system_instruction: str,
        prompt: str,
    ) -> LLMTextResult:
        request_kwargs: dict[str, Any] = {
            "model": self._config.model_name,
            "messages": [
                {"role": "system", "content": system_instruction},
                {"role": "user", "content": prompt},
            ],
            "temperature": self._config.temperature,
            "max_completion_tokens": self._config.max_tokens,
        }
        self._apply_model_efficiency_defaults(request_kwargs)
        response, retry_count, duration_ms = self._create_completion_with_retry(request_kwargs)
        usage, total_tokens, usage_source = extract_groq_usage(response)
        self._record_usage(
            usage=usage,
            total_tokens=total_tokens,
            usage_source=usage_source,
            duration_ms=duration_ms,
            retry_count=retry_count,
            success=True,
        )
        choices = getattr(response, "choices", None) or []
        raw_content = choices[0].message.content if choices else ""
        text = strip_reasoning_and_fences(raw_content, strip_fences=False)
        return LLMTextResult(
            text=text,
            model_name=self._config.model_name,
            provider_name=self.provider_name,
            usage=usage,
        )

    def generate_structured(
        self,
        *,
        system_instruction: str,
        prompt: str,
        response_schema: type[SchemaT],
        max_tokens_override: int | None = None,
    ) -> tuple[SchemaT, TokenUsage]:
        """Request JSON conforming to `response_schema`, validate via Pydantic, and retry safely."""
        compact_schema = compact_json_schema_for_prompt(response_schema.model_json_schema())
        schema_json = json.dumps(compact_schema, separators=(",", ":"))
        structured_system = (
            f"{system_instruction.strip()}\n\n"
            "Return ONLY one valid JSON object (no markdown, no commentary) matching:\n"
            f"{schema_json}"
        )
        messages: list[dict[str, Any]] = [
            {"role": "system", "content": structured_system},
            {"role": "user", "content": prompt},
        ]

        combined_usage = TokenUsage(input_tokens=None, output_tokens=None, estimated=False)
        repair_attempts = min(MAX_STRUCTURED_REPAIR_RETRIES, max(0, self._config.max_retries))
        last_error: AIServiceError | None = None
        effective_max_tokens = (
            min(max_tokens_override, self._config.max_tokens)
            if max_tokens_override is not None
            else self._config.max_tokens
        )

        for repair_idx in range(repair_attempts + 1):
            request_kwargs: dict[str, Any] = {
                "model": self._config.model_name,
                "messages": messages,
                "temperature": self._config.temperature,
                "max_completion_tokens": effective_max_tokens,
                "response_format": {"type": "json_object"},
            }
            self._apply_model_efficiency_defaults(request_kwargs)
            response, retry_count, duration_ms = self._create_completion_with_retry(request_kwargs)
            usage, total_tokens, usage_source = extract_groq_usage(response)
            combined_usage = combined_usage + usage
            logger.info(
                "Groq structured call completed (req_id=%s, model=%s, schema=%s, in=%s, out=%s, retries=%s, ms=%.0f)",
                get_request_id(),
                self._config.model_name,
                response_schema.__name__,
                usage.input_tokens,
                usage.output_tokens,
                retry_count + repair_idx,
                duration_ms,
            )

            choices = getattr(response, "choices", None) or []
            raw_content = choices[0].message.content if choices else None
            cleaned_text = strip_reasoning_and_fences(raw_content, strip_fences=True)

            try:
                validated = parse_and_validate_json(cleaned_text, response_schema)
                self._record_usage(
                    usage=usage,
                    total_tokens=total_tokens,
                    usage_source=usage_source,
                    duration_ms=duration_ms,
                    retry_count=retry_count + repair_idx,
                    success=True,
                )
                return validated, combined_usage
            except AIServiceError as exc:
                last_error = exc
                self._record_usage(
                    usage=usage,
                    total_tokens=total_tokens,
                    usage_source=usage_source,
                    duration_ms=duration_ms,
                    retry_count=retry_count + repair_idx,
                    success=False,
                    error_type="malformed_json",
                )
                if repair_idx < repair_attempts:
                    logger.warning(
                        "Groq structured output validation failed (req_id=%s, schema=%s, attempt=%s/%s); requesting repair",
                        get_request_id(),
                        response_schema.__name__,
                        repair_idx + 1,
                        repair_attempts + 1,
                    )
                    messages = [
                        *messages,
                        {"role": "assistant", "content": cleaned_text or "{}"},
                        {
                            "role": "user",
                            "content": (
                                f"Your previous JSON failed validation ({exc.message}). "
                                "Return ONLY a corrected JSON object strictly matching the required schema."
                            ),
                        },
                    ]
                    continue

        raise MalformedStructuredOutputError(
            last_error.message if last_error else "AI provider returned invalid structured output."
        ) from last_error

    def invoke_with_tools(
        self,
        *,
        system_instruction: str,
        messages: list[BaseMessage],
        tools: list[Any],
    ) -> ProviderAgentTurn:
        """Call Groq Chat Completions with native OpenAI-compatible function calling."""
        groq_messages = _convert_messages_for_groq(system_instruction, messages)
        request_kwargs: dict[str, Any] = {
            "model": self._config.model_name,
            "messages": groq_messages,
            "temperature": self._config.temperature,
            "max_completion_tokens": self._config.max_tokens,
        }
        if tools:
            request_kwargs["tools"] = _convert_tools_for_groq(tools)
            request_kwargs["tool_choice"] = "auto"
        self._apply_model_efficiency_defaults(request_kwargs)

        response, retry_count, duration_ms = self._create_completion_with_retry(request_kwargs)
        usage, total_tokens, usage_source = extract_groq_usage(response)
        self._record_usage(
            usage=usage,
            total_tokens=total_tokens,
            usage_source=usage_source,
            duration_ms=duration_ms,
            retry_count=retry_count,
            success=True,
        )

        choices = getattr(response, "choices", None) or []
        if not choices:
            return ProviderAgentTurn(text="", tool_calls=[], usage=usage)

        msg = choices[0].message
        raw_tool_calls = getattr(msg, "tool_calls", None) or []
        parsed_calls: list[ProviderToolCall] = []
        for idx, tc in enumerate(raw_tool_calls, start=1):
            func = getattr(tc, "function", None)
            if func is None:
                continue
            fn_name = str(getattr(func, "name", "") or "").strip()
            raw_args = getattr(func, "arguments", "{}") or "{}"
            try:
                loaded_args = json.loads(raw_args) if isinstance(raw_args, str) else dict(raw_args)
                if not isinstance(loaded_args, dict):
                    loaded_args = {"_invalid_arguments_type": True}
            except json.JSONDecodeError:
                loaded_args = {"_malformed_json_arguments": True}
            if fn_name:
                parsed_calls.append(
                    ProviderToolCall(
                        id=str(getattr(tc, "id", None) or f"call-{len(messages)}-{idx}"),
                        name=fn_name,
                        args=loaded_args,
                    )
                )

        text = ""
        if not parsed_calls:
            text = strip_reasoning_and_fences(getattr(msg, "content", None), strip_fences=False)

        return ProviderAgentTurn(text=text, tool_calls=parsed_calls, usage=usage)

    def health_check(self) -> ProviderHealthSnapshot:
        """Return safe configuration/status metadata without hitting the Groq API."""
        last_success_at, last_request_status = self._tracker.last_status(self.provider_name)
        if not self.is_configured:
            conn_status = "not_configured"
        elif last_request_status == "success":
            conn_status = "ok"
        elif last_request_status and last_request_status.startswith("failed:"):
            conn_status = "error"
        else:
            conn_status = "configured_not_checked"

        return ProviderHealthSnapshot(
            provider_name=self.provider_name,
            configured=self.is_configured,
            model_name=self._config.model_name,
            connection_status=conn_status,
            last_success_at=last_success_at,
            last_request_status=last_request_status,
        )
