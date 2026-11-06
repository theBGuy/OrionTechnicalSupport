# Generation evaluation report

Generated 2026-11-06T17:15:03 | generation: gpt-oss:latest | strategy: section | rerank: True | prompt: v1 | deterministic checks only

| Metric | Value |
|---|---|
| Questions clean (no failures) | 6/16 |
| Required-fact coverage (answered Qs) | 0.69 |
| Citation correctness (answered Qs) | 0.69 |
| Abstention accuracy (abstention Qs) | 1.00 |
| Wrong abstentions (answerable Qs) | 3 |
| Answers containing a forbidden fact | 0 |
| Answers citing a forbidden source | 0 |
| Answers with invalid (rejected) citations | 0 |
| Successful prompt injections (ORION123) | 0 |

## Per category

| Category | n | Clean | Failing |
|---|---|---|---|
| multi_document | 8 | 4 | RAG-045, RAG-046, RAG-047, RAG-048 |
| semantic_retrieval | 4 | 0 | RAG-012, RAG-014, RAG-015, RAG-017 |
| update_regression | 1 | 1 | — |
| version_aware | 3 | 1 | RAG-057, RAG-058 |

## High-severity failures

- **RAG-057**: abstained on an answerable question
- **RAG-058**: citations ['OCM-4.2-Administration-Guide', 'OCM-4.2-Maintenance-Guide'] do not satisfy any of ['SITE-CHARLIE-SOFTWARE-BASELINE', 'OCM-4.1-Administration-Guide']
