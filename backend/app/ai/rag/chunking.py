"""Recursive character text splitter preserving page numbers and word boundaries."""

from app.ai.rag.config import get_rag_config
from app.ai.rag.schemas.chunk import LoadedPage, TextChunk
from app.ai.utils.token_counter import estimate_token_count

DEFAULT_SEPARATORS = ("\n\n", "\n", ". ", " ", "")


def _recursive_split(
    text: str,
    *,
    chunk_size: int,
    separators: tuple[str, ...] = DEFAULT_SEPARATORS,
) -> list[str]:
    """Recursively split text using progressively finer separators."""
    cleaned = text.strip()
    if not cleaned:
        return []
    if len(cleaned) <= chunk_size:
        return [cleaned]

    sep = separators[0]
    rest = separators[1:] if len(separators) > 1 else ("",)

    if sep == "":
        # Last-resort hard character split when a single token exceeds chunk_size
        return [cleaned[i : i + chunk_size] for i in range(0, len(cleaned), chunk_size)]

    parts = cleaned.split(sep)
    if len(parts) == 1:
        return _recursive_split(cleaned, chunk_size=chunk_size, separators=rest)

    pieces: list[str] = []
    current = ""
    for part in parts:
        candidate = f"{current}{sep}{part}" if current else part
        if len(candidate) <= chunk_size:
            current = candidate
        else:
            if current.strip():
                pieces.append(current.strip())
            if len(part) <= chunk_size:
                current = part
            else:
                pieces.extend(_recursive_split(part, chunk_size=chunk_size, separators=rest))
                current = ""

    if current.strip():
        pieces.append(current.strip())
    return pieces


def _apply_overlap(chunks: list[str], *, chunk_size: int, chunk_overlap: int) -> list[str]:
    """Apply bounded trailing overlap snapped cleanly to word boundaries."""
    if chunk_overlap <= 0 or len(chunks) <= 1:
        return chunks

    overlapped = [chunks[0]]
    for prev, curr in zip(chunks, chunks[1:]):
        tail = prev[-chunk_overlap:]
        # Avoid cutting a word mid-character when snapping overlap boundary
        if " " in tail and len(prev) > chunk_overlap:
            tail = tail.split(" ", 1)[1]
        combined = f"{tail.strip()} {curr}".strip() if tail.strip() else curr
        if len(combined) > chunk_size + chunk_overlap:
            combined = curr
        overlapped.append(combined)
    return overlapped


def split_pages_into_chunks(
    pages: list[LoadedPage],
    *,
    document_type: str = "other",
    chunk_size: int | None = None,
    chunk_overlap: int | None = None,
) -> list[TextChunk]:
    """Split page-numbered document text into ordered, non-empty TextChunks."""
    cfg = get_rag_config()
    size = chunk_size if chunk_size is not None else cfg.chunk_size
    overlap = chunk_overlap if chunk_overlap is not None else cfg.chunk_overlap
    if overlap >= size:
        overlap = max(0, size // 5)

    all_chunks: list[TextChunk] = []
    seen_chunks: set[str] = set()
    chunk_index = 0
    for page in pages:
        raw_pieces = _recursive_split(page.content, chunk_size=size)
        overlapped = _apply_overlap(raw_pieces, chunk_size=size, chunk_overlap=overlap)
        search_cursor = 0
        for text in overlapped:
            cleaned = text.strip()
            if not cleaned:
                continue
            fingerprint = " ".join(cleaned.lower().split())
            if fingerprint in seen_chunks:
                continue
            seen_chunks.add(fingerprint)

            # Track best-effort character offsets within the page content
            found_at = page.content.find(cleaned, max(0, search_cursor - overlap))
            if found_at == -1:
                probe = cleaned[: min(40, len(cleaned))]
                found_at = page.content.find(probe, max(0, search_cursor - overlap))
            if found_at == -1:
                start_pos = search_cursor
            else:
                start_pos = found_at
            end_pos = start_pos + len(cleaned)
            search_cursor = max(search_cursor, end_pos)

            all_chunks.append(
                TextChunk(
                    chunk_index=chunk_index,
                    page_number=page.page_number,
                    start_position=start_pos,
                    end_position=end_pos,
                    source_filename=page.source_filename,
                    content=cleaned,
                    token_count=estimate_token_count(cleaned),
                    metadata={
                        "document_type": document_type,
                        "page_number": page.page_number,
                        "start_position": start_pos,
                        "end_position": end_pos,
                        "source_filename": page.source_filename,
                        "chunk_length": len(cleaned),
                    },
                )
            )
            chunk_index += 1

    return all_chunks
