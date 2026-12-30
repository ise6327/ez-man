# EZ Man: Medical Equipment Service Assistant

> Ask questions about medical device service manuals and get answers with page-level citations, plus an
> honest "not found" when the manuals don't cover it. Built on AWS serverless with measured RAG quality.

<!-- Phase 4: demo GIF here -->

**Live demo:** _coming soon_ · **Demo video:** _coming soon_

## Why I built this
I spent 8 years as a biomedical engineer maintaining hospital equipment. Finding the right procedure
in a 300-page service manual is slow. EZ Man turns manuals into a searchable assistant that always
shows its source, because in a hospital setting an unsourced answer isn't useful.

## Architecture
<!-- Phase 4: diagram image (export from docs/ARCHITECTURE.md mermaid) -->
See [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md).

**Stack:** FastAPI · LangChain · Gemini · Postgres/pgvector · AWS Lambda · API Gateway · S3 · CloudFront ·
Terraform · GitHub Actions (OIDC) · React

## Results (evals)
<!-- Phase 2: fill from eval/results -->
| Config | Hit@5 | Correctness | Faithfulness | Refusal acc. | p95 latency | Cost/q |
|---|---|---|---|---|---|---|
| [Baseline](eval/results/2026-12-29-baseline.md) | 100% | 85% | 0.91 | 100% | 2.6 s | $0.0011 |
| [+ complete-answer prompt](eval/results/2026-12-30-complete-answers.md) | 100% | 92% | 0.92 | 100% | 7.5 s* | $0.0012 |

47 questions: 39 answerable, 8 not covered by the manuals. Correctness is an LLM judge's verdict with failures
reviewed by hand (judge alone: 82% baseline,
92% improved). The prompt was tuned on these same questions, so expect a smaller gain on new ones.

\* Measured while Gemini's free tier was returning "high demand" errors; the median rose only from 1.6 s to 1.9 s.

Methodology: [docs/EVALS.md](docs/EVALS.md)

## Cost
Runs at under US$5/month. Breakdown and guardrails: [docs/COST.md](docs/COST.md)

## Security
OIDC deploys (no stored AWS keys), least-privilege IAM per function, secrets in SSM, private encrypted S3,
API throttling. Public manuals only.

## Run locally
```bash
cp .env.example .env          # add your keys
docker compose up -d db
uv sync
uv run python -m app.rag.ingest data/manuals/
uv run uvicorn app.main:app --reload
```

## Design decisions
See [docs/DECISIONS.md](docs/DECISIONS.md).

## What I'd do next
<!-- Phase 4 -->
