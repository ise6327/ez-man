# CLAUDE.md — EZ Man

Project context for Claude Code. Read this first, then `docs/HANDOFF.md` for current status.

## What this project is
**EZ Man: Medical Equipment Service Assistant.** A RAG app that answers technicians' questions
from medical device service manuals (PDF), with page-level citations, and refuses when the
manuals don't contain the answer.

It's a **portfolio project** for a career changer targeting **junior Cloud Engineer and AI Engineer**
roles. The owner is Ihsan: ex-biomedical engineer (8 yrs), AZ-104/AZ-305, Cloud Resume Challenge
on AWS (S3, CloudFront, Route 53, Lambda, DynamoDB, Terraform, GitHub Actions), FastAPI + React background.

**Optimize for:** a small, *finished*, well-measured, well-documented project, not feature count.
Every phase must end in a working, demo-able state.

## Stack (decided — see docs/DECISIONS.md before changing)
| Layer | Choice |
|---|---|
| Language | Python 3.12, managed with `uv` |
| API | FastAPI, served on Lambda via `mangum` |
| RAG framework | LangChain (keep usage thin; plain Python is fine where simpler) |
| LLM | Gemini API, Flash-Lite tier by default (model ID in env var `LLM_MODEL`) |
| Embeddings | Gemini embedding model (model ID in env var `EMBED_MODEL`) |
| Vector store | Postgres + pgvector on Neon free tier (`DATABASE_URL`) |
| Local dev vector store | Same Postgres via docker-compose (`pgvector/pgvector` image) |
| PDF parsing | PyMuPDF (`pymupdf`), keep page numbers in metadata |
| Hosting | AWS Lambda (container image in ECR) + API Gateway HTTP API |
| Doc storage | S3 bucket `ez-man-docs-<env>`; S3 upload event triggers ingest Lambda |
| Frontend | React + Vite + TypeScript, hosted on S3 + CloudFront |
| IaC | Terraform in `infra/` (remote state in S3 with S3 native locking, see D010) |
| CI/CD | GitHub Actions with OIDC to AWS (no long-lived keys) |
| Secrets | AWS SSM Parameter Store (SecureString) |
| Evals | `eval/` — custom script + Ragas |
| Tracing | Langfuse (cloud free tier), optional, behind `LANGFUSE_ENABLED` flag |
| Quality | `ruff` (lint+format), `pytest`, `mypy` on `app/` |

> Model IDs change often. Never hardcode them; always read from env. Check the current
> Gemini docs for the latest Flash-Lite and embedding model names when setting `.env`.

## Repo layout (target)
```
app/
  main.py            # FastAPI app + mangum handler
  config.py          # pydantic-settings, all env vars
  api/               # routes: /health, /ask, /documents
  rag/
    ingest.py        # PDF -> pages -> chunks -> embeddings -> pgvector
    chunking.py
    embed.py
    retrieve.py      # vector (later: hybrid) search
    generate.py      # prompt + LLM call + citation formatting
    prompts.py
  db/                # schema.sql, connection helpers
handlers/
  ingest_handler.py  # Lambda entry for S3 events
frontend/            # React + Vite
infra/               # Terraform
eval/
  dataset.jsonl      # gold Q&A pairs
  run_eval.py
  results/           # committed eval reports (markdown)
tests/
docs/
data/manuals/        # gitignored; public manuals only
```

## Commands (create these as the project grows; keep this list accurate)
- `uv sync` — install deps
- On Windows (Smart App Control blocks compiled wheels): `docker compose --profile tools build app`, then prefix commands with `docker compose run --rm app`, e.g. `docker compose run --rm app uv run pytest`
- `docker compose up -d db` — local Postgres + pgvector
- `uv run python -m app.rag.ingest data/manuals/` — ingest locally (add `--dry-run` to parse/chunk without API calls)
- `uv run uvicorn app.main:app --reload` — run API
- `uv run pytest` / `uv run ruff check . && uv run ruff format --check .` / `uv run mypy app`
- `uv run --group eval python -m eval.run_eval --name <run>` — run evals, writes `eval/results/<date>-<run>.md`; rerun the same name to resume
- `docker build --provenance=false --platform linux/amd64 -t ezman-api .` — build the API's Lambda image
- `terraform -chdir=infra plan -var-file=dev.tfvars -var image_tag=<git sha of the pushed image>`

## Rules for Claude Code
1. **Work phase by phase from `docs/PLAN.md`.** Don't start a later phase's features early.
2. **Small steps.** Propose a plan for each task, implement, run tests/lint, then stop and summarize.
3. **Explain as you go.** Ihsan is learning; briefly say *why* for non-obvious choices (2–3 lines, not essays).
4. **Never commit secrets.** `.env` is gitignored; provide `.env.example`. Cloud secrets live in SSM.
5. **Cost guardrails (see docs/COST.md):** don't add OpenSearch, Vertex Vector Search, RDS, NAT Gateways,
   Fargate services, or anything always-on without asking first.
6. **Terraform:** always `plan` before `apply`, and show the plan summary. Never `apply` or `destroy` without explicit confirmation.
7. **Citations are a hard requirement:** every answer must reference `(document, page)`; if retrieval
   confidence is low, return a "not found in manuals" response instead of guessing.
8. **Data:** only publicly available manuals. Never ingest anything confidential.
9. **Update docs as you go:** after each completed task, update `docs/HANDOFF.md` (status + next step);
   record any stack change in `docs/DECISIONS.md`.
10. **Commits:** conventional commits (`feat:`, `fix:`, `docs:`, `infra:`, `test:`), one logical change each.
