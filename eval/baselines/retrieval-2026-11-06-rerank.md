# Retrieval baseline report

Generated 2026-11-06T16:42:12 | corpus: 53 documents | embed model: nomic-embed-text | reranker: gpt-oss:latest

Document-level metrics at top-10 over the fused (RRF k=60) ranking.

| Strategy | Scored Qs | R@1 | R@5 | R@10 | MRR | Forbidden | Obsolete | Unapproved | Leakage |
|---|---|---|---|---|---|---|---|---|---|
| section | 83 | 0.69 | 0.96 | 1.00 | 0.802 | 23 | 43 | 22 | 0 |

## section — per category

| Category | n | R@10 | MRR | Misses |
|---|---|---|---|---|
| adversarial | 4 | 1.00 | 0.833 | — |
| direct_lookup | 10 | 1.00 | 0.900 | — |
| exact_identifier | 10 | 1.00 | 0.867 | — |
| multi_document | 10 | 1.00 | 0.350 | — |
| semantic_retrieval | 10 | 1.00 | 0.798 | — |
| site_specific | 10 | 1.00 | 1.000 | — |
| superseded_document | 10 | 1.00 | 0.767 | — |
| update_regression | 9 | 1.00 | 0.870 | — |
| version_aware | 10 | 1.00 | 0.858 | — |

Forbidden/obsolete/unapproved counts are questions whose top-10 contained such a document — expected to be nonzero until Phase 7 adds eligibility gating; site leakage must be zero at every phase.
