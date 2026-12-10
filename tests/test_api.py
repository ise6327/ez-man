from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient

from app.api.deps import get_embedder, get_llm, get_retriever
from app.main import app
from tests.fakes import CHUNKS, FakeEmbedder, FakeLLM, FakeRetriever


@pytest.fixture
def client() -> Iterator[TestClient]:
    app.dependency_overrides[get_embedder] = FakeEmbedder
    app.dependency_overrides[get_retriever] = lambda: FakeRetriever(CHUNKS)
    app.dependency_overrides[get_llm] = lambda: FakeLLM("Every 24 months [pump.pdf p.12].")
    yield TestClient(app)
    app.dependency_overrides.clear()


def test_ask_returns_answer_with_citations(client: TestClient) -> None:
    r = client.post("/ask", json={"question": "Battery replacement interval?"})
    assert r.status_code == 200
    body = r.json()
    assert body["found"] is True
    assert body["citations"][0] == {
        "document": "pump.pdf",
        "page": 12,
        "snippet": "Replace the battery every 24 months.",
    }
    assert isinstance(body["latency_ms"], int)


def test_ask_rejects_too_long_question(client: TestClient) -> None:
    r = client.post("/ask", json={"question": "x" * 501})
    assert r.status_code == 422


def test_ask_rejects_blank_question(client: TestClient) -> None:
    r = client.post("/ask", json={"question": "    "})
    assert r.status_code == 422
