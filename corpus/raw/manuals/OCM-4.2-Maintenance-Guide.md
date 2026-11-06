---
document_id: OCM-4.2-Maintenance-Guide
title: Orion Call Manager (OCM) 4.2 Maintenance Guide
document_type: current_product_manual
product: OCM
applicable_versions: ["4.2", "4.2.3", "4.2.4"]
revision: "2"
effective_date: 2026-05-01
status: current
superseded_by: null
authority_level: 80
site_scope: COMMON
---

# Orion Call Manager (OCM) 4.2 Maintenance Guide

This guide covers routine and periodic maintenance of Orion Call Manager (OCM) 4.2: health checks, backup and restore, the software patching workflow, certificate renewal, service restart procedures, and log collection. It is written for operations staff who already know the configuration concepts in OCM-4.2-Administration-Guide.

Initial installation is in OCM-4.2-Installation-Guide. OCM 4.1 sites should use OCM-4.1-Administration-Guide, which is archived and applies to 4.1 only.

**Note:** Consult the current Technical Support Bulletins (TSBs) and the release notes for your installed release before performing maintenance on a production system. This guide describes standard procedures; release-specific advisories are published separately.

## 1. Maintenance Principles

### 1.1 Goals

Maintenance on a call-control platform has three goals: keep calls flowing, keep recoverable copies of configuration and data, and keep the system on an approved, supportable software release. Every procedure in this guide is written to protect those three goals in that order.

### 1.2 General rules

- Perform disruptive work in an approved maintenance window.
- Take an on-demand backup with the Orion Backup Service before any change that modifies configuration, software, or certificates.
- Maintain one change record per maintenance activity, listing what was changed, by whom, and how it was verified.
- Work on one cluster node at a time. Confirm that the node is healthy and the cluster is synchronized before moving to the next.
- Use your site baseline as the reference for what a correct system looks like.
- Remember that OMC is the management console. It can display status and launch some operations, but call control runs on OCM. Maintenance is performed on OCM nodes.

### 1.3 Maintenance activities at a glance

| Activity | Typical cadence | Disruptive? | Section |
|---|---|---|---|
| Health review | Continuous, with periodic manual review | No | 2 |
| Scheduled backup | Per site policy | No | 3 |
| Restore | On demand | Yes | 3 |
| Software patching | Per site policy and approved release list | Yes, staged | 4 |
| Certificate renewal | Before expiry | Brief, if cut over correctly | 5 |
| Service restart | On demand | Yes for the affected service | 6 |
| Log collection | On demand | No | 7 |

**Note:** Cadences are set by your organization's policy and recorded in your site baseline. This guide does not prescribe them.

## 2. Health Checks

### 2.1 How the health monitor works

Each OCM node runs a health monitor that checks core services, the Orion Registration Service, the Orion Backup Service, storage, certificate validity, and cluster connectivity. The default health-check interval is 30 seconds. Health data is available in the web interface at **System > Health > Overview**, through `ocmctl health show`, and in OMC.

### 2.2 Prerequisites for a manual health review

- Administrator or operator access to the OCM web interface or `ocmctl`.
- Access to the management interface on port 7419.
- Your most recent site baseline for comparison.

### 2.3 Performing a manual health review

1. Sign in to the OCM web interface and navigate to **System > Health > Overview**.
2. Confirm that every component shows a healthy state. Note any degraded or failed component and the time of the first failed check.
3. Navigate to **System > Cluster > Status** (cluster deployments) and confirm that every node is present, that the roles match your expectation, and that every node reports a synchronized state.
4. Navigate to **Endpoints > Registrations** and compare the registered endpoint count with the expected population recorded in your site baseline. A significant unexplained drop is a reason to investigate before proceeding with any other maintenance.
5. Navigate to **System > Backups** and confirm that the most recent scheduled backup completed.
6. Navigate to **Security > Certificates** and note the expiry state of every certificate in use.
7. Record the review in your maintenance log.

Command-line equivalent:

```
ocmctl health show
ocmctl cluster status
ocmctl backup list
ocmctl cert list
```

### 2.4 Interpreting health states

| State | Meaning | Action |
|---|---|---|
| Healthy | The most recent check passed | None |
| Degraded | The check passed with warnings, or intermittent failures were observed | Investigate; plan corrective action |
| Failed | The most recent check failed | Investigate immediately; see Section 6 for restarts |
| Unknown | The monitor could not complete the check | Check monitor service and node connectivity |

