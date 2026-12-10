"""Vector search over chunks (top-k by cosine similarity)."""

from dataclasses import dataclass
from typing import Protocol

import numpy as np
import psycopg


@dataclass(frozen=True)
class RetrievedChunk:
    document: str  # filename, used in citations
    page: int
    content: str
    score: float  # cosine similarity, 1.0 = identical


class Retriever(Protocol):
    def search(self, query_vector: np.ndarray, k: int) -> list[RetrievedChunk]: ...


class PgVectorRetriever:
    def __init__(self, conn: psycopg.Connection) -> None:
        self._conn = conn

    def search(self, query_vector: np.ndarray, k: int) -> list[RetrievedChunk]:
        # <=> is pgvector's cosine *distance*; similarity = 1 - distance.
        rows = self._conn.execute(
            """
            SELECT d.filename, c.page, c.content, 1 - (c.embedding <=> %(q)s) AS score
            FROM chunks c JOIN documents d ON d.id = c.document_id
            ORDER BY c.embedding <=> %(q)s
            LIMIT %(k)s
            """,
            {"q": query_vector, "k": k},
        ).fetchall()
        return [RetrievedChunk(r[0], int(r[1]), r[2], float(r[3])) for r in rows]
