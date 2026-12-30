"""Gemini embedding generation service using the official google-genai SDK."""

import hashlib
import logging
import math
import re
import time
from dataclasses import dataclass

from app.ai.config import (
    INITIAL_RETRY_BACKOFF_SECONDS,
    MAX_RETRY_ATTEMPTS,
    MAX_RETRY_BACKOFF_SECONDS,
)
from app.core.config import get_settings
from app.core.exceptions import (
    AIServiceError,
    AIServiceUnavailableError,
    BadRequestError,
    GatewayTimeoutError,
    RateLimitExceededError,
)

logger = logging.getLogger(__name__)

_WHITESPACE_RE = re.compile(r"[ \t]+")
_MULTI_NEWLINE_RE = re.compile(r"\n{3,}")


@dataclass(frozen=True)
class EmbeddingConfig:
    """Immutable configuration snapshot for a specific embedding task."""

    api_key: str | None
    model_name: str
    dimensions: int
    task_type: str
    batch_size: int
    timeout_seconds: int
    version: str

    @property
    def is_configured(self) -> bool:
        if not self.api_key:
            return False
        cleaned = self.api_key.strip()
        return bool(cleaned) and cleaned != "your_gemini_api_key"


@dataclass(frozen=True)
class EmbeddingResult:
    """Validated embedding vector paired with model provenance metadata."""

    vector: list[float]
    model_name: str
    dimensions: int
    task_type: str
    content_hash: str
    embedding_version: str


def normalize_embedding_text(text: str) -> str:
    """Normalize whitespace and line breaks deterministically prior to hashing/embedding."""
    if not text:
        return ""
    cleaned = text.replace("\r\n", "\n").replace("\r", "\n")
    cleaned = _WHITESPACE_RE.sub(" ", cleaned)
    cleaned = _MULTI_NEWLINE_RE.sub("\n\n", cleaned)
    return cleaned.strip()


def compute_content_hash(normalized_text: str) -> str:
    """Compute SHA-256 digest used to skip redundant embedding regeneration."""
    return hashlib.sha256(normalized_text.encode("utf-8")).hexdigest()


def get_embedding_config(purpose: str = "job") -> EmbeddingConfig:
    """Build task-specific EmbeddingConfig for 'resume', 'job', or 'query'."""
    settings = get_settings()
    if purpose == "resume":
        task_type = settings.resume_embedding_task_type
    elif purpose == "query":
        task_type = settings.query_embedding_task_type
    else:
        task_type = settings.job_embedding_task_type

    return EmbeddingConfig(
        api_key=settings.gemini_api_key,
        model_name=settings.gemini_embedding_model.strip(),
        dimensions=settings.gemini_embedding_dimensions,
        task_type=task_type.strip(),
        batch_size=settings.embedding_batch_size,
        timeout_seconds=settings.ai_request_timeout,
        version=settings.embedding_version,
    )


def validate_vector_dimensions(vector: list[float], expected_dim: int) -> list[float]:
    """Validate that an embedding vector has exact expected length and finite floats."""
    if not isinstance(vector, list) or len(vector) != expected_dim:
        actual = len(vector) if isinstance(vector, list) else type(vector).__name__
        raise AIServiceError(
            f"Embedding dimension mismatch: expected {expected_dim}, got {actual}"
        )
    validated: list[float] = []
    for value in vector:
        num = float(value)
        if not math.isfinite(num):
            raise AIServiceError("Embedding vector contains non-finite values")
        validated.append(num)
    return validated


def cosine_similarity(vec_a: list[float], vec_b: list[float]) -> float:
    """Compute cosine similarity in [-1.0, 1.0] with strict dimension verification."""
    if len(vec_a) != len(vec_b):
        raise ValueError(
            f"Vector dimension mismatch in cosine_similarity: {len(vec_a)} vs {len(vec_b)}"
        )
    dot = sum(a * b for a, b in zip(vec_a, vec_b))
    norm_a = math.sqrt(sum(a * a for a in vec_a))
    norm_b = math.sqrt(sum(b * b for b in vec_b))
    if norm_a == 0.0 or norm_b == 0.0:
        return 0.0
    sim = dot / (norm_a * norm_b)
    return max(-1.0, min(1.0, sim))


