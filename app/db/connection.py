"""Postgres connection helpers."""

from pathlib import Path

import psycopg
from pgvector.psycopg import register_vector

SCHEMA_PATH = Path(__file__).with_name("schema.sql")


def connect(database_url: str, autocommit: bool = False) -> psycopg.Connection:
    """Open a connection with the pgvector type registered (numpy arrays <-> vector).

    With autocommit=True every ``with conn.transaction():`` block is a real transaction that
    commits on exit. Without it, any earlier query opens an implicit transaction and those
    blocks become savepoints that are thrown away unless conn.commit() is called.
    """
    # prepare_threshold=None: Neon's pooled address shares server connections between clients,
    # and server-side prepared statements belong to one server connection.
    conn = psycopg.connect(
        database_url, autocommit=autocommit, connect_timeout=10, prepare_threshold=None
    )
    # The extension must exist before register_vector can look up the type.
    conn.execute("CREATE EXTENSION IF NOT EXISTS vector")
    conn.commit()
    register_vector(conn)
    return conn


def init_schema(conn: psycopg.Connection) -> None:
    conn.execute(SCHEMA_PATH.read_text())  # type: ignore[arg-type,unused-ignore]
    conn.commit()
