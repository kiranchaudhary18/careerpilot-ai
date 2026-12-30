"""Strict JSON parsing and Pydantic validation for LLM outputs."""

import json
import re
from typing import TypeVar

from pydantic import BaseModel, ValidationError

from app.core.exceptions import AIServiceError

SchemaT = TypeVar("SchemaT", bound=BaseModel)

_CODE_FENCE_RE = re.compile(r"^```(?:json)?\s*|\s*```$", re.IGNORECASE)


def _strip_markdown_fences(raw_text: str) -> str:
    """Strip accidental ```json ... ``` wrappers without modifying inner JSON."""
    cleaned = raw_text.strip()
    if cleaned.startswith("```"):
        cleaned = _CODE_FENCE_RE.sub("", cleaned).strip()
    return cleaned


def parse_and_validate_json(raw_text: str | None, schema: type[SchemaT]) -> SchemaT:
    """Parse raw model output text as JSON and validate against a Pydantic schema."""
    if not raw_text or not raw_text.strip():
        raise AIServiceError("AI returned an empty response")

    cleaned = _strip_markdown_fences(raw_text)
    try:
        parsed = json.loads(cleaned)
    except json.JSONDecodeError as exc:
        raise AIServiceError("AI returned malformed JSON output") from exc

    if not isinstance(parsed, dict):
        raise AIServiceError("AI returned an unexpected non-object JSON payload")

    try:
        return schema.model_validate(parsed)
    except ValidationError as exc:
        raise AIServiceError(
            f"AI output failed schema validation ({len(exc.errors())} issue(s))"
        ) from exc