### 2.5 Verifying the health-check interval

The default health-check interval is 30 seconds. During each manual review, confirm that all nodes use the same interval.

1. Navigate to **System > Health > Settings**.
2. Read the **Health-check interval** value and compare it with your site baseline. The expected value is 30 seconds unless the baseline records a different approved value.
3. In a cluster, repeat on every node, or read the value from **System > Cluster > Status**.
4. If a node differs from the baseline, correct it using the procedure in OCM-4.2-Administration-Guide, Chapter 7, and add a note to the change record.

### 2.6 Trend review

Beyond the current state, look at trends. In **System > Health > History**, select a component and review the pattern of degraded and failed events. Repeated brief degradations of the same component are an early warning of capacity, network, or dependency problems. Attach trend observations to the maintenance record so that the pattern is visible across successive reviews.

## 3. Backup and Restore

### 3.1 The Orion Backup Service

The Orion Backup Service creates backups of OCM configuration and data. It supports scheduled backups and on-demand backups. A backup contains configuration, dial plans, subscriber data, security profiles, and certificate material. Registration state is rebuilt by endpoints and is not the primary purpose of a backup.

Backups are written to the destination configured under **System > Backups > Destination**. Use a destination that is outside the OCM node, so that a node failure does not also remove its backups.

**Warning:** A backup that stays on the node it protects does not protect you against loss of that node. Configure an off-node destination and test restoring from it.

### 3.2 Prerequisites

- The Orion Backup Service is running (check with `ocmctl service status`).
- The backup destination is reachable and has free capacity. Capacity planning follows your site baseline; do not infer it from this guide.
- You have an administrator account.
- For restores, you have a maintenance window and a change record.

### 3.3 Configuring scheduled backups

1. Navigate to **System > Backups > Schedule**.
2. Select **Add Schedule**.
3. Choose the content to include: configuration only, or configuration plus subscriber and routing data.
4. Choose the recurrence from the offered options, in line with your site policy.
5. Choose a retention rule that matches your organization's retention policy.
6. Select **Save**. The Orion Backup Service shows the next planned run on the schedule page.

### 3.4 Taking an on-demand backup

1. Navigate to **System > Backups > Run Now**.
2. Select the content to include and add a label that identifies the reason, such as the change record reference.
3. Select **Start**.
4. Watch the job status. A completed backup shows a verification result.
5. Confirm that the backup appears in the list with a success state.

Command line:

```
ocmctl backup run --label <label>
ocmctl backup list
```

### 3.5 Verifying a backup

An unverified backup is a hope, not a recovery plan.

1. Navigate to **System > Backups**, select a backup, and select **Verify**.
2. The Orion Backup Service checks the integrity of the archive and reports success or failure.
3. Periodically, restore a backup into a non-production environment to prove that the procedure works end to end. Record the result.

### 3.6 Restoring from a backup

Restores replace the current configuration with the content of the backup. They interrupt call processing on the restored node.

1. Open a change record and obtain approval for the restore.
2. Take an on-demand backup of the current state so that you can return to it if needed.
3. Navigate to **System > Backups**, select the backup to restore, and review its label and content.
4. Select **Restore**. OCM presents the components that will be replaced.
5. Confirm. OCM stops call processing on the node, restores the data, and restarts services.
6. Wait until **System > Health > Overview** shows every component as healthy.
7. Verify that dial plans, subscribers, and security profiles match expectations.
8. Confirm that endpoints re-register and that test calls succeed.
9. Update the change record.

Command line:

```
ocmctl backup restore --id <backup-id>
```

**Warning:** Restoring a backup replaces configuration made after the backup was taken. Review what will be lost before confirming.

### 3.7 Restoring in a cluster

In a cluster, restore on the primary node and let the other nodes synchronize.

1. Drain the member nodes from **System > Cluster > Nodes** so that registrations move away from them where possible.
2. Restore on the primary node as in 3.6.
3. When the primary reports healthy, rejoin or resynchronize each member, one at a time, from **System > Cluster > Status**.
4. Confirm that cluster-aware endpoint registration is active and that registrations are visible across nodes.

