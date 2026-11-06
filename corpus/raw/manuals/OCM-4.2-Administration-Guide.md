---
document_id: OCM-4.2-Administration-Guide
title: Orion Call Manager (OCM) 4.2 Administration Guide
document_type: current_product_manual
product: OCM
applicable_versions: ["4.2", "4.2.3", "4.2.4"]
revision: "3"
effective_date: 2026-05-01
status: current
superseded_by: null
authority_level: 80
site_scope: COMMON
---

# Orion Call Manager (OCM) 4.2 Administration Guide

This guide describes how to configure, operate, and administer Orion Call Manager (OCM) 4.2. OCM is the central call-control platform of the Orion Communications Platform. It processes SIP signaling, maintains endpoint registrations, applies dial-plan and routing policy, and coordinates with the Orion GX500 media gateway and Orion EP9200 desk endpoints.

Installation procedures are in OCM-4.2-Installation-Guide. Routine maintenance, backup, patching, and certificate renewal are in OCM-4.2-Maintenance-Guide. For sites still running OCM 4.1, see OCM-4.1-Administration-Guide, which is archived and applies to 4.1 only.

**Note:** Always consult the current Technical Support Bulletins (TSBs) and the release notes for your installed OCM release before making production changes. Manuals state defaults and standard procedures; bulletins and release notes carry release-specific advisories.

## 1. Overview and Architecture

### 1.1 What OCM does

OCM is the single point of call control for an Orion deployment. Its responsibilities are:

- Receiving, authenticating, and routing SIP signaling from endpoints, gateways, and trunks.
- Maintaining the registration state of every endpoint through the Orion Registration Service.
- Applying dial plans, class-of-service rules, and call-routing policy.
- Directing the Orion GX500 media gateway to anchor media where required.
- Exposing a management interface for administrative tools, including the Orion Management Console (OMC).
- Producing logs, audit records, and health data that operations teams use to monitor the system.

**Note:** The Orion Management Console (OMC) is the administrative and monitoring interface. OMC is not a call-control service. All call control, registration, and routing decisions are made by OCM. If a call is not being routed, investigate OCM, not OMC.

### 1.2 Principal components

| Component | Role | Notes |
|---|---|---|
| OCM core | Call processing, routing, policy | Runs on every cluster node |
| Orion Registration Service | Maintains endpoint registration records | Cluster-aware in 4.2 |
| Orion Backup Service | Scheduled and on-demand configuration and data backup | See OCM-4.2-Maintenance-Guide |
| Management interface | Administrative API and CLI endpoint | Listens on port 7419 |
| SIP signaling listeners | Plain and secure SIP | Ports 5092 and 5481 |
| Health monitor | Periodic self-check of services and dependencies | Default interval is 30 seconds |

### 1.3 Deployment topologies

OCM 4.2 supports two deployment topologies:

1. **Single node.** One OCM server provides all services. This is appropriate for small sites or labs where an outage of the single server is acceptable.
2. **Cluster.** Multiple OCM nodes operate together and share registration and configuration state. OCM 4.2 supports clusters of up to 4 nodes.

Clustering is described in detail in Chapter 6. Cluster-aware endpoint registration is new in OCM 4.2; earlier releases supported only a two-node active/standby arrangement.

### 1.4 How OCM relates to other Orion products

- **GX500 media gateway.** Connects endpoint media and external interfaces to OCM. The GX500 is administered separately; see GX500-4.2-Administration-Guide.
- **EP9200 desk endpoint.** Registers to OCM. EP9200 endpoints locate OCM using DHCP option 188 at startup; the discovery process and endpoint-side settings are covered in EP9200-2.7-Administration-Guide.
- **OMC.** Provides a console for monitoring and configuring Orion products, including OCM. See OMC-4.2-Administration-Guide.

## 2. Prerequisites for Administration

Before performing the procedures in this guide, confirm the following.

- You have an administrator account on the OCM node with the role needed for the task. Configuration changes require an administrator role; read-only operators can view status only.
- You can reach the OCM management interface on port 7419 from your administration workstation. See Chapter 4 and OCM-4.2-Installation-Guide for the network rules involved.
- You have the site baseline document for your installation, which records the settings that were approved at commissioning, including the health-check interval and the TLS certificates in use.
- A recent backup exists. Take an on-demand backup with the Orion Backup Service before any significant configuration change (see OCM-4.2-Maintenance-Guide).
- For cluster changes, you have identified which node currently holds the primary role and you are connected to the correct node.

