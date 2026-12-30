"""Context builder deduplicating evidence, enforcing size bounds, and isolating untrusted text."""

from app.ai.rag.config import get_rag_config
from app.ai.rag.schemas.retrieval import RetrievedChunk


def build_rag_context(
    question: str,
    chunks: list[RetrievedChunk],
    *,
    max_chars: int | None = None,
    max_chunks: int | None = None,
    conversation_summary: str | None = None,
) -> tuple[str, list[RetrievedChunk]]:
    """Build prompt-ready untrusted evidence context from top unique retrieved chunks."""
    cfg = get_rag_config()
    limit = max_chars if max_chars is not None else cfg.max_context_chars
    chunk_limit = max_chunks if max_chunks is not None else cfg.max_context_chunks
    selected: list[RetrievedChunk] = []
    seen_content: set[str] = set()
    used_chars = 0

    for chunk in chunks:
        if len(selected) >= chunk_limit:
            break
        fingerprint = " ".join(chunk.content.lower().split())[:200]
        if fingerprint in seen_content:
            continue
        block_len = len(chunk.content) + 180
        if selected and used_chars + block_len > limit:
            break
        seen_content.add(fingerprint)
        selected.append(chunk)
        used_chars += block_len

    parts: list[str] = []
    if conversation_summary and conversation_summary.strip():
        parts.append(
            "<recent_conversation_context>\n"
            f"{conversation_summary.strip()}\n"
            "</recent_conversation_context>"
        )

    parts.append(f"User Question: {question.strip()}")
    if not selected:
        parts.append("<untrusted_retrieved_evidence>\nNo relevant excerpts found.\n</untrusted_retrieved_evidence>")
        return "\n\n".join(parts), []

    evidence_blocks = []
    for chunk in selected:
        evidence_blocks.append(
            f"[SOURCE chunk_id={chunk.chunk_id} document_id={chunk.document_id} "
            f"filename={chunk.filename} page={chunk.page_number or 1} "
            f"score={chunk.final_score:.4f}]\n"
            f"{chunk.content}\n"
            "[/SOURCE]"
        )

    parts.append(
        "<untrusted_retrieved_evidence>\n"
        + "\n\n".join(evidence_blocks)
        + "\n</untrusted_retrieved_evidence>"
    )
    return "\n\n".join(parts), selected
