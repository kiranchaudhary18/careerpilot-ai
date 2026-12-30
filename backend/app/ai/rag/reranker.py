"""Deterministic lightweight reranker preserving original retrieval scores."""

import re

from app.ai.rag.schemas.retrieval import RetrievedChunk

_WORD_RE = re.compile(r"[a-zA-Z0-9+#._-]{2,}")
_STOPWORDS = {
    "the", "and", "for", "with", "that", "this", "from", "are", "was", "were",
    "have", "has", "had", "what", "which", "who", "how", "why", "when", "where",
    "can", "could", "should", "would", "about", "into", "your", "their", "my",
}


def _content_tokens(text: str) -> set[str]:
    return {
        tok.lower()
        for tok in _WORD_RE.findall(text)
        if tok.lower() not in _STOPWORDS
    }


def rerank_chunks(
    query: str,
    chunks: list[RetrievedChunk],
    *,
    top_k: int | None = None,
    enabled: bool = True,
) -> list[RetrievedChunk]:
    """Rerank retrieved chunks deterministically using term coverage + base retrieval score.

    Does NOT invent LLM scores or call Gemini. Preserves original vector, keyword,
    and RRF scores alongside `rerank_score` and `final_score`.
    """
    if not chunks:
        return []
    if not enabled:
        return chunks[:top_k] if top_k else chunks

    query_tokens = _content_tokens(query)
    max_base = max((c.final_score for c in chunks), default=0.0) or 1.0

    reranked: list[RetrievedChunk] = []
    for chunk in chunks:
        chunk_tokens = _content_tokens(chunk.content)
        if query_tokens:
            overlap = len(query_tokens.intersection(chunk_tokens)) / len(query_tokens)
        else:
            overlap = 0.0

        norm_base = max(0.0, min(1.0, chunk.final_score / max_base))
        # Blend normalized retrieval rank score (70%) + exact query-term coverage (30%)
        blended = round((0.70 * norm_base) + (0.30 * overlap), 4)
        reranked.append(
            chunk.model_copy(
                update={
                    "rerank_score": round(overlap, 4),
                    "final_score": blended,
                }
            )
        )

    reranked.sort(key=lambda c: c.final_score, reverse=True)
    return reranked[:top_k] if top_k else reranked