**Warning:** Do not make configuration changes during active call-handling hours unless the change is explicitly classified as non-disruptive in this guide. Several settings, including SIP listener changes and security profile changes, restart signaling listeners and drop in-progress call setup.

### 2.1 Administration interfaces

You can administer OCM through any of the following.

| Interface | Use | Access |
|---|---|---|
| OCM web administration | Day-to-day configuration, status, dial plans | Browser to the management interface on port 7419 |
| `ocmctl` command-line tool | Scripted tasks, recovery, service control | Local console or secure shell to the node |
| OMC | Fleet-level monitoring and configuration across Orion products | Via the OMC console; OMC connects to the OCM management interface |

The procedures below show web administration menu paths first and the equivalent `ocmctl` command where one exists.

## 3. Licensing

OCM is licensed per deployment. The license file determines which features are enabled and the capacity that the system will accept.

### 3.1 Viewing license status

1. Sign in to the OCM web administration interface.
2. Navigate to **System > Licensing > Overview**.
3. Review the license holder, the enabled feature set, and the license state.

From the command line:

```
ocmctl license status
```

### 3.2 Installing or replacing a license file

1. Obtain the license file from your Orion account representative. Store it on your administration workstation.
2. Navigate to **System > Licensing > Install License**.
3. Select **Browse**, choose the license file, and select **Upload**.
4. Review the displayed feature summary and confirm that it matches your entitlement.
5. Select **Apply**. The license is applied without restarting call processing.
6. In a cluster, repeat the process only if the console reports that the license has not propagated. Licensing information is normally shared across cluster nodes automatically.

**Note:** If a license file does not match the platform identity of the node, the upload is rejected with a license-mismatch message. Contact your account representative rather than editing the file.

### 3.3 License alarms

OCM raises a license alarm when the installed license is nearing its limits or has lapsed. Alarms appear on the **System > Alarms** page and are exported to OMC. Treat a lapsed-license alarm as urgent, because restricted features may stop accepting new sessions.

## 4. SIP Signaling Configuration

### 4.1 Default ports

OCM listens for SIP signaling on dedicated ports. The management interface listens on its own port, separate from call signaling.

| Purpose | Default port |
|---|---|
| SIP signaling (default) | 5092 |
| Secure SIP signaling | 5481 |
| Management interface | 7419 |

Endpoints, gateways, and trunks that are provisioned with default settings use port 5092 for SIP signaling. When a security profile enforces transport security, signaling uses the secure SIP port, 5481.

**Warning:** Port 7419 carries administrative traffic. Do not expose the management interface to untrusted networks. Restrict it to administration subnets and to OMC.

### 4.2 Viewing the current listener configuration

1. Navigate to **Signaling > SIP > Listeners**.
2. The table shows each listener, its bind address, its port, and its security profile.
3. Confirm that the default listener is bound to port 5092 and that the secure listener is bound to port 5481.

Command line:

```
ocmctl sip listeners
```

### 4.3 Changing a listener port

Most sites use the default ports. If your network design requires a different port, plan the change carefully because every device that registers to OCM must be told about it.

1. Record the current listener configuration in your change record.
2. Take an on-demand backup with the Orion Backup Service.
3. Navigate to **Signaling > SIP > Listeners** and select the listener to change.
4. Enter the new port number, which must be consistent with your site firewall rules, and select **Validate**. OCM checks that the port is not already in use on the node.
5. Update firewall rules to permit the new port before applying the change.
6. Select **Apply**. The listener restarts, and in-progress call setup on that listener is dropped.
7. Update the provisioning for endpoints and gateways so that they use the new port.
8. Confirm that endpoints re-register (see Chapter 5).

**Warning:** Changing the SIP listener port without updating endpoint provisioning causes endpoints to lose registration. Perform the change in a maintenance window.

### 4.4 Trunks and gateway peers

SIP trunks and gateway peers are configured under **Signaling > Peers**. For each peer you define the address, the signaling port, the security profile, and the routing role. Gateway peers for the GX500 are normally created during gateway commissioning; see GX500-4.2-Administration-Guide for the gateway-side steps.

When you add a peer:

1. Navigate to **Signaling > Peers > Add Peer**.
2. Select the peer type (trunk or media gateway).
3. Enter the peer address and signaling port.
4. Select a security profile. Peers that must use TLS are assigned a profile that enforces secure SIP on port 5481.
5. Select **Test Connection**. OCM sends a signaling probe and reports success or the failure reason.
6. Select **Save**.

