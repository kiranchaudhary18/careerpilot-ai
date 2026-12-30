"""RAG generation subpackage: prompts, citation validation, and chat generation."""

from app.ai.rag.generation.citation_builder import (
    build_knowledge_chat_response,
    validate_and_build_answer,
)
from app.ai.rag.generation.rag_generator import (
    generate_grounded_answer,
    generate_knowledge_chat_response,
)
from app.ai.rag.generation.rag_prompts import (
    RAG_ANSWER_PROMPT_VERSION,
    RAG_SYSTEM_INSTRUCTION,
)

__all__ = [
    "RAG_ANSWER_PROMPT_VERSION",
    "RAG_SYSTEM_INSTRUCTION",
    "validate_and_build_answer",
    "build_knowledge_chat_response",
    "generate_grounded_answer",
    "generate_knowledge_chat_response",
]
