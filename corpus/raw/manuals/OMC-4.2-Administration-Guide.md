---
document_id: OMC-4.2-Administration-Guide
title: Orion Management Console (OMC) 4.2 Administration Guide
document_type: current_product_manual
product: OMC
applicable_versions: ["4.2"]
revision: "2"
effective_date: 2026-04-20
status: current
superseded_by: null
authority_level: 80
site_scope: COMMON
---

# Orion Management Console (OMC) 4.2 Administration Guide

## 1. About This Guide

### 1.1 Purpose

This guide explains how to access, secure, configure, and operate the Orion Management Console (OMC) release 4.2. It is written for platform administrators who monitor the health of an Orion Communications Platform deployment, manage administrator accounts, respond to alarms, and maintain audit records.

OMC is the administrative and monitoring interface of the platform. It gives administrators a single place to see the state of the platform's components, to review alarms and events, to view software inventory, and to inspect an audit trail of administrative activity. Call control is the responsibility of the Orion Call Manager (OCM), and OMC is not part of the call path. Anything concerning how calls are routed, how endpoints register, or how clusters behave belongs to OCM and is documented in OCM-4.2-Administration-Guide.

### 1.2 Applicable Version

This guide applies to OMC 4.2. OMC 4.2 is the current approved release. Earlier releases are archived and are not covered here. Before upgrading or changing configuration at a site, consult the site software baseline and current Technical Support Bulletins.

### 1.3 Related Documents

| Document ID | Subject |
|---|---|
| OCM-4.2-Administration-Guide | Call-control configuration, clustering, and endpoint registration policy |
| OCM-4.2-Maintenance-Guide | Routine maintenance of the call-control platform |
| OCM-4.2-Installation-Guide | Installing the call-control platform |
| GX500-4.2-Administration-Guide | Media gateway configuration |
| GX500-4.2-Troubleshooting-Guide | Media gateway diagnostics |
| EP9200-2.7-Administration-Guide | Deploying and managing desk endpoints |

### 1.4 Conventions

Procedures use numbered steps. Menu paths use a greater-than sign between levels, for example **Administration > Security > Sessions**. Warnings describe actions that can cause loss of access or loss of data. Notes provide supporting information.

## 2. Product Overview

### 2.1 What OMC Does

OMC provides the following capabilities.

- **Monitoring dashboards.** Summary and detail views that show the status of OCM, the GX500 media gateway, and EP9200 endpoints as reported to the console.
- **Alarm management.** Collection, display, acknowledgment, and clearing of alarms raised by monitored components.
- **Administrator account management.** Creation of administrator accounts, assignment of roles, and control of administrator sessions.
- **Audit logging.** A record of administrative actions taken in OMC, retained according to a configurable retention period.
- **Software inventory.** A view of which software and firmware versions are installed on monitored components.
- **Configuration backup.** Export and restoration of OMC's own configuration.

### 2.2 What OMC Does Not Do

OMC is an administrative and monitoring console. It does not provide call control. Call control, call routing, and endpoint registration are functions of the Orion Call Manager (OCM). Media handling at the edge of the platform belongs to the Orion GX500 media gateway. If a user cannot place or receive a call, the investigation begins on the OCM side, with OMC serving as the tool that shows alarms and component status.

> **Note:** Taking OMC offline does not interrupt call handling. Components continue to operate while the console is unavailable, but administrators lose their monitoring view and audit trail for the duration.

### 2.3 Roles of the Platform Products

| Product | Role |
|---|---|
| Orion Call Manager (OCM) | Central call-control platform |
| Orion GX500 Media Gateway | Media gateway connecting endpoint traffic and external interfaces to OCM |
| Orion EP9200 Endpoint | Desk communications endpoint |
| Orion Management Console (OMC) | Administrative and monitoring interface |

### 2.4 Console Architecture

