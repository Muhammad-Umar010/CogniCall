"""Text extraction unit tests."""

from pathlib import Path

import pytest

from app.modules.documents.extraction import TextExtractionError, extract_text_from_file


def test_extract_plain_text(tmp_path: Path):
    path = tmp_path / "note.txt"
    path.write_text("Hello knowledge base", encoding="utf-8")
    assert extract_text_from_file(path, "text/plain") == "Hello knowledge base"


def test_extract_markdown(tmp_path: Path):
    path = tmp_path / "readme.md"
    path.write_text("# Title\n\nBody text", encoding="utf-8")
    text = extract_text_from_file(path, "text/markdown")
    assert "Body text" in text


def test_extract_unsupported_type(tmp_path: Path):
    path = tmp_path / "file.bin"
    path.write_bytes(b"\x00\x01")
    with pytest.raises(TextExtractionError):
        extract_text_from_file(path, "application/octet-stream")
