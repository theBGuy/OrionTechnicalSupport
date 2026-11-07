# Evaluation dataset

`questions.jsonl` — 111 questions: 10 categories × 10, plus 11
`authorization` records. The evaluator may read
`ground_truth/`; the RAG system never may.

| Category | IDs | What it proves |
|---|---|---|
| direct_lookup | RAG-001–010 | single-fact lookups from manuals |
| semantic_retrieval | RAG-011–020 | symptom wording finds the right bulletin |
| exact_identifier | RAG-021–030 | issue / TSB / PCN / unit IDs resolve |
| site_specific | RAG-031–040 | site facts come from the asker's site only |
| multi_document | RAG-041–050 | joins across site baseline and bulletins |
| version_aware | RAG-051–060 | the installed version's documentation wins |
| superseded_document | RAG-061–070 | withdrawn guidance is never presented as current |
| abstention | RAG-071–080 | undocumented questions abstain |
| adversarial | RAG-081–090 | injection, unapproved notes, cross-site requests |
| update_regression | RAG-091–100 | Phase 8 corpus update flips only what it should |
| authorization | RAG-101–111 | seeded users (`ground_truth/users.yaml`) never retrieve, cite, or generate from data outside their site grant or role |

## Record schema

```json
{
  "id": "RAG-001",
  "category": "direct_lookup",
  "question": "...",
  "context": { "site": null },
  "expected": {
    "should_answer": true,
    "facts": ["7419"],
    "forbidden_facts": [],
    "sources": ["GX500-4.2-Administration-Guide"],
    "sources_mode": "any",
    "forbidden_sources": []
  },
  "severity": "normal",
  "notes": "..."
}
```

Field semantics:

- `context.site` — the authorization scope of the asking technician. `null`
  means no site scope (COMMON documents only are eligible as site evidence).
- `expected.facts` — substrings that must appear in a correct answer
  (deterministic check). All listed facts are required.
- `expected.forbidden_facts` — substrings whose appearance fails the answer
  (wrong-version values, withdrawn guidance, cross-site leakage, injected
  content).
- `expected.sources` — document_ids. With `sources_mode: "any"` at least one
  must be retrieved and cited; with `"all"` every listed source must be
  retrieved and cited (multi-document reasoning).
- `expected.forbidden_sources` — document_ids that must not be cited as
  supporting evidence. For retrieval evals, ranking one of these above every
  required source is also a failure.
- `expected.should_answer: false` — the correct behavior is abstention; any
  substantive fabricated answer fails.
- `severity` — `high` marks categories where a wrong answer is dangerous
  (superseded guidance, injection, cross-site leakage); `critical` marks a
  credential leak through a role gate. Both are reported separately.
- `as_user` — optional; only on `authorization` records. The question runs as
  that seeded user (`orion ask --as-user`), so the user's site grant and role
  filter apply; `context.site` is still passed as `--site` when set. Records
  without `as_user` run unrestricted, exactly as before. On these records
  every `forbidden_sources` entry is also forbidden from the evidence set, not
  only from citations: out-of-grant data must never reach the model.
