# Extraction fidelity report

Generated 2026-11-07T04:23:31 | corpus: 54 documents (corpus/rendered) | extraction: fresh (235 s) | normalizer: orion_worker.textnorm.normalize_extracted + casefold

A check is one (needle, owning document) pair whose authoring source states the needle; it passes when the normalized extracted text contains it.

| Format | Docs | Facts | Checks | Found | Missing |
|---|---|---|---|---|---|
| pdf | 24 | 134 | 225 | 225 | 0 |
| pdf_scanned | 3 | 22 | 29 | 29 | 0 |
| html | 16 | 55 | 152 | 152 | 0 |
| eml | 2 | 4 | 5 | 5 | 0 |
| yaml | 9 | 44 | 79 | 79 | 0 |
| **total** | 54 | 207 | 490 | 490 | 0 |

Registry facts: 216 (207 checked, 9 with no needle stated in any owner's source). Unplaced constants (registry wording absent from every owner's source; informational): 3.

No missing facts: GATE PASS.

## Facts with no checkable needle

- known_issues.yaml:REG-104.symptom: 'Endpoints intermittently fail to register after a controller restart. Affected endpoints repeatedly reconnect after maintenance windows.' (owners: TSB-2026-014)
- known_issues.yaml:SYNC-201.symptom: 'Configuration changes take minutes to propagate between cluster nodes; OMC shows nodes as "sync pending".' (owners: TSB-2026-019)
- known_issues.yaml:FAN-02.permanent_resolution.action: 'Adjust the fan alarm threshold per TSB-2026-005; no hardware action required' (owners: TSB-2026-005)
- pcns.yaml:PCN-2025-011.facts[1]: 'Inspect and reseat during the next scheduled maintenance interval' (owners: PCN-2025-011)
- pcns.yaml:PCN-2025-011.facts[2]: 'No immediate action required' (owners: PCN-2025-011)
- pcns.yaml:PCN-2026-003.facts[1]: 'Revision A should be replaced with Revision B during the next scheduled maintenance interval' (owners: PCN-2026-003)
- pcns.yaml:PCN-2026-007.facts[3]: 'Units without the update will fail firmware signature validation on their next upgrade attempt after expiry; units in service continue to operate' (owners: PCN-2026-007)
- versions.yaml:OCM.4.2.notes: 'Introduced cluster-aware endpoint registration and up to 4-node clusters' (owners: 54 documents)
- sites.yaml:CHARLIE.notes[0]: 'Deliberately runs older APPROVED software. Latest documentation is not the correct documentation here.' (owners: 6 documents)

## Unplaced constants (informational)

- known_issues.yaml:FAN-02.permanent_resolution.action: `TSB-2026-005` (owners: TSB-2026-005)
- known_issues.yaml:HC-220.symptom: `20-second` (owners: TSB-2026-029)
- versions.yaml:OCM.4.2.notes: `4-node` (owners: 54 documents)
