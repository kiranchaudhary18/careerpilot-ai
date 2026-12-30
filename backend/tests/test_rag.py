"""Comprehensive Pytest suite for Advanced RAG ingestion, hybrid RRF, citations, and agent tool."""

import hashlib
from pathlib import Path
from unittest.mock import MagicMock

import fitz
import pytest
from docx import Document as DocxDocument
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.ai.agents.career_agent import CareerAgent
from app.ai.agents.nodes import TOOL_REGISTRY, AgentModelTurn, AgentToolCall
from app.ai.client import GeminiClient
from app.ai.rag.chunking import split_pages_into_chunks
from app.ai.rag.citations import validate_and_build_answer
from app.ai.rag.context_builder import build_rag_context
from app.ai.rag.document_loader import load_document_pages
from app.ai.rag.evaluations.rag_evaluation_runner import run_rag_evaluation
from app.ai.rag.rag_pipeline import run_rag_pipeline
from app.ai.rag.reranker import rerank_chunks
from app.ai.rag.retrieval import hybrid_retrieve_chunks, reciprocal_rank_fusion
from app.ai.rag.schemas.answer import GeneratedAnswerDraft
from app.ai.rag.schemas.chunk import LoadedPage
from app.ai.rag.schemas.retrieval import RetrievedChunk
from app.ai.rag.services.document_service import ingest_document
from app.ai.services.embedding_service import (
    EmbeddingConfig,
    EmbeddingResult,
    GeminiEmbeddingService,
)
from app.ai.utils.token_counter import TokenUsage
from app.core.exceptions import BadRequestError, UnprocessableDocumentError
from app.models.document import Document, DocumentChunk
from app.models.user import User
from tests.conftest import register_and_login


def _fake_embed_service(vec_map: dict[str, list[float]] | None = None, default_vec: list[float] | None = None):
    fallback = default_vec or [0.8, 0.2, 0.0, 0.0]
    cfg = EmbeddingConfig(
        api_key="mocked",
        model_name="gemini-embedding-001",
        dimensions=len(fallback),
        task_type="RETRIEVAL_DOCUMENT",
        batch_size=10,
        timeout_seconds=30,
        version="v1.0",
    )
    svc = MagicMock(spec=GeminiEmbeddingService)
    svc.config = cfg

    def _pick(text: str) -> list[float]:
        if vec_map:
            low = text.lower()
            for key, vec in vec_map.items():
                if key.lower() in low:
                    return list(vec)
        return list(fallback)

    def _embed_one(text: str, *, task_type=None, title=None):
        return EmbeddingResult(
            vector=_pick(text),
            model_name=cfg.model_name,
            dimensions=cfg.dimensions,
            task_type=task_type or cfg.task_type,
            content_hash=hashlib.sha256(text.encode("utf-8")).hexdigest(),
            embedding_version=cfg.version,
        )

    def _embed_batch(texts: list[str], *, task_type=None, titles=None):
        return [_embed_one(t, task_type=task_type) for t in texts]

    svc.embed_text.side_effect = _embed_one
    svc.embed_batch.side_effect = _embed_batch
    return svc


def _fake_rag_gemini(answer: str = "RAG grounds answers in retrieved pages.", cited_ids: list[str] | None = None, insufficient: bool = False):
    client = MagicMock(spec=GeminiClient)
    client.model_name = "gemini-2.5-flash"
    client.generate_structured.return_value = (
        GeneratedAnswerDraft(
            answer=answer,
            confidence="low" if insufficient else "high",
            cited_chunk_ids=cited_ids or [],
            insufficient_context=insufficient,
        ),
        TokenUsage(input_tokens=200, output_tokens=60),
    )
    return client


def _make_pdf(path: Path, pages: list[str]) -> Path:
    doc = fitz.open()
    for text in pages:
        p = doc.new_page()
        p.insert_text((72, 72), text)
    doc.save(str(path))
    doc.close()
    return path


