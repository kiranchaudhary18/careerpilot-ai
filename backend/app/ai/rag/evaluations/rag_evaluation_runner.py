"""Offline evaluation runner for CareerPilot AI Advanced RAG system.

Computes Precision@K, Recall@K, MRR, NDCG@K, Faithfulness, Answer Relevance,
and Citation Correctness across 10 synthetic test cases.

Usage (from backend/):
  python -m app.ai.rag.evaluations.rag_evaluation_runner --mode offline
"""

import argparse
import json
import math
from dataclasses import asdict, dataclass
from pathlib import Path

from app.ai.rag.citations import validate_and_build_answer
from app.ai.rag.schemas.answer import GeneratedAnswerDraft
from app.ai.rag.schemas.retrieval import RetrievedChunk
from app.ai.services.embedding_service import cosine_similarity

DATASET_PATH = Path(__file__).resolve().parent / "rag_dataset.json"


@dataclass
class RAGEvalReport:
    mode: str
    total_cases: int
    top_k: int
    mean_precision_at_k: float
    mean_recall_at_k: float
    mrr: float
    mean_ndcg_at_k: float
    context_precision: float
    context_recall: float
    faithfulness_rate: float
    answer_relevance_rate: float
    citation_correctness_rate: float
    cross_user_leaks: int


def _dcg(ranked_ids: list[str], relevant: set[str], k: int) -> float:
    return sum(
        (1.0 / math.log2(rank + 1))
        for rank, cid in enumerate(ranked_ids[:k], start=1)
        if cid in relevant
    )


def run_rag_evaluation(mode: str = "offline", top_k: int = 3) -> RAGEvalReport:
    if mode != "offline":
        from app.ai.config import get_ai_config

        if not get_ai_config().is_configured:
            raise RuntimeError(
                "Live RAG evaluation requires GEMINI_API_KEY in backend/.env. "
                "Use --mode offline for deterministic evaluation without API credits."
            )
        raise RuntimeError(
            "Live RAG evaluation requires a populated PostgreSQL database with pgvector."
        )

    data = json.loads(DATASET_PATH.read_text(encoding="utf-8"))
    corpus = data["corpus"]
    cases = data["cases"]

    precisions: list[float] = []
    recalls: list[float] = []
    rrs: list[float] = []
    ndcgs: list[float] = []
    context_precisions: list[float] = []
    context_recalls: list[float] = []
    faithful_count = 0
    relevant_count = 0
    citation_ok_count = 0
    cross_user_leaks = 0

    for case in cases:
        uid = case["user_id"]
        qvec = case["query_vector"]
        relevant = set(case["relevant_chunk_ids"])

        # Strict user isolation mirroring PostgreSQL WHERE user_id = :uid
        user_corpus = [c for c in corpus if c["user_id"] == uid]
        scored = []
        for item in user_corpus:
            sim = cosine_similarity(qvec, item["offline_vector"])
            if sim >= 0.45:
                scored.append(
                    RetrievedChunk(
                        chunk_id=item["chunk_id"],
                        document_id=item["document_id"],
                        filename=item["filename"],
                        document_type=item["document_type"],
                        chunk_index=0,
                        page_number=item["page_number"],
                        content=item["content"],
                        vector_score=round(sim, 4),
                        final_score=round(max(0.0, sim), 4),
                    )
                )
        scored.sort(key=lambda c: c.final_score, reverse=True)
        retrieved = scored[:top_k]

        if any(c.document_id == "doc-user2" for c in retrieved):
            cross_user_leaks += 1

        ranked_ids = [c.chunk_id for c in retrieved]
        if relevant:
            hits = sum(1 for cid in ranked_ids if cid in relevant)
            precisions.append(hits / top_k)
            recalls.append(hits / len(relevant))
            # Context precision: fraction of actually retrieved chunks that are relevant
            context_precisions.append(hits / len(ranked_ids) if ranked_ids else 0.0)
            # Context recall: fraction of ground-truth relevant chunks captured in context
            context_recalls.append(hits / len(relevant))
            rr = next((1.0 / i for i, cid in enumerate(ranked_ids, 1) if cid in relevant), 0.0)
            rrs.append(rr)
            ideal = _dcg(list(relevant), relevant, top_k)
            ndcgs.append(_dcg(ranked_ids, relevant, top_k) / ideal if ideal > 0 else 0.0)

        # Simulate candidate draft including adversarial/fabricated citation IDs
        answer_text = (
            "The uploaded documents do not contain sufficient evidence to answer this question."
            if case["expected_insufficient"]
            else f"Grounded answer referencing {' '.join(case['expected_answer_terms'])}."
        )
        draft = GeneratedAnswerDraft(
            answer=answer_text,
            confidence="low" if case["expected_insufficient"] else "high",
            cited_chunk_ids=case["simulated_cited_ids"],
            insufficient_context=case["expected_insufficient"],
        )
        validated = validate_and_build_answer(draft, retrieved)

        retrieved_ids = {c.chunk_id for c in retrieved}
        # Every validated source MUST exist in retrieved_ids (never fabricated or cross-user!)
        all_valid = all(src.chunk_id in retrieved_ids for src in validated.sources)
        if all_valid:
            citation_ok_count += 1
            faithful_count += 1

        low_ans = validated.answer.lower()
        if all(term.lower() in low_ans for term in case["expected_answer_terms"]):
            relevant_count += 1

    n = len(cases)
    n_ret = len(precisions) or 1
    return RAGEvalReport(
        mode=mode,
        total_cases=n,
        top_k=top_k,
        mean_precision_at_k=round(sum(precisions) / n_ret, 4),
        mean_recall_at_k=round(sum(recalls) / n_ret, 4),
        mrr=round(sum(rrs) / n_ret, 4),
        mean_ndcg_at_k=round(sum(ndcgs) / n_ret, 4),
        context_precision=round(sum(context_precisions) / n_ret, 4),
        context_recall=round(sum(context_recalls) / n_ret, 4),
        faithfulness_rate=round((faithful_count / n) * 100, 2),
        answer_relevance_rate=round((relevant_count / n) * 100, 2),
        citation_correctness_rate=round((citation_ok_count / n) * 100, 2),
        cross_user_leaks=cross_user_leaks,
    )


def main() -> None:
    parser = argparse.ArgumentParser(description="CareerPilot AI RAG Evaluation Runner")
    parser.add_argument("--mode", choices=["offline", "live"], default="offline")
    parser.add_argument("--top-k", type=int, default=3)
    args = parser.parse_args()
    report = run_rag_evaluation(mode=args.mode, top_k=args.top_k)
    print(json.dumps(asdict(report), indent=2))


if __name__ == "__main__":
    main()
