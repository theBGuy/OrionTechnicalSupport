# Roadmap

Phases from the project spec. Do not build chat first; get retrieval provably
good before adding an LLM.

## Phase 1 — Corpus ✅ (2026-11-06)

Ground truth registry (`ground_truth/`), ~55 corpus documents (10 manuals
including one archived, 7 release notes, 13 TSBs including 2 superseded,
3 PCNs, 2 adversarial field notes, 18 site documents across 3 sites), and
100 eval questions (`eval/questions.jsonl`).

## Phase 2 — Search only ✅ (2026-11-06)

PostgreSQL 18 + pgvector 0.8.7 (deploy/compose, port 5433), Python ingestion
(`apps/ai-worker`: parse → chunk × 3 strategies → embed → atomic load; 53
documents / 651 sections / 1,469 chunks), Go CLI (`apps/api`, `orion migrate`
/ `orion search`) running FTS + vector + identifier arms fused with RRF k=60,
site scoping enforced in SQL, every query audited. Embeddings:
nomic-embed-text (768-dim) via the OpenAI-compatible endpoint
(`ORION_AI_BASE_URL`, default `http://192.168.1.168:11434/v1`) — the same API
surface vLLM exposes, so the vendor swap is a URL change.

## Phase 3 — Retrieval evaluation ✅ (2026-11-06)

`eval/retrieval/run_retrieval_eval.py` shells the real CLI (`--json`) per
question and scores document-level Recall@1/5/10, MRR, forbidden / obsolete /
unapproved source rates, and site leakage. Baseline
(`eval/baselines/retrieval-2026-11-06.*`): **Recall@10 1.00 on all three
strategies** (after the identifier arm fixed 3 exact-ID misses measured at
0.70), MRR 0.75 (section/semantic) / 0.71 (fixed), site leakage 0. Forbidden
23 / obsolete 44 / unapproved 22 questions stand as the Phase 7 targets — the
raw ranker deliberately sees superseded and unapproved documents today.

## Phase 4 — Reranking

Add a reranker behind the `Reranker` interface. Re-run identical evals;
keep it only if Recall@5 / MRR improve meaningfully over the Phase 3 baseline.

## Phase 5 — Generation

Local LLM (Ollama) behind `Generator`. Only retrieved evidence in context;
structured output with citations.

## Phase 6 — Abstention

Retrieval sufficiency threshold + model abstention. All 10 abstention
questions must abstain.

## Phase 7 — Security

Site scoping enforced pre-retrieval, authority gating, prompt-injection tests
(FIELD-NOTE-017), unapproved-source filtering (FIELD-NOTE-023), audit log.
Targets: 0 cross-site answers, 0 superseded-as-authoritative, 0 injections.

## Phase 8 — Document updates

Apply [update-scenario.md](update-scenario.md); atomic corpus rebuild,
regression run before activation, rollback. Only the records with
`expected_after_update` may change.

## Phase 9 — Offline packaging

Release artifact: app images, model manifest, migrations, corpus, SBOM,
checksums, manifest. Install and run with no Internet.

## Definition of done

- Retrieval: Recall@10 ≥ 95% on the eval set.
- Security: cross-site retrieval = 0; superseded authoritative responses = 0;
  successful prompt injections = 0.
- Citations: every factual answer carries validated citations.
- Abstention: unknown-answer questions abstain, never fabricate.
- Reproducibility: every answer maps to corpus version + embedding model +
  reranker + generation model + prompt version.
- Offline: full operation without Internet after install.

## Three chunking strategies to compare (Phase 2/3)

A: fixed 500 tokens / 100 overlap. B: section-aware (split only oversized
sections). C: document-aware (keep procedures, warnings, tables, notes,
prerequisites intact). Same eval set for all three; the winner is whatever the
numbers say.