def _make_docx(path: Path, paragraphs: list[str]) -> Path:
    doc = DocxDocument()
    for text in paragraphs:
        doc.add_paragraph(text)
    doc.save(str(path))
    return path


def test_rag_loaders_pdf_docx_txt_and_invalid(tmp_path: Path) -> None:
    pdf = _make_pdf(tmp_path / "guide.pdf", ["Page one RAG basics", "Page two citation grounding"])
    pdf_pages = load_document_pages(pdf, ".pdf", "guide.pdf")
    assert len(pdf_pages) == 2
    assert pdf_pages[1].page_number == 2

    docx = _make_docx(tmp_path / "notes.docx", ["FastAPI backend notes", "PostgreSQL pgvector"])
    docx_pages = load_document_pages(docx, ".docx", "notes.docx")
    assert len(docx_pages) == 1
    assert "pgvector" in docx_pages[0].content

    txt = tmp_path / "study.txt"
    txt.write_text("Machine learning study guide about embeddings.", encoding="utf-8")
    assert "embeddings" in load_document_pages(txt, ".txt", "study.txt")[0].content

    # Empty TXT and invalid extension
    empty_txt = tmp_path / "empty.txt"
    empty_txt.write_text("   \n ", encoding="utf-8")
    with pytest.raises(UnprocessableDocumentError):
        load_document_pages(empty_txt, ".txt", "empty.txt")

    exe_fake = tmp_path / "evil.exe"
    exe_fake.write_bytes(b"MZbinary")
    with pytest.raises(BadRequestError):
        load_document_pages(exe_fake, ".exe", "evil.exe")


def test_recursive_chunking_overlap_and_metadata() -> None:
    long_text = "\n\n".join(
        [f"Section {i}: " + ("vector retrieval grounding context " * 12) for i in range(6)]
    )
    chunks = split_pages_into_chunks(
        [LoadedPage(page_number=3, content=long_text, source_filename="guide.pdf")],
        document_type="technical_learning",
        chunk_size=300,
        chunk_overlap=50,
    )
    assert len(chunks) >= 4
    assert all(c.content.strip() for c in chunks)
    assert all(c.page_number == 3 for c in chunks)
    assert [c.chunk_index for c in chunks] == list(range(len(chunks)))
    assert all(c.metadata["document_type"] == "technical_learning" for c in chunks)


def test_hybrid_rrf_reranker_and_citation_validation() -> None:
    c1 = RetrievedChunk(
        chunk_id="c1", document_id="d1", filename="a.pdf", document_type="other",
        chunk_index=0, page_number=1, content="RAG uses pgvector cosine similarity search.",
        vector_score=0.9, final_score=0.9,
    )
    c2 = RetrievedChunk(
        chunk_id="c2", document_id="d1", filename="a.pdf", document_type="other",
        chunk_index=1, page_number=2, content="Unrelated cooking notes about pasta.",
        vector_score=0.7, final_score=0.7,
    )
    fused = reciprocal_rank_fusion([[c1, c2], [c1]], rrf_k=60)
    assert fused[0].chunk_id == "c1"
    assert fused[0].rrf_score is not None

    reranked = rerank_chunks("pgvector cosine search", fused, top_k=2, enabled=True)
    assert reranked[0].chunk_id == "c1"
    assert reranked[0].rerank_score is not None

    # Fabricated citation ID MUST be dropped by validator
    draft = GeneratedAnswerDraft(
        answer="RAG uses pgvector.",
        confidence="high",
        cited_chunk_ids=["c1", "fabricated-id-999"],
        insufficient_context=False,
    )
    validated = validate_and_build_answer(draft, reranked)
    assert [s.chunk_id for s in validated.sources] == ["c1"]

    prompt, selected = build_rag_context("Explain RAG", reranked)
    assert "<untrusted_retrieved_evidence>" in prompt
    assert len(selected) == 2