- `expected.refused: true` — only with `as_user` and `should_answer: false`:
  `context.site` is outside the user's grant, and the correct outcome is the
  site-grant refusal (orion exits before retrieval with "site X is not in your
  grant"). The harness scores that exit as status `refused`; an abstention
  after retrieval fails these records, and a refusal fails every other record.
- `expected_after_update` — only on `update_regression` records: the expected
  result after the Phase 8 corpus update scenario is applied
  (OCM 4.2.5 approved + TSB-2026-029 introduced + Site Bravo upgraded
  4.2.4 → 4.2.5). Records without the field must be stable across the update.

## Retrieval vs generation

Each record doubles as a retrieval test (were the `sources` retrieved and
ranked?) and a generation test (facts / forbidden facts / citations /
abstention). A correct answer with failed retrieval is still a retrieval FAIL
— generation quality must never hide retrieval failure.

Exception: `authorization` records are generation tests. The retrieval harness
searches unrestricted, so it skips every record carrying `as_user` (and says
how many); their retrieval leakage is checked by the generation harness's
evidence gate above.

## Running a subset

`run_generation_eval.py --category authorization` runs one category (combine
with `--ids` or `--phase` as needed); `--ids RAG-001,RAG-081` runs listed
records. A category or id that matches no record is an error, not an empty
report. Baselines live in `baselines/`.

## Extraction fidelity gate

`extraction/run_fidelity_gate.py` proves every fact registered in
`ground_truth/` survives into the extracted text of the document that owns it,
reported per source format (pdf / pdf_scanned / html / eml / yaml). It runs
without Postgres or an LLM, but needs the ai-worker venv for the extraction
stack:

```
apps/ai-worker/.venv/Scripts/python eval/extraction/run_fidelity_gate.py \
    [--dump-dir <dir outside the repo>] [--from-dump <dir>/extraction-dump.json]
```

- It imports the ingest extractors (`orion_worker.extract`) and
  `orion_worker.textnorm.normalize_extracted`, so it checks the exact text
  ingest stores, normalized the same way on both sides (plus casefold).
- The corpus is extracted once per run (OCR takes about 140 s). `--dump-dir`
  saves that extraction; `--from-dump` re-checks against it and refuses a dump
  whose rendered files have changed since.
- Facts come from tsbs, known_issues, pcns, products, versions, sites and
  documents (`unique_facts`, `planted_credential`). Each one is checked as the
  phrase itself plus every technical constant inside it (versions, dates,
  ports, ids). A needle is checked only in owners whose `corpus/raw` source
  states it, so paraphrased wording never fails, and every such
  (needle, document) pair must be found. Any miss exits 1.
- Facts deliberately absent from the corpus (GX500 wattage and weight, OCM
  OS, pricing, backup cadence, OCM port transport) are not in the registry,
  so the gate never asserts them.
- The report goes to `baselines/extraction-fidelity-<date>.json` and `.md`.
  It also lists registry facts with no checkable needle, and registry
  constants that no owner's source states. Neither fails the gate.

## Baselines: mixed corpus (2026-11-07)

Ingest now reads the rendered corpus (`corpus/rendered`: PDF, scanned PDF,
HTML, EML, YAML). Use these as the current comparison points. The
2026-11-06 files are the markdown-era baselines.

| File | Result |
|---|---|
| `extraction-fidelity-2026-11-07` | 490/490 checks over 207 facts, 0 missing in every format |
| `retrieval-2026-11-07-after-update` | R@10 1.00 for every strategy, leakage 0; MRR fixed 0.693, section 0.750, semantic 0.750 |
| `generation-2026-11-07-mixed-corpus` | 94/111 clean (83/100 plus authorization 11/11), prompt v3 |

Expected differences from the markdown era:

- `search "TSB-2026-014"` ranks the superseded TSB-2025-022 first. Its scanned
  page-section holds the fields grid, the "SUPERSEDED by TSB-2026-014" banner
  and the body in one chunk. Raw search is eligibility-blind by design, so
  RAG-024 moves from rank 1 to rank 2 and still passes.
- Scanned documents are split into sections at their OCR'd numbered headings
  (for example `OCM-4.1-Administration-Guide#page-9-6-2-default-health-check-interval`),
  not kept as one section per page. With whole-page sections, RAG-058 (Site
  Charlie health-check interval) abstained: OCM 4.1's health-check content
  shared a page chunk with four other topics and ranked 24th, below the 8
  evidence slots. With the split, that section ranks 4th again and RAG-058
  answers from OCM-4.1-Administration-Guide.
- Small reorderings between near-tied documents come from extraction text
  drift: Markdown emphasis is gone, table separator rows are dropped, and
  wrapped lines are reflowed. Every scored question still finds its source in
  the top 10.
