import math

from eval.dataset import GoldItem, Source
from eval.metrics import all_pages_found, first_hit_rank, mean, percentile, reciprocal_rank
from eval.run_eval import answer_sha, score_item

RETRIEVED = [("a.pdf", 3), ("b.pdf", 7), ("a.pdf", 9)]


def test_first_hit_rank_uses_document_and_page() -> None:
    assert first_hit_rank(RETRIEVED, [("a.pdf", 9), ("b.pdf", 7)]) == 2
    assert first_hit_rank(RETRIEVED, [("b.pdf", 3)]) is None


def test_reciprocal_rank() -> None:
    assert reciprocal_rank(2) == 0.5
    assert reciprocal_rank(None) == 0.0


def test_all_pages_found_needs_every_page() -> None:
    assert all_pages_found(RETRIEVED, [("a.pdf", 3), ("a.pdf", 9)])
    assert not all_pages_found(RETRIEVED, [("a.pdf", 3), ("a.pdf", 4)])


def test_percentile_and_mean() -> None:
    assert percentile([4, 1, 3, 2], 50) == 2.5
    assert percentile([5], 95) == 5
    assert mean([1, 2]) == 1.5
    assert math.isnan(percentile([], 50))
    assert math.isnan(mean([]))


def test_review_overrides_judge_only_for_the_same_answer() -> None:
    item = GoldItem(
        id="x",
        question="Interval?",
        answer="Yearly",
        source=Source(document="a.pdf", pages=[3]),
        type="factual",
        answerable=True,
    )
    row = {
        "answer": "Every year",
        "found": True,
        "correct": 0,
        "citations": [["a.pdf", 3]],
        "retrieved": [["a.pdf", 3, 0.8]],
        "usage": {},
    }
    reviews = {("x", answer_sha("Every year")): {"correct": 1, "note": "", "by": "me"}}
    scored = score_item(item, row, reviews)
    assert scored["ok"] and not scored["judge_ok"] and scored["cited_gold"]
    assert not score_item(item, {**row, "answer": "Every 2 years"}, reviews)["ok"]
