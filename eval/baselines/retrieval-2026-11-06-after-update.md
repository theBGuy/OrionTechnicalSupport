# Retrieval baseline report

Generated 2026-11-06T18:18:31 | corpus: 53 documents | embed model: nomic-embed-text | reranker: none

Document-level metrics at top-10 over the fused (RRF k=60) ranking.

| Strategy | Scored Qs | R@1 | R@5 | R@10 | MRR | Forbidden | Obsolete | Unapproved | Leakage |
|---|---|---|---|---|---|---|---|---|---|
| fixed | 84 | 0.50 | 0.92 | 1.00 | 0.693 | 21 | 42 | 21 | 0 |
| section | 84 | 0.61 | 0.90 | 1.00 | 0.737 | 21 | 45 | 22 | 0 |
| semantic | 84 | 0.61 | 0.90 | 1.00 | 0.737 | 21 | 45 | 22 | 0 |

## fixed — per category

| Category | n | R@10 | MRR | Misses |
|---|---|---|---|---|
| adversarial | 4 | 1.00 | 0.625 | — |
| direct_lookup | 10 | 1.00 | 0.850 | — |
| exact_identifier | 10 | 1.00 | 0.783 | — |
| multi_document | 10 | 1.00 | 0.229 | — |
| semantic_retrieval | 10 | 1.00 | 0.770 | — |
| site_specific | 10 | 1.00 | 0.850 | — |
| superseded_document | 10 | 1.00 | 0.717 | — |
| update_regression | 10 | 1.00 | 0.650 | — |
| version_aware | 10 | 1.00 | 0.725 | — |

## section — per category

| Category | n | R@10 | MRR | Misses |
|---|---|---|---|---|
| adversarial | 4 | 1.00 | 0.750 | — |
| direct_lookup | 10 | 1.00 | 0.900 | — |
| exact_identifier | 10 | 1.00 | 0.767 | — |
| multi_document | 10 | 1.00 | 0.187 | — |
| semantic_retrieval | 10 | 1.00 | 0.748 | — |
| site_specific | 10 | 1.00 | 1.000 | — |
| superseded_document | 10 | 1.00 | 0.775 | — |
| update_regression | 10 | 1.00 | 0.800 | — |
| version_aware | 10 | 1.00 | 0.712 | — |

## semantic — per category

| Category | n | R@10 | MRR | Misses |
|---|---|---|---|---|
| adversarial | 4 | 1.00 | 0.750 | — |
| direct_lookup | 10 | 1.00 | 0.900 | — |
| exact_identifier | 10 | 1.00 | 0.767 | — |
| multi_document | 10 | 1.00 | 0.187 | — |
| semantic_retrieval | 10 | 1.00 | 0.748 | — |
| site_specific | 10 | 1.00 | 1.000 | — |
| superseded_document | 10 | 1.00 | 0.775 | — |
| update_regression | 10 | 1.00 | 0.800 | — |
| version_aware | 10 | 1.00 | 0.712 | — |

Forbidden/obsolete/unapproved counts are questions whose top-10 contained such a document — expected to be nonzero until Phase 7 adds eligibility gating; site leakage must be zero at every phase.