OMC runs as a web-based service. Administrators connect to it with a browser over HTTPS. The service collects status information from monitored components, stores alarms and events, and stores audit records on a dedicated audit partition. Monitored components report to OMC; the console presents what they report and does not alter their call-handling behavior.

## 3. Prerequisites

Before you begin administering OMC, confirm the following.

1. The OMC service is installed and running on a supported server for your site.
2. The administrator workstation can reach the OMC server over the network and has a current supported web browser.
3. You have an initial administrator account provided by the installation team.
4. A dedicated audit partition is provisioned on the OMC server and sized for your retention policy (see Chapter 8).
5. You have identified, in the site network documents, the network firewall rules that permit administrators to reach the console.
6. You understand your organization's policy on administrator accounts, including password rules and session handling.

> **Warning:** Do not run the console with the audit partition missing or full. Audit logging is a security control, and a full partition can cause new audit records to be dropped or administrative actions to be refused. See Chapter 8.

## 4. Accessing the Console

### 4.1 Default HTTPS Port

The OMC web interface listens for HTTPS connections on port 9447 by default. To reach the console, enter the server address followed by the port in your browser, for example the console address with ":9447" appended. All access is encrypted; OMC does not offer an unencrypted web interface.

| Item | Value |
|---|---|
| Protocol | HTTPS |
| Default HTTPS port | 9447 |

> **Note:** If your organization changes the console port to meet local policy, document the new value in your site network configuration and update firewall rules accordingly. Unless a site document says otherwise, assume the default.

### 4.2 Logging In

1. Open a supported web browser.
2. Enter the OMC address, including the HTTPS port.
3. If the browser warns about the server certificate, verify with your security team that the certificate is the one installed for OMC, then continue only if it is.
4. Enter your administrator user name and password.
5. If multi-factor authentication is enabled for your account, complete the second step.
6. The console opens to the main dashboard.

### 4.3 Certificates

OMC presents a server certificate to browsers. For production use, replace the initial certificate with one issued by your organization's certificate authority.

1. Open **Administration > Security > Certificates**.
2. Select **Generate request** and complete the form with your organization details.
3. Submit the request to your certificate authority.
4. When you receive the signed certificate, select **Import certificate** and upload it together with any intermediate certificates.
5. Select **Apply**. The console restarts its web service. Active sessions are ended.

> **Warning:** Applying a new certificate ends all active administrator sessions. Schedule the change at a time when other administrators are not in the middle of work.

### 4.4 Browser Guidance

Use a current browser and keep it updated. Avoid saving passwords in shared browsers, and always sign out when you leave your workstation.

## 5. Administrator Accounts and Sessions

### 5.1 Roles

OMC separates duties through roles. A role is a set of permissions assigned to one or more administrator accounts.

| Role | Typical purpose | Scope |
|---|---|---|
| Viewer | Read-only monitoring | Dashboards, alarms, and inventory; cannot change settings |
| Operator | Day-to-day operations | Acknowledge and clear alarms, run reports |
| Administrator | Full administration | Manage accounts, sessions, backups, and settings |
| Auditor | Compliance review | Read access to audit records without the ability to change configuration |

Assign the lowest role that lets a person do their job.

### 5.2 Creating an Administrator Account

**Prerequisites:** You must be signed in with the Administrator role.

1. Open **Administration > Accounts**.
2. Select **Add account**.
3. Enter the user name, display name, and contact details.
4. Choose a role.
5. Select how the initial credential will be provided: by setting a temporary password or by sending an enrollment link.
6. Select **Save**.
7. Ask the new administrator to sign in and change the temporary password immediately.

### 5.3 Modifying or Disabling an Account

1. Open **Administration > Accounts** and select the account.
2. To change the role, choose a new role and select **Save**.
3. To block sign-in without deleting history, select **Disable**.
4. To remove the account entirely, select **Delete** and confirm.

> **Note:** Disabling an account preserves the audit history attributed to it. Deleting an account does not delete the audit records that name it.

