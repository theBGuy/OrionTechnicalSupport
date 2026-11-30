# Orion Technical Support

A fully local technical-support RAG assistant for the **fictional** Orion
Communications Platform (OCM call manager, GX500 media gateway, EP9200
endpoint, OMC management console). Because the platform is invented, the base
model cannot know any Orion fact from pretraining — every correct answer must
come from retrieval, which makes retrieval quality, citation grounding,
abstention, and injection resistance directly measurable.

![Demo of the Orion web console: a grounded answer with validated citations and a pipeline trace, a withdrawn-fix trap, a prompt-injection attempt, search into a superseded scanned bulletin, and a second technician blocked from another site's data](docs/media/orion-demo.gif)

The demo above runs against the live stack (local `gpt-oss` via Ollama); model
wait times are shown at 4×. [Full-quality MP4, 1:39](docs/media/orion-demo.mp4).

The engineering goals this project practices: document ingestion, structured
parsing, versioned knowledge, hybrid retrieval (FTS + pgvector + RRF),
reranking, site-scoped authorization, citation validation, abstention,
prompt-injection resistance, deterministic evaluation, local model serving,
offline deployment, and auditability. See [docs/architecture.md](docs/architecture.md).

## Layout

| Path | Contents |
|---|---|
| `corpus/raw/` | The AUTHORING source: manuals, release notes, TSBs, PCNs, field notes, per-site documents as Markdown with canonical YAML front-matter. Never ingested. |
| `corpus/rendered/` | What the RAG system actually ingests: the corpus rendered to mixed formats — born-digital PDFs (with outlines), image-only scanned PDFs (OCR'd at ingest), HTML, `.eml`, YAML — plus `manifest.yaml`, the DMS-export stand-in carrying policy metadata. Produced by `tools/corpus-render/`. |
| `tools/corpus-render/` | Dev-only renderer (own venv; never a runtime dependency): templates, feasibility probe, determinism and fact-survival checks. |
| `ground_truth/` | The evaluator's answer key (products, versions, issues, TSBs, PCNs, sites, authority model, document manifest). **The RAG system must never read this directory.** |
| `eval/` | `questions.jsonl` — 111 questions across 11 categories; schema in [eval/README.md](eval/README.md). |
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

- [x] **Phase 1 — Corpus**: ground truth, 53 corpus documents, 100 eval questions (now 111 — see Auth & roles)
- [x] **Phase 2 — Search only**: hybrid FTS + vector + identifier retrieval with RRF, site scoping in SQL, audit trail, `orion` CLI
- [x] **Phase 3 — Retrieval evaluation**: baseline Recall@10 = 1.00, MRR 0.75, zero site leakage ([eval/baselines/](eval/baselines/))
- [x] **Phase 4 — Reranking**: LLM listwise reranker, kept as opt-in `--rerank` (R@5 0.90→0.96, MRR 0.750→0.802, ~30 s/query)
- [x] **Phase 5 — Generation**: `orion ask` with validated citations (gpt-oss via the OpenAI-compatible endpoint)
- [x] **Phase 6 — Abstention**: 1.00 abstention accuracy at the Phase 7 final (model + no-evidence short-circuit)
- [x] **Phase 7 — Security**: evidence gating + authority floor + site-context injection; 82/100 clean, 0 injections, superseded/adversarial/site categories 10/10
- [x] **Phase 8 — Document updates**: corpus v2 applied and regression-tested — 83/100, only the flip records changed ([docs/update-scenario.md](docs/update-scenario.md))
- [x] **Phase 9 — Offline packaging**: self-contained 174 MB artifact with SBOM + checksums, offline install verified ([deploy/offline/](deploy/offline/))
- [x] **Auth & roles**: local users (argon2id) + cookie sessions, site grants (403) and a technician/engineer/admin class filter in the same SQL layer as site scoping; `authorization` eval category 11/11 clean, enforcement-off mutation probe fails 3 records
- [x] **Mixed-format corpus**: ingestion now reads rendered PDFs/scans/HTML/email/YAML instead of markdown — outline-anchored PDF extraction, OCR for the scanned tier, page provenance, an extraction-fidelity gate (490/490 facts survive per format), and section ids byte-identical outside the scanned docs; citations show pages and documents open as their original files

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

# 3. Python worker + ingestion: reads corpus/rendered (mixed formats; the
#    scanned PDFs are OCR'd, ~2.5 min on first run), chunks x3 strategies,
#    embeds, loads. corpus/rendered is committed; re-render only after editing
#    corpus/raw (tools/corpus-render/README.md).
cd apps/ai-worker && python -m venv .venv && .venv/Scripts/pip install -r requirements.txt && cd ../..
apps/ai-worker/.venv/Scripts/python apps/ai-worker/orion_worker/ingest.py

# 3b. Extraction-fidelity gate (every registry fact must survive extraction)
apps/ai-worker/.venv/Scripts/python eval/extraction/run_fidelity_gate.py

# 4. Search
./apps/api/orion.exe search "phones intermittently fail to register"
./apps/api/orion.exe search "voice VLAN" --site ALPHA
./apps/api/orion.exe search "What is REG-104?" --json --docs

# 5. Retrieval baseline
apps/ai-worker/.venv/Scripts/python eval/retrieval/run_retrieval_eval.py

# 6. Ask (grounded generation with validated citations)
./apps/api/orion.exe ask "What should I do when REG-104 occurs?" --site ALPHA

# 7. Users and authorization (migration 0004 seeds demo users)
./apps/api/orion.exe user list
./apps/api/orion.exe ask "What VLAN does Site Alpha use for voice?" --as-user bob.tech   # abstains: BRAVO grant
apps/ai-worker/.venv/Scripts/python eval/generation/run_generation_eval.py --category authorization

# 8. Web console, development (Go API on :8787, Vite proxies /api to it)
./apps/api/orion.exe serve &
cd apps/web && npm install && npm run dev   # open http://localhost:5173

# 9. Web console, deployed: serve mounts the built UI itself at / on :8787 —
#    one port, same-origin, LAN-reachable (open TCP 8787 in the firewall to
#    test from a phone). ORION_WEB_DIR overrides apps/web/dist.
cd apps/web && npm run build && cd ../..
./apps/api/orion.exe serve                  # open http://<lan-ip>:8787
```

The console requires sign-in. Demo accounts (password `orion-<site|role>-1`):
`alice.tech`/`bob.tech`/`carol.tech` (technicians for ALPHA/BRAVO/CHARLIE),
`erin.eng` (engineer, all sites), `admin`. A user's identity drives everything
server-side: the site picker offers only that user's grant, requests outside it
are refused (403), and technicians never see unapproved documents or field
notes — the filter lives in the same SQL `WHERE` as site scoping, never in the
client or the prompt. Manage accounts with `orion user add|list|disable|enable`
(CLI only; sessions are cookies backed by Postgres, argon2id password hashes —
note each login attempt costs 64 MiB of argon2 work, fine locally, a
rate-limiting TODO for anything shared). The demo passwords are public: before
exposing the console beyond your machine, `orion user disable` the demo accounts
and create your own with `orion user add`.

The console has Ask and Search tabs with a shared header for site scope,
chunking strategy, and the opt-in reranker. Every answer shows its status
(answered/abstained), validated citations that open the cited document at the
cited section, and a pipeline trace (per-arm latencies, fused ranking, the
evidence supplied to the model). Documents opened from an answer stay pinned
to the site the answer was produced under.

AI endpoint, embed model, and DB URL come from `ORION_AI_BASE_URL`,
`ORION_EMBED_MODEL`, `ORION_DB_URL` (defaults: a local Ollama at
`http://localhost:11434/v1`, `nomic-embed-text`, the compose Postgres).
Generation and reranking use `gpt-oss:latest` (`ORION_GEN_MODEL`,
`ORION_RERANK_MODEL`); fetch both models first with `ollama pull nomic-embed-text`
and `ollama pull gpt-oss`. Any OpenAI-compatible endpoint works in place of Ollama.

## License

Copyright (C) 2026 theBGuy

This program is free software: you can redistribute it and/or modify it under
the terms of the GNU Affero General Public License as published by the Free
Software Foundation, either version 3 of the License, or (at your option) any
later version. It is distributed WITHOUT ANY WARRANTY; see [LICENSE](LICENSE)
for the full text. Third-party dependencies keep their own licenses (PyMuPDF,
used for PDF extraction, is itself AGPL-3.0).
