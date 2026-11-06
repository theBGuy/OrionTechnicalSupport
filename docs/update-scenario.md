# Phase 8 update scenario

The corpus lifecycle test. Applied as ONE atomic corpus version bump after the
baseline system passes; `eval/questions.jsonl` records carrying
`expected_after_update` flip to those expectations, every other record must be
stable.

## Changes

1. **OCM 4.2.5 becomes approved.** Revise `OCM-4.2.5-Release-Notes` (revision
   "2"): remove the LAB ONLY banner, state production approval. Update
   `ground_truth/versions.yaml` (`current_approved: "4.2.5"`, status
   `approved`).
2. **Introduce TSB-2026-029** (new bulletin; content to be defined when the
   phase runs — give it a fresh issue ID and register it in
   `ground_truth/tsbs.yaml` and `known_issues.yaml` first, facts-first like the
   rest of the corpus).
3. **Site Bravo upgrades OCM 4.2.4 → 4.2.5.** Update
   `SITE-BRAVO-SOFTWARE-BASELINE` and append a change-log entry (next CR-B id,
   dated at apply time); mirror in `ground_truth/sites.yaml`.

Nothing else changes: Alpha stays on 4.2.3 (health-check answers there must
still be 30 seconds), Charlie stays frozen under WAIVER-C-012, all GX500/EP9200
answers are untouched.

## Affected eval records

RAG-091 (Bravo health-check 30 → 20), RAG-092 (Bravo version), RAG-096
(current approved release), RAG-097 (4.2.5 approval), RAG-100 (TSB-2026-029
exists). RAG-093/094/095/098/099 are explicit stability sentinels; the other
90 records are implicit ones.
