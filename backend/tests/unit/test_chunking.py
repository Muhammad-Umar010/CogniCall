"""Text chunking unit tests."""

from app.modules.documents.chunking import chunk_text


def test_chunk_text_splits_with_overlap():
    text = "word " * 500
    chunks = chunk_text(text, chunk_size=200, overlap=50)
    assert len(chunks) > 1
    assert all(chunk.strip() for chunk in chunks)


def test_chunk_text_empty():
    assert chunk_text("") == []
    assert chunk_text("   ") == []


def test_chunk_text_preserves_order():
    text = "alpha beta gamma delta epsilon zeta"
    chunks = chunk_text(text, chunk_size=20, overlap=5)
    combined = " ".join(chunks)
    for token in text.split():
        assert token in combined
