"""Ingest PDFs: pages -> chunks -> embeddings -> pgvector.

Usage:
    uv run python -m app.rag.ingest data/manuals/            # ingest every PDF in the folder
    uv run python -m app.rag.ingest data/manuals/x.pdf       # one file
    uv run python -m app.rag.ingest data/manuals/ --dry-run  # parse and chunk only, no API calls
    uv run python -m app.rag.ingest data/manuals/ --force    # re-embed even unchanged files

Files already stored with the same content are skipped (saves embedding quota).
Re-ingesting a changed file replaces its chunks, so running this twice is safe.
"""

import argparse
import hashlib
import sys
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import psycopg
import pymupdf

from app.config import Settings, get_settings
from app.db.connection import connect, init_schema
from app.rag.chunking import chunk_page
from app.rag.embed import Embedder, GeminiEmbedder


@dataclass(frozen=True)
class PageChunk:
    page: int  # 1-based
    chunk_index: int
    content: str


def title_from_filename(path: Path) -> str:
    """Use the file name, not PDF metadata: manufacturers' metadata is often wrong."""
    return path.stem.replace("_", " ").replace("-", " ").strip()


def extract_chunks(path: Path, max_chars: int, overlap_chars: int) -> tuple[int, list[PageChunk]]:
    chunks: list[PageChunk] = []
    with pymupdf.open(path) as doc:  # type: ignore[no-untyped-call,unused-ignore]
        page_count = doc.page_count
        for page_number, page in enumerate(doc, start=1):
            text = page.get_text("text")
            for i, content in enumerate(chunk_page(text, max_chars, overlap_chars)):
                chunks.append(PageChunk(page_number, i, content))
    return page_count, chunks


def file_sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def already_stored(conn: psycopg.Connection, filename: str, sha256: str) -> bool:
    row = conn.execute(
        """
        SELECT 1 FROM documents d
        WHERE d.filename = %s AND d.sha256 = %s
          AND EXISTS (SELECT 1 FROM chunks c WHERE c.document_id = d.id)
        """,
        (filename, sha256),
    ).fetchone()
    return row is not None


def store_document(
    conn: psycopg.Connection,
    filename: str,
    title: str,
    pages: int,
    chunks: list[PageChunk],
    vectors: list[np.ndarray],
    sha256: str | None = None,
) -> None:
    with conn.transaction():
        row = conn.execute(
            """
            INSERT INTO documents (filename, title, pages, sha256) VALUES (%s, %s, %s, %s)
            ON CONFLICT (filename) DO UPDATE
                SET title = EXCLUDED.title, pages = EXCLUDED.pages,
                    sha256 = EXCLUDED.sha256, uploaded_at = now()
            RETURNING id
            """,
            (filename, title, pages, sha256),
        ).fetchone()
        assert row is not None
        document_id = row[0]
        conn.execute("DELETE FROM chunks WHERE document_id = %s", (document_id,))
        with conn.cursor() as cur:
            cur.executemany(
                """
                INSERT INTO chunks (document_id, page, chunk_index, content, embedding)
                VALUES (%s, %s, %s, %s, %s)
                """,
                [
                    (document_id, c.page, c.chunk_index, c.content, v)
                    for c, v in zip(chunks, vectors, strict=True)
                ],
            )


def ingest_file(
    path: Path,
    *,
    settings: Settings,
    conn: psycopg.Connection | None,
    embedder: Embedder | None,
    dry_run: bool = False,
    force: bool = False,
) -> int:
    sha256 = file_sha256(path)
    if conn is not None and not force and already_stored(conn, path.name, sha256):
        print(f"{path.name}: already stored, skipping (use --force to re-embed)")
        return 0
    pages, chunks = extract_chunks(path, settings.chunk_chars, settings.chunk_overlap_chars)
    empty_pages = pages - len({c.page for c in chunks})
    print(f"{path.name}: {pages} pages, {len(chunks)} chunks ({empty_pages} pages without text)")
    if dry_run or not chunks:
        return len(chunks)
    assert conn is not None and embedder is not None
    title = title_from_filename(path)
    vectors = embedder.embed_documents(title, [c.content for c in chunks])
    store_document(conn, path.name, title, pages, chunks, vectors, sha256)
    print(f"  stored {len(chunks)} chunks")
    return len(chunks)


def find_pdfs(target: Path) -> list[Path]:
    if target.is_file():
        return [target]
    return sorted(p for p in target.iterdir() if p.suffix.lower() == ".pdf")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Ingest PDF manuals into pgvector.")
    parser.add_argument("path", type=Path, help="A PDF file or a folder of PDFs")
    parser.add_argument("--dry-run", action="store_true", help="Parse and chunk only")
    parser.add_argument("--force", action="store_true", help="Re-embed unchanged files too")
    args = parser.parse_args(argv)

    pdfs = find_pdfs(args.path)
    if not pdfs:
        print(f"No PDFs found at {args.path}", file=sys.stderr)
        return 1

    settings = get_settings()
    conn = None
    embedder = None
    if not args.dry_run:
        # autocommit: each file's store_document transaction commits as soon as it finishes.
        conn = connect(settings.database_url, autocommit=True)
        init_schema(conn)
        embedder = GeminiEmbedder(
            settings.google_api_key,
            settings.embed_model,
            settings.embed_dim,
            texts_per_minute=settings.embed_texts_per_minute,
        )

    total = 0
    for pdf in pdfs:
        total += ingest_file(
            pdf,
            settings=settings,
            conn=conn,
            embedder=embedder,
            dry_run=args.dry_run,
            force=args.force,
        )
    print(f"Done: {len(pdfs)} file(s), {total} chunks")
    if conn is not None:
        conn.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
