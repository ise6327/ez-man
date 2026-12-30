# Eval report: complete-answers (2026-12-30)

| Metric | Result |
|---|---|
| Retrieval hit@5 (any gold page) | 100% (39/39) |
| All gold pages in top 5 (multi-page) | 83% (5/6) |
| MRR | 0.94 |
| Answer correctness (after review) | 92% (36/39) |
| Answer correctness (LLM judge alone) | 92% (36/39) |
| Faithfulness (Ragas, answered items) | 0.92 |
| Citation accuracy (answered items) | 100% (39/39) |
| Refusal accuracy (unanswerable) | 100% (8/8) |
| Wrong refusals (answerable) | 0% (0/39) |
| Latency p50 | 1.9 s |
| Latency p95 | 7.5 s |
| Cost per question (paid-tier prices) | $0.00123 |

## Correctness by type (after review)

| Type | Correct |
|---|---|
| factual | 95% (20/21) |
| procedural | 100% (5/5) |
| troubleshooting | 86% (6/7) |
| multi-page | 83% (5/6) |

## Failures

- **q016** After replacing the C500720 main board battery on the Atom V-2100G, what are the settings reset to? *wrong or incomplete answer.* Extraction: the garbled OCR table shows Manual Control mode only as 'MC', so the model skips it.
- **q020** The oxygen sensor alarm is on for the Atom V-2100G. How do I fix it? *wrong or incomplete answer.* Generation: drops the last step, asking for service if the alarm stays on. The baseline had it.
- **q038** How do I upgrade the Mindray ePM software from a USB disk? *wrong or incomplete answer.* Retrieval: p.92 was not in the top 5, so selecting the file and restarting are missing.

## Top retrieval score

Answerable 0.76 to 0.85; unanswerable 0.66 to 0.79. Refusal threshold: 0.55.

## Config

| Setting | Value |
|---|---|
| llm_model | gemini-3.5-flash-lite |
| embed_model | gemini-embedding-2 |
| judge_model | gemini-3.5-flash-lite |
| chunk_chars | 3200 |
| chunk_overlap_chars | 400 |
| top_k | 5 |
| threshold | 0.55 |
| chunks_in_db | 330 |
| prompt | 4c7af66675 |
| dataset | 938dda44e4 |

Prices used (USD per 1M tokens): input 0.3, output 2.5, embeddings 0.2.
