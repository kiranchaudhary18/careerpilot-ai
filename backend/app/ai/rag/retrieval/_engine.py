"""Semantic, PostgreSQL FTS keyword, and Reciprocal Rank Fusion (RRF) hybrid retrieval."""

import re
from datetime import datetime

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.ai.rag.config import get_rag_config
from app.ai.rag.reranker import rerank_chunks
from app.ai.rag.schemas.retrieval import RetrievedChunk
from app.ai.rag.services.embedding_service import embed_rag_query
from app.ai.services.embedding_service import (
    GeminiEmbeddingService,
    cosine_similarity,
    get_embedding_config,
)
from app.models.document import Document, DocumentChunk
from app.models.user import User

_WORD_RE = re.compile(r"[a-zA-Z0-9+#._-]{2,}")


def reciprocal_rank_fusion(
    ranked_lists: list[list[RetrievedChunk]],
    *,
    rrf_k: int = 60,
) -> list[RetrievedChunk]:
    """Merge ranked lists cleanly via Reciprocal Rank Fusion without raw-score distortion."""
    fused_scores: dict[str, float] = {}
    best_chunk: dict[str, RetrievedChunk] = {}

    for rlist in ranked_lists:
        for rank, chunk in enumerate(rlist, start=1):
            cid = chunk.chunk_id
            fused_scores[cid] = fused_scores.get(cid, 0.0) + (1.0 / (rrf_k + rank))
            if cid not in best_chunk:
                best_chunk[cid] = chunk
            else:
                prev = best_chunk[cid]
                best_chunk[cid] = prev.model_copy(
                    update={
                        "vector_score": prev.vector_score if prev.vector_score is not None else chunk.vector_score,
                        "keyword_score": prev.keyword_score if prev.keyword_score is not None else chunk.keyword_score,
                    }
                )

    merged: list[RetrievedChunk] = []
    for cid, score in fused_scores.items():
        merged.append(
            best_chunk[cid].model_copy(
                update={
                    "rrf_score": round(score, 6),
                    "final_score": round(score, 6),
                }
            )
        )
    merged.sort(key=lambda c: c.final_score, reverse=True)
    return merged


def _base_scoped_query(
    user: User,
    document_ids: list[str] | None,
    document_type: str | None,
    uploaded_after: datetime | None = None,
    uploaded_before: datetime | None = None,
    document_status: str = "completed",
):
    stmt = (
        select(DocumentChunk, Document)
        .join(Document, Document.id == DocumentChunk.document_id)
        .where(
            DocumentChunk.user_id == user.id,
            Document.user_id == user.id,
            Document.processing_status == document_status,
        )
    )
    if document_ids:
        stmt = stmt.where(DocumentChunk.document_id.in_(document_ids))
    if document_type:
        stmt = stmt.where(Document.document_type == document_type)
    if uploaded_after is not None:
        stmt = stmt.where(Document.created_at >= uploaded_after)
    if uploaded_before is not None:
        stmt = stmt.where(Document.created_at <= uploaded_before)
    return stmt


def semantic_retrieve_chunks(
    db: Session,
    user: User,
    query: str,
    *,
    top_k: int = 5,
    similarity_threshold: float | None = None,
    document_ids: list[str] | None = None,
    document_type: str | None = None,
    uploaded_after: datetime | None = None,
    uploaded_before: datetime | None = None,
    document_status: str = "completed",
    embedding_service: GeminiEmbeddingService | None = None,
) -> list[RetrievedChunk]:
    """Retrieve user-owned chunks ranked by pgvector cosine similarity."""
    cfg = get_rag_config()
    threshold = similarity_threshold if similarity_threshold is not None else cfg.similarity_threshold
    emb_cfg = embedding_service.config if embedding_service else get_embedding_config("query")
    if embedding_service is None and not emb_cfg.is_configured:
        return []

    query_emb = embed_rag_query(query, embedding_service=embedding_service)
    query_vec = query_emb.vector
    dialect = db.get_bind().dialect.name
    base_stmt = _base_scoped_query(
        user,
        document_ids,
        document_type,
        uploaded_after=uploaded_after,
        uploaded_before=uploaded_before,
        document_status=document_status,
    ).where(DocumentChunk.embedding.is_not(None))

    results: list[RetrievedChunk] = []
    if dialect == "postgresql":
        dist_expr = DocumentChunk.embedding.cosine_distance(query_vec).label("distance")
        rows = db.execute(base_stmt.add_columns(dist_expr).order_by(dist_expr.asc()).limit(top_k * 2)).all()
        for chunk, doc, dist in rows:
            sim = max(-1.0, min(1.0, 1.0 - float(dist)))
            if sim < threshold:
                continue
            results.append(
                RetrievedChunk(
                    chunk_id=chunk.id,
                    document_id=doc.id,
                    filename=doc.filename,
                    document_type=doc.document_type,
                    chunk_index=chunk.chunk_index,
                    page_number=chunk.page_number,
                    content=chunk.content,
                    vector_score=round(sim, 4),
                    final_score=round(max(0.0, sim), 4),
                    metadata=chunk.chunk_metadata or {},
                )
            )
        return results[:top_k]

    # Isolated SQLite test fallback
    rows = db.execute(base_stmt).all()
    scored: list[tuple[DocumentChunk, Document, float]] = []
    for chunk, doc in rows:
        if not chunk.embedding or len(chunk.embedding) != len(query_vec):
            continue
        sim = cosine_similarity(query_vec, list(chunk.embedding))
        if sim >= threshold:
            scored.append((chunk, doc, sim))
    scored.sort(key=lambda item: item[2], reverse=True)
    return [
        RetrievedChunk(
            chunk_id=chunk.id,
            document_id=doc.id,
            filename=doc.filename,
            document_type=doc.document_type,
            chunk_index=chunk.chunk_index,
            page_number=chunk.page_number,
            content=chunk.content,
            vector_score=round(sim, 4),
            final_score=round(max(0.0, sim), 4),
            metadata=chunk.chunk_metadata or {},
        )
        for chunk, doc, sim in scored[:top_k]
    ]


