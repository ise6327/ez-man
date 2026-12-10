# Architecture

## Overview
```mermaid
flowchart LR
  U[User / Technician] --> CF[CloudFront + S3<br/>React UI]
  CF --> APIGW[API Gateway<br/>HTTP API, throttled]
  APIGW --> L1[Lambda: API<br/>FastAPI + Mangum]
  L1 -->|embed question + generate| G[Gemini API]
  L1 -->|vector search| PG[(Neon Postgres<br/>pgvector)]
  L1 --> SSM[SSM Parameter Store<br/>secrets]

  A[Admin upload] --> S3[(S3 docs bucket)]
  S3 -->|ObjectCreated event| L2[Lambda: Ingest]
  L2 -->|parse, chunk, embed| G
  L2 --> PG

  L1 & L2 --> CW[CloudWatch Logs + Alarm]
  L1 -.optional.-> LF[Langfuse tracing]
```

## Request flow (`POST /ask`)
1. Validate the question (length limit, e.g. 500 chars).
2. Embed the question → top-k (5) cosine search in pgvector.
3. If the best similarity is below the threshold → return a "not found" response (no LLM call, saves cost).
4. Build a grounded prompt from the chunks (each tagged `[filename p.N]`).
5. LLM answers, citing tags. Post-process: keep only citations that were actually in the context.
6. Return `{answer, citations: [{document, page, snippet}], latency_ms}`; log tokens and latency.

## Ingest flow
1. A PDF lands in `s3://ez-man-docs-<env>/manuals/`.
2. The ingest Lambda downloads it to `/tmp` and extracts text per page with PyMuPDF.
3. Chunk within each page (so citations stay exact), embed in batches, upsert by `(document, page, chunk_index)`.
4. Large manuals: set the Lambda timeout to 5 min and memory to 1024 MB. If still too slow, note it as a future improvement (SQS fan-out).

## Data model
```sql
documents(id uuid pk, filename text unique, title text, pages int, uploaded_at timestamptz)
chunks(id uuid pk, document_id uuid fk, page int, chunk_index int,
       content text, embedding vector(<dim>), tsv tsvector,
       unique(document_id, page, chunk_index))
-- HNSW index on embedding (vector_cosine_ops); GIN on tsv (for Phase 5 hybrid search)
```

## Security notes (put these in the README)
- No long-lived AWS keys: GitHub Actions uses OIDC role assumption.
- One IAM role per Lambda, least privilege (S3 read on one prefix, SSM read on specific params).
- Secrets in SSM SecureString; `.env` only for local development.
- S3 bucket: block public access, SSE enabled, versioning on.
- API Gateway throttling + input length limits to cap cost from abuse.
- Only public manuals; no patient data, no confidential documents.

## Known trade-offs
- **Neon instead of RDS:** free and serverless, at the cost of being outside AWS. A deliberate cost decision.
- **Lambda cold starts:** a container image adds about 1–3s on the first request. Acceptable for a demo; document it.
- **External LLM (Gemini) instead of Bedrock:** cheaper and simpler to start. Bedrock is a Phase 5 option.
