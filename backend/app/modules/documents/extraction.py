"""Text extraction from supported document formats."""

from pathlib import Path


class TextExtractionError(Exception):
    """Raised when text cannot be extracted from a document."""


def extract_text_from_file(path: Path, content_type: str) -> str:
    """Extract plain text from PDF, TXT, Markdown, or DOCX files."""
    if not path.exists():
        raise TextExtractionError(f"File not found: {path}")

    if content_type in ("text/plain", "text/markdown"):
        return _extract_plain_text(path)
    if content_type == "application/pdf":
        return _extract_pdf(path)
    if content_type == "application/vnd.openxmlformats-officedocument.wordprocessingml.document":
        return _extract_docx(path)

    raise TextExtractionError(f"Unsupported content type: {content_type}")


def _extract_plain_text(path: Path) -> str:
    try:
        return path.read_text(encoding="utf-8")
    except UnicodeDecodeError as exc:
        raise TextExtractionError("Unable to decode text file as UTF-8") from exc


def _extract_pdf(path: Path) -> str:
    from pypdf import PdfReader

    try:
        reader = PdfReader(str(path))
    except Exception as exc:
        raise TextExtractionError(f"Invalid or corrupted PDF: {exc}") from exc

    pages: list[str] = []
    for page in reader.pages:
        text = page.extract_text() or ""
        if text.strip():
            pages.append(text)
    if not pages:
        raise TextExtractionError("PDF contains no extractable text")
    return "\n\n".join(pages)


def _extract_docx(path: Path) -> str:
    from docx import Document as DocxDocument

    try:
        doc = DocxDocument(str(path))
    except Exception as exc:
        raise TextExtractionError(f"Invalid or corrupted DOCX: {exc}") from exc

    paragraphs = [p.text.strip() for p in doc.paragraphs if p.text.strip()]
    if not paragraphs:
        raise TextExtractionError("DOCX contains no extractable text")
    return "\n\n".join(paragraphs)