If a member node itself must be rebuilt, reinstall it per OCM-4.2-Installation-Guide and rejoin it to the cluster rather than restoring a member from a backup of the primary.

### 3.8 Backup troubleshooting

| Symptom | Likely cause | Action |
|---|---|---|
| Scheduled job did not run | Orion Backup Service stopped | Restart the service (Section 6) |
| Job failed writing destination | Destination unreachable or full | Verify connectivity and capacity |
| Verification failed | Archive incomplete | Re-run the backup; investigate destination stability |
| Restore refused | Backup from a different release | Use a backup taken on the same release |

## 4. Patching Workflow

### 4.1 Scope

This chapter covers applying approved OCM software updates within the 4.2 family. Moving between major or minor releases, for example from 4.1 to 4.2, is a migration project and is outside the scope of this chapter.

Apply only releases that appear on your organization's approved release list. A newer release is not automatically an approved release. Check the release notes and Technical Support Bulletins for each candidate, and confirm its approval status for production before scheduling it.

### 4.2 Prerequisites

- Approved target release identified in your change record.
- Release notes for the target release have been read, and relevant bulletins have been reviewed.
- Compatibility with the Orion GX500 firmware, EP9200 firmware, and OMC release in your environment has been confirmed against the release notes.
- A verified on-demand backup taken immediately before the change.
- An approved maintenance window, with a rollback decision point agreed in advance.
- The update package has been downloaded from the official distribution source and its integrity checked per the instructions with the package.

### 4.3 Staged update on a single node

1. Take and verify an on-demand backup (Section 3).
2. Record the current release and health state from **System > About** and **System > Health > Overview**.
3. Upload the update package at **System > Software > Upload Package**.
4. Select **Validate**. OCM checks that the package applies to the installed release and that prerequisites are met.
5. Select **Stage**. OCM prepares the update without interrupting service.
6. At the start of the maintenance window, select **Install**. OCM stops call processing, applies the update, and restarts services.
7. Wait for **System > Health > Overview** to show every component as healthy.
8. Run the validation checklist in Section 4.6.

Command line:

```
ocmctl software validate --package <package-file>
ocmctl software install --package <package-file>
```

### 4.4 Rolling update in a cluster

Update a cluster one node at a time so that call control stays available.

1. Confirm that the cluster is fully synchronized on **System > Cluster > Status**.
2. Take and verify a backup from the primary node.
3. Begin with a member node, not the primary. Drain it from **System > Cluster > Nodes** and wait for the drain to complete.
4. Stage and install the update on the drained node as in 4.3.
5. Wait for the node to rejoin and synchronize. Confirm health and registration visibility.
6. Repeat for each remaining member.
7. Update the primary last. Before doing so, choose which node should become the new primary, and perform a controlled role transfer from **System > Cluster > Nodes > Transfer Primary**.
8. Install on the former primary and let it rejoin as a member.
9. Run the validation checklist in 4.6 against the whole cluster.

**Warning:** Do not leave a cluster in a mixed-release state longer than the rolling update requires. Mixed releases are supported only transiently during a controlled update.

### 4.5 Rollback

If validation fails, decide at the agreed decision point whether to roll back.

1. Stop further updates on other nodes.
2. Navigate to **System > Software > Installed Releases** and select the previous release.
3. Select **Roll Back**. OCM restores the previous software.
4. If configuration was also changed, restore from the backup taken in step 1 of 4.3 (Section 3.6).
5. Re-run the validation checklist.
6. Contact Technical Support with the logs described in Section 7.

### 4.6 Post-update validation checklist

- [ ] Every component is healthy on **System > Health > Overview**.
- [ ] The health-check interval still matches the site baseline (30 seconds unless the baseline records a different approved value).
- [ ] The Orion Registration Service and the Orion Backup Service are running.
- [ ] Endpoints have re-registered and the registered count is consistent with the baseline.
- [ ] Listeners on port 5092 and port 5481 are up, and the management interface answers on port 7419.
- [ ] Test calls succeed between endpoints and through each gateway and trunk.
- [ ] A fresh on-demand backup completes and verifies.
- [ ] The change record and site baseline are updated.

### 4.7 Related components

When you update OCM, the environment around it matters. Endpoint firmware, gateway firmware, and OMC are patched on their own cycles, documented in EP9200-2.7-Administration-Guide, GX500-4.2-Administration-Guide, and OMC-4.2-Administration-Guide. Always check the release notes of each for cross-product compatibility statements before planning an update that spans products.