## 5. Endpoint Registration

### 5.1 How registration works

When an EP9200 endpoint starts, it discovers OCM, sends a registration request, authenticates, and receives its configuration. The Orion Registration Service records the endpoint, tracks its current state, and refreshes it as the endpoint renews registration.

EP9200 endpoints discover OCM using DHCP option 188. Your DHCP server must supply this option so that endpoints can find OCM at startup. The endpoint-side behavior, including fallback discovery and retry behavior, is documented in EP9200-2.7-Administration-Guide. Do not configure endpoint retry behavior from OCM; those are endpoint settings.

### 5.2 Cluster-aware endpoint registration

Cluster-aware endpoint registration is new in OCM 4.2. In a clustered deployment, the Orion Registration Service shares registration records across the nodes of the cluster. An endpoint that registers through one node is known to all nodes, so that:

- Calls to that endpoint can be routed correctly regardless of which node receives the call.
- If the node that accepted the registration becomes unavailable, the endpoint can continue to be served by another node without waiting for a full new registration cycle.
- Administrators see one consolidated registration view instead of one view per node.

**Note:** Cluster-aware endpoint registration is a feature of OCM 4.2. It was not available in OCM 4.1, which supported only two-node active/standby clustering. See OCM-4.1-Administration-Guide for how 4.1 differs.

### 5.3 Viewing registered endpoints

1. Navigate to **Endpoints > Registrations**.
2. Use the filter bar to narrow by extension, model, status, or registering node.
3. Select an endpoint to see its registration details, including the node that accepted it, the time of the last renewal, and its configuration profile.

Command line:

```
ocmctl registrations list
ocmctl registrations show <endpoint-id>
```

### 5.4 Registration policy

Registration behavior is controlled under **Endpoints > Registration Policy**. The options include:

| Option | Effect |
|---|---|
| Registration authentication | Requires endpoints to authenticate; recommended for all sites |
| Auto-provisioning | Allows a new endpoint to receive a configuration profile on first contact |
| Approved model list | Restricts registration to specific endpoint models |
| Cluster registration sharing | Enables cluster-aware registration across nodes (cluster deployments) |

Cluster registration sharing is enabled by default when you form a cluster in 4.2. Do not disable it on a node without planning, because endpoints registered through that node will no longer be visible to the rest of the cluster.

### 5.5 Restarting the Orion Registration Service

Restarting the Orion Registration Service forces endpoints to renew their registrations. Do this only when directed by a documented procedure or by Technical Support. The procedure is in OCM-4.2-Maintenance-Guide, chapter on service restart procedures.

**Warning:** Restarting the Orion Registration Service on a production node causes a registration surge as endpoints renew. Perform restarts in a maintenance window unless Technical Support directs otherwise.

### 5.6 Removing or re-provisioning an endpoint

1. Navigate to **Endpoints > Registrations** and select the endpoint.
2. Select **Deregister** to remove the active registration.
3. To re-provision, select **Reset Configuration**, then power-cycle the endpoint or let it renew.
4. Confirm that the endpoint appears again with the expected configuration profile.

## 6. Clustering

### 6.1 Cluster capabilities in OCM 4.2

OCM 4.2 supports clusters of up to 4 nodes. Clusters provide redundancy for call control and registration: when a node fails or is taken out of service, the remaining nodes continue to process calls and serve registered endpoints.

| Capability | OCM 4.2 |
|---|---|
| Maximum cluster size | Up to 4 nodes |
| Cluster-aware endpoint registration | Yes |
| Shared configuration | Yes |
| Single administrative view | Yes |

### 6.2 Cluster roles

Every cluster has a primary node that coordinates configuration changes. Other nodes act as members. Any member can accept SIP signaling and registrations, but configuration changes are committed through the primary. If the primary becomes unavailable, the remaining nodes elect a new primary.

### 6.3 Viewing cluster status

1. Navigate to **System > Cluster > Status**.
2. The page lists each node, its role, its health state, and its synchronization state.

Command line:

```
ocmctl cluster status
```

### 6.4 Adding a node to a cluster

Cluster installation is covered in OCM-4.2-Installation-Guide. To add a node to an existing cluster you must first install the OCM software on the new server at the same release as the cluster.

