"""Score EZ Man on the gold dataset and write a markdown report.

    uv run python -m eval.run_eval --name baseline

Every answer and verdict is saved to eval/results/raw/<name>.jsonl as it arrives. Rerunning
the same command continues where it stopped, which matters on the free tier's daily limits.
"""

from __future__ import annotations

import argparse
import asyncio
import hashlib
import json
import math
import time
from collections.abc import Callable
from datetime import date
from pathlib import Path
from typing import Any

import numpy as np
from google.genai import errors

from app.config import Settings, get_settings
from app.db.connection import connect
from app.rag.embed import GeminiEmbedder, retry_delay
from app.rag.generate import CITATION_RE, GeminiLLM, answer_question
from app.rag.prompts import SYSTEM_PROMPT
from app.rag.retrieve import PgVectorRetriever, RetrievedChunk
from eval.dataset import DATASET_PATH, GoldItem, load_dataset
from eval.judge import (
    RETRYABLE,
    GeminiJudge,
    judge_correctness,
    judge_faithfulness,
    stop_if_daily_quota,
    verdict_version,
)
from eval.metrics import all_pages_found, first_hit_rank, mean, percentile, reciprocal_rank

RESULTS = Path(__file__).parent / "results"
REVIEWS = Path(__file__).parent / "reviews.jsonl"
Row = dict[str, Any]

# Paid-tier USD per 1M tokens for the current LLM_MODEL / EMBED_MODEL, from
# https://ai.google.dev/gemini-api/docs/pricing (2026-12-29). Update when the model changes.
PRICE_IN, PRICE_OUT, PRICE_EMBED = 0.30, 2.50, 0.20
CHARS_PER_TOKEN = 4  # the embedding API does not report tokens; this only affects a tiny cost


class RecordingRetriever:
    """Passes searches through and remembers the chunks, which /ask does not return."""

    def __init__(self, inner: PgVectorRetriever) -> None:
        self._inner = inner
        self.last: list[RetrievedChunk] = []

    def search(self, query_vector: np.ndarray, k: int) -> list[RetrievedChunk]:
        self.last = self._inner.search(query_vector, k)
        return self.last


def load_reviews(path: Path = REVIEWS) -> dict[tuple[str, str], Row]:
    """Human checks of judge verdicts, keyed by question and exact answer text.

    A new answer to the same question never inherits an old review.
    """
    if not path.exists():
        return {}
    lines = path.read_text(encoding="utf-8").splitlines()
    return {(r["id"], r["answer_sha"]): r for r in map(json.loads, filter(None, lines))}


def answer_sha(answer: str) -> str:
    return hashlib.sha256(answer.encode()).hexdigest()[:10]


def run_config(s: Settings, judge_model: str, chunks: int) -> Row:
    def digest(text: str) -> str:
        return hashlib.sha256(text.encode()).hexdigest()[:10]

    return {
        "llm_model": s.llm_model,
        "embed_model": s.embed_model,
        "judge_model": judge_model,
        "chunk_chars": s.chunk_chars,
        "chunk_overlap_chars": s.chunk_overlap_chars,
        "top_k": s.retrieval_top_k,
        "threshold": s.refusal_threshold,
        "chunks_in_db": chunks,
        "prompt": digest(SYSTEM_PROMPT),
        "dataset": digest(DATASET_PATH.read_text(encoding="utf-8")),
    }


def load_raw(path: Path, config: Row) -> dict[str, Row]:
    if not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps({"config": config}) + "\n", encoding="utf-8")
        return {}
    lines = [json.loads(x) for x in path.read_text(encoding="utf-8").splitlines() if x.strip()]
    # A changed dataset is fine: edited reference answers are re-graded, not asked again.
    # If you reword a question itself, use a new --name.
    old = {**lines[0]["config"], "dataset": config["dataset"]}
    if old != config:
        raise SystemExit(f"{path} was made with other settings. Use a new --name.")
    # Later lines win: a judged row is appended after its unjudged version.
    return {r["id"]: r for r in lines[1:]}


def append(path: Path, row: Row) -> None:
    with path.open("a", encoding="utf-8") as f:
        f.write(json.dumps(row, ensure_ascii=False) + "\n")


def with_retry(fn: Callable[[], Row]) -> Row:
    """Retry the whole question, so waiting for quota never counts as answer latency."""
    for attempt in range(6):
        try:
            return fn()
        except errors.APIError as exc:
            stop_if_daily_quota(exc)
            if exc.code not in RETRYABLE or attempt == 5:
                raise
            wait = retry_delay(str(exc)) + 1 if exc.code == 429 else 5.0 * (attempt + 1)
            print(f"  got {exc.code}, retrying in {wait:.0f}s", flush=True)
            time.sleep(wait)
    raise AssertionError("unreachable")


