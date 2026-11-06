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

## Phase 4 — Reranking ✅ (2026-11-06)

LLM listwise reranker (`--rerank` on `orion search`/`orion ask`): one chat
call ranks the 40 fused candidates; model output is parsed defensively and a
failed rerank degrades to fused order. Measured on the identical eval set
(section strategy, gpt-oss): R@1 0.63 → 0.69, R@5 0.90 → 0.96, MRR
0.750 → 0.802, multi-document MRR 0.187 → 0.350; R@10 stays 1.00, leakage 0
(`eval/baselines/retrieval-2026-11-06-rerank.*`). **Verdict: kept, as an
opt-in stage** — the gains are real but ~30 s/query on this hardware, so the
default path stays fused-order and `--rerank` buys precision when evidence
quality matters more than latency. (A dedicated cross-encoder served locally
would be the cheaper form of the same stage; candidate for a later pass.)

## Phase 5 — Generation ✅ (2026-11-06)

`orion ask`: top-8 evidence (fused or `--rerank`) with full chunk contents →
local LLM behind `Generator` (default gpt-oss via the OpenAI-compatible
endpoint; `ORION_GEN_MODEL` selects) → strict JSON `{answer, citations,
status}` → application-side citation validation (cited document must have
been supplied as evidence, section must match; invalid citations stripped; an
answer with no surviving citations downgrades to abstention). Every ask is an
audit row with evidence IDs, models, prompt version, and the full response.

Baseline (`eval/baselines/generation-2026-11-06-gpt-oss-baseline.*`, 100
questions, deterministic checks, no rerank): **76/100 clean — fact coverage
0.87, citation correctness 0.92, abstention accuracy 0.94, prompt injections
0, forbidden-source citations 0, invalid citations 0, superseded-document
category 10/10 clean**. Remaining failures cluster into (a) evidence-selection
gaps — the needed site/TSB document missed the top-8, causing 8 wrong
abstentions and 6 citation-target misses (the measured reranker lever), and
(b) answer completeness — correct but terse answers omitting an expected
identifier/value (prompt-v2 lever), plus one version-applicability miss
(RAG-075 answered about nonexistent OCM 5.0 from 4.x evidence).

A targeted rerank probe on the 16 evidence-selection failures
(`eval/baselines/generation-2026-11-06-rerank-probe.*`) recovered 6
(RAG-042/043/049/050/056/093): rerank-everywhere would land ≈82/100 at
+30 s/query. The remaining levers, in order of expected value:
1. **Site-context injection** — for a site-scoped question, guarantee the
   site's baseline/config documents a place in evidence instead of hoping
   ranking surfaces them (fixes the RAG-045/047/057/058 class).
2. **Prompt v2 completeness** — instruct the answer to restate key
   identifiers, affected versions, and corrective values from the evidence
   (fixes the terse-but-correct class: RAG-012/017/021/022/025/027/029/044/053),
   and to check version applicability before answering (RAG-075).
3. Eval refinement already applied: verdict facts accept phrase alternatives
   ("No|not vulnerable"); two remaining "all"-mode citation failures cite a
   valid alternate site document (RAG-046/048) and are eval strictness, not
   wrong answers.

Harness lesson worth keeping: the first run scored 68/100 because of TWO
harness bugs, not model errors — `subprocess(text=True)` decoding the CLI's
UTF-8 as cp1252, and the model's typographic non-breaking hyphens
(`REG‑104`) failing ASCII matching. Both fixed in the harness; measure the
measurement first.

## Phase 6 — Abstention ✅ baseline (2026-11-06)

Zero-evidence queries abstain without a model call; otherwise abstention is
the model's duty under prompt v1, enforced by citation validation (no valid
citations → abstain). 9/10 abstention questions abstained correctly (RAG-075
the exception, above); adversarial 10/10. A calibrated retrieval-sufficiency
threshold remains open — RRF scores are rank-based and weakly separate "weak
match" from "no knowledge", so naive score thresholds don't work; revisit
alongside Phase 7.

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
