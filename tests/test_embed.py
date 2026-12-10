from types import SimpleNamespace
from typing import Any

import numpy as np
import pytest

from app.rag import embed as embed_module
from app.rag.embed import GeminiEmbedder, format_document, format_query


class FakeModels:
    def __init__(self, merge: bool = False) -> None:
        self.merge = merge
        self.calls: list[Any] = []

    def embed_content(self, model: str, contents: list[Any], config: Any) -> Any:
        self.calls.append(contents)
        n = 1 if self.merge else len(contents)
        return SimpleNamespace(embeddings=[SimpleNamespace(values=[3.0, 4.0]) for _ in range(n)])


def make(monkeypatch: pytest.MonkeyPatch, models: FakeModels) -> GeminiEmbedder:
    monkeypatch.setattr(
        embed_module.genai, "Client", lambda api_key: SimpleNamespace(models=models)
    )
    return GeminiEmbedder("key", "model", 2)


def test_each_text_is_sent_as_its_own_content(monkeypatch: pytest.MonkeyPatch) -> None:
    models = FakeModels()
    vectors = make(monkeypatch, models).embed_documents("manual", ["a", "b", "c"])
    assert len(vectors) == 3
    sent = models.calls[0]
    assert [c.parts[0].text for c in sent] == [format_document("manual", t) for t in "abc"]
    np.testing.assert_allclose(vectors[0], [0.6, 0.8])  # normalised


def test_batches_of_100(monkeypatch: pytest.MonkeyPatch) -> None:
    models = FakeModels()
    vectors = make(monkeypatch, models).embed_documents("m", [str(i) for i in range(250)])
    assert len(vectors) == 250
    assert [len(c) for c in models.calls] == [100, 100, 50]


def test_count_mismatch_raises(monkeypatch: pytest.MonkeyPatch) -> None:
    with pytest.raises(RuntimeError, match="1 embeddings for 2 texts"):
        make(monkeypatch, FakeModels(merge=True)).embed_documents("m", ["a", "b"])


def test_query_prefix() -> None:
    assert format_query("why E04?") == "task: question answering | query: why E04?"


class FlakyModels(FakeModels):
    def __init__(self, failures: int) -> None:
        super().__init__()
        self.failures = failures

    def embed_content(self, model: str, contents: list[Any], config: Any) -> Any:
        if self.failures:
            self.failures -= 1
            raise embed_module.errors.APIError(
                429, {"error": {"message": "Quota exceeded. Please retry in 54.2s.", "code": 429}}
            )
        return super().embed_content(model, contents, config)


def test_429_is_retried_after_suggested_delay(monkeypatch: pytest.MonkeyPatch) -> None:
    slept: list[float] = []
    models = FlakyModels(failures=1)
    monkeypatch.setattr(
        embed_module.genai, "Client", lambda api_key: SimpleNamespace(models=models)
    )
    embedder = GeminiEmbedder("key", "model", 2, sleep=slept.append)
    assert len(embedder.embed_documents("m", ["a"])) == 1
    assert slept == [pytest.approx(55.2)]


def test_pacing_respects_texts_per_minute(monkeypatch: pytest.MonkeyPatch) -> None:
    slept: list[float] = []
    models = FakeModels()
    monkeypatch.setattr(
        embed_module.genai, "Client", lambda api_key: SimpleNamespace(models=models)
    )
    embedder = GeminiEmbedder("key", "model", 2, texts_per_minute=50, sleep=slept.append)
    embedder.embed_documents("m", [str(i) for i in range(120)])
    assert [len(c) for c in models.calls] == [50, 50, 20]
    assert slept == [60.0, 60.0]


def test_retry_delay_parsing() -> None:
    assert embed_module.retry_delay("Please retry in 7s") == 7.0
    assert embed_module.retry_delay("no hint") == 60.0
