from app.rag.generate import (
    NOT_FOUND_MESSAGE,
    answer_question,
    extract_citations,
    strip_invalid_tags,
)
from app.rag.prompts import NOT_FOUND
from tests.fakes import CHUNKS, FakeEmbedder, FakeLLM, FakeRetriever


def run(reply: str, chunks=CHUNKS, threshold: float = 0.55):  # type: ignore[no-untyped-def]
    llm = FakeLLM(reply)
    result = answer_question(
        "How often is the battery replaced?",
        embedder=FakeEmbedder(),
        retriever=FakeRetriever(chunks),
        llm=llm,
        top_k=5,
        threshold=threshold,
    )
    return result, llm


def test_extract_citations_keeps_only_retrieved_pages_in_order() -> None:
    text = (
        "Replace every 24 months [pump.pdf p.12]. Occlusion is E04 [PUMP.PDF p.30]. "
        "Made up [pump.pdf p.99]. Again [pump.pdf p.12]."
    )
    cites = extract_citations(text, CHUNKS)
    assert [(c.document, c.page) for c in cites] == [("pump.pdf", 12), ("pump.pdf", 30)]
    assert cites[0].snippet.startswith("Replace the battery")


def test_strip_invalid_tags_removes_hallucinated_citation() -> None:
    text = "A [pump.pdf p.12]. B [pump.pdf p.99]."
    cites = extract_citations(text, CHUNKS)
    assert strip_invalid_tags(text, cites) == "A [pump.pdf p.12]. B ."


def test_several_citations_in_one_bracket_are_split_and_checked() -> None:
    text = "A [pump.pdf p.12, monitor.pdf p.5]. B [pump.pdf p.12, p.30]. C [pump.pdf p.12, p.99]."
    cites = extract_citations(text, CHUNKS)
    assert [(c.document, c.page) for c in cites] == [
        ("pump.pdf", 12),
        ("monitor.pdf", 5),
        ("pump.pdf", 30),
    ]
    assert strip_invalid_tags(text, cites) == (
        "A [pump.pdf p.12] [monitor.pdf p.5]. B [pump.pdf p.12] [pump.pdf p.30]. C [pump.pdf p.12]."
    )


def test_cited_answer_is_returned() -> None:
    result, llm = run("Replace the battery every 24 months [pump.pdf p.12].")
    assert result.found
    assert result.citations[0].page == 12
    assert llm.calls == 1
    assert "[pump.pdf p.12]" in llm.last_prompt  # excerpts are tagged for the model


def test_low_retrieval_score_refuses_without_calling_llm() -> None:
    result, llm = run("irrelevant", threshold=0.9)
    assert not result.found
    assert result.answer == NOT_FOUND_MESSAGE
    assert result.citations == []
    assert llm.calls == 0


def test_no_retrieved_chunks_refuses() -> None:
    result, llm = run("irrelevant", chunks=[])
    assert not result.found
    assert llm.calls == 0


def test_model_not_found_reply_refuses() -> None:
    result, _ = run(NOT_FOUND)
    assert not result.found
    assert result.answer == NOT_FOUND_MESSAGE


def test_uncited_answer_is_never_shown() -> None:
    result, _ = run("Replace the battery every 24 months.")
    assert not result.found
    assert result.answer == NOT_FOUND_MESSAGE


def test_answer_citing_only_unretrieved_pages_is_refused() -> None:
    result, _ = run("Replace it yearly [pump.pdf p.99].")
    assert not result.found
