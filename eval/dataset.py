"""Load and validate the gold Q&A set in eval/dataset.jsonl.

Pages are 1-based PDF page indexes, the same numbers ingest stores in `chunks.page`,
not the labels printed on the page (Mindray prints "4-1" on PDF page 35).
"""

from __future__ import annotations

from pathlib import Path
from typing import Literal, Self

from pydantic import BaseModel, Field, model_validator

DATASET_PATH = Path(__file__).parent / "dataset.jsonl"

QuestionType = Literal["factual", "procedural", "troubleshooting", "multi-page", "unanswerable"]


class Source(BaseModel):
    document: str
    pages: list[int] = Field(min_length=1)


class GoldItem(BaseModel):
    id: str
    question: str
    answer: str | None
    source: Source | None
    type: QuestionType
    answerable: bool

    @model_validator(mode="after")
    def _consistent(self) -> Self:
        if self.answerable:
            if self.answer is None or self.source is None:
                raise ValueError(f"{self.id}: answerable items need answer and source")
            if self.type == "unanswerable":
                raise ValueError(f"{self.id}: answerable item typed 'unanswerable'")
        else:
            if self.answer is not None or self.source is not None:
                raise ValueError(f"{self.id}: unanswerable items have no answer or source")
            if self.type != "unanswerable":
                raise ValueError(f"{self.id}: unanswerable item must have type 'unanswerable'")
        if self.type == "multi-page" and (self.source is None or len(self.source.pages) < 2):
            raise ValueError(f"{self.id}: multi-page items need at least two pages")
        return self


def load_dataset(path: Path = DATASET_PATH) -> list[GoldItem]:
    """Parse every non-empty line; raises on the first invalid item."""
    lines = path.read_text(encoding="utf-8").splitlines()
    return [GoldItem.model_validate_json(line) for line in lines if line.strip()]