1. Confirm that the cluster has fewer than the maximum of 4 nodes.
2. Install OCM on the new server using the procedure in OCM-4.2-Installation-Guide and stop after the base installation; do not configure it as a standalone system.
3. On the primary node, navigate to **System > Cluster > Add Node**.
4. Enter the new node address and select **Generate Join Token**.
5. On the new node, run:

   ```
   ocmctl cluster join --primary <primary-address> --token <join-token>
   ```

6. Return to **System > Cluster > Status** on the primary node and wait for the new node to show a synchronized state.
7. Verify that cluster-aware endpoint registration is active on the new node by checking that existing registrations are visible in **Endpoints > Registrations**.

**Note:** All nodes in a cluster must run the same OCM release. Do not mix releases except transiently during a controlled update; see the patching workflow in OCM-4.2-Maintenance-Guide.

### 6.5 Removing a node from a cluster

1. On the primary node, navigate to **System > Cluster > Nodes** and select the node.
2. Select **Drain**. The node stops accepting new registrations and calls, and existing registrations are transferred to other nodes.
3. When the node shows as drained, select **Remove from Cluster**.
4. Confirm. The node returns to an unclustered state and can be shut down or re-purposed.

**Warning:** Do not remove a node that is the only synchronized member holding current registration data. Check the synchronization state of all nodes first.

### 6.6 Failure behavior

If a member node fails, the cluster continues to operate on the remaining nodes. Endpoints that were registered through the failed node are served by other nodes through cluster-aware registration. If the primary node fails, a new primary is elected; configuration changes are unavailable during the election and resume afterward.

If connectivity between cluster nodes is lost, nodes that cannot reach a majority of the cluster stop accepting configuration changes to prevent divergent state. Restore inter-node connectivity before attempting administrative changes. Cluster health events appear in the alarm list and in the log files described in Chapter 10.

## 7. Health Monitoring

### 7.1 The health monitor

OCM runs a health monitor on every node. It periodically checks core services, the Orion Registration Service, the Orion Backup Service, storage, certificate validity, and cluster connectivity. Each check yields a state of healthy, degraded, or failed, and the results are available in the web interface, the command line, and OMC.

### 7.2 Default health-check interval

The default health-check interval is 30 seconds. Unless your site baseline records a different approved value, every node runs its health checks every 30 seconds.

| Setting | Default |
|---|---|
| Health-check interval | 30 seconds |

**Note:** Keep the health-check interval consistent across all nodes of a cluster. Inconsistent intervals make health comparisons between nodes difficult to interpret.

### 7.3 Viewing health status

1. Navigate to **System > Health > Overview**.
2. Review the state of each monitored component.
3. Select a component to see its recent check history and the most recent failure reason, if any.

Command line:

```
ocmctl health show
ocmctl health history --component <name>
```

### 7.4 Changing the health-check interval

Most sites should retain the default of 30 seconds. If your site baseline requires a different interval, follow this procedure.

1. Record the current value, which should match the default of 30 seconds unless your baseline says otherwise.
2. Navigate to **System > Health > Settings**.
3. Enter the new interval in the **Health-check interval** field.
4. Select **Validate**. OCM checks that the value is within the supported range for the installed release.
5. Select **Apply**. The change takes effect without restarting call processing.
6. In a cluster, confirm that the new value has propagated to every node on **System > Cluster > Status**.
7. Update your site baseline record.

**Warning:** Shortening the interval increases the load that the health monitor places on the system and on dependencies. Lengthening it delays detection of failures. Change it only with a documented reason.

### 7.5 Health alarms and thresholds

Each health component has an alarm configuration under **System > Health > Alarm Rules**. You can set how many consecutive failed checks are required before an alarm is raised and where the alarm is delivered. Alarm destinations include the OCM alarm list, OMC, and email or syslog targets configured under **System > Notifications**.

Use qualitative tuning: raise the required count of consecutive failures to reduce nuisance alarms on a link that is occasionally slow, and lower it where early warning matters more than noise.

### 7.6 Responding to a failed check

1. Open the failed component on **System > Health > Overview** and read the failure reason.
2. Check the related log file (see Chapter 10).
3. If the failed component is a service, consult the service restart procedures in OCM-4.2-Maintenance-Guide.
4. If the failure persists, collect logs as described in OCM-4.2-Maintenance-Guide and contact Technical Support, citing the component name and the time of the first failed check.

## 8. User Administration and Dial Plans

### 8.1 Administrator accounts and roles

OCM separates administrative roles so that people hold only the access they need.

