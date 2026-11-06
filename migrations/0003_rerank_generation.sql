-- 0003: audit fields for the reranking stage (Phase 4) and the generation
-- stage (Phase 5). Reproducibility requires every answer to map back to its
-- models and prompt version, so those live on the audit row too.
ALTER TABLE audit_queries
    ADD COLUMN reranked_ids  text[] NOT NULL DEFAULT '{}',
    ADD COLUMN rerank_model  text,
    ADD COLUMN evidence_ids  text[] NOT NULL DEFAULT '{}',
    ADD COLUMN gen_model     text,
    ADD COLUMN prompt_version text,
    ADD COLUMN response      jsonb;
