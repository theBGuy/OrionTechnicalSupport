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
