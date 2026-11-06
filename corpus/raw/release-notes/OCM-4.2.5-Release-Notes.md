---
document_id: OCM-4.2.5-Release-Notes
title: Orion Call Manager (OCM) 4.2.5 Release Notes
document_type: release_notes
product: OCM
applicable_versions: ["4.2.5"]
revision: "1"
effective_date: 2026-09-14
status: current
superseded_by: null
authority_level: 70
site_scope: COMMON
---

> **LAB ONLY / NOT APPROVED** — OCM 4.2.5 is not approved for production deployment.

# Orion Call Manager (OCM) 4.2.5 Release Notes

## Overview

OCM 4.2.5 is an evaluation release of the OCM 4.2 line. It is provided for laboratory validation and staging environments so that administrators can assess upcoming behavior changes before any future approved release. It has not completed the qualification required for production use.

**This release is LAB ONLY and NOT APPROVED for production deployment.** Production sites must not install OCM 4.2.5. OCM 4.2.4 remains the current approved production release. A newer version number does not indicate production approval; always confirm approval status before deploying any release.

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

- This release is a laboratory evaluation build. It has not been validated for production workloads, and it is not covered by production support commitments.
- Behavior observed in a lab environment with the changed health-check default may differ from behavior in a production network.

## Upgrade Notes

- **Do not deploy OCM 4.2.5 in production.** Use it only in lab or staging environments that are isolated from production call traffic.
- Production sites should remain on the current approved release, OCM 4.2.4.
- Before installing in a lab, take a configuration backup with the Orion Backup Service so that the lab environment can be returned to a known state.
- In a clustered lab deployment, upgrade nodes one at a time and confirm that each node has rejoined the cluster before continuing.
- Review any monitoring or alerting thresholds in the lab that depend on the health-check interval, as the changed default may affect them.
- Because this release changes a default, lab administrators who wish to retain earlier behavior should set the health-check interval explicitly in the lab configuration.
- Report observations from lab evaluation through your normal support channel, and do not extrapolate lab results to production without approval.

> **Warning:** Installing a lab-only release on a production controller can invalidate your support status and expose live call traffic to unvalidated behavior.

## References

- OCM 4.2 Administration Guide (OCM-4.2-Administration-Guide)
- OCM 4.2 Maintenance Guide (OCM-4.2-Maintenance-Guide)
- OCM 4.2.4 Release Notes (OCM-4.2.4-Release-Notes): current approved production release
