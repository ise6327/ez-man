from collections import Counter
from pathlib import Path

import pymupdf
import pytest

from eval.dataset import GoldItem, load_dataset

MANUALS = Path(__file__).parent.parent / "data" / "manuals"


def test_dataset_size_and_mix() -> None:
    items = load_dataset()
    assert 30 <= len(items) <= 50
    types = Counter(i.type for i in items)
    assert types["unanswerable"] >= 8
    for t in ("factual", "procedural", "troubleshooting", "multi-page"):
        assert types[t] >= 3, t


def test_ids_are_unique() -> None:
    ids = [i.id for i in load_dataset()]
    assert len(ids) == len(set(ids))


def test_every_answerable_item_cites_a_page() -> None:
    for item in load_dataset():
        if item.answerable:
            assert item.source is not None and item.source.pages


def test_inconsistent_item_is_rejected() -> None:
    with pytest.raises(ValueError):
        GoldItem.model_validate(
            {
                "id": "x",
                "question": "?",
                "answer": "a",
                "source": None,
                "type": "factual",
                "answerable": True,
            }
        )


@pytest.mark.skipif(not MANUALS.is_dir(), reason="manuals are local only (gitignored)")
def test_cited_pages_exist_in_the_pdfs() -> None:
    for item in load_dataset():
        if item.source is None:
            continue
        pdf = MANUALS / item.source.document
        assert pdf.is_file(), f"{item.id}: missing {pdf.name}"
        with pymupdf.open(pdf) as doc:
            for page in item.source.pages:
                assert 1 <= page <= doc.page_count, f"{item.id}: page {page}"
                assert doc[page - 1].get_text().strip(), f"{item.id}: page {page} has no text"
