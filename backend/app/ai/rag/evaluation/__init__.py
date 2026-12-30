"""RAG evaluation subpackage exposing dataset path, report schema, and runner."""

from app.ai.rag.evaluations.rag_evaluation_runner import (
    DATASET_PATH,
    RAGEvalReport,
    run_rag_evaluation,
)

__all__ = ["DATASET_PATH", "RAGEvalReport", "run_rag_evaluation"]
