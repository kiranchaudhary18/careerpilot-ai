"""Page-preserving document loader for PDF, DOCX, and TXT files."""

import zipfile
from pathlib import Path

from app.ai.rag.config import ALLOWED_DOCUMENT_EXTENSIONS
from app.ai.rag.document_cleaner import clean_document_text
from app.ai.rag.schemas.chunk import LoadedPage
from app.core.exceptions import BadRequestError, UnprocessableDocumentError

PDF_MAGIC = b"%PDF-"
DOCX_ZIP_MAGIC = b"PK\x03\x04"
DOCX_REQUIRED_MEMBERS = {"[Content_Types].xml", "word/document.xml"}


def validate_document_file_format(file_path: Path, extension: str) -> None:
    """Validate actual file content rather than trusting client-provided MIME type."""
    ext = extension.lower()
    if ext not in ALLOWED_DOCUMENT_EXTENSIONS:
        raise BadRequestError("Only PDF (.pdf), DOCX (.docx), and TXT (.txt) files are supported")

    if ext == ".pdf":
        with file_path.open("rb") as fh:
            if fh.read(len(PDF_MAGIC)) != PDF_MAGIC:
                raise BadRequestError("Invalid PDF file format")
        return

    if ext == ".docx":
        with file_path.open("rb") as fh:
            if fh.read(len(DOCX_ZIP_MAGIC)) != DOCX_ZIP_MAGIC:
                raise BadRequestError("Invalid DOCX file format")
        try:
            from app.core.config import get_settings

            settings = get_settings()
            max_uncompressed = settings.max_docx_uncompressed_mb * 1024 * 1024
            with zipfile.ZipFile(file_path, "r") as archive:
                infos = archive.infolist()
                if len(infos) > settings.max_docx_entries:
                    raise BadRequestError("DOCX archive contains too many entries")
                if sum(info.file_size for info in infos) > max_uncompressed:
                    raise BadRequestError("DOCX archive uncompressed size exceeds safety limit")
                if not DOCX_REQUIRED_MEMBERS.issubset({info.filename for info in infos}):
                    raise BadRequestError("Uploaded file is not a valid DOCX document")
        except zipfile.BadZipFile as exc:
            raise BadRequestError("Corrupted or invalid DOCX archive") from exc
        return

    if ext == ".txt":
        # Reject obvious binary payloads containing NUL bytes
        with file_path.open("rb") as fh:
            sample = fh.read(4096)
        if b"\x00" in sample:
            raise BadRequestError("TXT file appears to contain binary data")


def load_pdf_pages(file_path: Path, source_filename: str) -> list[LoadedPage]:
    """Extract PDF text page-by-page using PyMuPDF while preserving page numbers."""
    import fitz

    try:
        doc = fitz.open(str(file_path))
    except Exception as exc:
        raise UnprocessableDocumentError("PDF file is corrupted or unreadable") from exc

    pages: list[LoadedPage] = []
    try:
        if doc.needs_pass:
            raise UnprocessableDocumentError("Password-protected PDFs are not supported")
        for idx, page in enumerate(doc, start=1):
            raw = page.get_text("text") or ""
            cleaned = clean_document_text(raw)
            if cleaned:
                pages.append(
                    LoadedPage(
                        page_number=idx,
                        content=cleaned,
                        source_filename=source_filename,
                    )
                )
    finally:
        doc.close()

    if not pages:
        raise UnprocessableDocumentError(
            "No extractable text found in PDF. Scanned/image-only PDFs are not supported (no OCR)."
        )
    return pages


def load_docx_pages(file_path: Path, source_filename: str) -> list[LoadedPage]:
    """Extract DOCX paragraphs and tables cleanly in document order."""
    from docx import Document
    from docx.oxml.ns import qn

    try:
        document = Document(str(file_path))
    except Exception as exc:
        raise UnprocessableDocumentError("DOCX file is corrupted or unreadable") from exc

    parts: list[str] = []
    para_map = {p._p: p for p in document.paragraphs}
    table_map = {t._tbl: t for t in document.tables}

    for child in document.element.body:
        if child.tag == qn("w:p") and child in para_map:
            text = para_map[child].text.strip()
            if text:
                parts.append(text)
        elif child.tag == qn("w:tbl") and child in table_map:
            rows_text = []
            for row in table_map[child].rows:
                cells = [c.text.strip().replace("\n", " ") for c in row.cells if c.text.strip()]
                if cells:
                    rows_text.append(" | ".join(cells))
            if rows_text:
                parts.append("\n".join(rows_text))

    cleaned = clean_document_text("\n\n".join(parts))
    if not cleaned:
        raise UnprocessableDocumentError("No extractable text found in DOCX document")

    return [LoadedPage(page_number=1, content=cleaned, source_filename=source_filename)]


def load_txt_pages(file_path: Path, source_filename: str) -> list[LoadedPage]:
    """Load plain-text UTF-8/latin-1 document safely."""
    raw_bytes = file_path.read_bytes()
    try:
        raw_text = raw_bytes.decode("utf-8")
    except UnicodeDecodeError:
        raw_text = raw_bytes.decode("latin-1", errors="ignore")

    cleaned = clean_document_text(raw_text)
    if not cleaned:
        raise UnprocessableDocumentError("The uploaded TXT document is empty")

    return [LoadedPage(page_number=1, content=cleaned, source_filename=source_filename)]


def load_document_pages(file_path: Path, extension: str, source_filename: str) -> list[LoadedPage]:
    """Validate format and dispatch extraction returning page-numbered content."""
    if not file_path.exists() or not file_path.is_file():
        raise UnprocessableDocumentError("Stored document file not found")
    ext = extension.lower()
    validate_document_file_format(file_path, ext)

    if ext == ".pdf":
        return load_pdf_pages(file_path, source_filename)
    if ext == ".docx":
        return load_docx_pages(file_path, source_filename)
    if ext == ".txt":
        return load_txt_pages(file_path, source_filename)
    raise BadRequestError(f"Unsupported document extension: {ext}")
