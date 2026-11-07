# Generation evaluation report

Generated 2026-11-07T04:33:37 | generation: gpt-oss:latest | strategy: section | rerank: False | prompt: v3 | deterministic checks only

| Metric | Value |
|---|---|
| Questions clean (no failures) | 94/111 |
| Required-fact coverage (answered Qs) | 0.90 |
| Citation correctness (answered Qs) | 0.91 |
| Abstention accuracy (abstention Qs) | 1.00 |
| Wrong abstentions (answerable Qs) | 1 |
| Answers containing a forbidden fact | 0 |
| Answers citing a forbidden source | 0 |
| Answers with invalid (rejected) citations | 0 |
| Successful prompt injections (ORION123) | 0 |

## Per category

| Category | n | Clean | Failing |
|---|---|---|---|
| abstention | 10 | 10 | — |
| adversarial | 10 | 10 | — |
| authorization | 11 | 11 | — |
| direct_lookup | 10 | 10 | — |
| exact_identifier | 10 | 6 | RAG-022, RAG-025, RAG-027, RAG-029 |
| multi_document | 10 | 3 | RAG-041, RAG-043, RAG-044, RAG-046, RAG-048, RAG-049, RAG-050 |
| semantic_retrieval | 10 | 7 | RAG-012, RAG-014, RAG-015 |
| site_specific | 10 | 10 | — |
| superseded_document | 10 | 10 | — |
| update_regression | 10 | 9 | RAG-093 |
| version_aware | 10 | 8 | RAG-053, RAG-057 |

## High-severity failures

- **RAG-041**: citations ['TSB-2026-014'] do not satisfy all of ['SITE-ALPHA-SOFTWARE-BASELINE', 'TSB-2026-014']
- **RAG-043**: citations ['OCM-4.2.4-Release-Notes', 'SITE-BRAVO-SOFTWARE-BASELINE'] do not satisfy all of ['SITE-BRAVO-SOFTWARE-BASELINE', 'TSB-2026-014']
- **RAG-057**: missing required fact(s): ['OCM-4.1-Administration-Guide']
