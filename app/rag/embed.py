"""Embeddings via the Gemini API.

gemini-embedding-2 takes no ``task_type``; the task is written into the text itself,
with different prefixes for stored documents and for search queries. Both sides must
use these exact formats or retrieval quality drops silently.
"""

import re
import time
from collections.abc import Callable, Sequence
from typing import Protocol

import numpy as np
from google import genai
from google.genai import errors, types

from app.rag.retry import retry_transient

# One API call embeds up to this many texts. Note: the free tier counts every text in a
# batch as one request against its per-minute limit, so batching saves calls, not quota.
BATCH_SIZE = 100
MAX_RETRIES = 4
DEFAULT_RETRY_SECONDS = 60.0
_RETRY_IN = re.compile(r"retry in ([0-9.]+)s", re.IGNORECASE)


def format_document(title: str, text: str) -> str:
    return f"title: {title or 'none'} | text: {text}"


def format_query(question: str) -> str:
    return f"task: question answering | query: {question}"


class Embedder(Protocol):
    def embed_documents(self, title: str, texts: Sequence[str]) -> list[np.ndarray]: ...
    def embed_query(self, question: str) -> np.ndarray: ...


class GeminiEmbedder:
    def __init__(
        self,
        api_key: str,
        model: str,
        dim: int,
        texts_per_minute: int = 0,
        sleep: Callable[[float], None] = time.sleep,
    ) -> None:
        if not api_key or not model:
            raise ValueError("GOOGLE_API_KEY and EMBED_MODEL must be set in .env")
        self._client = genai.Client(api_key=api_key)
        self._model = model
        self._dim = dim
        # 0 = no pacing. Free tier: 100 texts/minute for gemini-embedding-2.
        self._texts_per_minute = texts_per_minute
        self._sleep = sleep

    def embed_documents(self, title: str, texts: Sequence[str]) -> list[np.ndarray]:
        batch_size = BATCH_SIZE
        if self._texts_per_minute:
            batch_size = min(batch_size, self._texts_per_minute)
        vectors: list[np.ndarray] = []
        for i in range(0, len(texts), batch_size):
            if i and self._texts_per_minute:
                # Pace so the per-minute quota is never exceeded.
                wait = 60.0 * batch_size / self._texts_per_minute
                print(f"  pacing for free-tier quota: waiting {wait:.0f}s")
                self._sleep(wait)
            batch = [format_document(title, t) for t in texts[i : i + batch_size]]
            vectors.extend(self._embed_with_retry(batch))
        return vectors

    def embed_query(self, question: str) -> np.ndarray:
        # Someone is waiting: no long 429 wait here, unlike ingest.
        return retry_transient(lambda: self._embed([format_query(question)]), self._sleep)[0]

    def _embed_with_retry(self, contents: list[str]) -> list[np.ndarray]:
        for attempt in range(MAX_RETRIES + 1):
            try:
                return retry_transient(lambda: self._embed(contents), self._sleep)
            except errors.APIError as exc:
                if exc.code != 429 or attempt == MAX_RETRIES:
                    raise
                wait = retry_delay(str(exc)) + 1
                print(f"  rate limited (429), retrying in {wait:.0f}s")
                self._sleep(wait)
        raise AssertionError("unreachable")

    def _embed(self, contents: list[str]) -> list[np.ndarray]:
        # Each text must be its own Content: a bare list of strings is merged by
        # gemini-embedding-2 into ONE embedding for the whole list.
        result = self._client.models.embed_content(
            model=self._model,
            contents=[types.Content(parts=[types.Part(text=t)]) for t in contents],
            config=types.EmbedContentConfig(output_dimensionality=self._dim),
        )
        got = len(result.embeddings or [])
        if got != len(contents):
            raise RuntimeError(f"Embedding API returned {got} embeddings for {len(contents)} texts")
        assert result.embeddings is not None
        return [normalize(np.asarray(e.values, dtype=np.float32)) for e in result.embeddings]


def retry_delay(message: str) -> float:
    """Google's 429 message says e.g. 'Please retry in 54.2s'."""
    match = _RETRY_IN.search(message)
    return float(match.group(1)) if match else DEFAULT_RETRY_SECONDS


def normalize(vector: np.ndarray) -> np.ndarray:
    """L2-normalise. Truncated (768-dim) embeddings are not guaranteed unit length."""
    norm = float(np.linalg.norm(vector))
    return vector if norm == 0 else vector / norm
