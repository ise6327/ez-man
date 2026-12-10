import pytest

from app.rag.chunking import chunk_page, clean_text


def test_short_page_is_one_chunk() -> None:
    assert chunk_page("Hello   world.\n\n\n\nSecond line.") == ["Hello world.\n\nSecond line."]


def test_empty_page_has_no_chunks() -> None:
    assert chunk_page("   \n\n  ") == []


def test_long_page_is_split_with_size_limit_and_overlap() -> None:
    sentences = [f"Sentence number {i} about pump maintenance." for i in range(200)]
    text = " ".join(sentences)
    chunks = chunk_page(text, max_chars=500, overlap_chars=100)
    assert len(chunks) > 1
    assert all(len(c) <= 500 for c in chunks)
    # Every sentence survives somewhere.
    joined = " ".join(chunks)
    assert all(s in joined for s in sentences)
    # Consecutive chunks overlap: the end of one chunk reappears at the start of the next.
    assert chunks[0].split()[-1] in chunks[1][:150]


def test_cuts_do_not_split_words() -> None:
    text = "word " * 1000
    for chunk in chunk_page(text, max_chars=300, overlap_chars=50):
        assert all(w == "word" for w in chunk.split())


def test_overlap_must_be_smaller_than_size() -> None:
    with pytest.raises(ValueError):
        chunk_page("abc", max_chars=100, overlap_chars=100)


def test_clean_text_collapses_whitespace() -> None:
    assert clean_text("a \t b\n\n\n\nc  ") == "a b\n\nc"


def test_nul_bytes_are_removed() -> None:
    assert chunk_page("WiFi\n\x00 optional\x00Internal card cage") == [
        "WiFi\noptional Internal card cage"
    ]
