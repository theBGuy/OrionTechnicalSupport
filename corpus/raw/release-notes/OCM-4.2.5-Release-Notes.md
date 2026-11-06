---
document_id: OCM-4.2.5-Release-Notes
title: Orion Call Manager (OCM) 4.2.5 Release Notes
document_type: release_notes
product: OCM
applicable_versions: ["4.2.5"]
revision: "2"
effective_date: 2026-11-06
status: current
superseded_by: null
authority_level: 70
site_scope: COMMON
---

> **Revision 2 (2026-11-06):** OCM 4.2.5 is **approved for production deployment**. Revision 1 of these notes designated the release LAB ONLY; that restriction is lifted.

# Orion Call Manager (OCM) 4.2.5 Release Notes

## Overview

OCM 4.2.5 is a maintenance release of the OCM 4.2 line. Following completion of production qualification, OCM 4.2.5 is approved for production deployment as of 2026-11-06 and is the current approved production release, succeeding OCM 4.2.4.

OCM remains the call-control service for the platform. The Orion Management Console (OMC) provides the administrative and monitoring interface only.

## Changes

### Health-check interval

The default health-check interval changes from 30 seconds to 20 seconds.

This change makes the controller detect an unresponsive service, node, or peer sooner than in earlier releases. Sites that have explicitly configured their own health-check interval keep their configured value; the new default applies only where the interval has not been customized.

Lab evaluators should pay particular attention to how the shorter default behaves in clustered deployments and on links with variable network quality, since a shorter interval can surface transient network conditions more visibly in logs and status displays.

There are no other default-value changes in this release.

### Logging and diagnostics

- Health-check events are now logged with clearer context, so evaluators can see what triggered a state change.
- Diagnostic bundles include additional health-check history to support lab analysis.

### Administration experience

- Health status indicators in the data surfaced to OMC reflect state transitions more promptly.
- Minor interface wording and layout improvements.

## Resolved Issues

| Area | Description |
| --- | --- |
| Health monitoring | Resolved inconsistent health status display following a planned service restart. |
| Logging | Resolved missing context in some health-related log entries. |
| Administration | Resolved minor interface inconsistencies in status views. |

## Known Issues

- Clustered deployments whose inter-node links carry high latency may observe health-state flapping under the new 20-second default health-check interval. See TSB-2026-029 for the affected conditions and the recommended configuration.

## Upgrade Notes

- Take a configuration backup with the Orion Backup Service before upgrading.
- In a clustered deployment, upgrade nodes one at a time and confirm that each node has rejoined the cluster before continuing.
- Review monitoring and alerting thresholds that depend on the health-check interval, as the changed default may affect them.
- Sites that wish to retain the earlier health-check behavior should set the interval explicitly; configured values are preserved across the upgrade.
- Clusters with high inter-node latency should review TSB-2026-029 before adopting the new default.

## References

- TSB-2026-029: OCM 4.2.5 Health-Check Flapping on High-Latency Cluster Links
- OCM 4.2 Administration Guide (OCM-4.2-Administration-Guide)
- OCM 4.2 Maintenance Guide (OCM-4.2-Maintenance-Guide)
- OCM 4.2.4 Release Notes (OCM-4.2.4-Release-Notes)
