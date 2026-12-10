"""Embeddings via the Gemini API.

gemini-embedding-2 takes no ``task_type``; the task is written into the text itself,
with different prefixes for stored documents and for search queries. Both sides must
use these exact formats or retrieval quality drops silently.
"""

from collections.abc import Sequence
from typing import Protocol

import numpy as np
from google import genai
from google.genai import types

# Free-tier friendly: one API request embeds up to this many texts.
BATCH_SIZE = 100


def format_document(title: str, text: str) -> str:
    return f"title: {title or 'none'} | text: {text}"


def format_query(question: str) -> str:
    return f"task: question answering | query: {question}"


class Embedder(Protocol):
    def embed_documents(self, title: str, texts: Sequence[str]) -> list[np.ndarray]: ...
    def embed_query(self, question: str) -> np.ndarray: ...


class GeminiEmbedder:
    def __init__(self, api_key: str, model: str, dim: int) -> None:
        if not api_key or not model:
            raise ValueError("GOOGLE_API_KEY and EMBED_MODEL must be set in .env")
        self._client = genai.Client(api_key=api_key)
        self._model = model
        self._dim = dim

    def embed_documents(self, title: str, texts: Sequence[str]) -> list[np.ndarray]:
        vectors: list[np.ndarray] = []
        for i in range(0, len(texts), BATCH_SIZE):
            batch = [format_document(title, t) for t in texts[i : i + BATCH_SIZE]]
            vectors.extend(self._embed(batch))
        return vectors

    def embed_query(self, question: str) -> np.ndarray:
        return self._embed([format_query(question)])[0]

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


def normalize(vector: np.ndarray) -> np.ndarray:
    """L2-normalise. Truncated (768-dim) embeddings are not guaranteed unit length."""
    norm = float(np.linalg.norm(vector))
    return vector if norm == 0 else vector / norm