### 5.4 Password and Sign-in Policy

Under **Administration > Security > Password Policy** you can set rules for password complexity, password reuse, and the lockout behavior that applies after repeated failed sign-ins. Choose rules consistent with your organization's security policy.

### 5.5 Simultaneous Administrator Sessions

OMC limits how many administrators can be signed in at the same time.

| Parameter | Value |
|---|---|
| Maximum simultaneous admin sessions | 25 |
| Default admin session idle timeout | 30 minutes |

When the maximum of 25 simultaneous sessions is reached, further sign-in attempts are refused until a session ends. An administrator can sign out explicitly, or a session ends automatically when it has been idle for longer than the idle timeout. The default idle timeout is 30 minutes.

### 5.6 Viewing and Ending Sessions

**Prerequisites:** Administrator role.

1. Open **Administration > Security > Sessions**.
2. Review the list of active sessions, which shows the account, source address, and last activity.
3. To end a session, select it and choose **Terminate**.
4. Confirm the prompt.

> **Warning:** Terminating a session discards any unsaved changes by that administrator. Contact the administrator first when possible.

### 5.7 Changing the Idle Timeout

1. Open **Administration > Security > Sessions**.
2. Select **Edit session policy**.
3. Change the value of **Idle timeout** to the desired duration.
4. Select **Save**.

The new value applies to sessions that begin after you save it. The default remains 30 minutes until you change it.

> **Note:** A long idle timeout increases the exposure of unattended workstations. Choose a value consistent with your security policy.

### 5.8 Troubleshooting Sign-in Problems

| Symptom | Likely cause | Action |
|---|---|---|
| "Maximum sessions reached" message | The limit of 25 simultaneous sessions is in use | Ask idle administrators to sign out, or terminate stale sessions |
| Signed out unexpectedly | The idle timeout elapsed | Sign in again; consider a different timeout if appropriate |
| Account locked | Repeated failed sign-ins | An Administrator can unlock the account under **Administration > Accounts** |
| Browser cannot reach the console | Port blocked or service down | Verify the port 9447 route and that the OMC service is running |

## 6. Monitoring Dashboards

### 6.1 Overview

Dashboards give a live view of the platform. They collect status information that monitored components report to OMC and present it in summary and detail views. The dashboards are read-only: they show state, and they do not change the way monitored components handle calls.

### 6.2 Main Dashboard

After sign-in, the main dashboard shows summary tiles.

| Tile | What it shows |
|---|---|
| Platform health | Overall status of the monitored OCM, GX500, and endpoint population |
| Active alarms | Counts of alarms by severity |
| Endpoint registration | Overview of registered and unregistered endpoints as reported by OCM |
| Gateway status | Health of monitored GX500 media gateways |
| Recent events | The most recent notable events |
| Console status | Health of OMC itself, including audit partition usage |

### 6.3 Drilling Down

1. Select a tile on the main dashboard.
2. Use the filters at the top of the detail page to narrow by site, product, or time range.
3. Select a row to see full details, including the component name, software version, and recent history.

### 6.4 Component Views

Dedicated views are provided for each monitored product family.

- **Call manager view.** Shows each OCM node, its role in the cluster, and its reported health. Configuration and policy changes are made in OCM, not here; see OCM-4.2-Administration-Guide.
- **Gateway view.** Shows each GX500 media gateway and its reported health. Configuration is described in GX500-4.2-Administration-Guide.
- **Endpoint view.** Shows EP9200 endpoints as reported by OCM, including registration state and firmware version. Endpoint behavior is described in EP9200-2.7-Administration-Guide.

### 6.5 Customizing Dashboards

Users can create personal dashboards to show the tiles they use most.

1. Select **Dashboards > New dashboard**.
2. Name the dashboard.
3. Choose **Add tile** and select from the available tiles.
4. Arrange the tiles by dragging them.
5. Select **Save**.

