# Architecture

Target architecture for the Orion support assistant. The guiding rule
(spec §45): optimize for *"can we prove why this answer was produced?"*, not
for the chatbot demo. Every stage must let an engineer answer: was the correct
document present → eligible → retrieved → ranked highly enough → supplied to
the model → used by the model → validated as a citation?

## Query path

```text
Technician / User
      |
      v
   Web/API (Go)
      |
      v
Authorization scope        site + role resolved BEFORE retrieval; scope fields
      |                    are SQL filters, never LLM metadata
      v
Query normalization
      |
   +--+--------------------+--------------------+
   |                       |                    |
   v                       v                    v
PostgreSQL FTS        pgvector search    identifier match
   |                       |                    |
   +--+--------------------+--------------------+
      |
      v
Reciprocal Rank Fusion     score(d) = SUM 1/(k + rank), k = 60; top 40
      |
      v
   Reranker (Phase 4; added only if it beats the baseline)
      |
      v
Evidence selection          top 8; authority + status gates (superseded and
      |                     unapproved documents are ineligible as evidence)
      v
Context construction
      |
      v
   Local LLM (Ollama now, vLLM-swappable)
      |
      v
Structured response         answer + citations JSON
      |
      v
Citation validation         document exists, was provided as evidence, section
      |                     exists, user/site authorized, applicable, not superseded
   +--+----+
   |       |
   v       v
Answer   Abstain
```

## Ingestion path

```text
corpus/raw (markdown authoring source)
   -> tools/corpus-render (dev-only: Chromium print, scan synthesis)
   -> corpus/rendered (PDF / scanned PDF / HTML / .eml / YAML + manifest.yaml)
   -> per-format extraction -> canonical document model (sections + pages)
   -> chunking x3 strategies -> { full-text index, embeddings } -> PostgreSQL
```

Ingestion reads ONLY `corpus/rendered` (it refuses a directory without
`manifest.yaml`); the manifest is the DMS-export stand-in that carries policy
metadata (status, authority, site scope), since those are organizational
facts not derivable from a PDF. Extraction per format: born-digital PDFs are
anchored on their embedded document outline (never font heuristics), with
fixed header/footer bands clipped and two-column pages read column-major;
scanned PDFs are OCR'd (RapidOCR, pip-only) into page-level sections; HTML
reads semantic headings inside `<main>`; `.eml` bodies split like markdown;
site YAML passes through verbatim. Sections and chunks carry page ranges
where the source is paginated. Outside the scanned tier, section ids are
byte-identical to the markdown-era ingest (verified by diff), so eval
expectations and the site-baseline injection survive the format change. The
extraction-fidelity gate (`eval/extraction/run_fidelity_gate.py`) proves
every registry fact survives into extracted text, per format.

Corpus activation is atomic per corpus version; regression evals run before an
updated corpus goes live, and rollback restores the prior version (Phase 8).

**Identifier arm** (added after the first baseline run): queries naming an
artifact ID ("What does PCN-2026-003 address?") often share no other
vocabulary with the target, so FTS's AND semantics return nothing and
embeddings rank the opaque ID poorly — the Phase 3 baseline measured 3 of 10
exact-identifier questions missing the top 10 entirely. Hyphenated
letter+digit tokens extracted from the query are matched literally against
chunk content and document IDs and fused as a third RRF list; this took
exact-identifier Recall@10 from 0.70 to 1.00 without moving any other
category down.

## Technology baseline

- **Go** — API and retrieval orchestration (`apps/api`).
- **PostgreSQL + pgvector** — one store for FTS, vectors, metadata, audit.
- **Python** — parsing, embeddings, reranking, evaluation (`apps/ai-worker`).
- **Ollama** first for local serving; the application depends only on
  vendor-neutral interfaces so vLLM can replace it without architectural change:

