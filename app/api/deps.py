"""Shared dependencies, created lazily so /health works without a database or API key."""

from functools import lru_cache

import psycopg

from app.config import get_settings
from app.db.connection import connect
from app.rag.embed import GeminiEmbedder
from app.rag.generate import GeminiLLM
from app.rag.retrieve import PgVectorRetriever

_conn: psycopg.Connection | None = None


def get_conn() -> psycopg.Connection:
    """One connection, reused between requests and replaced when it has died.

    Neon goes to sleep after 5 idle minutes and drops its connections, while a Lambda can stay
    warm for longer. Without the check, the first question after a quiet spell would fail.
    """
    global _conn
    if _conn is not None:
        try:
            _conn.execute("SELECT 1")
            return _conn
        except psycopg.OperationalError:
            _conn.close()
            _conn = None
    # autocommit: this connection only reads, and a failed query must not poison later ones.
    _conn = connect(get_settings().database_url, autocommit=True)
    return _conn


@lru_cache
def get_embedder() -> GeminiEmbedder:
    s = get_settings()
    return GeminiEmbedder(s.google_api_key, s.embed_model, s.embed_dim)


@lru_cache
def get_llm() -> GeminiLLM:
    s = get_settings()
    return GeminiLLM(s.google_api_key, s.llm_model)


def get_retriever() -> PgVectorRetriever:
    return PgVectorRetriever(get_conn())
