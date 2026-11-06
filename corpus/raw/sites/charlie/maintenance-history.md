---
document_id: SITE-CHARLIE-MAINTENANCE-HISTORY
title: Site Charlie Maintenance History
document_type: approved_site_configuration
product: null
applicable_versions: []
revision: "1"
effective_date: 2026-10-01
status: current
superseded_by: null
authority_level: 80
site_scope: CHARLIE
---

# Site Charlie Maintenance History

Completed maintenance windows for Site Charlie, oldest first.

| Date | Window | Work performed | Outcome |
|---|---|---|---|
| 2025-04-14 | Change window (CR-C-031) | OCM upgrade on OCM-C-01; backup verification before the upgrade and log review after cutover | Completed |
| 2025-09-22 | Baseline freeze (CR-C-040) | Baseline recorded under WAIVER-C-012; configuration backup verified | Completed |
| 2025-10-12 | Scheduled maintenance | PCN-2025-011 memory retention clip inspection on GX-C-009 | Completed; see below |
| 2026-02-09 | Scheduled maintenance | Routine log review, backup verification, and gateway filter cleaning | Completed |
| 2026-07-13 | Scheduled maintenance | Routine log review, backup verification, and gateway filter cleaning | Completed |

## Window Detail

### 2025-10-12 - PCN-2025-011 clip inspection

The memory retention clip inspection required by PCN-2025-011 was performed on **GX-C-009** (serial GXA-29-00118). The memory module was **reseated** and the inspection **passed**.

### Routine windows

The routine windows follow the standard checklist: review audit and system logs on the OCM node, verify that the most recent scheduled backup is restorable, clean the gateway filters, and confirm the gateway reports healthy status. No findings were recorded.

### Change windows

The 2025-04-14 and 2025-09-22 windows relate to CR-C-031 and CR-C-040 respectively. See SITE-CHARLIE-CHANGE-LOG for the change descriptions.
