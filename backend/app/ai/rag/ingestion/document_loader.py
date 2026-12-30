"""Unified document loader dispatching validated PDF/DOCX/TXT extraction."""

from app.ai.rag.document_loader import load_document_pages
from app.ai.rag.ingestion import document_validator, text_extractor

__all__ = ["load_document_pages", "document_validator", "text_extractor"]