## 5. Certificate Renewal

### 5.1 Why renewal needs planning

OCM uses certificates for secure SIP signaling on port 5481, for the management interface on port 7419, and for peer authentication. An expired certificate causes secure connections to fail. Health checks report certificate validity so that renewal can be scheduled in advance.

### 5.2 Prerequisites

- The security profiles and listeners that use each certificate are known (**Security > Certificates > Usage**).
- You can request a signed certificate from your certificate authority.
- The issuing chain is available.
- Peers (GX500 gateways, trunk partners) can accept the new certificate or chain. If a peer pins the old certificate, schedule the change with that peer's administrator.
- A verified backup exists.

### 5.3 Renewal procedure

1. Navigate to **Security > Certificates** and select the certificate to renew. Note which profiles use it.
2. Select **Generate Signing Request**, keeping the existing subject information unless it has changed. Submit the request to your certificate authority.
3. When the signed certificate is returned, select **Import Signed Certificate** and associate it with the pending request. The new certificate is stored alongside the existing one and is not yet active.
4. Import the issuing chain if it has changed.
5. Check peers: confirm that GX500 gateways and trunk partners trust the issuing chain.
6. During the maintenance window, select **Activate** on the new certificate, or assign it to each security profile in turn.
7. The affected listeners reload the certificate. Established secure sessions may re-establish.
8. Verify secure SIP: confirm that endpoints and peers using port 5481 are connected, and that the management interface on port 7419 presents the new certificate.
9. Retire the old certificate only after verification.

Command line:

```
ocmctl cert request --name <name>
ocmctl cert import --name <name> --file <signed-cert-file>
ocmctl cert activate --name <name>
```

### 5.4 Cluster considerations

Certificates are shared across cluster nodes where the profile references the cluster certificate. If your design uses a distinct certificate per node, renew each node separately and verify each before moving on.

**Warning:** Do not remove the existing certificate before the new one is active and verified. Removing the active certificate immediately interrupts secure signaling.

### 5.5 Verification checklist

- [ ] The new certificate shows as active on every intended profile.
- [ ] Secure SIP sessions on port 5481 are established.
- [ ] The management interface on port 7419 presents the new certificate and OMC remains connected.
- [ ] GX500 gateway links using secure SIP are up.
- [ ] Health checks report certificate validity as healthy.
- [ ] The renewal is recorded in the change record and baseline.

## 6. Service Restart Procedures

### 6.1 When to restart

Restart a service only when a documented procedure, a health alarm, or Technical Support instructs you to. A restart is not a diagnostic tool and can hide the evidence you need. Collect logs first (Section 7).

### 6.2 Services

| Service | Function | Impact of restart |
|---|---|---|
| OCM core call-processing service | Signaling, routing | Drops in-progress call setup; established media continues where gateways can anchor it |
| Orion Registration Service | Endpoint registration records | Endpoints renew registration; a surge of registrations follows |
| Orion Backup Service | Backup scheduling and execution | No call impact; running jobs stop |
| Health monitor | Health checks | No call impact; health data pauses |
| Management interface | Administrative access on port 7419 | Administrative sessions end; calls unaffected |

### 6.3 Prerequisites

- Logs collected for the affected node (Section 7).
- A maintenance window, unless the service is down already.
- For clusters, the node's role and the cluster's synchronization state are known.

### 6.4 Restarting the Orion Registration Service

1. Collect logs from the node (Section 7).
2. In a cluster, drain the node from **System > Cluster > Nodes** so that registrations are served elsewhere.
3. Navigate to **System > Services**, select the **Orion Registration Service**, and select **Restart**.
4. Wait for the service state to return to running and for **System > Health > Overview** to show healthy.
5. In a cluster, return the node to service and confirm that it synchronizes.
6. Navigate to **Endpoints > Registrations** and confirm that endpoints re-register and the count approaches the baseline.
7. Record the restart in the change record.

Command line:

```
ocmctl service restart registration
ocmctl service status
```

**Warning:** Do not repeatedly restart the Orion Registration Service as a routine remedy. If registrations fail, collect logs, consult the current Technical Support Bulletins, and contact Technical Support.

### 6.5 Restarting the Orion Backup Service

