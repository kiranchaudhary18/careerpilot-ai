"""Advanced RAG knowledge-base document upload, search, and Q&A endpoints."""

from typing import Annotated

from fastapi import APIRouter, Depends, File, Form, Query, UploadFile, status
from sqlalchemy.orm import Session

from app.ai.rag.generation.rag_generator import generate_knowledge_chat_response
from app.ai.rag.rag_pipeline import run_rag_pipeline
from app.ai.rag.schemas.answer import (
    KnowledgeAskRequest,
    KnowledgeChatRequest,
    KnowledgeChatResponse,
    RAGAnswerResponse,
)
from app.ai.rag.schemas.document import (
    DocumentChunkResponse,
    DocumentResponse,
    PaginatedChunksResponse,
    PaginatedDocumentsResponse,
)
from app.ai.rag.schemas.retrieval import (
    KnowledgeSearchRequest,
    KnowledgeSearchResponse,
    PaginatedSearchHistoryResponse,
    SearchHistoryItem,
)
from app.ai.rag.services.document_service import (
    delete_user_document,
    get_user_document,
    list_document_chunks,
    list_user_documents,
    reprocess_user_document,
    upload_and_ingest_document,
    validate_owned_document_ids,
)
from app.ai.rag.services.retrieval_service import (
    list_search_history,
    record_search_history,
    search_user_knowledge,
)
from app.api.dependencies.auth import get_current_user
from app.db.session import get_db
from app.models.document import Document
from app.models.user import User
from app.schemas.auth import MessageResponse

router = APIRouter(prefix="/knowledge", tags=["Knowledge Base (RAG)"])


@router.post(
    "/documents/upload",
    response_model=DocumentResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Upload and ingest a PDF, DOCX, or TXT knowledge document",
)
async def upload_document_endpoint(
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
    file: UploadFile = File(..., description="PDF, DOCX, or TXT file."),
    document_type: str = Form(
        default="other",
        description="resume | job_description | career_guidance | technical_learning | interview_prep | other",
    ),
) -> Document:
    return await upload_and_ingest_document(
        db,
        current_user,
        file,
        document_type=document_type,
    )


@router.get(
    "/documents",
    response_model=PaginatedDocumentsResponse,
    summary="List authenticated user's knowledge documents",
)
def list_documents_endpoint(
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
    document_type: str | None = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
) -> PaginatedDocumentsResponse:
    rows, total = list_user_documents(
        db,
        current_user,
        document_type=document_type,
        page=page,
        page_size=page_size,
    )
    return PaginatedDocumentsResponse(
        items=[DocumentResponse.model_validate(r) for r in rows],
        total=total,
        page=page,
        page_size=page_size,
    )


@router.get(
    "/documents/{document_id}",
    response_model=DocumentResponse,
    summary="Get metadata for a single owned document",
)
def get_document_endpoint(
    document_id: str,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> Document:
    return get_user_document(db, current_user, document_id)


@router.delete(
    "/documents/{document_id}",
    response_model=MessageResponse,
    summary="Delete an owned document and cascade-remove its chunks",
)
def delete_document_endpoint(
    document_id: str,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> MessageResponse:
    delete_user_document(db, current_user, document_id)
    return MessageResponse(status="success", message="Document deleted successfully")


@router.post(
    "/documents/{document_id}/reprocess",
    response_model=DocumentResponse,
    summary="Re-extract, rechunk, and re-embed an owned document",
)
def reprocess_document_endpoint(
    document_id: str,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> Document:
    return reprocess_user_document(db, current_user, document_id)


@router.get(
    "/documents/{document_id}/chunks",
    response_model=PaginatedChunksResponse,
    summary="List paginated chunks belonging to an owned knowledge document",
)
def list_document_chunks_endpoint(
    document_id: str,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
) -> PaginatedChunksResponse:
    chunks, total = list_document_chunks(
        db,
        current_user,
        document_id,
        page=page,
        page_size=page_size,
    )
    items = [
        DocumentChunkResponse(
            id=c.id,
            document_id=c.document_id,
            chunk_index=c.chunk_index,
            page_number=c.page_number,
            start_position=c.start_position,
            end_position=c.end_position,
            content=c.content,
            embedding_model=c.embedding_model,
            token_count=c.token_count,
            metadata=c.chunk_metadata or {},
            created_at=c.created_at,
        )
        for c in chunks
    ]
    return PaginatedChunksResponse(
        document_id=document_id,
        items=items,
        total=total,
        page=page,
        page_size=page_size,
    )


@router.post(
    "/search",
    response_model=KnowledgeSearchResponse,
    summary="Search authenticated user's document chunks (semantic, keyword, or hybrid RRF)",
)
def search_knowledge_endpoint(
    payload: KnowledgeSearchRequest,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> KnowledgeSearchResponse:
    scoped_ids = validate_owned_document_ids(db, current_user, payload.document_ids)
    items = search_user_knowledge(
        db,
        current_user,
        query=payload.query,
        mode=payload.mode,
        top_k=payload.top_k,
        document_ids=scoped_ids,
        document_type=payload.document_type,
        uploaded_after=payload.uploaded_after,
        uploaded_before=payload.uploaded_before,
        document_status=payload.document_status,
    )
    record_search_history(
        db,
        current_user,
        query=payload.query,
        mode=payload.mode,
        result_count=len(items),
        filters={
            "document_ids": scoped_ids,
            "document_type": payload.document_type,
            "uploaded_after": payload.uploaded_after.isoformat() if payload.uploaded_after else None,
            "uploaded_before": payload.uploaded_before.isoformat() if payload.uploaded_before else None,
            "document_status": payload.document_status,
            "top_k": payload.top_k,
        },
    )
    return KnowledgeSearchResponse(
        query=payload.query,
        mode=payload.mode,
        total=len(items),
        items=items,
    )


@router.get(
    "/search/history",
    response_model=PaginatedSearchHistoryResponse,
    summary="List paginated knowledge-base search history for the authenticated user",
)
def search_history_endpoint(
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
) -> PaginatedSearchHistoryResponse:
    rows, total = list_search_history(db, current_user, page=page, page_size=page_size)
    return PaginatedSearchHistoryResponse(
        items=[SearchHistoryItem.model_validate(r) for r in rows],
        total=total,
        page=page,
        page_size=page_size,
    )


@router.post(
    "/chat",
    response_model=KnowledgeChatResponse,
    summary="Grounded RAG Q&A returning answer, sufficiency flag, citations, and limitations",
)
def chat_knowledge_endpoint(
    payload: KnowledgeChatRequest,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> KnowledgeChatResponse:
    return generate_knowledge_chat_response(
        db,
        current_user,
        question=payload.question,
        document_ids=payload.document_ids,
    )


@router.post(
    "/ask",
    response_model=RAGAnswerResponse,
    summary="Answer a question strictly grounded in uploaded documents with citations",
)
def ask_knowledge_endpoint(
    payload: KnowledgeAskRequest,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> RAGAnswerResponse:
    return run_rag_pipeline(
        db,
        current_user,
        question=payload.question,
        document_ids=payload.document_ids,
        document_type=payload.document_type,
        conversation_id=payload.conversation_id,
        top_k=payload.top_k,
    )