Shared dashboards can be published by a user with the Administrator role so that all administrators see a common view.

### 6.6 Exporting Views

Most list views include an **Export** control that saves the visible rows to a file. Exported data may contain sensitive information, such as addresses and user names, so store and share it according to your organization's policy.

## 7. Alarm Management

### 7.1 Alarm Lifecycle

Alarms are raised when a monitored component reports a condition that needs attention. Each alarm moves through a lifecycle.

| State | Meaning |
|---|---|
| Active | The condition exists and has not been acknowledged |
| Acknowledged | An operator has seen the alarm and taken ownership |
| Cleared | The condition no longer exists |
| Closed | The alarm has been reviewed and archived in the alarm history |

### 7.2 Alarm Severities

Alarms carry one of the following severities, from most to least urgent: Critical, Major, Minor, and Warning. An informational event is recorded but does not raise an alarm.

> **Note:** Severity reflects the impact reported by the component. Review related alarms together; a single underlying fault often produces several alarms.

### 7.3 Reviewing Active Alarms

1. Open **Alarms > Active**.
2. Sort by severity or time.
3. Select an alarm to see the originating component, the condition, and any suggested actions.
4. Use the related-alarms panel to see other alarms from the same component.

### 7.4 Acknowledging and Clearing Alarms

**Prerequisites:** Operator or Administrator role.

1. Open **Alarms > Active** and select the alarm.
2. Select **Acknowledge** and add a comment describing what you are doing.
3. Resolve the condition on the affected component.
4. When the component reports recovery, OMC clears the alarm. If the component cannot report recovery, an Operator can select **Clear manually** and enter a comment.

> **Warning:** Clearing an alarm manually does not fix the underlying condition. Clear alarms manually only when you have confirmed the condition no longer exists.

### 7.5 Alarm Notifications

OMC can notify administrators when alarms occur.

1. Open **Alarms > Notifications**.
2. Select **Add rule**.
3. Choose the severity threshold and the product or site the rule applies to.
4. Choose the delivery method, such as email, and enter the recipients.
5. Select **Save**.

Test each rule by using the **Send test** control before relying on it.

### 7.6 Alarm Suppression

During planned maintenance you can suppress alarms from the affected components so that expected conditions do not flood the console.

1. Open **Alarms > Maintenance windows**.
2. Select **New window**.
3. Choose the components and enter the start and end of the window.
4. Add a comment describing the work.
5. Select **Save**.

Alarms raised during a window are still recorded, but they are marked as suppressed and are not sent as notifications.

### 7.7 Alarm History and Reports

**Alarms > History** keeps a searchable record of closed alarms. Use filters for time range, severity, and component, and export the results for post-incident review. Include the alarm history when you contact Technical Support.

### 7.8 Responding to Alarms About Registration or Media

OMC reports alarms but does not resolve them. Typical responses are:

| Alarm area | First response |
|---|---|
| Endpoint registration | Check endpoint status in EP9200-2.7-Administration-Guide and registration policy in OCM-4.2-Administration-Guide |
| Call-control node health | Follow OCM-4.2-Administration-Guide and OCM-4.2-Maintenance-Guide |
| Gateway health | Follow GX500-4.2-Troubleshooting-Guide |
| Console health | See Chapter 11 of this guide |

> **Note:** If many alarms appear at once after a software change, check current Technical Support Bulletins before taking corrective action on individual components.

## 8. Audit Logging

### 8.1 What Is Audited

OMC writes an audit record whenever an administrator performs a significant action in the console. Examples include sign-in and sign-out, failed sign-ins, account creation and role changes, session termination, changes to alarm rules and security settings, backup and restore operations, and changes to audit settings. Each record identifies the account, the action, the time, and the source address.

### 8.2 Audit Parameters

| Parameter | Value |
|---|---|
| Audit log retention default | 90 days |
| Audit partition path | /var/orion/audit |
| Sizing rule | Allocate 1 GB per 30 days of configured retention |

