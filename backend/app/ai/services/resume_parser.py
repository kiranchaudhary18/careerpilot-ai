"""PDF and DOCX resume text extraction using PyMuPDF and python-docx."""

from collections import OrderedDict
import hashlib
from pathlib import Path
import threading

from app.ai.config import get_ai_config
from app.core.exceptions import PayloadTooLargeError, UnprocessableDocumentError

# Bounded extracted-text cache keyed by (resolved_path, file_size, mtime_ns).
# Never bypasses ownership checks (callers always authorize before invoking extract_resume_text).
_EXTRACT_CACHE_MAX_ENTRIES = 128
_EXTRACT_CACHE_LOCK = threading.Lock()
_EXTRACT_CACHE: OrderedDict[tuple[str, int, int], str] = OrderedDict()


def clear_extracted_text_cache() -> None:
    with _EXTRACT_CACHE_LOCK:
        _EXTRACT_CACHE.clear()


def compute_text_sha256(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _normalize_extracted_text(text: str) -> str:
    """Clean excessive blank lines while preserving section and line boundaries."""
    lines = [line.rstrip() for line in text.replace("\r\n", "\n").replace("\r", "\n").split("\n")]
    normalized_lines: list[str] = []
    blank_streak = 0
    for line in lines:
        if line.strip():
            blank_streak = 0
            normalized_lines.append(line)
        else:
            blank_streak += 1
            if blank_streak <= 1:
                normalized_lines.append("")
    return "\n".join(normalized_lines).strip()


def extract_text_from_pdf(file_path: Path, *, max_pages: int | None = None) -> str:
    """Extract text page-by-page from a PDF using PyMuPDF.

    Rejects corrupted PDFs, page counts over limit, and empty/image-only PDFs.
    Does not pretend OCR is implemented for scanned documents.
    """
    import pymupdf

    config = get_ai_config()
    page_limit = max_pages if max_pages is not None else config.max_pdf_pages

    try:
        document = pymupdf.open(str(file_path))
    except Exception as exc:
        raise UnprocessableDocumentError(
            "The PDF file is corrupted or unreadable."
        ) from exc

    try:
        if document.needs_pass:
            raise UnprocessableDocumentError(
                "Password-protected PDFs are not supported."
            )
        if document.page_count == 0:
            raise UnprocessableDocumentError("The PDF document contains no pages.")
        if document.page_count > page_limit:
            raise PayloadTooLargeError(
                f"PDF exceeds the maximum supported page count ({page_limit} pages). "
                "Please upload a shorter resume without silent truncation."
            )

        page_texts: list[str] = []
        for idx, page in enumerate(document, start=1):
            text = page.get_text("text") or ""
            cleaned = text.strip()
            if cleaned:
                page_texts.append(f"--- Page {idx} ---\n{cleaned}")
    except (UnprocessableDocumentError, PayloadTooLargeError):
        raise
    except Exception as exc:
        raise UnprocessableDocumentError(
            "Failed to read text from the PDF document."
        ) from exc
    finally:
        document.close()

    combined = _normalize_extracted_text("\n\n".join(page_texts))
    if not combined:
        raise UnprocessableDocumentError(
            "No extractable text found in PDF. Scanned or image-only PDFs are not "
            "supported in this phase (OCR is not yet implemented)."
        )
    return combined


def extract_text_from_docx(file_path: Path) -> str:
    """Extract paragraphs and table contents from a DOCX file using python-docx."""
    from docx import Document
    from docx.oxml.ns import qn

    try:
        document = Document(str(file_path))
    except Exception as exc:
        raise UnprocessableDocumentError(
            "The DOCX file is corrupted or unreadable."
        ) from exc

    sections: list[str] = []

    # Iterate body children in document order so paragraphs and tables keep sequence.
    body = document.element.body
    para_map = {p._p: p for p in document.paragraphs}
    table_map = {t._tbl: t for t in document.tables}

    for child in body:
        if child.tag == qn("w:p") and child in para_map:
            text = para_map[child].text.strip()
            if text:
                sections.append(text)
        elif child.tag == qn("w:tbl") and child in table_map:
            table_lines: list[str] = []
            for row in table_map[child].rows:
                cells = [cell.text.strip().replace("\n", " ") for cell in row.cells]
                # Deduplicate adjacent identical merged cells cleanly
                non_empty = [c for c in cells if c]
                if non_empty:
                    table_lines.append(" | ".join(non_empty))
            if table_lines:
                sections.append("\n".join(table_lines))

    combined = _normalize_extracted_text("\n\n".join(sections))
    if not combined:
        raise UnprocessableDocumentError(
            "No extractable text found in the DOCX document."
        )
    return combined


def extract_resume_text(file_path: Path, file_type: str, *, use_cache: bool = True) -> str:
    """Dispatch extraction by validated file type with bounded file-signature caching."""
    if not file_path.exists() or not file_path.is_file():
        raise UnprocessableDocumentError("Stored resume file could not be found.")

    cache_key: tuple[str, int, int] | None = None
    if use_cache:
        try:
            st = file_path.stat()
            cache_key = (str(file_path.resolve()), st.st_size, st.st_mtime_ns)
            with _EXTRACT_CACHE_LOCK:
                cached = _EXTRACT_CACHE.get(cache_key)
                if cached is not None:
                    _EXTRACT_CACHE.move_to_end(cache_key)
                    return cached
        except OSError:
            cache_key = None

    normalized_type = file_type.lower().lstrip(".")
    if normalized_type == "pdf":
        text = extract_text_from_pdf(file_path)
    elif normalized_type == "docx":
        text = extract_text_from_docx(file_path)
    else:
        raise UnprocessableDocumentError(
            f"Unsupported document format for text extraction: {normalized_type}"
        )

    config = get_ai_config()
    if len(text) > config.max_input_chars:
        raise PayloadTooLargeError(
            f"Extracted resume text ({len(text):,} characters) exceeds the processing "
            f"limit of {config.max_input_chars:,} characters. Silent truncation is disabled "
            "to preserve accuracy; please upload a more concise resume."
        )

    if cache_key is not None:
        with _EXTRACT_CACHE_LOCK:
            _EXTRACT_CACHE[cache_key] = text
            _EXTRACT_CACHE.move_to_end(cache_key)
            while len(_EXTRACT_CACHE) > _EXTRACT_CACHE_MAX_ENTRIES:
                _EXTRACT_CACHE.popitem(last=False)

    return text
