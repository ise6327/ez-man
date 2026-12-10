"""Test doubles: no network, no database."""

from collections.abc import Sequence

import numpy as np

from app.rag.generate import LLMResult
from app.rag.retrieve import RetrievedChunk


class FakeEmbedder:
    def __init__(self, dim: int = 768) -> None:
        self.dim = dim
        self.queries: list[str] = []
        self.documents_embedded = 0

    def embed_documents(self, title: str, texts: Sequence[str]) -> list[np.ndarray]:
        self.documents_embedded += len(texts)
        return [self._vec(t) for t in texts]

    def embed_query(self, question: str) -> np.ndarray:
        self.queries.append(question)
        return self._vec(question)

    def _vec(self, text: str) -> np.ndarray:
        rng = np.random.default_rng(abs(hash(text)) % (2**32))
        v = rng.standard_normal(self.dim).astype(np.float32)
        return v / np.linalg.norm(v)


class FakeRetriever:
    def __init__(self, chunks: list[RetrievedChunk]) -> None:
        self.chunks = chunks

    def search(self, query_vector: np.ndarray, k: int) -> list[RetrievedChunk]:
        return self.chunks[:k]


class FakeLLM:
    def __init__(self, reply: str) -> None:
        self.reply = reply
        self.calls = 0
        self.last_prompt = ""

    def complete(self, system: str, prompt: str) -> LLMResult:
        self.calls += 1
        self.last_prompt = prompt
        return LLMResult(text=self.reply, usage={"input_tokens": 100, "output_tokens": 20})


CHUNKS = [
    RetrievedChunk("pump.pdf", 12, "Replace the battery every 24 months.", 0.82),
    RetrievedChunk("pump.pdf", 30, "Error E04 means occlusion downstream.", 0.71),
    RetrievedChunk("monitor.pdf", 5, "Perform the NIBP leak test annually.", 0.60),
]