def collect_answers(
    items: list[GoldItem], rows: dict[str, Row], raw: Path, s: Settings, rpm: float
) -> None:
    slept = 0.0

    def tracked_sleep(seconds: float) -> None:
        nonlocal slept
        slept += seconds
        time.sleep(seconds)

    embedder = GeminiEmbedder(s.google_api_key, s.embed_model, s.embed_dim, sleep=tracked_sleep)
    llm = GeminiLLM(s.google_api_key, s.llm_model, sleep=tracked_sleep)
    with connect(s.database_url, autocommit=True) as conn:
        retriever = RecordingRetriever(PgVectorRetriever(conn))

        def ask(item: GoldItem) -> Row:
            nonlocal slept
            slept = 0.0
            a = answer_question(
                item.question,
                embedder=embedder,
                retriever=retriever,
                llm=llm,
                top_k=s.retrieval_top_k,
                threshold=s.refusal_threshold,
            )
            return {
                "id": item.id,
                "answer": a.answer,
                "found": a.found,
                "citations": [[c.document, c.page] for c in a.citations],
                "retrieved": [[c.document, c.page, round(c.score, 4)] for c in retriever.last],
                "contexts": [c.content for c in retriever.last],
                "latency_ms": a.latency_ms - int(slept * 1000),
                "usage": a.usage,
            }

        for item in items:
            if item.id in rows:
                continue
            started = time.monotonic()
            row = with_retry(lambda item=item: ask(item))  # type: ignore[misc]
            rows[item.id] = row
            append(raw, row)
            print(f"{item.id} found={row['found']} {row['latency_ms']} ms", flush=True)
            time.sleep(max(0.0, 60.0 / rpm - (time.monotonic() - started)))


async def collect_verdicts(
    items: list[GoldItem], rows: dict[str, Row], raw: Path, judge: GeminiJudge
) -> None:
    async def score(item: GoldItem) -> None:
        row = rows[item.id]
        # Refusals need no judge: right for unanswerable items, wrong for the rest.
        if not row["found"]:
            return
        clean = CITATION_RE.sub("", row["answer"])
        updates: Row = {}
        if item.answer is not None and row.get("judge_version") != verdict_version(item.answer):
            updates = await judge_correctness(judge, item.question, item.answer, clean)
        if "faithfulness" not in row:
            faith = await judge_faithfulness(judge, item.question, clean, row["contexts"])
            updates["faithfulness"] = None if math.isnan(faith) else faith
        if not updates:
            return
        row = {**row, **updates}
        rows[item.id] = row
        append(raw, row)
        print(f"{item.id} correct={row.get('correct')} {row.get('reason', '')}", flush=True)

    await asyncio.gather(*(score(i) for i in items))


def cost_usd(item: GoldItem, row: Row) -> float:
    u: dict[str, int] = row["usage"]
    return (
        u.get("input_tokens", 0) * PRICE_IN
        + u.get("output_tokens", 0) * PRICE_OUT
        + len(item.question) / CHARS_PER_TOKEN * PRICE_EMBED
    ) / 1e6


def score_item(item: GoldItem, row: Row, reviews: dict[tuple[str, str], Row]) -> Row:
    review = reviews.get((item.id, answer_sha(row["answer"])))
    out: Row = {"item": item, "row": row, "cost": cost_usd(item, row), "review": review}
    if not item.answerable or item.source is None:
        return {**out, "ok": not row["found"], "judge_ok": not row["found"]}
    gold = [(item.source.document, p) for p in item.source.pages]
    pages = [(d, p) for d, p, _ in row["retrieved"]]
    cited = [(d, p) for d, p in row["citations"]]
    return {
        **out,
        "judge_ok": bool(row.get("correct", 0)),
        "ok": bool(review["correct"] if review else row.get("correct", 0)),
        "rank": first_hit_rank(pages, gold),
        "all_pages": all_pages_found(pages, gold),
        "cited_gold": first_hit_rank(cited, gold) is not None,
    }


def diagnose(s: Row) -> str:
    item, row = s["item"], s["row"]
    if not item.answerable:
        return "should have refused"
    if s["rank"] is None:
        return "retrieval miss" + ("" if row["found"] else ", refused")
    if not row["found"]:
        return f"refused although the page was retrieved (rank {s['rank']})"
    return "wrong or incomplete answer"