| Role | Capabilities |
|---|---|
| Administrator | Full configuration and service control |
| Operator | Status, registrations, and call-control actions such as deregistering an endpoint |
| Auditor | Read-only access to configuration and logs |
| Read-only | Status views only |

To create an administrator account:

1. Navigate to **System > Users > Add User**.
2. Enter the user name and display name.
3. Select the role.
4. Select the authentication method: local credentials, or an external directory if one has been integrated under **System > Users > Directory Integration**.
5. Select **Save**. For local accounts, the user is prompted to set a password at first sign-in.

**Note:** Use individual accounts for every administrator. Shared accounts defeat audit logging.

### 8.2 Subscriber and extension management

Subscribers (extension holders) are managed under **Users > Subscribers**.

1. Select **Add Subscriber**.
2. Enter the extension, display name, and class of service.
3. Assign an endpoint configuration profile.
4. Optionally associate the subscriber with a specific endpoint.
5. Select **Save**. The subscriber becomes available for registration.

Bulk import is available under **Users > Subscribers > Import**, which accepts a spreadsheet-style file. Validate the file with **Preview** before importing.

### 8.3 Dial plans

A dial plan defines how dialed digits are interpreted and routed. OCM evaluates dial-plan rules in order, and the first matching rule determines routing.

Dial-plan components:

- **Patterns** that match dialed digit strings.
- **Transformations** that add, remove, or replace digits before routing.
- **Route targets** such as a local subscriber, a trunk, or a gateway peer.
- **Class-of-service restrictions** that permit or deny a match based on the caller's class.

To create a dial-plan rule:

1. Navigate to **Routing > Dial Plans** and select the plan.
2. Select **Add Rule**.
3. Enter a pattern, optional transformation, and the route target.
4. Set the class-of-service restrictions.
5. Use **Test Rule** to enter a sample dialed string and a caller class. OCM shows which rule matches and the resulting routing decision.
6. Position the rule using the up and down controls. More specific patterns should precede more general ones.
7. Select **Save**, then **Activate Plan**.

**Warning:** Activating a dial plan takes effect immediately for new calls. Test every change with **Test Rule** and keep a copy of the previous plan so that you can revert quickly.

### 8.4 Emergency and special-purpose routes

Emergency-number routing must always have a valid route target. Verify emergency routes after every dial-plan change and after any change to trunks or gateway peers. Your site policy defines the numbers and test procedure; this guide does not prescribe them.

## 9. Security Profiles

### 9.1 What a security profile controls

A security profile is a named set of transport and authentication settings that you assign to listeners, peers, and endpoint groups. A profile controls:

- Whether signaling must use TLS.
- Which certificate OCM presents.
- Whether OCM requires and validates certificates from peers (mutual authentication).
- Whether endpoints must authenticate at registration.

### 9.2 Using TLS for secure SIP

Secure SIP signaling uses port 5481. To use it, a listener bound to port 5481 must be assigned a profile that enforces TLS, and the node must hold a valid certificate.

| Item | Value |
|---|---|
| Plain SIP signaling | Port 5092 |
| Secure SIP signaling | Port 5481 |

### 9.3 Creating a TLS security profile

1. Navigate to **Security > Profiles > Add Profile**.
2. Name the profile, for example `secure-sip-endpoints`.
3. Set **Transport security** to **Required**.
4. Select the server certificate under **Certificate**. If none is present, import one first (see 9.4).
5. Choose whether to require peer certificates (mutual authentication). Gateway and trunk peers commonly use mutual authentication; desk endpoints depend on your endpoint certificate strategy.
6. Select **Save**.
7. Assign the profile to the secure SIP listener at **Signaling > SIP > Listeners**, and to the endpoint groups and peers that must use it.
8. Apply. Signaling listeners restart.

**Warning:** Applying a TLS-required profile to a listener that endpoints are using in plain mode disconnects them until their provisioning is updated to use secure SIP on port 5481. Stage the change by group.

### 9.4 Certificate management

Certificates are managed under **Security > Certificates**.

1. Select **Generate Signing Request** to create a request for your certificate authority, or **Import** to load an existing certificate and private key.
2. After the authority returns the signed certificate, select **Import Signed Certificate** and associate it with the request.
3. Import the issuing chain so that OCM can present a complete chain to peers.
4. Assign the certificate to the relevant security profile.

Certificate renewal, including the cutover procedure that avoids signaling interruption, is in OCM-4.2-Maintenance-Guide. The health monitor reports certificate validity so that upcoming expiry appears in advance.

