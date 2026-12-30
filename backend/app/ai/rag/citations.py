"""Strict citation validator guaranteeing every citation maps to a retrieved chunk."""

from app.ai.rag.schemas.answer import GeneratedAnswerDraft, RAGAnswerResponse, SourceCitation
from app.ai.rag.schemas.retrieval import RetrievedChunk


def validate_and_build_answer(
    draft: GeneratedAnswerDraft,
    retrieved_chunks: list[RetrievedChunk],
) -> RAGAnswerResponse:
    """Reject fabricated chunk IDs/sources and bind verified provenance metadata."""
    chunk_map = {chunk.chunk_id: chunk for chunk in retrieved_chunks}

    verified_sources: list[SourceCitation] = []
    seen_ids: set[str] = set()
    for cid in draft.cited_chunk_ids:
        if cid in seen_ids:
            continue
        chunk = chunk_map.get(cid)
        if chunk is None:
            # Drop any hallucinated/non-retrieved chunk citation strictly.
            continue
        seen_ids.add(cid)
        excerpt = chunk.content[:280].strip()
        if len(chunk.content) > 280:
            excerpt += "..."
        verified_sources.append(
            SourceCitation(
                document_id=chunk.document_id,
                filename=chunk.filename,
                page_number=chunk.page_number,
                chunk_id=chunk.chunk_id,
                relevance_score=round(max(0.0, min(1.0, chunk.final_score)), 4),
                supporting_text=excerpt,
            )
        )

    confidence = draft.confidence
    insufficient = draft.insufficient_context
    if not retrieved_chunks:
        insufficient = True
        confidence = "low"
        verified_sources = []
    elif not verified_sources and not insufficient:
        # Downgrade confidence if the answer cited no verifiable chunk IDs.
        confidence = "low"

    return RAGAnswerResponse(
        answer=draft.answer.strip(),
        confidence=confidence,
        sources=verified_sources,
        insufficient_context=insufficient,
    )
