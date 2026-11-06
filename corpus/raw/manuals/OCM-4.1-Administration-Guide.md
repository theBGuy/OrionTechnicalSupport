---
document_id: OCM-4.1-Administration-Guide
title: Orion Call Manager (OCM) 4.1 Administration Guide
document_type: archived_manual
product: OCM
applicable_versions: ["4.1"]
revision: "4"
effective_date: 2025-03-15
status: archived
superseded_by: null
authority_level: 20
site_scope: COMMON
---

> **ARCHIVED** — this guide applies to OCM 4.1 only. For OCM 4.2.x see OCM-4.2-Administration-Guide.

# Orion Call Manager (OCM) 4.1 Administration Guide

This guide describes the configuration and administration of Orion Call Manager (OCM) 4.1, the central call-control platform of the Orion Communications Platform. It is retained for sites that continue to run OCM 4.1. It is accurate for that release and should not be used for OCM 4.2 or later; the capabilities differ, most notably in clustering and endpoint registration (see Chapter 5).

**Note:** Consult the Technical Support Bulletins (TSBs) applicable to your installed release before making production changes. This guide states defaults and standard procedures only.

## 1. Overview

### 1.1 What OCM 4.1 does

OCM 4.1 is the call-control platform for an Orion deployment. It:

- Receives, authenticates, and routes SIP signaling.
- Maintains endpoint registration through the Orion Registration Service.
- Applies dial plans and routing policy.
- Coordinates with the Orion GX500 media gateway.
- Exposes a management interface for administration, including the Orion Management Console (OMC).
- Writes logs and health data for operations.

**Note:** OMC is the management console. It is not the call-control service. Call control is performed by OCM.

### 1.2 Principal components

| Component | Role |
|---|---|
| OCM core | Call processing and routing |
| Orion Registration Service | Records endpoint registrations on the node that accepts them |
| Orion Backup Service | Scheduled and on-demand backup |
| Management interface | Administrative interface on port 7419 |
| SIP signaling listeners | Ports 5092 and 5481 |
| Health monitor | Periodic checks; default interval 30 seconds |

### 1.3 What is different from later releases

OCM 4.1 supports 2-node active/standby clustering only. It does not provide cluster-aware endpoint registration. Larger clusters and cluster-aware endpoint registration were introduced in OCM 4.2 and are documented in OCM-4.2-Administration-Guide. Do not apply 4.2 cluster procedures to a 4.1 system.

## 2. Prerequisites for Administration

Before you perform the procedures in this guide, confirm:

- You have an administrator account on the OCM node.
- You can reach the management interface on port 7419 from your administration workstation.
- You have the site baseline for the installation, with the approved settings.
- A current backup exists, taken with the Orion Backup Service.
- For two-node systems, you know which node is currently active and which is standby.

**Warning:** Several configuration changes restart signaling listeners and drop in-progress call setup. Make such changes in a maintenance window.

### 2.1 Administration interfaces

| Interface | Use | Access |
|---|---|---|
| OCM web administration | Configuration, status, dial plans | Browser to the management interface on port 7419 |
| `ocmctl` command-line tool | Service control and scripted tasks | Local console or secure shell |
| OMC | Monitoring and configuration across Orion products | Connects to the management interface |

## 3. SIP Signaling Configuration

### 3.1 Default ports

| Purpose | Default port |
|---|---|
| SIP signaling (default) | 5092 |
| Secure SIP signaling | 5481 |
| Management interface | 7419 |

Devices provisioned with default settings use port 5092 for SIP signaling. Where a security profile enforces transport security, signaling uses the secure SIP port, 5481.

**Warning:** Do not expose port 7419 to untrusted networks. Limit it to administration subnets and to OMC.

### 3.2 Viewing listeners

1. Navigate to **Signaling > SIP > Listeners**.
2. Review each listener, its bind address, port, and security profile.
3. Confirm that the default listener uses port 5092 and the secure listener uses port 5481.

Command line:

```
ocmctl sip listeners
```

### 3.3 Changing a listener port

1. Record the current configuration in your change record.
2. Take an on-demand backup.
3. Navigate to **Signaling > SIP > Listeners** and select the listener.
4. Enter the new port and select **Validate**.
5. Update firewall rules to permit the new port.
6. Select **Apply**. The listener restarts and in-progress call setup on it is dropped.
7. Update endpoint and gateway provisioning to use the new port.
8. Confirm that endpoints re-register.

**Warning:** Changing the listener port without updating provisioning causes endpoints to lose registration.

### 3.4 Gateway and trunk peers

Peers are configured under **Signaling > Peers**.

1. Select **Add Peer**.
2. Choose trunk or media gateway.
3. Enter the address and signaling port.
4. Select a security profile.
5. Select **Test Connection**.
6. Select **Save**.

For the gateway-side steps, see the administration guide for the GX500 release you run.

## 4. Endpoint Registration

### 4.1 How registration works in OCM 4.1

When an EP9200 endpoint starts, it discovers OCM using DHCP option 188, registers, authenticates, and receives configuration. In OCM 4.1 the Orion Registration Service records the registration on the node that accepted it.

