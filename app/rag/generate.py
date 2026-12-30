"""Answer generation: grounded prompt -> LLM -> validated citations.

Citations are a hard requirement: an answer that cites nothing valid is turned into a
"not found" response rather than shown to a technician unsourced.
"""

import re
import time
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Protocol

from google import genai
from google.genai import types

from app.rag.embed import Embedder
from app.rag.prompts import NOT_FOUND, SYSTEM_PROMPT, build_context, build_user_prompt
from app.rag.retrieve import RetrievedChunk, Retriever
from app.rag.retry import retry_transient

NOT_FOUND_MESSAGE = "I couldn't find this in the manuals."
SNIPPET_CHARS = 240

# A bracket holding one or more citations: [a.pdf p.12], [a.pdf p.12, b.pdf p.3], [a.pdf p.12, p.13]
CITATION_RE = re.compile(r"\[[^\[\]]+?\.pdf p\.\d+[^\[\]]*\]", re.IGNORECASE)
# One citation inside it. The filename is optional: "p.13" then belongs to the previous file.
_REF_RE = re.compile(r"(?:([^\[\],;]+?\.pdf) )?\bp\.(\d+)", re.IGNORECASE)


@dataclass(frozen=True)
class Citation:
    document: str
    page: int
    snippet: str


@dataclass
class Answer:
    answer: str
    citations: list[Citation]
    found: bool
    latency_ms: int = 0
    top_score: float | None = None
    usage: dict[str, int] = field(default_factory=dict)


@dataclass(frozen=True)
class LLMResult:
    text: str
    usage: dict[str, int]


class LLM(Protocol):
    def complete(self, system: str, prompt: str) -> LLMResult: ...


class GeminiLLM:
    def __init__(
        self, api_key: str, model: str, sleep: Callable[[float], None] = time.sleep
    ) -> None:
        if not api_key or not model:
            raise ValueError("GOOGLE_API_KEY and LLM_MODEL must be set in .env")
        self._client = genai.Client(api_key=api_key)
        self._model = model
        self._sleep = sleep

    def complete(self, system: str, prompt: str) -> LLMResult:
        response = retry_transient(
            lambda: self._client.models.generate_content(
                model=self._model,
                contents=prompt,
                config=types.GenerateContentConfig(system_instruction=system, temperature=0.0),
            ),
            self._sleep,
        )
        usage: dict[str, int] = {}
        meta = response.usage_metadata
        if meta is not None:
            usage = {
                "input_tokens": meta.prompt_token_count or 0,
                # Thinking tokens are billed as output but reported separately.
                "output_tokens": (meta.candidates_token_count or 0)
                + (meta.thoughts_token_count or 0),
            }
        return LLMResult(text=(response.text or "").strip(), usage=usage)


def tag_for(chunk: RetrievedChunk) -> str:
    return f"[{chunk.document} p.{chunk.page}]"


def _refs(tag: str) -> list[tuple[str, int]]:
    """(document, page) pairs in one citation bracket, document in lower case."""
    refs: list[tuple[str, int]] = []
    document = ""
    for name, page in _REF_RE.findall(tag):
        document = name.strip().lower() or document
        refs.append((document, int(page)))
    return refs


def extract_citations(answer: str, chunks: list[RetrievedChunk]) -> list[Citation]:
    """Keep only citations that point at a chunk we actually gave the model, in order."""
    by_key: dict[tuple[str, int], RetrievedChunk] = {}
    for c in chunks:
        by_key.setdefault((c.document.lower(), c.page), c)
    seen: set[tuple[str, int]] = set()
    citations: list[Citation] = []
    for key in (ref for tag in CITATION_RE.findall(answer) for ref in _refs(tag)):
        if key in seen or key not in by_key:
            continue
        seen.add(key)
        chunk = by_key[key]
        citations.append(Citation(chunk.document, chunk.page, _snippet(chunk.content)))
    return citations


def strip_invalid_tags(answer: str, citations: list[Citation]) -> str:
    """Drop unverifiable citations and rewrite the rest as one [file p.N] tag per page."""
    valid = {(c.document.lower(), c.page): f"[{c.document} p.{c.page}]" for c in citations}

    def keep(match: re.Match[str]) -> str:
        return " ".join(valid[ref] for ref in _refs(match.group(0)) if ref in valid)

    return CITATION_RE.sub(keep, answer).strip()


def _snippet(text: str) -> str:
    text = " ".join(text.split())
    return text if len(text) <= SNIPPET_CHARS else text[: SNIPPET_CHARS - 1].rstrip() + "…"


def not_found(start: float, top_score: float | None, usage: dict[str, int] | None = None) -> Answer:
    return Answer(
        answer=NOT_FOUND_MESSAGE,
        citations=[],
        found=False,
        latency_ms=_ms_since(start),
        top_score=top_score,
        usage=usage or {},
    )


def _ms_since(start: float) -> int:
    return int((time.perf_counter() - start) * 1000)


def answer_question(
    question: str,
    *,
    embedder: Embedder,
    retriever: Retriever,
    llm: LLM,
    top_k: int,
    threshold: float,
) -> Answer:
    start = time.perf_counter()
    chunks = retriever.search(embedder.embed_query(question), top_k)
    top_score = chunks[0].score if chunks else None

    # Low retrieval confidence: refuse before spending an LLM call.
    if top_score is None or top_score < threshold:
        return not_found(start, top_score)

    context = build_context([(tag_for(c), c.content) for c in chunks])
    result = llm.complete(SYSTEM_PROMPT, build_user_prompt(question, context))

    if not result.text or result.text.strip().upper().startswith(NOT_FOUND):
        return not_found(start, top_score, result.usage)

    citations = extract_citations(result.text, chunks)
    if not citations:
        # The model answered but cited nothing we can verify: never show an unsourced answer.
        return not_found(start, top_score, result.usage)

    return Answer(
        answer=strip_invalid_tags(result.text, citations),
        citations=citations,
        found=True,
        latency_ms=_ms_since(start),
        top_score=top_score,
        usage=result.usage,
    )
