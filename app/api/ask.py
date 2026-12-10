import logging
from typing import Annotated

import psycopg
from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field, field_validator

from app.api.deps import get_conn, get_embedder, get_llm, get_retriever
from app.config import get_settings
from app.rag.embed import Embedder
from app.rag.generate import LLM, answer_question
from app.rag.retrieve import Retriever

logger = logging.getLogger("ezman.ask")
router = APIRouter()

MAX_QUESTION_CHARS = get_settings().max_question_chars


class AskRequest(BaseModel):
    question: str = Field(min_length=3, max_length=MAX_QUESTION_CHARS)

    @field_validator("question")
    @classmethod
    def not_blank(cls, v: str) -> str:
        v = v.strip()
        if len(v) < 3:
            raise ValueError("question is too short")
        return v


class CitationOut(BaseModel):
    document: str
    page: int
    snippet: str


class AskResponse(BaseModel):
    answer: str
    citations: list[CitationOut]
    found: bool
    latency_ms: int


class DocumentOut(BaseModel):
    filename: str
    title: str
    pages: int
    chunks: int


@router.post("/ask", response_model=AskResponse)
def ask(
    body: AskRequest,
    embedder: Annotated[Embedder, Depends(get_embedder)],
    retriever: Annotated[Retriever, Depends(get_retriever)],
    llm: Annotated[LLM, Depends(get_llm)],
) -> AskResponse:
    s = get_settings()
    result = answer_question(
        body.question,
        embedder=embedder,
        retriever=retriever,
        llm=llm,
        top_k=s.retrieval_top_k,
        threshold=s.refusal_threshold,
    )
    logger.info(
        "ask found=%s top_score=%s latency_ms=%s usage=%s",
        result.found,
        None if result.top_score is None else round(result.top_score, 3),
        result.latency_ms,
        result.usage,
    )
    return AskResponse(
        answer=result.answer,
        citations=[CitationOut(**c.__dict__) for c in result.citations],
        found=result.found,
        latency_ms=result.latency_ms,
    )


@router.get("/documents", response_model=list[DocumentOut])
def documents(conn: Annotated[psycopg.Connection, Depends(get_conn)]) -> list[DocumentOut]:
    rows = conn.execute(
        """
        SELECT d.filename, d.title, d.pages, count(c.id)
        FROM documents d LEFT JOIN chunks c ON c.document_id = d.id
        GROUP BY d.id ORDER BY d.filename
        """
    ).fetchall()
    return [DocumentOut(filename=r[0], title=r[1], pages=r[2], chunks=r[3]) for r in rows]