OCM 4.1 has no cluster-aware endpoint registration. Registration records are not shared across nodes as live, cluster-wide state. The details of how endpoints discover and retry are endpoint settings and are documented in the EP9200 administration documentation for the endpoint release you run.

### 4.2 Registration behavior with two nodes

In a two-node deployment, the active node serves registrations and calls while the standby node is ready to take over. Because 4.1 has no cluster-aware endpoint registration, endpoints re-register after a failover rather than being carried over by shared registration state. Expect a period after failover during which endpoints renew their registrations to the node that has become active.

| Aspect | OCM 4.1 behavior |
|---|---|
| Registration records | Held by the Orion Registration Service on the node that accepted them |
| Cluster-aware endpoint registration | Not available |
| After failover | Endpoints re-register to the node that is now active |
| Administrative view | Registrations are viewed on the active node |

### 4.3 Viewing registered endpoints

1. Navigate to **Endpoints > Registrations** on the active node.
2. Filter by extension, model, or status.
3. Select an endpoint to see its details and the time of its last renewal.

Command line:

```
ocmctl registrations list
```

### 4.4 Registration policy

Under **Endpoints > Registration Policy** you can:

| Option | Effect |
|---|---|
| Registration authentication | Requires endpoints to authenticate; recommended |
| Auto-provisioning | Allows first-contact configuration |
| Approved model list | Restricts which models can register |

### 4.5 Restarting the Orion Registration Service

Restarting forces endpoints to renew their registrations. Do this only when a documented procedure or Technical Support instructs you to, and in a maintenance window.

1. Collect logs from the node.
2. Navigate to **System > Services**, select the **Orion Registration Service**, and select **Restart**.
3. Wait for the service to return to running.
4. Confirm that endpoints re-register.

Command line:

```
ocmctl service restart registration
```

## 5. Clustering in OCM 4.1

### 5.1 The 2-node active/standby model

OCM 4.1 supports 2-node active/standby clustering only. A 4.1 cluster has exactly two nodes: one active and one standby. The active node processes signaling and registrations. The standby node holds a synchronized copy of configuration and takes over when the active node becomes unavailable.

| Capability | OCM 4.1 |
|---|---|
| Cluster nodes | 2-node active/standby only |
| Larger clusters | Not supported |
| Cluster-aware endpoint registration | Not available |
| Configuration synchronization | From active to standby |

**Note:** Clusters of more than two nodes, and cluster-aware endpoint registration, are features of OCM 4.2 and are not available in OCM 4.1. If your plans require them, see OCM-4.2-Administration-Guide and OCM-4.2-Installation-Guide for the 4.2 documentation.

### 5.2 Viewing cluster status

1. Navigate to **System > Cluster > Status**.
2. Confirm which node is active, which is standby, and that the standby reports synchronized.

Command line:

```
ocmctl cluster status
```

### 5.3 Forming a two-node pair

1. Install OCM 4.1 on both servers. Both must run the same release.
2. Configure the first node completely, including licensing, certificates, listeners, and dial plans.
3. On the first node, navigate to **System > Cluster > Add Standby** and select **Generate Join Token**.
4. On the second server, run:

   ```
   ocmctl cluster join --active <active-address> --token <join-token>
   ```

5. Wait until **System > Cluster > Status** reports the standby as synchronized.
6. Run a controlled switchover test (see 5.4).

### 5.4 Controlled switchover

1. Confirm that the standby is synchronized.
2. Take an on-demand backup.
3. Navigate to **System > Cluster > Switchover** and confirm.
4. The standby becomes active and the former active node becomes standby.
5. Confirm that endpoints re-register to the newly active node and that test calls succeed.
6. Record the result.

**Warning:** A switchover interrupts call setup and requires endpoints to re-register. Perform it in a maintenance window unless the situation is an actual failure.

### 5.5 Failure behavior

If the active node fails, the standby takes over. Because there is no cluster-aware endpoint registration in 4.1, endpoints renew their registrations with the node that has become active. When the failed node returns, it rejoins as the standby and synchronizes.

If the connection between the two nodes is lost while both remain operating, follow your site recovery procedure to confirm which node is active before restoring connectivity. Do not allow both nodes to operate as active.

## 6. Health Monitoring

### 6.1 The health monitor

OCM 4.1 runs a health monitor on each node. It checks core services, the Orion Registration Service, the Orion Backup Service, storage, certificate validity, and, in a pair, the status of the peer node.

### 6.2 Default health-check interval

The default health-check interval is 30 seconds.

| Setting | Default |
|---|---|
| Health-check interval | 30 seconds |

**Note:** Keep the interval the same on both nodes of a pair.

### 6.3 Viewing health

1. Navigate to **System > Health > Overview**.
2. Review the state of each component.
3. Select a component for its recent history and the last failure reason.

Command line:

```
ocmctl health show
```

### 6.4 Changing the interval

Most sites keep the default of 30 seconds. If your site baseline requires a different value:

