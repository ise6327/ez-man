# Decision Log

Short records of architecture choices. Add a new entry whenever the stack or approach changes.
Interviewers love asking "why did you choose X?" This file is your answer sheet.

---

### D001: Pick AWS as the cloud (2026-12-10)
**Context:** Already hold AZ-104/AZ-305; need AWS hands-on to cover both major clouds.
**Decision:** Deploy on AWS (Lambda, API Gateway, S3, CloudFront, SSM).
**Trade-off:** Doesn't reuse Azure certs here. Azure is covered by a separate project.

### D002: Serverless, scale-to-zero (2026-12-10)
**Decision:** Lambda + API Gateway instead of Fargate/EC2.
**Why:** Portfolio traffic is near zero; target total cost < US$5/month.
**Trade-off:** Cold starts; 15-min Lambda limit for ingest.

### D003: pgvector on Neon instead of Chroma / OpenSearch / RDS (2026-12-10)
**Why:** Chroma needs persistent disk (bad fit for Lambda). OpenSearch Serverless and RDS have always-on costs.
Neon's free tier is serverless Postgres, and pgvector + Postgres full-text enables hybrid search later.
**Trade-off:** Database sits outside AWS (extra network hop, separate provider).

### D004: Gemini API for LLM + embeddings (2026-12-10)
**Why:** Low cost (Flash-Lite tier), free tier for development, already familiar from the AIris project.
**Trade-off:** Not AWS-native. Bedrock is listed as a Phase 5 alternative behind the same interface.

### D005: Chunk within page boundaries (2026-12-10)
**Why:** Exact page citations matter more than slightly better context for technicians.
**Revisit:** If multi-page questions score poorly in evals.

### D006: Run Python tooling in a Linux dev container on Windows (2026-12-10)
**Context:** Windows Smart App Control on the dev laptop blocks unsigned compiled wheels (PyMuPDF's `_mupdf.pyd`, mypy, `pytest.exe`).
**Decision:** Add `Dockerfile.dev` and an `app` service (profile `tools`) in docker-compose; run tests, mypy and ingestion with `docker compose run --rm app ...`.
**Why:** Keeps the planned stack (PyMuPDF), matches the Linux runtime on Lambda, and leaves Windows security settings untouched.
**Trade-off:** Slightly slower feedback than native runs; first build downloads dependencies.

### D007: Models and calling Gemini directly (2026-12-10)
**Context:** Development runs on the Gemini free tier; Flash models allow ~20 requests/day there, Flash-Lite ~500.
**Decision:** `LLM_MODEL=gemini-3.5-flash-lite`, `EMBED_MODEL=gemini-embedding-2` at 768 dimensions. Call the
`google-genai` SDK directly for embeddings and generation instead of through LangChain.
**Why:** Flash-Lite's free quota covers testing and eval runs. 768 dims fits pgvector's HNSW limit (2,000) and Neon's
free storage. gemini-embedding-2 needs task prefixes in the text (`title: … | text: …` / `task: question answering | query: …`)
rather than `task_type`; plain SDK calls make that explicit and keep the code small.
**Trade-off / Revisit when:** Compare Flash vs Flash-Lite in Phase 2 evals. Changing embedding model or size means re-ingesting.

### D008: Eval setup: Ragas in its own dependency group, judge verdicts reviewed (2026-12-29)
**Decision:** Ragas (faithfulness) lives in the `eval` dependency group; correctness uses our own judge prompt. Both run on
Flash-Lite. Judge failures are reviewed by hand in `eval/reviews.jsonl`, and the report shows both numbers.
**Why:** Ragas pulls in about 46 packages that must not reach the Lambda image. Flash's free tier (~20 requests/day) is too
small to judge a run. Asked for a bare 0/1, the judge passed incomplete answers (38/39); asked to list missing and wrong
facts it was stricter than a technician would be (29/39).
**Trade-off:** The same model answers and judges, and reviews take a few minutes per run.

### D009: Prompt for complete answers (2026-12-30)
**Context:** Most baseline failures were incomplete or misread answers, not missed pages. Chunk size was not worth testing
first: 330 chunks for 327 pages means nearly every page is already one chunk.
**Decision:** Keep the prompt that asks for every table row, prerequisite, step and conflicting value.
**Result:** Correct answers 33/39 -> 36/39; refusals stay 8/8. Fixed q005, q008, q011, q039; q020 got worse.
**Trade-off:** About 15% more cost per question and longer answers. p95 latency went from 2.6 s to 7.5 s, probably from
Gemini load during the run (median 1.6 -> 1.9 s); re-measure. Tuned and scored on the same questions.

### D010: S3 native state locking instead of DynamoDB (2026-12-30)
**Decision:** The Terraform backend uses `use_lockfile = true`, which keeps the lock as a file next to the state in S3.
**Why:** HashiCorp has deprecated DynamoDB locking for the S3 backend. One less resource and one less IAM permission.
**Trade-off:** Needs a recent Terraform; we require 1.15 or later, which can also read `aws login` credentials.

### D011: API on Lambda: lean image, secrets stored by hand (2026-12-30)
**Decision:** The Lambda image leaves out LangChain and uvicorn. Secrets are put into SSM by hand and read at cold start;
Terraform only grants access to their names. The API Lambda may run at most 5 copies at once.
**Why:** The code never imports LangChain, so it would only slow cold starts. Secrets created by Terraform would be readable
in its state file, and Lambda environment variables are visible in the console.
**Trade-off:** One manual step per environment, and a changed secret is only picked up by new Lambda instances.

---
<!-- Template
### D00X: Title (YYYY-MM-DD)
**Context:**
**Decision:**
**Why:**
**Trade-off / Revisit when:**
-->