1. Navigate to **System > Services**, select the **Orion Backup Service**, and select **Restart**.
2. Confirm the service is running and that the next scheduled backup is shown on **System > Backups**.
3. If a job was interrupted, run an on-demand backup to re-establish a recent restore point.

Command line:

```
ocmctl service restart backup
```

### 6.6 Restarting the OCM core call-processing service

1. Plan for the interruption and obtain approval.
2. In a cluster, drain the node first and restart one node at a time.
3. Navigate to **System > Services**, select **OCM core**, and select **Restart**.
4. Wait for listeners on ports 5092 and 5481 to come up and for the management interface on port 7419 to respond.
5. Confirm health, registrations, and a test call.

Command line:

```
ocmctl service restart core
```

### 6.7 Restarting a whole node

Use a full node restart when a service restart does not clear the condition, or when an operating-system level change requires it.

1. Drain the node (cluster) or announce the outage (single node).
2. Take an on-demand backup if one has not been taken recently.
3. Use **System > Maintenance > Restart Node**, or `ocmctl node restart`.
4. After startup, verify services, listeners, health, and cluster membership.

## 7. Log Collection

### 7.1 Why collect logs

Logs are the main evidence for diagnosing faults. Collect them before restarting services, before rollbacks, and whenever you open a case with Technical Support.

### 7.2 Prerequisites

- Administrator or auditor access.
- Enough local storage to hold the collection bundle; check available capacity on **System > Maintenance > Storage**.
- The time of the first observed symptom and a short description of what was seen.

### 7.3 Collecting a support bundle

1. Note the time of the first symptom and the affected components.
2. Navigate to **System > Maintenance > Support Bundle**.
3. Select the node. For clusters, select every node involved, or run the collection on each node.
4. Select the time span to include. Choose a span that starts before the first symptom.
5. Select the categories: signaling, registration, system, health, backup, audit, and security.
6. Select **Collect**.
7. Download the bundle when complete and record its name in the case notes.

Command line, run on each node:

```
ocmctl support collect
ocmctl cluster status > cluster-status.txt
ocmctl health show > health.txt
```

### 7.4 Raising verbosity for a reproduction

If the problem can be reproduced, raise logging verbosity for the specific category before reproducing it, and restore the normal level afterward. See OCM-4.2-Administration-Guide, Chapter 10.

**Warning:** Support bundles can contain configuration details and identifiers. Transmit them only through the channels that Technical Support provides.

### 7.5 What to include in a case

- The document identifiers and release you are running (from **System > About**).
- Your site baseline reference.
- The time of the first symptom and what changed beforehand.
- The support bundle from each node involved.
- Output of cluster status and health.
- The list of any bulletins you have reviewed.

## 8. Maintenance Records and Baselines

### 8.1 Maintenance record

For every activity, record the date, the operator, the nodes affected, the pre-change state, the steps taken, the verification results, and any deviation from the procedure.

### 8.2 Updating the site baseline

After any change that alters configuration, software, or certificates, update the site baseline. The baseline should capture:

| Baseline item | Source |
|---|---|
| Installed OCM release | **System > About** |
| Health-check interval | **System > Health > Settings** (default 30 seconds) |
| Listener ports in use | **Signaling > SIP > Listeners** (defaults 5092 and 5481) |
| Management interface port | **System > Network** (default 7419) |
| Certificates and expiry state | **Security > Certificates** |
| Cluster membership | **System > Cluster > Status** |
| Backup schedule and destination | **System > Backups** |

### 8.3 Periodic maintenance checklist

- Review health and trends.
- Verify the most recent backup and test a restore in a non-production environment periodically.
- Review certificate expiry status.
- Review the approved release list and bulletins.
- Confirm cluster synchronization.
- Review administrator accounts and remove those no longer needed.
- Confirm that log forwarding still reaches the central collector.

## 9. Related Documents

| Document | Subject |
|---|---|
| OCM-4.2-Administration-Guide | Configuration and administration |
| OCM-4.2-Installation-Guide | Installation, network requirements, validation |
| OCM-4.1-Administration-Guide | Archived guide for OCM 4.1 |
| GX500-4.2-Administration-Guide | Media gateway administration |
| EP9200-2.7-Administration-Guide | Endpoint behavior and settings |
| OMC-4.2-Administration-Guide | Management console administration |
