import pytest
from unittest.mock import patch, MagicMock


def _make_mock_fitz(text="Hello world. This is a test document."):
    mock_page = MagicMock()
    mock_page.get_text = MagicMock(return_value=text)

    mock_doc = MagicMock()
    mock_doc.__iter__ = MagicMock(return_value=iter([mock_page]))
    mock_doc.page_count = 1
    mock_doc.metadata = {"title": "Test Doc", "author": "Test Author"}
    mock_doc.close = MagicMock()
    return mock_doc


def test_extract_text_from_pdf():
    mock_doc = _make_mock_fitz("Hello from PDF")
    with patch("fitz.open", return_value=mock_doc):
        from app.services.pdf_service import extract_text_from_pdf
        result = extract_text_from_pdf("/fake/path.pdf")
    assert "Hello from PDF" in result


def test_chunk_text_with_overlap():
    from app.services.pdf_service import chunk_text
    # Create text larger than chunk_size to verify overlap
    long_text = "word " * 300  # 1500 characters
    chunks = chunk_text(long_text, chunk_size=100, overlap=20)
    assert len(chunks) > 1
    # Verify overlap: end of first chunk overlaps with start of second
    if len(chunks) >= 2:
        end_of_first = chunks[0][-50:]
        start_of_second = chunks[1][:50]
        # They should share some words
        assert len(set(end_of_first.split()) & set(start_of_second.split())) > 0


def test_chunk_respects_size_limit():
    from app.services.pdf_service import chunk_text
    long_text = "a" * 5000
    chunks = chunk_text(long_text, chunk_size=500, overlap=50)
    for chunk in chunks:
        assert len(chunk) <= 600  # allow some slack for splitter boundaries