def keyword_retrieve_chunks(
    db: Session,
    user: User,
    query: str,
    *,
    top_k: int = 5,
    document_ids: list[str] | None = None,
    document_type: str | None = None,
    uploaded_after: datetime | None = None,
    uploaded_before: datetime | None = None,
    document_status: str = "completed",
) -> list[RetrievedChunk]:
    """Retrieve user-owned chunks using PostgreSQL full-text search (SQLite fallback in tests)."""
    dialect = db.get_bind().dialect.name
    base_stmt = _base_scoped_query(
        user,
        document_ids,
        document_type,
        uploaded_after=uploaded_after,
        uploaded_before=uploaded_before,
        document_status=document_status,
    )

    if dialect == "postgresql":
        ts_vec = func.to_tsvector("english", DocumentChunk.content)
        ts_q = func.plainto_tsquery("english", query)
        rank_expr = func.ts_rank_cd(ts_vec, ts_q).label("kw_score")
        rows = db.execute(
            base_stmt.add_columns(rank_expr)
            .where(ts_vec.op("@@")(ts_q))
            .order_by(rank_expr.desc())
            .limit(top_k * 2)
        ).all()
        return [
            RetrievedChunk(
                chunk_id=chunk.id,
                document_id=doc.id,
                filename=doc.filename,
                document_type=doc.document_type,
                chunk_index=chunk.chunk_index,
                page_number=chunk.page_number,
                content=chunk.content,
                keyword_score=round(float(score), 4),
                final_score=round(float(score), 4),
                metadata=chunk.chunk_metadata or {},
            )
            for chunk, doc, score in rows[:top_k]
        ]

    # SQLite term-overlap fallback for isolated unit tests
    q_terms = {t.lower() for t in _WORD_RE.findall(query)}
    if not q_terms:
        return []
    rows = db.execute(base_stmt).all()
    scored: list[tuple[DocumentChunk, Document, float]] = []
    for chunk, doc in rows:
        c_terms = [t.lower() for t in _WORD_RE.findall(chunk.content)]
        hits = sum(1 for t in c_terms if t in q_terms)
        unique_hits = len(q_terms.intersection(set(c_terms)))
        if unique_hits > 0:
            score = (unique_hits / len(q_terms)) + (0.01 * hits)
            scored.append((chunk, doc, score))
    scored.sort(key=lambda item: item[2], reverse=True)
    return [
        RetrievedChunk(
            chunk_id=chunk.id,
            document_id=doc.id,
            filename=doc.filename,
            document_type=doc.document_type,
            chunk_index=chunk.chunk_index,
            page_number=chunk.page_number,
            content=chunk.content,
            keyword_score=round(score, 4),
            final_score=round(min(1.0, score), 4),
            metadata=chunk.chunk_metadata or {},
        )
        for chunk, doc, score in scored[:top_k]
    ]


def hybrid_retrieve_chunks(
    db: Session,
    user: User,
    query: str,
    *,
    mode: str = "hybrid",
    top_k: int | None = None,
    similarity_threshold: float | None = None,
    document_ids: list[str] | None = None,
    document_type: str | None = None,
    uploaded_after: datetime | None = None,
    uploaded_before: datetime | None = None,
    document_status: str = "completed",
    embedding_service: GeminiEmbeddingService | None = None,
    enable_reranking: bool | None = None,
) -> list[RetrievedChunk]:
    """Run semantic, keyword, or RRF hybrid retrieval with optional deterministic reranking."""
    cfg = get_rag_config()
    limit = top_k if top_k is not None else cfg.top_k
    should_rerank = cfg.enable_reranking if enable_reranking is None else enable_reranking
    candidate_k = limit * 2

    if mode == "semantic":
        raw = semantic_retrieve_chunks(
            db, user, query, top_k=candidate_k,
            similarity_threshold=similarity_threshold,
            document_ids=document_ids, document_type=document_type,
            uploaded_after=uploaded_after, uploaded_before=uploaded_before,
            document_status=document_status,
            embedding_service=embedding_service,
        )
        return rerank_chunks(query, raw, top_k=limit, enabled=should_rerank)

    if mode == "keyword":
        raw = keyword_retrieve_chunks(
            db, user, query, top_k=candidate_k,
            document_ids=document_ids, document_type=document_type,
            uploaded_after=uploaded_after, uploaded_before=uploaded_before,
            document_status=document_status,
        )
        return rerank_chunks(query, raw, top_k=limit, enabled=should_rerank)

    vec_hits = semantic_retrieve_chunks(
        db, user, query, top_k=candidate_k,
        similarity_threshold=similarity_threshold,
        document_ids=document_ids, document_type=document_type,
        uploaded_after=uploaded_after, uploaded_before=uploaded_before,
        document_status=document_status,
        embedding_service=embedding_service,
    )
    kw_hits = keyword_retrieve_chunks(
        db, user, query, top_k=candidate_k,
        document_ids=document_ids, document_type=document_type,
        uploaded_after=uploaded_after, uploaded_before=uploaded_before,
        document_status=document_status,
    )
    ranked_lists = [lst for lst in (vec_hits, kw_hits) if lst]
    if not ranked_lists:
        return []
    fused = reciprocal_rank_fusion(ranked_lists, rrf_k=cfg.rrf_k)
    return rerank_chunks(query, fused, top_k=limit, enabled=should_rerank)