class GeminiEmbeddingService:
    """Real Gemini embedding generator using `google-genai` with retries and batching."""

    def __init__(self, config: EmbeddingConfig | None = None) -> None:
        self._config = config or get_embedding_config("job")
        self._sdk_client = None

    @property
    def config(self) -> EmbeddingConfig:
        return self._config

    def _ensure_sdk_client(self):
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

    def embed_text(
        self,
        text: str,
        *,
        task_type: str | None = None,
        title: str | None = None,
    ) -> EmbeddingResult:
        """Generate a single validated embedding vector for normalized input text."""
        results = self.embed_batch([text], task_type=task_type, titles=[title] if title else None)
        return results[0]

    def embed_batch(
        self,
        texts: list[str],
        *,
        task_type: str | None = None,
        titles: list[str | None] | None = None,
    ) -> list[EmbeddingResult]:
        """Generate validated embeddings in bounded batches with controlled retries."""
        from google.genai import errors as genai_errors
        from google.genai import types

        if not texts:
            return []

        normalized = [normalize_embedding_text(t) for t in texts]
        for idx, item in enumerate(normalized):
            if not item:
                raise BadRequestError(f"Cannot generate embedding for empty text (item {idx})")

        effective_task = (task_type or self._config.task_type).strip()
        client = self._ensure_sdk_client()
        all_results: list[EmbeddingResult] = []

        batch_size = max(1, self._config.batch_size)
        for start in range(0, len(normalized), batch_size):
            chunk = normalized[start : start + batch_size]
            cfg_kwargs = {
                "task_type": effective_task,
                "output_dimensionality": self._config.dimensions,
            }
            if titles and len(chunk) == 1 and titles[start]:
                cfg_kwargs["title"] = titles[start]
            embed_config = types.EmbedContentConfig(**cfg_kwargs)

            last_exc: Exception | None = None
            response = None
            for attempt in range(1, MAX_RETRY_ATTEMPTS + 1):
                try:
                    contents = chunk[0] if len(chunk) == 1 else chunk
                    response = client.models.embed_content(
                        model=self._config.model_name,
                        contents=contents,
                        config=embed_config,
                    )
                    break
                except genai_errors.APIError as exc:
                    status_code = getattr(exc, "code", None)
                    last_exc = exc
                    if status_code in {400, 401, 403, 404}:
                        logger.warning(
                            "Gemini embedding permanent error (status=%s, model=%s)",
                            status_code,
                            self._config.model_name,
                        )
                        raise AIServiceError(
                            "Gemini embedding request failed due to API configuration or credentials."
                        ) from exc
                    if status_code in {429, 500, 502, 503, 504}:
                        if attempt < MAX_RETRY_ATTEMPTS:
                            delay = min(
                                INITIAL_RETRY_BACKOFF_SECONDS * (2 ** (attempt - 1)),
                                MAX_RETRY_BACKOFF_SECONDS,
                            )
                            time.sleep(delay)
                            continue
                        if status_code == 429:
                            raise RateLimitExceededError() from exc
                        if status_code == 504:
                            raise GatewayTimeoutError() from exc
                        raise AIServiceUnavailableError(
                            "Gemini embedding service is temporarily unavailable."
                        ) from exc
                    raise AIServiceError("Upstream embedding provider error") from exc
                except TimeoutError as exc:
                    last_exc = exc
                    if attempt < MAX_RETRY_ATTEMPTS:
                        time.sleep(
                            min(
                                INITIAL_RETRY_BACKOFF_SECONDS * (2 ** (attempt - 1)),
                                MAX_RETRY_BACKOFF_SECONDS,
                            )
                        )
                        continue
                    raise GatewayTimeoutError() from exc

            if response is None:
                raise AIServiceUnavailableError(
                    "Embedding generation failed after retries"
                ) from last_exc

            embeddings = getattr(response, "embeddings", None) or []
            if len(embeddings) != len(chunk):
                raise AIServiceError(
                    f"Embedding response count mismatch: expected {len(chunk)}, got {len(embeddings)}"
                )

            for text_item, emb_obj in zip(chunk, embeddings):
                raw_values = list(getattr(emb_obj, "values", None) or [])
                vector = validate_vector_dimensions(raw_values, self._config.dimensions)
                all_results.append(
                    EmbeddingResult(
                        vector=vector,
                        model_name=self._config.model_name,
                        dimensions=self._config.dimensions,
                        task_type=effective_task,
                        content_hash=compute_content_hash(text_item),
                        embedding_version=self._config.version,
                    )
                )

        return all_results