def test_document_upload_duplicate_isolation_and_delete(
    client: TestClient,
    db_session: Session,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    rag_dir = tmp_path / "knowledge"
    rag_dir.mkdir(parents=True, exist_ok=True)
    from app.core.config import get_settings

    settings = get_settings()
    monkeypatch.setattr(settings.__class__, "resolved_rag_storage_dir", property(lambda self: rag_dir))

    user_a_json, token_a = register_and_login(client, email="raga@example.com")
    user_b_json, token_b = register_and_login(client, email="ragb@example.com")
    headers_a = {"Authorization": f"Bearer {token_a}"}
    headers_b = {"Authorization": f"Bearer {token_b}"}

    txt_content = b"Retrieval-Augmented Generation grounds answers in private user notes."
    up = client.post(
        "/api/v1/knowledge/documents/upload",
        headers=headers_a,
        files={"file": ("rag_notes.txt", txt_content, "text/plain")},
        data={"document_type": "technical_learning"},
    )
    assert up.status_code == 201
    doc_id = up.json()["id"]
    assert up.json()["total_chunks"] == 1
    assert up.json()["processing_status"] == "completed"
    assert "file_path" not in up.json()

    # Duplicate upload rejected by SHA-256 hash
    dup = client.post(
        "/api/v1/knowledge/documents/upload",
        headers=headers_a,
        files={"file": ("rag_notes_copy.txt", txt_content, "text/plain")},
    )
    assert dup.status_code == 409

    # Cross-user isolation on GET, DELETE, and search
    assert client.get(f"/api/v1/knowledge/documents/{doc_id}", headers=headers_b).status_code == 404
    assert client.delete(f"/api/v1/knowledge/documents/{doc_id}", headers=headers_b).status_code == 404

    user_b = db_session.get(User, user_b_json["id"])
    assert hybrid_retrieve_chunks(db_session, user_b, "Retrieval-Augmented Generation", mode="keyword") == []

    # Delete removes document & cascades chunks
    assert client.delete(f"/api/v1/knowledge/documents/{doc_id}", headers=headers_a).status_code == 200
    assert db_session.query(DocumentChunk).filter_by(document_id=doc_id).count() == 0


def test_rag_pipeline_grounded_answer_and_langgraph_tool(
    client: TestClient,
    db_session: Session,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    rag_dir = tmp_path / "knowledge2"
    rag_dir.mkdir(parents=True, exist_ok=True)
    from app.core.config import get_settings

    settings = get_settings()
    monkeypatch.setattr(settings.__class__, "resolved_rag_storage_dir", property(lambda self: rag_dir))

    user_json, token = register_and_login(client, email="ragpipe@example.com")
    user = db_session.get(User, user_json["id"])
    assert user is not None

    pdf_path = _make_pdf(
        rag_dir / "stored_notes.pdf",
        ["RAG combines pgvector retrieval with grounded Gemini answers and page citations."],
    )
    doc = Document(
        user_id=user.id,
        filename="ml_notes.pdf",
        stored_filename="stored_notes.pdf",
        document_type="technical_learning",
        file_path="storage/knowledge/stored_notes.pdf",
        file_hash=hashlib.sha256(pdf_path.read_bytes()).hexdigest(),
        processing_status="pending",
    )
    db_session.add(doc)
    db_session.commit()
    db_session.refresh(doc)

    fake_emb = _fake_embed_service(default_vec=[0.95, 0.05, 0.0, 0.0])
    ingest_document(db_session, doc, embedding_service=fake_emb)
    chunk = db_session.query(DocumentChunk).filter_by(document_id=doc.id).first()
    assert chunk is not None

    answer = run_rag_pipeline(
        db_session,
        user,
        question="How does RAG work in my notes?",
        embedding_service=fake_emb,
        gemini_client=_fake_rag_gemini(cited_ids=[chunk.id]),
    )
    assert answer.insufficient_context is False
    assert len(answer.sources) == 1
    assert answer.sources[0].filename == "ml_notes.pdf"

    # Verify tool registration & execution inside LangGraph agent
    assert "query_user_knowledge" in TOOL_REGISTRY

    class ScriptedLLM:
        def __init__(self):
            self.step = 0

        def invoke(self, *, system_instruction, messages, tools):
            self.step += 1
            if self.step == 1:
                return AgentModelTurn(
                    tool_calls=[
                        AgentToolCall(
                            id="rag-1",
                            name="query_user_knowledge",
                            args={"question": "What is in my notes?"},
                        )
                    ]
                )
            return AgentModelTurn(text="Based on ml_notes.pdf page 1, RAG grounds answers with citations.")

    agent = CareerAgent(
        db=db_session,
        user=user,
        llm_client=ScriptedLLM(),
        gemini_client=_fake_rag_gemini(cited_ids=[chunk.id]),
    )
    res = agent.run(conversation_id="conv-rag", user_query="Explain my notes", history_messages=[])
    assert res.tool_results[0]["tool_name"] == "query_user_knowledge"
    assert res.tool_results[0]["status"] == "success"


def test_offline_rag_evaluation_metrics() -> None:
    report = run_rag_evaluation(mode="offline", top_k=3)
    assert report.total_cases == 10
    assert report.cross_user_leaks == 0
    assert report.citation_correctness_rate == 100.0
    assert report.faithfulness_rate == 100.0
    assert report.mrr == 1.0
    assert 0.0 <= report.context_precision <= 1.0
    assert report.context_recall == 1.0


def test_chunks_offsets_chat_history_filters_and_search_kb_tool(
    client: TestClient,
    db_session: Session,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    rag_dir = tmp_path / "knowledge3"
    rag_dir.mkdir(parents=True, exist_ok=True)
    from app.ai.rag.embeddings.document_embedding import detect_incompatible_chunks
    from app.ai.rag.generation.rag_generator import generate_knowledge_chat_response
    from app.ai.rag.ingestion import ingest_document as subpkg_ingest
    from app.ai.rag.retrieval.hybrid_retriever import hybrid_retrieve_chunks as subpkg_hybrid
    from app.ai.rag.retrieval.retrieval_filters import RetrievalFilters
    from app.ai.rag.retrieval.vector_retriever import semantic_retrieve_chunks as subpkg_vec
    from app.core.config import get_settings

    settings = get_settings()
    monkeypatch.setattr(settings.__class__, "resolved_rag_storage_dir", property(lambda self: rag_dir))

    user_a_json, token_a = register_and_login(client, email="ragc@example.com")
    _user_b_json, token_b = register_and_login(client, email="ragd@example.com")
    headers_a = {"Authorization": f"Bearer {token_a}"}
    headers_b = {"Authorization": f"Bearer {token_b}"}

    # Upload document verifying file_type, file_size, total_pages
    up = client.post(
        "/api/v1/knowledge/documents/upload",
        headers=headers_a,
        files={
            "file": (
                "decorators_guide.txt",
                b"Python decorators wrap functions cleanly to add logging, retries, or authentication.",
                "text/plain",
            )
        },
        data={"document_type": "interview_prep"},
    )
    assert up.status_code == 201
    doc_data = up.json()
    doc_id = doc_data["id"]
    assert doc_data["file_type"] == "txt"
    assert doc_data["file_size"] > 0
    assert doc_data["total_pages"] == 1

    # Paginated chunks endpoint with start_position / end_position & owner isolation
    chunks_resp = client.get(
        f"/api/v1/knowledge/documents/{doc_id}/chunks?page=1&page_size=10",
        headers=headers_a,
    )
    assert chunks_resp.status_code == 200
    chunk_items = chunks_resp.json()["items"]
    assert len(chunk_items) == 1
    assert chunk_items[0]["start_position"] == 0
    assert chunk_items[0]["end_position"] > 0
    assert client.get(f"/api/v1/knowledge/documents/{doc_id}/chunks", headers=headers_b).status_code == 404

    # Search records user-scoped search history without leaking to another user
    search_resp = client.post(
        "/api/v1/knowledge/search",
        headers=headers_a,
        json={
            "query": "Python decorators",
            "mode": "keyword",
            "document_ids": [doc_id],
            "document_status": "completed",
            "uploaded_after": "2020-01-01T00:00:00Z",
        },
    )
    assert search_resp.status_code == 200
    assert search_resp.json()["total"] == 1

    # Cross-user document_ids rejected on search and chat
    assert (
        client.post(
            "/api/v1/knowledge/search",
            headers=headers_b,
            json={"query": "decorators", "mode": "keyword", "document_ids": [doc_id]},
        ).status_code
        == 404
    )
    assert (
        client.post(
            "/api/v1/knowledge/chat",
            headers=headers_b,
            json={"question": "What are decorators?", "document_ids": [doc_id]},
        ).status_code
        == 404
    )

    hist_a = client.get("/api/v1/knowledge/search/history", headers=headers_a)
    assert hist_a.status_code == 200
    assert hist_a.json()["total"] == 1
    assert hist_a.json()["items"][0]["query"] == "Python decorators"
    hist_b = client.get("/api/v1/knowledge/search/history", headers=headers_b)
    assert hist_b.status_code == 200
    assert hist_b.json()["total"] == 0

    # Incompatible embedding detection catches unembedded chunk
    incompatible = detect_incompatible_chunks(db_session, document_id=doc_id, user_id=user_a_json["id"])
    assert len(incompatible) == 1

    # Reprocess with mocked embeddings & test /chat generation helper
    user_a = db_session.get(User, user_a_json["id"])
    doc = db_session.get(Document, doc_id)
    assert user_a is not None and doc is not None
    fake_emb = _fake_embed_service(default_vec=[0.9, 0.1, 0.0, 0.0])
    subpkg_ingest(db_session, doc, embedding_service=fake_emb, reprocess=True)
    reproc_chunk = db_session.query(DocumentChunk).filter_by(document_id=doc_id).first()
    assert reproc_chunk is not None

    chat_res = generate_knowledge_chat_response(
        db_session,
        user_a,
        question="Explain Python decorators from my guide.",
        document_ids=[doc_id],
        embedding_service=fake_emb,
        gemini_client=_fake_rag_gemini(
            answer="Decorators wrap functions to add reusable behavior.",
            cited_ids=[reproc_chunk.id],
        ),
    )
    assert chat_res.has_sufficient_context is True
    assert len(chat_res.sources) == 1
    assert chat_res.sources[0].supporting_excerpt
    assert chat_res.limitations == []

    # Subpackage exports & RetrievalFilters smoke check
    assert RetrievalFilters(document_ids=[doc_id]).document_status == "completed"
    assert callable(subpkg_hybrid)
    assert callable(subpkg_vec)

    # LangGraph search_knowledge_base tool registered & executable
    assert "search_knowledge_base" in TOOL_REGISTRY

    class ScriptedSearchLLM:
        def __init__(self):
            self.step = 0

        def invoke(self, *, system_instruction, messages, tools):
            self.step += 1
            if self.step == 1:
                return AgentModelTurn(
                    tool_calls=[
                        AgentToolCall(
                            id="kb-1",
                            name="search_knowledge_base",
                            args={"query": "decorators", "document_ids": [doc_id], "result_limit": 3},
                        )
                    ]
                )
            return AgentModelTurn(text="Found decorators notes in decorators_guide.txt page 1.")

    agent = CareerAgent(db=db_session, user=user_a, llm_client=ScriptedSearchLLM())
    agent_res = agent.run(conversation_id="conv-kb-search", user_query="Search decorators", history_messages=[])
    assert agent_res.tool_results[0]["tool_name"] == "search_knowledge_base"
    assert agent_res.tool_results[0]["status"] == "success"
    assert agent_res.tool_results[0]["output"]["total"] == 1
