---
document_id: SITE-ALPHA-MAINTENANCE-HISTORY
title: Site Alpha Maintenance History
document_type: approved_site_configuration
product: null
applicable_versions: []
revision: "1"
effective_date: 2026-10-01
status: current
superseded_by: null
authority_level: 80
site_scope: ALPHA
---

# Site Alpha Maintenance History

Completed maintenance windows for Site Alpha, oldest first, followed by the next scheduled window.

| Date | Window | Work performed | Outcome |
|---|---|---|---|
| 2026-01-20 | Change window (CR-A-098) | GX500 firmware upgrade on GX-A-017 and GX-A-018; backup verification before and after | Completed |
| 2026-03-02 | Change window (CR-A-104) | OCM upgrade on OCM-A-01 and OCM-A-02; log review after cutover | Completed |
| 2026-04-20 | Scheduled maintenance | PCN-2026-003 PSU inspection on both gateways; filter cleaning | Completed; see below |
| 2026-08-17 | Scheduled maintenance | Routine log review, backup verification, and gateway filter cleaning | Completed |
| 2026-12-10 | Scheduled maintenance | OCM upgrade under CR-A-118; GX-A-017 PSU Revision A replacement | Scheduled, not yet performed |

## Window Detail

### 2026-04-20 - PCN-2026-003 PSU inspection

The PSU inspection required by PCN-2026-003 was performed on both GX500 gateways.

- **GX-A-017** (serial GXB-38-00417): PSU **Revision A** confirmed. Replacement with Revision B is scheduled for the 2026-12-10 maintenance window.
- **GX-A-018** (serial GXB-44-00552): PSU **Revision B** confirmed. No action required.

Gateway filters were also cleaned during this window.

### 2026-08-17 - Routine maintenance

Audit and system logs were reviewed on both OCM nodes, the most recent scheduled backup was verified as restorable, and gateway filters were cleaned. No findings.

### 2026-01-20 and 2026-03-02 - Change windows

These windows carried out CR-A-098 and CR-A-104 respectively. See SITE-ALPHA-CHANGE-LOG for the change descriptions.
