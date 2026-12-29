"""LLM-as-judge: answer correctness (own prompt) and faithfulness (Ragas metric).

Both go through one Gemini client with structured output, pacing and retries, so a
free-tier rate limit slows a run down instead of breaking it.
"""

from __future__ import annotations

import asyncio
import time
from typing import Any, TypeVar

from google import genai
from google.genai import errors, types
from pydantic import BaseModel
from ragas.llms.base import InstructorBaseRagasLLM
from ragas.metrics.collections import Faithfulness

from app.rag.embed import retry_delay

T = TypeVar("T", bound=BaseModel)
RETRYABLE = {429, 500, 503}
MAX_RETRIES = 6

CORRECTNESS_PROMPT = """You grade answers given to biomedical equipment technicians.
Compare the ANSWER with the REFERENCE, which was checked against the service manual.

Give score 1 if the answer gives every fact the QUESTION asks for (values, units, limits,
passwords, required steps) and nothing in it contradicts the reference.
Give score 0 if a needed value or step is missing or wrong, or the answer refuses.

- Ignore wording, order of unordered items, formatting and [file p.N] citation tags.
- Extra detail that does not contradict the reference is fine.
- Leaving out a side remark in the reference that the question did not ask for is fine.

QUESTION: {question}

REFERENCE: {reference}

ANSWER: {answer}

Give a one-sentence reason first, then the score."""


class Verdict(BaseModel):
    reason: str
    score: int


class GeminiJudge(InstructorBaseRagasLLM):
    """Structured-output Gemini calls; also usable as the LLM of a Ragas metric."""

    def __init__(self, api_key: str, model: str, rpm: float) -> None:
        self._client = genai.Client(api_key=api_key)
        self._model = model
        self._gap = 60.0 / rpm if rpm else 0.0
        self._next_start = 0.0

    def generate(self, prompt: str, response_model: type[T]) -> T:
        return asyncio.run(self.agenerate(prompt, response_model))

    async def agenerate(self, prompt: str, response_model: type[T]) -> T:
        for attempt in range(MAX_RETRIES + 1):
            await self._wait_turn()
            try:
                response = await self._client.aio.models.generate_content(
                    model=self._model,
                    contents=prompt,
                    config=types.GenerateContentConfig(
                        temperature=0.0,
                        response_mime_type="application/json",
                        response_schema=response_model,
                    ),
                )
                return response_model.model_validate_json(response.text or "")
            except errors.APIError as exc:
                if exc.code not in RETRYABLE or attempt == MAX_RETRIES:
                    raise
                wait = retry_delay(str(exc)) + 1 if exc.code == 429 else 5.0 * (attempt + 1)
                print(f"  judge got {exc.code}, retrying in {wait:.0f}s", flush=True)
                await asyncio.sleep(wait)
        raise AssertionError("unreachable")

    async def _wait_turn(self) -> None:
        # Reserve the next slot before sleeping, so concurrent callers queue up evenly.
        now = time.monotonic()
        start = max(now, self._next_start)
        self._next_start = start + self._gap
        await asyncio.sleep(start - now)


async def judge_correctness(judge: GeminiJudge, question: str, reference: str, answer: str) -> Any:
    prompt = CORRECTNESS_PROMPT.format(question=question, reference=reference, answer=answer)
    verdict = await judge.agenerate(prompt, Verdict)
    return {"correct": int(verdict.score >= 1), "reason": verdict.reason}


async def judge_faithfulness(
    judge: GeminiJudge, question: str, answer: str, contexts: list[str]
) -> float:
    """Share of the answer's claims that the retrieved excerpts support (0 to 1)."""
    result = await Faithfulness(llm=judge).ascore(
        user_input=question, response=answer, retrieved_contexts=contexts
    )
    return float(result.value)
