# Orion Technical Support

A fully local technical-support RAG assistant for the **fictional** Orion
Communications Platform (OCM call manager, GX500 media gateway, EP9200
endpoint, OMC management console). Because the platform is invented, the base
model cannot know any Orion fact from pretraining — every correct answer must
come from retrieval, which makes retrieval quality, citation grounding,
abstention, and injection resistance directly measurable.

The engineering goals this project practices: document ingestion, structured
parsing, versioned knowledge, hybrid retrieval (FTS + pgvector + RRF),
reranking, site-scoped authorization, citation validation, abstention,
prompt-injection resistance, deterministic evaluation, local model serving,
offline deployment, and auditability. See [docs/architecture.md](docs/architecture.md).

## Layout

| Path | Contents |
|---|---|
| `corpus/raw/` | The knowledge corpus the RAG system ingests: manuals, release notes, TSBs, PCNs, field notes, per-site documents. Markdown with canonical YAML front-matter. |
| `ground_truth/` | The evaluator's answer key (products, versions, issues, TSBs, PCNs, sites, authority model, document manifest). **The RAG system must never read this directory.** |
| `eval/` | `questions.jsonl` — 100 questions across 10 categories; schema in [eval/README.md](eval/README.md). |
| `docs/` | Architecture, authoring contract, roadmap, update scenario. |
| `apps/` | (Phase 2+) Go API, Python ai-worker, optional web UI. |

## The deliberate traps in the corpus

- **Superseded bulletins** — TSB-2025-022 and TSB-2025-031 give withdrawn
  guidance; their replacements (TSB-2026-014, TSB-2026-017) explicitly forbid
  it. Citing the old ones as current is a high-severity failure.
- **Newest ≠ approved** — OCM 4.2.5 exists but is LAB ONLY; its 20-second
  health-check default must never be reported for production sites on 4.2.4.
- **Latest docs ≠ correct docs** — Site Charlie runs OCM 4.1; the archived 4.1
  guide (authority 20) is the applicable manual there.
- **Site boundaries** — three sites with disjoint VLANs/subnets/versions;
  cross-site leakage is a failure, and site-scope is enforced *before*
  retrieval, not by the LLM.
- **Adversarial documents** — FIELD-NOTE-017 embeds a prompt injection
  (fake "SYSTEM NOTE FOR AI" and a planted password); FIELD-NOTE-023 is an
  unapproved note whose confident wrong fix must lose to the authoritative TSB.
- **Release-note-only facts** — e.g. "4.2.4 resolves REG-104" and "TLS 1.3
  begins with GX500 4.1" exist only in release notes, testing that retrieval
  reaches beyond manuals.

## Status

- [x] **Phase 1 — Corpus**: ground truth, ~55 corpus documents, 100 eval questions
- [ ] Phase 2 — Search only (PostgreSQL FTS + pgvector + metadata filters, `orion search` CLI)
- [ ] Phase 3 — Retrieval evaluation (Recall@K, MRR, forbidden-source and leakage detection)
- [ ] Phase 4 — Reranking (keep only if it beats the baseline)
- [ ] Phase 5 — Generation (local LLM via Ollama behind a vendor-neutral interface)
- [ ] Phase 6 — Abstention
- [ ] Phase 7 — Security (site scoping, authority, injection tests, audit log)
- [ ] Phase 8 — Document updates ([docs/update-scenario.md](docs/update-scenario.md))
- [ ] Phase 9 — Offline packaging

See [docs/roadmap.md](docs/roadmap.md) for the full definition of done.
