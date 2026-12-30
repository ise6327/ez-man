# HANDOFF — EZ Man

Living status file. **Claude Code: update this at the end of every session.**

## Current status
- Phase: **3 in progress** (AWS deploy). Phase 2 merged to main (36/39 correct, 8/8 refusals)
- Last updated: 2026-12-30
- Working: uv project (Python 3.12) with deps; FastAPI skeleton with `GET /health` and Mangum handler;
  `app/config.py` (pydantic-settings); docker-compose Postgres 16 + pgvector (extension auto-created by
  `docker/initdb/`); ruff + mypy (strict) + pytest config; one passing test; CI workflow in `.github/workflows/ci.yml`.
- GitHub repo `ise6327/ez-man` (public) with CI green on first push.
- Dev container (`Dockerfile.dev`, compose service `app`, profile `tools`) for running Python tooling on Windows; see D006.
- Manuals in `data/manuals/` (local only): Mindray ePM monitor service manual (193 p), Masimo Rad-97 service manual (76 p), Atom V-2100G incubator service manual (58 p, scanned with OCR text layer). All parse with PyMuPDF in the dev container.
- Ingest note: take document names from file names, not PDF title metadata (the Mindray PDF's title says "BeneView T8").
- Project renamed from DocuMind to EZ Man (bucket names now `ez-man-docs-<env>`).

## Next step
1. Apply the API plan (`infra/api.tf`) once Ihsan approves it. NOT applied yet. Order: ECR first
   (`-target=aws_ecr_repository.api -target=aws_ecr_lifecycle_policy.api`), push the image, then the rest.
   The image was tested locally against Neon: cited answer, refusal, and recovery from a Gemini 503.
   Neon (Postgres 18, Singapore) holds the 3 manuals / 330 chunks, copied from the local database on 2026-12-30.
   State bucket applied 2026-12-30 (6 resources, signed in as `admin-1`). On a fresh clone:
   `terraform -chdir=infra init -backend-config="bucket=ez-man-tfstate-<account id>"`.
   Bootstrap state is local only (`infra/bootstrap/terraform.tfstate`, gitignored).
   Secrets: Ihsan stores `/ez-man/dev/GOOGLE_API_KEY` and `/ez-man/dev/DATABASE_URL` in SSM by hand, so they never enter
   Terraform state. A US$5 budget with alerts already exists in the account, so Terraform does not create one.
2. Before deploying: re-measure p95 latency.

## Experiment 1: complete answers (2026-12-30, see D009)
- Change: prompt asks for every table row, prerequisite, step and conflicting value; combined citation tags are now kept.
- 36/39 (baseline 33/39); hand grading and the LLM judge agree on every item, 8/8 refusals, no wrong refusals. Fixed q005, q008, q011, q039.
  Still wrong: q016 (OCR table shows only "MC"), q038 (p.92 not retrieved). New failure: q020 drops "ask for service".
- Cost of it: output tokens up about 30%, and some answers are long-winded (q011 lists six rows for two values).
- The prompt was written after seeing these failures, so the gain may be smaller on new questions.

## Baseline findings (2026-12-29)
- 33/39 correct after Ihsan's review, 8/8 refusals, page found 39/39. Of the 6 failures, 5 are generation (incomplete or
  misread answers) and 1 is retrieval (q038, second page missed).
- Bug (fixed): the model sometimes cites two pages in one tag, `[a.pdf p.41, a.pdf p.42]`. `CITATION_RE` did not match it, so
  that sentence lost its source (seen in q006 and q034). The raw tag was confirmed by re-asking the model.
- Ragas faithfulness is noisy with Flash-Lite: q032 scores 0.0 twice although the answer quotes p.50, and q022 went from
  0.0 to 1.0 on a re-run. Treat 0.91 as a floor and compare runs, not single items.
- Gemini returned several 503 "high demand" errors during the run. Fixed 2026-12-30: `/ask` retries 5xx twice (1 s, 2 s),
  then returns a plain 503. 429 (quota) is not retried in `/ask`, only in ingest.
- Chunk size: 330 chunks for 327 pages, so nearly every page is already one chunk. Going above 800 tokens changes little.
- Threshold 0.55 never triggers (lowest top score 0.66); all 8 refusals came from the LLM.

## Gold dataset (drafted 2026-12-11, reviewed by Ihsan 2026-12-29)
- 47 items: 21 factual, 5 procedural, 7 troubleshooting, 6 multi-page, 8 unanswerable.
  Masimo 13, Atom 12, Mindray 14 answerable.