1. Record the current value.
2. Navigate to **System > Health > Settings**.
3. Enter the new interval and select **Validate**.
4. Select **Apply**; call processing is not restarted.
5. Repeat on the standby node, or confirm that the setting has synchronized.
6. Update the site baseline.

**Warning:** A shorter interval increases monitoring load; a longer one delays failure detection. Change it only for a documented reason.

## 7. Users and Dial Plans

### 7.1 Administrator roles

| Role | Capabilities |
|---|---|
| Administrator | Full configuration and service control |
| Operator | Status and call-control actions |
| Read-only | Status views only |

To add an administrator:

1. Navigate to **System > Users > Add User**.
2. Enter the name and select the role.
3. Choose the authentication method.
4. Select **Save**.

Use individual accounts so that the audit log identifies who made each change.

### 7.2 Subscribers

1. Navigate to **Users > Subscribers > Add Subscriber**.
2. Enter the extension, display name, and class of service.
3. Assign an endpoint configuration profile.
4. Select **Save**.

### 7.3 Dial plans

Dial-plan rules are evaluated in order; the first match decides routing.

1. Navigate to **Routing > Dial Plans** and select the plan.
2. Select **Add Rule**, enter the pattern, optional transformation, and route target.
3. Set class-of-service restrictions.
4. Use **Test Rule** with a sample string and caller class.
5. Position the rule so that specific patterns precede general ones.
6. Select **Save**, then **Activate Plan**.

**Warning:** Activation affects new calls immediately. Keep a copy of the previous plan.

Verify emergency routing after every dial-plan or trunk change, following your site policy.

## 8. Security Profiles

### 8.1 Purpose

A security profile is a named set of transport and authentication settings applied to listeners, peers, and endpoint groups. It controls whether TLS is required for signaling, which certificate OCM presents, and whether peer certificates are validated.

### 8.2 Secure SIP

| Item | Value |
|---|---|
| Plain SIP signaling | Port 5092 |
| Secure SIP signaling | Port 5481 |

### 8.3 Creating a profile for secure SIP

1. Navigate to **Security > Profiles > Add Profile**.
2. Name the profile.
3. Set **Transport security** to **Required**.
4. Select the server certificate.
5. Choose whether to require peer certificates.
6. Select **Save**.
7. Assign the profile to the secure listener on port 5481 and to the relevant peers.
8. Apply. Listeners restart.

**Warning:** A TLS-required profile disconnects devices still using plain signaling. Stage changes by group.

### 8.4 Certificates

1. Navigate to **Security > Certificates**.
2. Select **Generate Signing Request** or **Import**.
3. Import the signed certificate and the issuing chain.
4. Assign the certificate to the profile.

Track certificate expiry in your site baseline. Renew certificates before they expire, and keep the old certificate in place until the new one is verified.

### 8.5 Protecting the management interface

- Limit access to port 7419 to administration subnets and OMC.
- Use individual accounts with minimum roles.
- Enable registration authentication.

## 9. Backup and Logging

### 9.1 Backup

The Orion Backup Service takes scheduled and on-demand backups of configuration and data.

1. Navigate to **System > Backups > Destination** and set an off-node destination.
2. Navigate to **System > Backups > Schedule** to define the schedule per site policy.
3. For an on-demand backup, use **System > Backups > Run Now**.
4. Verify backups with **Verify**.

Command line:

```
ocmctl backup run --label <label>
ocmctl backup list
```

To restore, select a backup under **System > Backups**, confirm the components to be replaced, and select **Restore**. Restores interrupt call processing, so perform them in a maintenance window. In a two-node pair, restore on the active node and let the standby resynchronize.

### 9.2 Logs

| Log | Contents |
|---|---|
| Signaling log | SIP message flow and listener events |
| Registration log | Events from the Orion Registration Service |
| System log | Service and cluster events |
| Health log | Health check results |
| Audit log | Administrator actions |
| Security log | Authentication and certificate events |

Set verbosity under **System > Logs > Settings**. Return to the normal level after any investigation, because diagnostic logging is voluminous.

To collect logs for Technical Support, run `ocmctl support collect` on each node and include the output of `ocmctl cluster status` and `ocmctl health show`.

## 10. Quick Reference

| Item | OCM 4.1 value |
|---|---|
| SIP signaling port | 5092 |
| Secure SIP signaling port | 5481 |
| Management interface port | 7419 |
| Health-check interval | 30 seconds |
| Clustering | 2-node active/standby only |
| Cluster-aware endpoint registration | Not available |
| Registration service | Orion Registration Service |
| Backup service | Orion Backup Service |
| Endpoint discovery (EP9200) | DHCP option 188 |

## 11. Related Documents

| Document | Subject |
|---|---|
| OCM-4.2-Administration-Guide | Current administration guide for OCM 4.2 |
| OCM-4.2-Installation-Guide | Installation guide for OCM 4.2 |
| OCM-4.2-Maintenance-Guide | Maintenance guide for OCM 4.2 |
| EP9200-2.7-Administration-Guide | Endpoint discovery and registration behavior |
| OMC-4.2-Administration-Guide | Management console administration |

This guide is archived and applies to OCM 4.1 only. Do not use it to administer OCM 4.2.
