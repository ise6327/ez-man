"""Pure scoring functions: no network, no database, so they are easy to unit test."""

from __future__ import annotations

import math
from collections.abc import Iterable, Sequence

PageRef = tuple[str, int]  # (document, 1-based PDF page)


def first_hit_rank(retrieved: Sequence[PageRef], gold: Iterable[PageRef]) -> int | None:
    """1-based rank of the first retrieved chunk on any gold page, or None."""
    wanted = set(gold)
    for rank, ref in enumerate(retrieved, start=1):
        if ref in wanted:
            return rank
    return None


def reciprocal_rank(rank: int | None) -> float:
    return 0.0 if rank is None else 1.0 / rank


def all_pages_found(retrieved: Sequence[PageRef], gold: Iterable[PageRef]) -> bool:
    """Stricter check for multi-page questions, where every gold page is needed."""
    return set(gold) <= set(retrieved)


def percentile(values: Sequence[float], p: float) -> float:
    """Linear interpolation between closest ranks; NaN for no data."""
    if not values:
        return math.nan
    ordered = sorted(values)
    pos = (len(ordered) - 1) * p / 100
    low, high = math.floor(pos), math.ceil(pos)
    return ordered[low] + (ordered[high] - ordered[low]) * (pos - low)


def mean(values: Sequence[float]) -> float:
    return sum(values) / len(values) if values else math.nan
