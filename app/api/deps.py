"""Shared dependencies, created lazily so /health works without a database or API key."""

from functools import lru_cache

import psycopg

from app.config import get_settings
from app.db.connection import connect
from app.rag.embed import GeminiEmbedder
from app.rag.generate import GeminiLLM
from app.rag.retrieve import PgVectorRetriever


@lru_cache
def get_conn() -> psycopg.Connection:
    # autocommit: this connection only reads, and a failed query must not poison later ones.
    conn = connect(get_settings().database_url)
    conn.autocommit = True
    return conn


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
