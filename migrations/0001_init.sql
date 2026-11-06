-- 0001: canonical corpus model + audit trail.
-- Chunks exist once per chunking strategy (fixed | section | semantic) so the
-- strategies can be compared against the same eval set without re-ingesting.

CREATE EXTENSION IF NOT EXISTS vector;

CREATE TABLE corpus_documents (
    document_id          text PRIMARY KEY,
    title                text NOT NULL,
    document_type        text NOT NULL,
    product              text,
    applicable_versions  text[] NOT NULL DEFAULT '{}',
    revision             text,
    effective_date       date,
    status               text NOT NULL,
    supersedes           text[] NOT NULL DEFAULT '{}',
    superseded_by        text,
    authority_level      int  NOT NULL,
    site_scope           text NOT NULL,
    source_path          text NOT NULL,
    source_sha256        text NOT NULL,
    ingested_at          timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE corpus_sections (
    section_id   text PRIMARY KEY,
    document_id  text NOT NULL REFERENCES corpus_documents ON DELETE CASCADE,
    heading      text NOT NULL,
    level        int  NOT NULL,
    position     int  NOT NULL
);

CREATE TABLE corpus_chunks (
    strategy         text NOT NULL,
    chunk_id         text NOT NULL,
    document_id      text NOT NULL REFERENCES corpus_documents ON DELETE CASCADE,
    section_id       text REFERENCES corpus_sections,
    product          text,
    versions         text[] NOT NULL DEFAULT '{}',
    document_status  text NOT NULL,
    authority        int  NOT NULL,
    site_scope       text NOT NULL,
    -- header carries "<doc title> > <section heading>" context; it is part of
    -- both the lexical index and the embedded text, while content stays raw.
    header           text NOT NULL DEFAULT '',
    content          text NOT NULL,
    token_count      int  NOT NULL,
    tsv              tsvector GENERATED ALWAYS AS
                       (to_tsvector('english', header || ' ' || content)) STORED,
    embedding        vector(768),   -- nomic-embed-text
    PRIMARY KEY (strategy, chunk_id)
);

CREATE INDEX corpus_chunks_tsv_idx ON corpus_chunks USING gin (tsv);
CREATE INDEX corpus_chunks_embedding_idx ON corpus_chunks
    USING hnsw (embedding vector_cosine_ops);
CREATE INDEX corpus_chunks_scope_idx ON corpus_chunks (strategy, site_scope);

-- Every query is auditable: which IDs each retrieval stage produced, with
-- which models, at what cost. Site scoping is a filter at query time, so the
-- audit row is the proof of what was eligible.
CREATE TABLE audit_queries (
    query_id     uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    ts           timestamptz NOT NULL DEFAULT now(),
    site         text,
    question     text NOT NULL,
    strategy     text NOT NULL,
    lexical_ids  text[] NOT NULL DEFAULT '{}',
    vector_ids   text[] NOT NULL DEFAULT '{}',
    fused_ids    text[] NOT NULL DEFAULT '{}',
    embed_model  text NOT NULL,
    latency_ms   jsonb NOT NULL DEFAULT '{}'
);
