"""RAG LangGraph tools: grounded Q&A (`query_user_knowledge`) and retrieval (`search_knowledge_base`)."""

from pydantic import BaseModel, ConfigDict, Field

from app.ai.agents.tools import ToolContext, ToolDefinition
from app.ai.rag.rag_pipeline import run_rag_pipeline
from app.ai.rag.services.document_service import validate_owned_document_ids
from app.ai.rag.services.retrieval_service import search_user_knowledge


class QueryUserKnowledgeArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")

    question: str = Field(..., min_length=1, max_length=2000)
    document_ids: list[str] | None = None
    top_k: int = Field(default=5, ge=1, le=20)


class SearchKnowledgeBaseArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")

    query: str = Field(..., min_length=1, max_length=1000)
    document_ids: list[str] | None = None
    result_limit: int = Field(default=5, ge=1, le=20)


def _run_query_user_knowledge(ctx: ToolContext, args: QueryUserKnowledgeArgs) -> dict:
    scoped_ids = validate_owned_document_ids(ctx.db, ctx.user, args.document_ids)
    answer = run_rag_pipeline(
        ctx.db,
        ctx.user,
        question=args.question,
        document_ids=scoped_ids,
        top_k=args.top_k,
        gemini_client=ctx.gemini_client,
    )
    return answer.model_dump()


def _run_search_knowledge_base(ctx: ToolContext, args: SearchKnowledgeBaseArgs) -> dict:
    """Retrieve strictly user-owned document chunks with source references & scores."""
    scoped_ids = validate_owned_document_ids(ctx.db, ctx.user, args.document_ids)
    chunks = search_user_knowledge(
        ctx.db,
        ctx.user,
        query=args.query,
        mode="hybrid",
        top_k=args.result_limit,
        document_ids=scoped_ids,
    )
    return {
        "query": args.query,
        "total": len(chunks),
        "results": [
            {
                "chunk_id": chunk.chunk_id,
                "document_id": chunk.document_id,
                "filename": chunk.filename,
                "document_type": chunk.document_type,
                "page_number": chunk.page_number,
                "content": chunk.content,
                "relevance_score": chunk.final_score,
                "vector_score": chunk.vector_score,
                "keyword_score": chunk.keyword_score,
                "rrf_score": chunk.rrf_score,
                "rerank_score": chunk.rerank_score,
            }
            for chunk in chunks
        ],
    }


QUERY_USER_KNOWLEDGE_TOOL = ToolDefinition(
    name="query_user_knowledge",
    description=(
        "Search and answer questions strictly grounded in the authenticated user's uploaded "
        "knowledge-base documents (job descriptions, study notes, resumes, career guides) "
        "with verified source citations."
    ),
    args_schema=QueryUserKnowledgeArgs,
    handler=_run_query_user_knowledge,
    parameters_json_schema={
        "type": "OBJECT",
        "properties": {
            "question": {"type": "STRING"},
            "document_ids": {"type": "ARRAY", "items": {"type": "STRING"}},
            "top_k": {"type": "INTEGER"},
        },
        "required": ["question"],
    },
)

SEARCH_KNOWLEDGE_BASE_TOOL = ToolDefinition(
    name="search_knowledge_base",
    description=(
        "Retrieve relevant excerpts with page numbers and relevance scores from the "
        "authenticated user's uploaded knowledge-base documents (interview guides, "
        "technical study notes, career documents)."
    ),
    args_schema=SearchKnowledgeBaseArgs,
    handler=_run_search_knowledge_base,
    parameters_json_schema={
        "type": "OBJECT",
        "properties": {
            "query": {"type": "STRING"},
            "document_ids": {"type": "ARRAY", "items": {"type": "STRING"}},
            "result_limit": {"type": "INTEGER"},
        },
        "required": ["query"],
    },
)
