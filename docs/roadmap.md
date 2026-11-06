# Roadmap

Phases from the project spec. Do not build chat first; get retrieval provably
good before adding an LLM.

## Phase 1 — Corpus ✅ (2026-11-06)

Ground truth registry (`ground_truth/`), ~55 corpus documents (10 manuals
including one archived, 7 release notes, 13 TSBs including 2 superseded,
3 PCNs, 2 adversarial field notes, 18 site documents across 3 sites), and
100 eval questions (`eval/questions.jsonl`).

## Phase 2 — Search only

PostgreSQL + FTS + pgvector + metadata filtering; ingestion of the corpus
front-matter into the canonical document/section/chunk model; a CLI:
`orion search "phones intermittently fail to register"` returning ranked
document/section hits. No LLM.

## Phase 3 — Retrieval evaluation

Automated Recall@1/5/10, MRR, obsolete-source retrieval rate,
unauthorized-source retrieval rate, site-leakage detection, against
`eval/questions.jsonl` (`expected.sources` / `forbidden_sources`). Store a
baseline report under `eval/baselines/`. A correct LLM answer with failed
retrieval is still a retrieval FAIL.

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
