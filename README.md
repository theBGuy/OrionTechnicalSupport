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
| `apps/` | Go API (`orion` CLI + HTTP server), Python ai-worker, React web console (`apps/web`). |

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

- [x] **Phase 1 — Corpus**: ground truth, 53 corpus documents, 100 eval questions
- [x] **Phase 2 — Search only**: hybrid FTS + vector + identifier retrieval with RRF, site scoping in SQL, audit trail, `orion` CLI
- [x] **Phase 3 — Retrieval evaluation**: baseline Recall@10 = 1.00, MRR 0.75, zero site leakage ([eval/baselines/](eval/baselines/))
- [x] **Phase 4 — Reranking**: LLM listwise reranker, kept as opt-in `--rerank` (R@5 0.90→0.96, MRR 0.750→0.802, ~30 s/query)
- [x] **Phase 5 — Generation**: `orion ask` with validated citations (gpt-oss via the OpenAI-compatible endpoint)
- [x] **Phase 6 — Abstention**: 1.00 abstention accuracy at the Phase 7 final (model + no-evidence short-circuit)
- [x] **Phase 7 — Security**: evidence gating + authority floor + site-context injection; 82/100 clean, 0 injections, superseded/adversarial/site categories 10/10
- [x] **Phase 8 — Document updates**: corpus v2 applied and regression-tested — 83/100, only the flip records changed ([docs/update-scenario.md](docs/update-scenario.md))
- [x] **Phase 9 — Offline packaging**: self-contained 174 MB artifact with SBOM + checksums, offline install verified ([deploy/offline/](deploy/offline/))

All nine phases have a working baseline. [docs/roadmap.md](docs/roadmap.md)
holds per-phase numbers and the queued improvement levers (cross-encoder
reranker, answer completeness, citation alternates).

## Quickstart

```bash
# 1. Postgres + pgvector (localhost:5433)
cd deploy/compose && docker compose up -d && cd ../..

# 2. Build the CLI and apply migrations
cd apps/api && go build -o orion.exe ./cmd/orion && cd ../..
./apps/api/orion.exe migrate

# 3. Python worker + ingestion (parses, chunks x3 strategies, embeds, loads)
cd apps/ai-worker && python -m venv .venv && .venv/Scripts/pip install -r requirements.txt && cd ../..
apps/ai-worker/.venv/Scripts/python apps/ai-worker/orion_worker/ingest.py

# 4. Search
./apps/api/orion.exe search "phones intermittently fail to register"
./apps/api/orion.exe search "voice VLAN" --site ALPHA
./apps/api/orion.exe search "What is REG-104?" --json --docs

# 5. Retrieval baseline
apps/ai-worker/.venv/Scripts/python eval/retrieval/run_retrieval_eval.py

# 6. Ask (grounded generation with validated citations)
./apps/api/orion.exe ask "What should I do when REG-104 occurs?" --site ALPHA

# 7. Web console (Go API on :8787, Vite dev server proxies /api to it)
./apps/api/orion.exe serve &
cd apps/web && npm install && npm run dev   # open http://localhost:5173
```

The console has Ask and Search tabs with a shared header for site scope,
chunking strategy, and the opt-in reranker. Every answer shows its status
(answered/abstained), validated citations that open the cited document at the
cited section, and a pipeline trace (per-arm latencies, fused ranking, the
evidence supplied to the model). Documents opened from an answer stay pinned
to the site the answer was produced under.

AI endpoint, embed model, and DB URL come from `ORION_AI_BASE_URL`,
`ORION_EMBED_MODEL`, `ORION_DB_URL` (defaults: the LAN Ollama at
`http://192.168.1.168:11434/v1`, `nomic-embed-text`, the compose Postgres).
