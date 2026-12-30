# EZ Man — Build Plan

Target: about 4–6 weeks part-time. Every phase ends in a working state with a commit and a short note in HANDOFF.md.
Tick boxes as you go.

---

## Phase 0 — Setup (½ day)
- [x] Create GitHub repo `ez-man` (private for now; make public before sharing), add these docs
- [x] `uv init`, add deps: fastapi, uvicorn, mangum, pydantic-settings, langchain, langchain-google-genai,
      psycopg[binary], pgvector, pymupdf, pytest, ruff, mypy
- [x] `.gitignore` (.env, data/manuals/, .venv, terraform state, node_modules)
- [x] `.env.example` with `GOOGLE_API_KEY`, `LLM_MODEL`, `EMBED_MODEL`, `DATABASE_URL`, `LANGFUSE_*`
- [x] `docker-compose.yml` with `pgvector/pgvector:pg16`
- [x] Download 3–5 **public** medical device service/user manuals into `data/manuals/`
      (choose different device types, e.g. patient monitor, infusion pump, defibrillator, ventilator)
- [x] GitHub Actions: lint + test on push

**Done when:** `uv run pytest` passes (one trivial test), CI is green. ✅ Done 2026-12-10.

---

## Phase 1 — Core RAG, local (week 1–2)
- [x] `db/schema.sql`: `documents(id, filename, title, uploaded_at)`,
      `chunks(id, document_id, page, chunk_index, content, embedding vector(N), tsv tsvector)`; HNSW index on embedding
- [x] `ingest.py`: PDF → page text (PyMuPDF) → chunks (~800 tokens, ~100 overlap, never cross pages for citation accuracy)
      → embeddings (batched) → insert. Idempotent: re-ingesting the same file replaces its chunks.
- [x] `retrieve.py`: top-k cosine search (k=5), return chunks with score, filename, page
- [x] `generate.py`: grounded prompt ("answer only from context, cite [filename p.X], say NOT FOUND if absent")
- [x] Low-confidence refusal: if best score < threshold → "I couldn't find this in the manuals"
- [x] FastAPI: `GET /health`, `POST /ask {question}` → `{answer, citations[], latency_ms}`, `GET /documents`
- [x] Unit tests: chunking, citation formatting, refusal path (mock LLM)

**Done when:** you can ask 5 real questions locally and get cited answers, plus 1 correct refusal. ✅ Done 2026-12-10.

---

## Phase 2 — Evals (week 3). This is the most important phase for hiring
See `docs/EVALS.md`.
- [x] Write 30–50 gold Q&A pairs in `eval/dataset.jsonl` (incl. ~8 unanswerable questions): 47, reviewed by Ihsan 2026-12-29
- [x] `run_eval.py`: retrieval hit@5, MRR, answer correctness (LLM-as-judge), faithfulness (Ragas),
      refusal accuracy, p50/p95 latency, avg cost per question
- [x] Write the report to `eval/results/YYYY-MM-DD.md`; commit the baseline
- [x] Run one experiment and record the result in DECISIONS.md (prompt for complete answers instead of chunk size, see D009)
- [ ] Optional: Langfuse tracing on `/ask`

**Done when:** README shows a metrics table with baseline + one improvement backed by data.

---

## Phase 3 — AWS deploy with Terraform (week 4–5)
- [x] Terraform remote state bucket (bootstrap folder; S3 native locking instead of a lock table, D010)
- [ ] ECR repo; Dockerfile using AWS Lambda Python base image
- [ ] API Lambda (container) + API Gateway HTTP API; CORS locked to CloudFront domain
- [ ] S3 docs bucket (private, encrypted, versioned) → event notification → ingest Lambda
- [ ] SSM SecureString for `GOOGLE_API_KEY`, `DATABASE_URL`; Lambda reads at cold start
- [ ] IAM: one least-privilege role per Lambda (no `*` actions)
- [ ] CloudWatch log retention 14 days; one alarm on 5xx errors
- [ ] AWS Budget alert at US$5 with email notification
- [ ] GitHub Actions deploy via OIDC role: build → push ECR → terraform apply (manual approval on `main`)
- [ ] Basic API protection: API Gateway throttling (e.g. 5 req/s, burst 10) so a public demo can't run up costs

**Done when:** uploading a PDF to S3 makes it searchable and the public API answers with citations.

---

## Phase 4 — Frontend + polish (week 5–6)
- [ ] React + Vite chat UI: question box, answer, clickable citations (doc + page), "not found" styling
- [ ] Hosted on S3 + CloudFront (Terraform), HTTPS
- [ ] README: architecture diagram, demo GIF, eval table, cost breakdown, security notes, "what I'd do next"
- [ ] 1–2 min demo video
- [ ] LinkedIn post / short blog: "What I learned measuring a RAG system"

**Done when:** a recruiter can understand the project in 60 seconds from the README.

---

## Phase 5 — Stretch (only after Phase 4 is shipped)
- [ ] Hybrid search (pgvector + Postgres full-text, reciprocal rank fusion) → re-run evals
- [ ] Reranker → re-run evals
- [ ] Guardrail: refuse out-of-scope/medical-advice questions ("this tool supports equipment servicing, not clinical decisions")
- [ ] Simple auth (Cognito) for uploads
- [ ] Bedrock as an alternate LLM provider behind the same interface
