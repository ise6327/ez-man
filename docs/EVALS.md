# Evaluation Spec

Evals are the part of this project that shows "I can ship and measure an LLM system," not "I followed a tutorial."

## Dataset: `eval/dataset.jsonl`
One JSON object per line:
```json
{"id": "q001", "question": "What is the recommended preventive maintenance interval for <device>?",
 "answer": "Every 12 months", "source": {"document": "<file>.pdf", "pages": [45]},
 "type": "factual", "answerable": true}
```
- **30–50 questions**, written by hand from the manuals (your domain knowledge is the advantage here)
- Mix of types: `factual` (a single value), `procedural` (steps), `troubleshooting` (error code → action),
  `multi-page`, and **~8 `unanswerable`** questions (plausible, but not in any manual)
- Write them *before* tuning, so you don't overfit to the system
- `pages` are **1-based PDF page indexes** (same as `chunks.page`), not the printed page labels
- Unanswerable items use `"answer": null, "source": null`; the schema is enforced by `eval/dataset.py`

## Metrics
| Metric | What it measures | How |
|---|---|---|
| Retrieval hit@5 | Correct page is in the top 5 chunks | Compare retrieved (doc, page) to gold |
| MRR | How high the correct page ranks | 1/rank of first correct hit |
| Answer correctness | Answer matches gold | LLM-as-judge lists missing and wrong facts; failures are reviewed by hand in `eval/reviews.jsonl` |
| Faithfulness | Answer is supported by the retrieved context | Ragas `faithfulness` |
| Citation accuracy | Cited pages include the gold page | Exact match |
| Refusal accuracy | Unanswerable questions → "not found" | Exact check |
| Latency p50/p95 | Speed | Timer around `/ask` |
| Cost / question | Tokens × price | Token counts from API response |

## Report: `eval/results/YYYY-MM-DD.md`
Include config (model IDs, chunk size, k, threshold), the metrics table, and the 5 worst failures with a
one-line diagnosis each. Commit every report so the history shows improvement.

## Experiments to run (one at a time, record in DECISIONS.md)
1. Chunk size: 500 / 800 / 1200 tokens
2. k: 3 / 5 / 8
3. Refusal threshold tuning (trade-off between refusal accuracy and answer coverage)
4. Phase 5: hybrid search, reranker

## README table template
| Config | Hit@5 | Correctness | Faithfulness | Refusal acc. | p95 latency | Cost/q |
|---|---|---|---|---|---|---|
| Baseline (800/k=5) | | | | | | |
| + best experiment | | | | | | |
