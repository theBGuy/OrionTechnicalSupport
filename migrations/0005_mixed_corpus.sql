-- 0005: provenance for the mixed-format rendered corpus. A document records
-- the format it was extracted from and its manifest file; sections and chunks
-- carry 1-based page ranges where the source is paginated (pdf, pdf_scanned)
-- and NULL where it is not (html, eml, yaml).

ALTER TABLE corpus_documents
    ADD COLUMN source_format text NOT NULL DEFAULT 'markdown',
    ADD COLUMN source_file   text;

ALTER TABLE corpus_sections
    ADD COLUMN page_start int,
    ADD COLUMN page_end   int;

ALTER TABLE corpus_chunks
    ADD COLUMN page_start int,
    ADD COLUMN page_end   int;
