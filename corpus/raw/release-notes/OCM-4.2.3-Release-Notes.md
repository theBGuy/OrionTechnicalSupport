---
document_id: OCM-4.2.3-Release-Notes
title: Orion Call Manager (OCM) 4.2.3 Release Notes
document_type: release_notes
product: OCM
applicable_versions: ["4.2.3"]
revision: "1"
effective_date: 2025-10-06
status: current
superseded_by: null
authority_level: 70
site_scope: COMMON
---

# Orion Call Manager (OCM) 4.2.3 Release Notes

## Overview

OCM 4.2.3 is a maintenance release for the OCM 4.2 line. It focuses on stability, cleaner operational logging, and smoother day-to-day administration for sites already running OCM 4.2. It introduces no new platform architecture and no changes to default signaling, management, or clustering behavior. Existing OCM 4.2 configuration carries forward unchanged.

Sites running OCM 4.2 are encouraged to adopt this release during their next scheduled maintenance window. Sites running OCM 4.1 should plan a move to the 4.2 line separately and consult the OCM 4.2 Installation Guide and Administration Guide for migration guidance.

This release is intended for use with Orion Management Console (OMC) 4.2 for administration and monitoring, and with supported Orion GX500 media gateways and EP9200 endpoints. OCM remains the call-control service for the platform; OMC provides the administrative and monitoring interface only.

## Changes

### Stability improvements

- Improved resilience of the call-control process when handling bursts of signaling activity, reducing the likelihood of transient processing stalls under load.
- Hardened internal service supervision so that a failing background task is restarted cleanly without disturbing active call processing.
- Refined cluster membership handling so that nodes rejoin a cluster more predictably after a planned restart or a brief network interruption.
- Improved memory handling in long-running controller processes to reduce gradual resource growth over extended uptime.

### Logging and diagnostics

- Log messages for cluster events now carry clearer node identification, making multi-node troubleshooting easier.
- Reduced repetitive informational log entries that previously obscured more important warnings.
- Diagnostic bundle collection now gathers related service logs together in a consistent layout, simplifying hand-off to support.

### Administration experience

- Clearer validation messages when saving configuration changes that conflict with existing settings.
- More consistent status indicators for cluster nodes and services in the data surfaced to OMC.
- Minor wording and layout corrections in the OCM administration interface.

### Orion Backup Service

- Improved reliability of scheduled backup job reporting, so that completed and failed jobs are summarized more accurately in the job history.
- Better handling of interrupted backup jobs, which now report a clear status rather than an ambiguous one.

## Resolved Issues

| Area | Description |
| --- | --- |
| Call control | Resolved a rare condition in which a call-control worker could remain idle after a burst of signaling activity until the next service restart. |
| Clustering | Resolved inconsistent node status display following a planned node restart. |
| Logging | Resolved duplicated log entries produced by certain configuration reload operations. |
| Administration | Resolved an issue in which some configuration validation messages were truncated in the administration interface. |
| Backup | Resolved incorrect job summaries for backups that were interrupted by a service restart. |

## Known Issues

None documented at release.

## Upgrade Notes

- Plan the upgrade for a maintenance window. Controller services restart as part of the installation, and active calls on the node being upgraded are not preserved across the restart.
- In a clustered deployment, upgrade nodes one at a time and confirm that each node has rejoined the cluster and reports healthy status before moving to the next node.
- Take a configuration backup with the Orion Backup Service before beginning the upgrade, and confirm that the backup completed successfully.
- Review the OCM 4.2 Installation Guide for prerequisites and verification steps, and the OCM 4.2 Maintenance Guide for post-upgrade checks.
- After the upgrade, verify controller status and cluster membership in OMC, and confirm that endpoints and gateways have re-established their connections to the controller.
- No configuration changes are required for this release. Default values documented in the OCM 4.2 Administration Guide remain in effect.

> **Note:** Always upgrade OMC and OCM according to the compatibility guidance in the OCM 4.2 Installation Guide. Do not mix unsupported component combinations in a production environment.

## References

- OCM 4.2 Installation Guide (OCM-4.2-Installation-Guide)
- OCM 4.2 Administration Guide (OCM-4.2-Administration-Guide)
- OCM 4.2 Maintenance Guide (OCM-4.2-Maintenance-Guide)
- OMC 4.2 Administration Guide (OMC-4.2-Administration-Guide)