### 8.3 Retention

By default, OMC retains audit records for 90 days. When a record becomes older than the configured retention period, OMC removes it from the audit partition. If your organization must retain audit records longer than the retention period, export them to an archive before they age out, or increase the configured retention and the size of the audit partition.

### 8.4 Audit Partition

OMC stores audit records on a dedicated partition mounted at /var/orion/audit. A dedicated partition ensures that audit growth cannot fill the volume that holds the operating system or the console application, and that other activity on the server cannot starve the audit trail of space.

### 8.5 Sizing the Audit Partition

The sizing rule is to allocate 1 GB per 30 days of configured retention. Apply the rule whenever you provision the partition or change the retention period.

1. Decide how many days of audit retention your policy requires.
2. Divide the retention period by 30 days, rounding up to the next whole block.
3. Allocate 1 GB for each block.
4. Provision or resize the partition mounted at /var/orion/audit accordingly.
5. Confirm the new capacity under **Administration > Audit > Storage**.

> **Warning:** If you raise the audit retention period, raise the audit partition size in step with it. Retention that is longer than the partition can hold risks a full partition, which can cause audit records to be lost.

### 8.6 Changing Audit Retention

**Prerequisites:** Administrator role and a partition sized according to Section 8.5.

1. Open **Administration > Audit > Settings**.
2. Edit **Retention period**.
3. Select **Save**.
4. Verify on **Administration > Audit > Storage** that the partition has adequate space for the new period.

The change is itself recorded as an audit event.

> **Note:** The default retention period is 90 days. If you have not changed it, you do not need to take any action to keep the default.

### 8.7 Searching the Audit Log

1. Open **Administration > Audit > Search**.
2. Choose filters: account, action type, time range, or source address.
3. Select **Search**.
4. Select a record to view its full details.

### 8.8 Exporting Audit Records

1. Search for the records you need, or leave filters empty for everything within retention.
2. Select **Export**.
3. Choose a format and a protected destination.
4. Store the export according to your organization's records policy.

### 8.9 Monitoring Audit Storage

The Console status tile on the main dashboard shows the audit partition usage. Configure an alarm rule (Section 7.5) to notify you before the partition approaches capacity. If usage grows faster than expected, review whether retention was raised without a matching increase in partition size, and check for unusually high administrative activity such as repeated automated sign-in attempts.

### 8.10 Protecting the Audit Trail

Only the Auditor and Administrator roles can read audit records. No role can edit or delete individual records. Restrict operating system access to /var/orion/audit to the accounts that operate the server.

## 9. Backup and Restore of OMC Configuration

### 9.1 What Is Backed Up

An OMC configuration backup contains the console's own settings: administrator accounts and roles, session and password policy, alarm rules and notification settings, maintenance windows, shared dashboards, and audit settings. It does not contain the configuration of OCM, GX500, or EP9200 devices. Back up those components using their own procedures, such as those in OCM-4.2-Maintenance-Guide and GX500-4.2-Administration-Guide.

### 9.2 Creating a Backup

**Prerequisites:** Administrator role and a protected destination.

1. Open **Administration > Backup**.
2. Select **Create backup**.
3. Choose the destination.
4. Optionally choose to protect the backup with an encryption passphrase.
5. Select **Start**.
6. Wait for the status to show Completed, and verify that the backup file appears at the destination.

> **Warning:** Store the passphrase separately from the backup. A passphrase-protected backup cannot be restored without it.

### 9.3 Scheduling Backups

1. Open **Administration > Backup > Schedule**.
2. Select **Add schedule**.
3. Choose how often the backup runs and the destination.
4. Select **Save**.

Review the backup history periodically to confirm that scheduled jobs complete successfully.

### 9.4 Restoring a Backup

1. Open **Administration > Backup > Restore**.
2. Select the backup file and enter the passphrase if one was used.
3. Review the summary of what will be restored.
4. Select **Restore**.
5. The console restarts its services and ends all active sessions. Sign in again after the restart.