- Drafted by reading page text straight from the PDFs (PyMuPDF), not through the RAG system, so it isn't
  biased toward what retrieval finds. Written before any tuning.
- `pages` are 1-based PDF page indexes (what ingest stores), not printed labels. Mindray: printed "4-1" = PDF 35;
  Atom: printed page + 1.
- Unanswerable mix: 6 near-misses about our devices (topic plausible, fact absent) + 2 off-topic devices.
- `eval/dataset.py` validates the schema; `tests/test_eval_dataset.py` checks mix, unique ids and that every
  cited page exists and has text (skipped in CI where manuals are absent).
- Avoided Atom pages where the OCR is garbled (e.g. the 40% O2 check on p.34).
- 2026-12-29: every item re-checked against the extracted page text. Added missing pages where the same answer
  is repeated (q007, q027, q032, q033) and the final steps to q038. Ihsan checked all items and
  adjusted q030 and q034.
- `pages` can list alternatives (any one is enough) or parts (`multi-page`: all are needed). Score them accordingly.

## Phase 1 results (2026-12-10, local on Windows via dev container)
- Ingested 3 manuals: 330 chunks (Atom 58, Masimo 71, Mindray 201). Rerun skips unchanged files (sha256), 0 API calls.
- 7 real questions: 7/7 correct with the cited page verified by hand; 1/1 off-topic (Zoll defib) refused.
- Top retrieval score: answerable 0.77–0.86, off-topic 0.61. The off-topic refusal came from the LLM, not the
  0.55 threshold. Tune REFUSAL_THRESHOLD (~0.70?) with the eval set.
- Latency 1.2–6.7 s on the free tier.
- Free-tier quotas observed: embeddings 100 texts/min (each text in a batch counts), ingest paces itself.

## Gotchas learned
- gemini-embedding-2: send each text as its own `Content`; a bare list of strings returns ONE merged vector.
- psycopg 3: a SELECT opens an implicit transaction, turning `conn.transaction()` into a savepoint. Ingest uses autocommit.
- Some PDFs contain NUL bytes; `clean_text` strips them.

## Before the first session (Ihsan does these by hand)
1. Install: Python 3.12, `uv`, Docker Desktop, Node 20+, Terraform, AWS CLI, Claude Code.
2. Get a Gemini API key (Google AI Studio). Put it in `.env` only, never in chat or commits.
3. Create a Neon (or Supabase) free Postgres project for later. Local dev uses Docker.
4. Download 3–5 public device manuals into `data/manuals/`.
5. `git init`, copy this starter kit in, first commit: `docs: project plan and context`.

## First prompt to paste into Claude Code
```
Read CLAUDE.md, docs/PLAN.md, docs/ARCHITECTURE.md and docs/HANDOFF.md.
Then do Phase 0 only. First show me your plan as a short checklist and wait for my OK.
After implementing, run lint and tests, update docs/HANDOFF.md, and suggest a commit message.
Explain any non-obvious choice in 2–3 lines. I'm learning as we go.
```

## Prompt for starting each later session
```
Read CLAUDE.md and docs/HANDOFF.md. Continue with the next unchecked item in docs/PLAN.md.
Plan first, wait for my OK, implement, test, update HANDOFF.md.
```

## Session log
| Date | Phase | What was done | Next |
|---|---|---|---|
| 2026-12-10 | 0 | Project docs created | Scaffold repo |
| 2026-12-10 | 0 | Scaffold, local DB, lint/type/test config, CI workflow; renamed to EZ Man | Repo, CI green, manuals |
| 2026-12-10 | 0 | Dev container for Windows (D006), 3 manuals added; Phase 0 done | Phase 1 schema + ingest |
| 2026-12-10 | 1 | Schema, ingest, retrieval, cited generation, /ask, /documents; 7/7 verified answers + 1 refusal | Phase 2 evals |
| 2026-12-11 | 2 | Drafted 47-item gold dataset + loader + validation tests | Review dataset, then run_eval.py |
| 2026-12-30 | 2 | Eval runner, baseline 33/39, complete-answer prompt 36/39, combined-citation fix | Page-after-match experiment or Phase 3 |

## Open questions
- Final choice of manuals (aim for 3–5 different device types)
- Custom domain for the demo, or the CloudFront default domain? (Route 53 hosted zone costs ~US$0.50/mo)