**Note:** The GX500 media gateway must be able to validate the OCM certificate chain if it uses secure SIP to OCM. Check GX500-4.2-Administration-Guide for gateway-side trust store steps.

### 9.5 Management interface protection

The management interface on port 7419 should be protected as follows.

- Limit source addresses to administration subnets and to OMC.
- Enforce authenticated sessions for all administrative access.
- Review the **Security > Admin Access** page for session settings.
- Use individual administrator accounts with the minimum role required.

### 9.6 Security hardening checklist

- Registration authentication is enabled.
- Plain SIP on port 5092 is limited to trusted segments, or disabled where all devices support secure SIP.
- Secure SIP on port 5481 is in use for trunk and gateway links that cross untrusted networks.
- Default accounts are renamed or disabled.
- Certificates are tracked for renewal.

## 10. Logging and Audit

### 10.1 Log categories

OCM writes several log categories. Each can be viewed in the web interface at **System > Logs**, or read from the node.

| Log | Contents |
|---|---|
| Signaling log | SIP message flow, call setup, listener events |
| Registration log | Registration, renewal, and deregistration events from the Orion Registration Service |
| System log | Service starts and stops, cluster events, licensing |
| Health log | Results of health checks and alarm transitions |
| Backup log | Orion Backup Service job history |
| Audit log | Administrator sign-ins, configuration changes, and service actions |
| Security log | Authentication failures, certificate events, profile changes |

### 10.2 Setting log verbosity

1. Navigate to **System > Logs > Settings**.
2. Select the category.
3. Set the level (for example informational, detailed, or diagnostic).
4. Select **Apply**.

**Warning:** Diagnostic-level logging produces large volumes and can affect performance. Enable it only for a specific investigation and return to the normal level afterwards.

### 10.3 Forwarding logs

To forward logs to a central collector:

1. Navigate to **System > Notifications > Syslog Targets**.
2. Select **Add Target**.
3. Enter the collector address and select the categories to forward.
4. Select **Test**, then **Save**.

### 10.4 Audit logging

The audit log records who changed what, and when. Retain audit records according to your organization's policy. If OMC is used for fleet auditing, OCM audit events are also visible in OMC; see OMC-4.2-Administration-Guide for the OMC-side retention settings.

### 10.5 Collecting logs for Technical Support

The full log-collection procedure is in OCM-4.2-Maintenance-Guide. In summary, use `ocmctl support collect` on each affected node, and include the cluster status output.

## 11. Administrative Quick Reference

### 11.1 Key defaults

| Item | Default |
|---|---|
| SIP signaling port | 5092 |
| Secure SIP signaling port | 5481 |
| Management interface port | 7419 |
| Health-check interval | 30 seconds |
| Maximum cluster size (4.2) | Up to 4 nodes |
| Endpoint discovery mechanism | DHCP option 188 (EP9200) |

### 11.2 Common `ocmctl` commands

| Command | Purpose |
|---|---|
| `ocmctl license status` | Show license state |
| `ocmctl sip listeners` | List SIP listeners |
| `ocmctl registrations list` | List registered endpoints |
| `ocmctl cluster status` | Show cluster nodes and roles |
| `ocmctl health show` | Show current health state |
| `ocmctl service status` | Show state of OCM services |
| `ocmctl support collect` | Gather logs for Technical Support |

### 11.3 Administrative do and do not

- Do take a backup before configuration changes.
- Do keep the health-check interval consistent across nodes.
- Do record every change in your site change log.
- Do not expose port 7419 to untrusted networks.
- Do not treat OMC as the call-control service; OCM is.
- Do not apply a TLS-required profile without preparing endpoints.

## 12. Related Documents

| Document | Subject |
|---|---|
| OCM-4.2-Installation-Guide | Prerequisites, firewall rules, single-node and cluster installation |
| OCM-4.2-Maintenance-Guide | Health checks, backup and restore, patching, certificate renewal, restarts, log collection |
| OCM-4.1-Administration-Guide | Archived administration guide for OCM 4.1 |
| GX500-4.2-Administration-Guide | Media gateway administration |
| EP9200-2.7-Administration-Guide | Endpoint discovery, registration behavior, and endpoint settings |
| OMC-4.2-Administration-Guide | Management console administration |

For release-specific advisories, consult the current Technical Support Bulletins and the release notes for your installed release.