> **Warning:** A restore replaces current console settings with those in the backup, including administrator accounts. Anyone created after the backup was taken will no longer exist.

### 9.5 After a Restore

1. Verify that you can sign in using an account that existed at the time of the backup.
2. Check that alarm rules and shared dashboards are present.
3. Confirm the audit partition is still mounted at /var/orion/audit and that audit logging is active.

The restore itself is recorded as an audit event.

## 10. Software Inventory

### 10.1 Purpose

The software inventory view lists the software and firmware versions reported by the components OMC monitors. Use it to confirm that a site matches its approved software baseline, to plan upgrades, and to find components that are out of step with the rest of the deployment.

### 10.2 Inventory Views

| View | Contents |
|---|---|
| Call manager | Release installed on each OCM node |
| Gateway | Firmware installed on each GX500 media gateway |
| Endpoint | Firmware installed on each EP9200, grouped by version |
| Console | The OMC release and its installed components |

### 10.3 Reading the Inventory

1. Open **Inventory** and choose a view.
2. Use the grouping control to group components by version or by site.
3. Select a version group to list its components.
4. Compare the versions you see with the approved versions listed in the site software baseline.

> **Note:** The inventory shows what components report. It does not state whether a release is approved for your site. Consult the site software baseline and current Technical Support Bulletins for approval and known-issue information.

### 10.4 Using the Inventory During an Upgrade

1. Before the upgrade, export the current inventory as a record.
2. During a staged rollout, use the endpoint view grouped by version to see how many components have reached the target release.
3. After the upgrade, export the inventory again and file both exports with your change record.

### 10.5 Missing or Stale Entries

If a component is missing from the inventory, or its information is stale:

1. Check the component view for the last time it reported to OMC.
2. Verify that the component is running and can reach OMC across the network.
3. Check for active alarms about the component.
4. If the component is healthy but still missing, contact Technical Support.

## 11. Troubleshooting OMC

### 11.1 Console Cannot Be Reached

1. Confirm the OMC service is running on the server.
2. Confirm that the route to the console is open on the default HTTPS port 9447, or on the port configured for your site.
3. Confirm that the certificate has not expired.
4. Verify the browser address, including the port.

### 11.2 Dashboards Show No Data

1. Check Console status for errors.
2. Confirm the monitored components can reach OMC.
3. Look for alarms indicating that a collector is not reporting.
4. Check the time settings on the OMC server and the components; large time differences can make data appear missing.

### 11.3 Audit Logging Problems

| Symptom | Likely cause | Action |
|---|---|---|
| Console shows an audit storage alarm | The partition at /var/orion/audit is nearly full | Resize the partition per Section 8.5 or reduce retention |
| New audit records are missing | Audit partition full or not mounted | Verify the mount at /var/orion/audit and free or add space |
| Search returns no old records | Records aged beyond the retention period | Restore from an exported archive if you have one |

### 11.4 Gathering Information for Support

1. Open **Administration > Support > Collect diagnostics**.
2. Select the period of interest and select **Create bundle**.
3. Download the bundle and attach it to your support case.
4. Include relevant alarm history and the inventory export.

## 12. Quick Reference

| Item | Value |
|---|---|
| OMC role | Administrative and monitoring interface |
| Call control provided by | Orion Call Manager (OCM) |
| Default HTTPS port | 9447 |
| Maximum simultaneous admin sessions | 25 |
| Default admin session idle timeout | 30 minutes |
| Audit log retention default | 90 days |
| Audit partition path | /var/orion/audit |
| Audit sizing rule | Allocate 1 GB per 30 days of configured retention |

For call-control questions, see OCM-4.2-Administration-Guide. For endpoint questions, see EP9200-2.7-Administration-Guide. For media gateway questions, see GX500-4.2-Administration-Guide.
