"""Token usage extraction and conservative input-limit estimation helpers."""

import math
from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class TokenUsage:
    """Recorded token usage for one or more LLM calls."""

    input_tokens: int | None
    output_tokens: int | None
    estimated: bool = False

    def __add__(self, other: "TokenUsage") -> "TokenUsage":
        if self.input_tokens is None and other.input_tokens is None:
            combined_in = None
        else:
            combined_in = (self.input_tokens or 0) + (other.input_tokens or 0)

        if self.output_tokens is None and other.output_tokens is None:
            combined_out = None
        else:
            combined_out = (self.output_tokens or 0) + (other.output_tokens or 0)

        return TokenUsage(
            input_tokens=combined_in,
            output_tokens=combined_out,
            estimated=self.estimated or other.estimated,
        )


def estimate_token_count(text: str) -> int:
    """Conservative heuristic (~4 chars/token) used ONLY for pre-flight guards or fallback."""
    if not text:
        return 0
    return max(1, math.ceil(len(text) / 4))


def extract_usage_from_response(response: Any) -> TokenUsage:
    """Extract actual prompt/candidate token counts from a google-genai response.

    Returns None values when the API response does not supply usage metadata —
    never invents actual token usage counts.
    """
    metadata = getattr(response, "usage_metadata", None)
    if metadata is None:
        return TokenUsage(input_tokens=None, output_tokens=None, estimated=False)

    prompt_tokens = getattr(metadata, "prompt_token_count", None)
    candidate_tokens = getattr(metadata, "candidates_token_count", None)

    return TokenUsage(
        input_tokens=int(prompt_tokens) if isinstance(prompt_tokens, int) else None,
        output_tokens=(
            int(candidate_tokens) if isinstance(candidate_tokens, int) else None
        ),
        estimated=False,
    )
