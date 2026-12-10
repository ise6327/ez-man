from pathlib import Path

import pymupdf

from app.rag.ingest import extract_chunks, title_from_filename


def make_pdf(path: Path, pages: list[str]) -> None:
    doc = pymupdf.open()
    for text in pages:
        page = doc.new_page()
        page.insert_text((72, 72), text)
    doc.save(path)
    doc.close()


def test_title_comes_from_filename() -> None:
    assert title_from_filename(Path("masimo-rad97_service-manual.pdf")) == (
        "masimo rad97 service manual"
    )


def test_extract_chunks_keeps_1_based_page_numbers(tmp_path: Path) -> None:
    pdf = tmp_path / "m.pdf"
    make_pdf(pdf, ["First page text.", "", "Third page text."])
    pages, chunks = extract_chunks(pdf, max_chars=3200, overlap_chars=400)
    assert pages == 3
    assert [(c.page, c.chunk_index, c.content) for c in chunks] == [
        (1, 0, "First page text."),
        (3, 0, "Third page text."),
    ]
