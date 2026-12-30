"""Text cleaning helpers preserving section structure and readability."""

import re

_CONTROL_CHARS_RE = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")
_MULTI_SPACES_RE = re.compile(r"[ \t]+")
_MULTI_NEWLINES_RE = re.compile(r"\n{3,}")


def clean_document_text(text: str) -> str:
    """Normalize line endings, remove control chars, and collapse noisy whitespace."""
    if not text:
        return ""
    cleaned = text.replace("\r\n", "\n").replace("\r", "\n")
    cleaned = _CONTROL_CHARS_RE.sub("", cleaned)
    lines = [_MULTI_SPACES_RE.sub(" ", line).strip() for line in cleaned.split("\n")]
    joined = "\n".join(lines)
    joined = _MULTI_NEWLINES_RE.sub("\n\n", joined)
    return joined.strip()
