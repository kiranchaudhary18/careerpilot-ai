"""RAG ingestion subpackage: validation, extraction, loader, and ingestion pipeline."""

from app.ai.rag.ingestion._pipeline import ingest_document
from app.ai.rag.ingestion.document_loader import load_document_pages
from app.ai.rag.ingestion.document_validator import validate_document_file_format
from app.ai.rag.ingestion.text_extractor import (
    load_docx_pages,
    load_pdf_pages,
    load_txt_pages,
)

__all__ = [
    "ingest_document",
    "load_document_pages",
    "validate_document_file_format",
    "load_pdf_pages",
    "load_docx_pages",
    "load_txt_pages",
]
