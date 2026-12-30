"""Evaluation runner CLI entry point for `python -m app.ai.rag.evaluation.evaluation_runner`."""

from app.ai.rag.evaluations.rag_evaluation_runner import (
    DATASET_PATH,
    RAGEvalReport,
    main,
    run_rag_evaluation,
)

__all__ = ["DATASET_PATH", "RAGEvalReport", "run_rag_evaluation", "main"]

if __name__ == "__main__":
    main()