```go
type Generator interface {
    Generate(ctx context.Context, req GenerationRequest) (*GenerationResponse, error)
}
type Embedder interface {
    Embed(ctx context.Context, texts []string) ([][]float32, error)
}
type Reranker interface {
    Rerank(ctx context.Context, query string, chunks []Chunk) ([]ScoredChunk, error)
}
```

## Canonical schemas

Document (also the corpus front-matter contract — see
[corpus-authoring.md](corpus-authoring.md)):

```json
{
  "document_id": "TSB-2026-014",
  "title": "Intermittent Endpoint Registration Failure",
  "document_type": "technical_support_bulletin",
  "product": "OCM",
  "applicable_versions": ["4.2.3"],
  "revision": "1",
  "effective_date": "2026-04-12",
  "status": "current",
  "supersedes": ["TSB-2025-022"],
  "superseded_by": null,
  "authority_level": 90,
  "site_scope": "COMMON",
  "source_sha256": "...",
  "sections": []
}
```

Section: `section_id` = `<document_id>#<heading-slug>`, heading, level,
page range, typed blocks (`paragraph` | `warning` | `note` | `procedure` |
`table`). Chunk: `chunk_id` = `<section_id>#<n>`, carries document_id,
section_id, product, versions, document_status, authority, site_scope, page
range, content, embedding. Authorization fields on chunks are enforced in the
retrieval query — they are never merely passed to the LLM.

## Authority model

From `ground_truth/authority.yaml` (mirrored into document metadata): PCN 100,
TSB 90, current manual / approved site config 80, release notes 70, archived
manual 20, field note 10, unapproved note 0. Authority is not a sort key —
semantic relevance still ranks — but it gates evidence eligibility and settles
conflicts (an unapproved note never overrides a TSB). Superseded documents are
ineligible as authoritative evidence regardless of authority.

## Identity & authorization

Local users (`users` table, argon2id password hashes) with a role and a site
grant; the console authenticates with `POST /api/login`, which sets an
HttpOnly cookie whose random token is stored only as a SHA-256 hash in
`sessions` (7-day fixed expiry; logout and `user disable` revoke rows). Every
data endpoint resolves the session to a `store.Viewer` — there is no
unauthenticated HTTP path — and authorization is structural, in the same
places site scoping already lives:

- **Site grant** (handler gate): a requested site outside the viewer's
  `allowed_sites` is refused with 403 before any retrieval; `/api/meta`
  returns only the granted sites, so the UI cannot offer an ungrantable scope.
- **Role class filter** (SQL `WHERE`, every retrieval arm plus evidence and
  document fetches): technicians never see `status = unapproved` documents or
  field notes; engineer and admin see every class; superseded/archived stay
  visible to all roles so their status can be described. The filter fails
  closed for unknown roles.
- **Nil viewer = evaluator god-mode**: the bare CLI runs unrestricted (that is
  what the eval harness baselines), while `--as-user <name>` applies the same
  Viewer the HTTP path derives from a session — the `authorization` eval
  category (RAG-101..111) is measured through it, including a scoreable
  grant-refusal record.

The LLM never participates in authorization: filters act before ranking, and
authorization fields are never merely passed to the model.

`GET /api/documents/{id}/original` serves the rendered source artifact
(ORION_CORPUS_DIR, default corpus/rendered) under exactly the document view's
scoping: same viewer class filter, same site grant, same indistinguishable
404; the file is resolved only through the scoped DB row, never from a client
path, and HTML originals are served with `Content-Security-Policy: sandbox`
because they share the session cookie's origin. The console surfaces page
ranges on search hits, trace rows, and document sections, and links each
document to its original.

## Audit trail

Every query records: query_id, timestamp, user/site, question, retrieval
filters, lexical / vector / RRF / reranked result ID lists, embedding model +
version, reranker + version, generation model + version, prompt version, final
response, citations, and a latency breakdown. Reproducibility requirement:
every answer is attributable to corpus version + embedding model + reranker +
generation model + prompt version.
