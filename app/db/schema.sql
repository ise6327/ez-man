-- EZ Man schema. Idempotent: safe to run on every start.
CREATE EXTENSION IF NOT EXISTS vector;

CREATE TABLE IF NOT EXISTS documents (
    id          uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    filename    text NOT NULL UNIQUE,
    title       text NOT NULL,
    pages       int  NOT NULL,
    uploaded_at timestamptz NOT NULL DEFAULT now()
);
-- Content hash lets ingest skip files that are already stored unchanged.
ALTER TABLE documents ADD COLUMN IF NOT EXISTS sha256 text;

CREATE TABLE IF NOT EXISTS chunks (
    id          uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    document_id uuid NOT NULL REFERENCES documents(id) ON DELETE CASCADE,
    page        int  NOT NULL,          -- 1-based page number, as printed in citations
    chunk_index int  NOT NULL,          -- position of the chunk within its page
    content     text NOT NULL,
    embedding   vector(768) NOT NULL,   -- must match EMBED_DIM
    tsv         tsvector GENERATED ALWAYS AS (to_tsvector('english', content)) STORED,
    UNIQUE (document_id, page, chunk_index)
);

-- HNSW gives fast approximate nearest-neighbour search; cosine matches how we score.
CREATE INDEX IF NOT EXISTS chunks_embedding_hnsw
    ON chunks USING hnsw (embedding vector_cosine_ops);
-- For Phase 5 hybrid search.
CREATE INDEX IF NOT EXISTS chunks_tsv_gin ON chunks USING gin (tsv);
