"""Deterministic text chunking for RAG."""

from app.core.config.settings import settings


def chunk_text(
    text: str,
    *,
    chunk_size: int | None = None,
    overlap: int | None = None,
) -> list[str]:
    """Split normalized text into ordered chunks with overlap."""
    normalized = " ".join(text.split())
    if not normalized:
        return []

    size = chunk_size or settings.CHUNK_SIZE
    overlap_size = overlap or settings.CHUNK_OVERLAP
    if size <= 0:
        raise ValueError("chunk_size must be positive")
    if overlap_size >= size:
        overlap_size = max(0, size // 5)

    chunks: list[str] = []
    start = 0
    length = len(normalized)

    while start < length:
        end = min(start + size, length)
        piece = normalized[start:end].strip()
        if piece:
            chunks.append(piece)
        if end >= length:
            break
        start = end - overlap_size

    return chunks
