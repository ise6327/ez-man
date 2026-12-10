"""Integration test against a real Postgres + pgvector. Skipped if no database is reachable."""

import os
from collections.abc import Iterator
from pathlib import Path

import numpy as np
import psycopg
import pytest

from app.db.connection import connect, init_schema
from app.rag.ingest import PageChunk, store_document
from app.rag.retrieve import PgVectorRetriever

DB_URL = os.environ.get("TEST_DATABASE_URL") or os.environ.get(
    "DATABASE_URL", "postgresql://ezman:ezman@localhost:5432/ezman"
)


@pytest.fixture
def conn() -> Iterator[psycopg.Connection]:
    try:
        c = connect(DB_URL, autocommit=True)
    except psycopg.OperationalError:
        pytest.skip("no Postgres available")
    init_schema(c)
    yield c
    c.execute("DELETE FROM documents WHERE filename LIKE 'test-%'")
    c.close()


def unit(seed: int) -> np.ndarray:
    v = np.random.default_rng(seed).standard_normal(768).astype(np.float32)
    return v / np.linalg.norm(v)


def test_store_and_search_returns_nearest_page(conn: psycopg.Connection) -> None:
    chunks = [PageChunk(1, 0, "alpha"), PageChunk(2, 0, "beta"), PageChunk(2, 1, "gamma")]
    vectors = [unit(1), unit(2), unit(3)]
    store_document(conn, "test-manual.pdf", "test manual", 2, chunks, vectors)

    hits = PgVectorRetriever(conn).search(unit(2), k=2)
    assert hits[0].document == "test-manual.pdf"
    assert hits[0].page == 2
    assert hits[0].content == "beta"
    assert hits[0].score > 0.99


def test_reingest_replaces_chunks(conn: psycopg.Connection) -> None:
    store_document(conn, "test-re.pdf", "t", 1, [PageChunk(1, 0, "old")], [unit(5)])
    store_document(conn, "test-re.pdf", "t", 1, [PageChunk(1, 0, "new")], [unit(6)])
    rows = conn.execute(
        "SELECT c.content FROM chunks c JOIN documents d ON d.id = c.document_id "
        "WHERE d.filename = 'test-re.pdf'"
    ).fetchall()
    assert rows == [("new",)]


def test_already_stored_matches_hash(conn: psycopg.Connection) -> None:
    from app.rag.ingest import already_stored

    store_document(conn, "test-hash.pdf", "t", 1, [PageChunk(1, 0, "x")], [unit(7)], "abc")
    assert already_stored(conn, "test-hash.pdf", "abc")
    assert not already_stored(conn, "test-hash.pdf", "different")


def test_ingest_main_commits_and_then_skips(
    conn: psycopg.Connection, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Regression: ingest must commit (checked from a second connection), then skip reruns."""
    import pymupdf

    from app.config import get_settings
    from app.rag import ingest
    from tests.fakes import FakeEmbedder

    pdf = tmp_path / "test-e2e.pdf"
    doc = pymupdf.open()
    doc.new_page().insert_text((72, 72), "Replace the filter every three months.")
    doc.save(pdf)
    doc.close()

    embedder = FakeEmbedder()
    monkeypatch.setattr(ingest, "GeminiEmbedder", lambda *a, **k: embedder)
    monkeypatch.setenv("DATABASE_URL", DB_URL)
    get_settings.cache_clear()
    try:
        assert ingest.main([str(pdf)]) == 0
        with connect(DB_URL) as other:  # only sees committed data
            row = other.execute(
                "SELECT count(*) FROM chunks c JOIN documents d ON d.id = c.document_id "
                "WHERE d.filename = 'test-e2e.pdf'"
            ).fetchone()
        assert row == (1,)

        embedder.documents_embedded = 0
        assert ingest.main([str(pdf)]) == 0  # unchanged file: skipped
        assert embedder.documents_embedded == 0
    finally:
        get_settings.cache_clear()
