---
document_id: OCM-4.2.4-Release-Notes
title: Orion Call Manager (OCM) 4.2.4 Release Notes
document_type: release_notes
product: OCM
applicable_versions: ["4.2.4"]
revision: "1"
effective_date: 2026-03-23
status: current
superseded_by: null
authority_level: 70
site_scope: COMMON
---

# Orion Call Manager (OCM) 4.2.4 Release Notes

## Overview

OCM 4.2.4 is a corrective release for the OCM 4.2 line. Its principal purpose is to resolve REG-104, an intermittent endpoint registration failure that affected OCM 4.2.3 deployments in combination with certain EP9200 endpoint firmware. It also carries forward a number of stability and usability refinements.

OCM 4.2.4 is an approved production release. Sites running OCM 4.2.3 that use EP9200 endpoints are strongly encouraged to upgrade. OCM remains the call-control service for the platform; the Orion Management Console (OMC) provides the administrative and monitoring interface only.

## Changes

### Endpoint registration

- Corrected how the Orion Registration Service processes endpoint registration after a controller restart, so that endpoints re-register reliably once the controller is available again.
- Improved handling of endpoints that reconnect in close succession after a maintenance window, reducing repeated reconnect behavior.
- Clearer registration status reporting for endpoints, making it easier to distinguish between endpoints that are registered, in the process of registering, and unable to register.

### Stability and performance

- Further refinements to call-control process stability under sustained signaling load.
- Improved cluster node recovery behavior after planned restarts.
- Reduced resource usage by certain background maintenance tasks.

### Logging and diagnostics

- Registration-related log entries now include clearer context to assist troubleshooting.
- Diagnostic bundles include additional registration service information to speed up support analysis.

### Administration experience

- Improved consistency of endpoint and cluster status information surfaced to OMC.
- Minor interface wording and layout improvements.

## Resolved Issues

### REG-104: intermittent endpoint registration failure

OCM 4.2.4 resolves REG-104 (intermittent endpoint registration failure) when used with EP9200 firmware 2.7.1 or later.

Before this release, endpoints could intermittently fail to register after a controller restart and would repeatedly reconnect after maintenance windows. With OCM 4.2.4 installed, and with EP9200 endpoints running firmware 2.7.1 or later, endpoints register successfully following a controller restart.

The permanent resolution is to upgrade OCM to 4.2.4. For the full description of the issue, the affected configuration, and the guidance for sites that cannot upgrade immediately, see Technical Support Bulletin TSB-2026-014. Any temporary workaround described in that bulletin is an interim measure only and is not a substitute for upgrading.

### Other resolved issues

| Area | Description |
| --- | --- |
| Registration | Resolved a condition in which the Orion Registration Service could leave some endpoints in an indeterminate state after a controller restart. |
| Clustering | Resolved delayed node status updates after a planned node restart in certain cluster layouts. |
| Logging | Resolved missing context in some registration log entries. |
| Administration | Resolved inconsistent endpoint status display in some administration views. |

## Known Issues

None documented at release.

## Upgrade Notes

- Plan the upgrade for a maintenance window. Controller services restart during installation, and active calls on the node being upgraded are not preserved across the restart.
- In a clustered deployment, upgrade nodes one at a time. Confirm that each node has rejoined the cluster and reports healthy status before upgrading the next.
- Before upgrading, take a configuration backup with the Orion Backup Service and confirm that it completed successfully.
- To benefit from the REG-104 resolution, ensure that EP9200 endpoints run firmware 2.7.1 or later.
- After the upgrade, verify controller and cluster status in OMC, then confirm that endpoints re-register. Allow endpoints to complete registration before declaring the maintenance window complete.
- No configuration changes are required for this release. Default values documented in the OCM 4.2 Administration Guide remain in effect.
- Upgrade from OCM 4.2.3 to OCM 4.2.4 is a direct upgrade. Sites on earlier releases should consult the OCM 4.2 Installation Guide for the supported upgrade path.

> **Note:** If your site cannot upgrade immediately, follow TSB-2026-014 for the interim guidance and schedule the upgrade at the earliest opportunity.

## References

- TSB-2026-014: Intermittent Endpoint Registration Failure
- OCM 4.2 Installation Guide (OCM-4.2-Installation-Guide)
- OCM 4.2 Administration Guide (OCM-4.2-Administration-Guide)
- OCM 4.2 Maintenance Guide (OCM-4.2-Maintenance-Guide)
- EP9200 2.7 Administration Guide (EP9200-2.7-Administration-Guide)