def render(name: str, config: Row, scored: list[Row]) -> str:
    ans = [s for s in scored if s["item"].answerable]
    una = [s for s in scored if not s["item"].answerable]
    multi = [s for s in ans if s["item"].type == "multi-page"]
    answered = [s for s in ans if s["row"]["found"]]
    faith = [s["row"]["faithfulness"] for s in scored if s["row"].get("faithfulness") is not None]
    latency = [s["row"]["latency_ms"] / 1000 for s in scored]

    def share(rows: list[Row], test: Callable[[Row], bool]) -> str:
        n = sum(test(r) for r in rows)
        return f"{100 * n / len(rows):.0f}% ({n}/{len(rows)})" if rows else "n/a"

    k = config["top_k"]
    lines = [
        f"# Eval report: {name} ({date.today().isoformat()})",
        "",
        "| Metric | Result |",
        "|---|---|",
        f"| Retrieval hit@{k} (any gold page) | {share(ans, lambda s: s['rank'] is not None)} |",
        f"| All gold pages in top {k} (multi-page) | {share(multi, lambda s: s['all_pages'])} |",
        f"| MRR | {mean([reciprocal_rank(s['rank']) for s in ans]):.2f} |",
        f"| Answer correctness (after review) | {share(ans, lambda s: s['ok'])} |",
        f"| Answer correctness (LLM judge alone) | {share(ans, lambda s: s['judge_ok'])} |",
        f"| Faithfulness (Ragas, answered items) | {mean(faith):.2f} |",
        f"| Citation accuracy (answered items) | {share(answered, lambda s: s['cited_gold'])} |",
        f"| Refusal accuracy (unanswerable) | {share(una, lambda s: s['ok'])} |",
        f"| Wrong refusals (answerable) | {share(ans, lambda s: not s['row']['found'])} |",
        f"| Latency p50 | {percentile(latency, 50):.1f} s |",
        f"| Latency p95 | {percentile(latency, 95):.1f} s |",
        f"| Cost per question (paid-tier prices) | ${mean([s['cost'] for s in scored]):.5f} |",
        "",
        "## Correctness by type (after review)",
        "",
        "| Type | Correct |",
        "|---|---|",
    ]
    for t in ("factual", "procedural", "troubleshooting", "multi-page"):
        lines.append(
            f"| {t} | {share([s for s in ans if s['item'].type == t], lambda s: s['ok'])} |"
        )

    lines += ["", "## Failures", ""]
    failures = [s for s in scored if not s["ok"]]
    if not failures:
        lines.append("None.")
    for s in failures:
        reason = s["review"]["note"] if s["review"] else s["row"].get("reason", "")
        lines.append(f"- **{s['item'].id}** {s['item'].question} *{diagnose(s)}.* {reason}")

    overruled = [s for s in ans if s["ok"] != s["judge_ok"]]
    if overruled:
        lines += ["", "## Judge verdicts changed on review", ""]
    for s in overruled:
        verdict = "correct" if s["ok"] else "wrong"
        lines.append(
            f"- **{s['item'].id}** counted as {verdict}. {s['review']['note']} "
            f"(Review: {s['review']['by']})"
        )

    def top(rows: list[Row]) -> str:
        scores = [s["row"]["retrieved"][0][2] for s in rows if s["row"]["retrieved"]]
        return f"{min(scores):.2f} to {max(scores):.2f}" if scores else "n/a"

    lines += [
        "",
        "## Top retrieval score",
        "",
        f"Answerable {top(ans)}; unanswerable {top(una)}. "
        f"Refusal threshold: {config['threshold']}.",
        "",
        "## Config",
        "",
        "| Setting | Value |",
        "|---|---|",
        *(f"| {key} | {value} |" for key, value in config.items()),
        "",
        f"Prices used (USD per 1M tokens): input {PRICE_IN}, output {PRICE_OUT}, "
        f"embeddings {PRICE_EMBED}.",
    ]
    return "\n".join(lines) + "\n"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--name", default="baseline", help="run name; reuse it to resume")
    parser.add_argument("--rpm", type=float, default=14, help="LLM requests per minute")
    parser.add_argument("--judge-model", default="", help="defaults to LLM_MODEL")
    parser.add_argument("--only", nargs="*", help="question ids, for a quick check")
    args = parser.parse_args()

    s = get_settings()
    judge_model = args.judge_model or s.llm_model
    with connect(s.database_url, autocommit=True) as conn:
        found = conn.execute("SELECT count(*) FROM chunks").fetchone()
    config = run_config(s, judge_model, found[0] if found else 0)
    items = [i for i in load_dataset() if not args.only or i.id in args.only]

    raw = RESULTS / "raw" / f"{args.name}.jsonl"
    rows = load_raw(raw, config)
    collect_answers(items, rows, raw, s, args.rpm)
    judge = GeminiJudge(s.google_api_key, judge_model, args.rpm)
    asyncio.run(collect_verdicts(items, rows, raw, judge))

    reviews = load_reviews()
    report = render(args.name, config, [score_item(i, rows[i.id], reviews) for i in items])
    if args.only:
        print(report)
        return
    path = RESULTS / f"{date.today().isoformat()}-{args.name}.md"
    path.write_text(report, encoding="utf-8")
    print(f"wrote {path}")


if __name__ == "__main__":
    main()
