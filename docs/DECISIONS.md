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

---
<!-- Template
### D00X: Title (YYYY-MM-DD)
**Context:**
**Decision:**
**Why:**
**Trade-off / Revisit when:**
-->
