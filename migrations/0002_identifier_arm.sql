-- 0002: exact-identifier retrieval arm. Queries naming an artifact ID
-- (PCN-2026-003, GX-A-017, REG-104) often share no other vocabulary with the
-- target document, so FTS's AND semantics and embeddings both miss it; the
-- identifier arm joins RRF as a third ranked list and is audited like the rest.
ALTER TABLE audit_queries ADD COLUMN identifier_ids text[] NOT NULL DEFAULT '{}';
