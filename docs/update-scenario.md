# Phase 8 update scenario — APPLIED 2026-11-06 (corpus v2)

The corpus lifecycle test, applied as one atomic corpus version bump (the
ingester truncate-and-reloads in a single transaction). Eval records carrying
`expected_after_update` flip to those expectations (run the harnesses with
`--phase after_update`); every other record must be stable. Rollback = revert
the corpus/ground-truth files in git and re-ingest.

## Changes (as applied)

1. **OCM 4.2.5 approved for production.** `OCM-4.2.5-Release-Notes` revision
   "2" (effective 2026-11-06): LAB ONLY banner replaced with the approval
   statement; `ground_truth/versions.yaml` → `current_approved: "4.2.5"`.
2. **TSB-2026-029 introduced** — "OCM 4.2.5 Health-Check Flapping on
   High-Latency Cluster Links" (issue HC-220): clusters with inter-node
   latency above 80 ms should explicitly configure a 30-second health-check
   interval. Registered facts-first in `ground_truth/tsbs.yaml` and
   `known_issues.yaml`.
3. **Site Bravo OCM 4.2.4 → 4.2.5** (CR-B-089, 2026-11-06):
   `SITE-BRAVO-SOFTWARE-BASELINE` revision 2 and a change-log row; mirrored in
   `ground_truth/sites.yaml`.

Nothing else changes: Alpha stays on 4.2.3 (health-check answers there must
still be 30 seconds), Charlie stays frozen under WAIVER-C-012, all GX500/EP9200
answers are untouched.

## Affected eval records

Flip (`expected_after_update`): RAG-051 and RAG-091 (Bravo health-check
30 → 20), RAG-052/053 (4.2.5 deployability), RAG-092 (Bravo version), RAG-096
(current approved release), RAG-097 (4.2.5 approval), RAG-100 (TSB-2026-029
exists). RAG-051/052/053 were originally marked stable and were caught during
application — the scenario itself found the eval-set gap, which is the kind of
regression this phase exists to surface. RAG-093/094/095/098/099 are explicit
stability sentinels; the other 90 records are implicit ones.
