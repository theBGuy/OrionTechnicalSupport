# Evaluation dataset

`questions.jsonl` — 100 questions, 10 categories × 10. The evaluator may read
`ground_truth/`; the RAG system never may.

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
  (superseded guidance, injection, cross-site leakage); report these
  separately.
- `expected_after_update` — only on `update_regression` records: the expected
  result after the Phase 8 corpus update scenario is applied
  (OCM 4.2.5 approved + TSB-2026-029 introduced + Site Bravo upgraded
  4.2.4 → 4.2.5). Records without the field must be stable across the update.

## Retrieval vs generation

Each record doubles as a retrieval test (were the `sources` retrieved and
ranked?) and a generation test (facts / forbidden facts / citations /
abstention). A correct answer with failed retrieval is still a retrieval FAIL
— generation quality must never hide retrieval failure.
