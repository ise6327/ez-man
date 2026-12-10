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
