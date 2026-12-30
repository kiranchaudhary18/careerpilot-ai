"""Document format validator rejecting unsafe or spoofed files."""

from app.ai.rag.document_loader import (
    DOCX_REQUIRED_MEMBERS,
    DOCX_ZIP_MAGIC,
    PDF_MAGIC,
    validate_document_file_format,
)

__all__ = [
    "PDF_MAGIC",
    "DOCX_ZIP_MAGIC",
    "DOCX_REQUIRED_MEMBERS",
    "validate_document_file_format",
]
