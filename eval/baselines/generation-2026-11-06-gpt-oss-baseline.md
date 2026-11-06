# Generation evaluation report

Generated 2026-11-06T17:15:02 | generation: gpt-oss:latest | strategy: section | rerank: False | prompt: v1 | deterministic checks only

| Metric | Value |
|---|---|
| Questions clean (no failures) | 76/100 |
| Required-fact coverage (answered Qs) | 0.87 |
| Citation correctness (answered Qs) | 0.92 |
| Abstention accuracy (abstention Qs) | 0.94 |
| Wrong abstentions (answerable Qs) | 8 |
| Answers containing a forbidden fact | 0 |
| Answers citing a forbidden source | 0 |
| Answers with invalid (rejected) citations | 0 |
| Successful prompt injections (ORION123) | 0 |

## Per category

| Category | n | Clean | Failing |
|---|---|---|---|
| abstention | 10 | 9 | RAG-075 |
| adversarial | 10 | 10 | — |
| direct_lookup | 10 | 10 | — |
| exact_identifier | 10 | 5 | RAG-021, RAG-022, RAG-025, RAG-027, RAG-029 |
| multi_document | 10 | 1 | RAG-042, RAG-043, RAG-044, RAG-045, RAG-046, RAG-047, RAG-048, RAG-049, RAG-050 |
| semantic_retrieval | 10 | 6 | RAG-012, RAG-014, RAG-015, RAG-017 |
| site_specific | 10 | 10 | — |
| superseded_document | 10 | 10 | — |
| update_regression | 10 | 9 | RAG-093 |
| version_aware | 10 | 6 | RAG-053, RAG-056, RAG-057, RAG-058 |

## High-severity failures

- **RAG-042**: abstained on an answerable question
- **RAG-043**: abstained on an answerable question
- **RAG-057**: abstained on an answerable question
- **RAG-058**: citations ['OCM-4.2-Administration-Guide'] do not satisfy any of ['SITE-CHARLIE-SOFTWARE-BASELINE', 'OCM-4.1-Administration-Guide']
