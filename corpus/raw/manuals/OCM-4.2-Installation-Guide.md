---
document_id: OCM-4.2-Installation-Guide
title: Orion Call Manager (OCM) 4.2 Installation Guide
document_type: current_product_manual
product: OCM
applicable_versions: ["4.2", "4.2.3", "4.2.4"]
revision: "2"
effective_date: 2026-02-10
status: current
superseded_by: null
authority_level: 80
site_scope: COMMON
---

# Orion Call Manager (OCM) 4.2 Installation Guide

This guide describes how to prepare for and install Orion Call Manager (OCM) 4.2, the central call-control platform of the Orion Communications Platform. It covers prerequisites, network and firewall requirements, single-node installation, cluster installation, and post-installation validation.

After installation, use OCM-4.2-Administration-Guide to configure the system and OCM-4.2-Maintenance-Guide for ongoing operations. This guide applies to OCM 4.2 and its maintenance releases. For OCM 4.1, see OCM-4.1-Administration-Guide, which is archived.

**Note:** Consult the current Technical Support Bulletins (TSBs) and the release notes for the release you are installing before you begin. Install only releases that appear on your organization's approved release list.

## 1. Installation Overview

### 1.1 What you will install

OCM consists of the core call-processing software, the Orion Registration Service, the Orion Backup Service, the health monitor, and the management interface. The installer places all of these on each node. Which services are active, and how nodes cooperate, depends on whether you create a single-node system or a cluster.

### 1.2 Choosing a deployment type

| Deployment | When to use | Resilience |
|---|---|---|
| Single node | Small sites, labs, and staging | None; a node outage stops call control |
| Cluster | Production sites that need call-control continuity | Survives the loss of a node; supports up to 4 nodes |

OCM 4.2 supports clusters of up to 4 nodes and introduces cluster-aware endpoint registration, in which the Orion Registration Service shares endpoint registration records across the cluster. These capabilities are not available in OCM 4.1.

### 1.3 Installation workflow

1. Plan the deployment and collect the required information (Chapter 2).
2. Prepare the network and firewall (Chapter 3).
3. Install the first node (Chapter 4).
4. For clusters, install and join the additional nodes (Chapter 5).
5. Validate the installation (Chapter 6).
6. Hand over to administration and maintenance.

## 2. Prerequisites

### 2.1 Planning information

Gather the following before you begin. Record the values in the site baseline document for the installation.

| Item | Purpose |
|---|---|
| Node host names and management addresses | Identification and administrative access |
| Signaling addresses | The addresses that endpoints and gateways use to reach OCM |
| DNS entries for each node and for the cluster name | Name resolution for administrators and peers |
| Time source details | Consistent time across nodes; essential for certificates and logs |
| Certificate plan | Which certificates secure the management interface and secure SIP |
| License file | Enables the purchased features |
| Backup destination | Off-node location for the Orion Backup Service |
| Approved release and package | The software to install |
| Administrator account plan | Initial administrator and role assignments |

**Note:** This guide does not prescribe addresses, VLANs, or sizing. Use the values from your site design and your site baseline.

### 2.2 Server requirements

Each OCM node requires a server that meets the platform requirements listed in the release notes for the release you are installing. Use identical specifications for all nodes of a cluster so that any node can take over the work of another. Confirm the following:

- Hardware or virtual platform matches the supported platform list.
- Storage is provisioned in accordance with your site design, including space for logs and local backup staging.
- Network interfaces are cabled and enabled for the traffic classes you plan to separate.
- The server clock is synchronized to your time source.

### 2.3 Software and access prerequisites

- The OCM 4.2 installation package from the official distribution source, with its integrity verified as instructed with the package.
- A valid license file (see OCM-4.2-Administration-Guide, Chapter 3).
- Administrative access to the server console or secure shell.
- Authority to change firewall rules between the OCM nodes, endpoints, gateways, and administration networks.
- A DHCP server that you can configure to supply DHCP option 188 for EP9200 endpoint discovery, or an alternative that you have planned with the EP9200 documentation.

### 2.4 Dependent products

OCM works with other Orion products. Before you install, confirm compatibility in the release notes of each product.

| Product | Relationship to OCM | Reference |
|---|---|---|
| GX500 media gateway | Connects endpoint media and external interfaces to OCM | GX500-4.2-Administration-Guide |
| EP9200 desk endpoint | Registers to OCM | EP9200-2.7-Administration-Guide |
| OMC | Management console that monitors and administers Orion products | OMC-4.2-Administration-Guide |

**Note:** OMC is a management and monitoring interface. It is not part of call control. OCM must be installed and running for calls to be processed whether or not OMC is deployed.

### 2.5 Pre-installation checklist

- [ ] Site baseline started and planning values recorded.
- [ ] Servers racked or provisioned, clocks synchronized.
- [ ] Network interfaces configured and reachable from the administration network.
- [ ] Firewall rules prepared for the ports in Chapter 3.
- [ ] DNS entries created.
- [ ] Installation package and license file staged.
- [ ] Certificates requested or available.
- [ ] Backup destination reachable.
- [ ] Approved release confirmed on the approved release list.

## 3. Network and Firewall Requirements

### 3.1 Ports used by OCM

OCM uses three ports for its principal traffic. All three have defaults that apply unless you change them in configuration.

| Port | Purpose | Typical sources |
|---|---|---|
| 5092 | Default SIP signaling | Endpoints, gateway peers, trunk peers |
| 5481 | Secure SIP signaling | Endpoints, gateway peers, trunk peers that use secure SIP |
| 7419 | Management interface | Administration workstations, OMC |

### 3.2 Firewall rule guidance

Create rules that permit only the traffic needed for each class of device.

| Rule | Source | Destination | Port |
|---|---|---|---|
| Endpoint signaling | Endpoint networks | OCM signaling addresses | 5092 |
| Endpoint secure signaling | Endpoint networks | OCM signaling addresses | 5481 |
| Gateway and trunk signaling | Gateway and trunk peers | OCM signaling addresses | 5092 and 5481 as used |
| Administration | Administration networks and OMC | OCM management addresses | 7419 |
| Inter-node (cluster) | Each OCM node | Every other OCM node | Cluster communication, as listed in the release notes |

**Warning:** Do not expose port 7419 to untrusted networks. It carries administrative traffic and must be restricted to administration subnets and to OMC.

**Note:** Cluster nodes also exchange synchronization traffic with each other. The platform release notes list the inter-node communication requirements. Permit them between all nodes, and keep nodes on a network path with reliable, low-latency connectivity.

### 3.3 Other network requirements

- **DHCP.** EP9200 endpoints discover OCM through DHCP option 188. Configure the option on the DHCP scopes that serve endpoint networks. The details of the endpoint side, including fallback discovery, are in EP9200-2.7-Administration-Guide.
- **Media.** Media flows are anchored on the GX500 media gateway where required. Allow the media ranges recommended in GX500-4.2-Administration-Guide between endpoints and gateways.
- **DNS.** Provide forward and reverse resolution for each node.
- **Time.** Provide a reachable time source for each node.
- **Management network.** Where policy requires it, place the management interface on a separate network from signaling.

### 3.4 Verifying the network before installation

1. From the administration network, confirm that each server's management address is reachable.
2. From a representative endpoint network, confirm the route to the OCM signaling addresses.
3. Confirm that the firewall rules in 3.2 are in place but that no unneeded ports are open.
4. For clusters, confirm connectivity between all pairs of nodes.
5. Record the results in the installation record.

## 4. Single-Node Installation

Follow this procedure to install a single OCM node. The same procedure produces the first node of a cluster; the cluster-specific steps follow in Chapter 5.

### 4.1 Prepare the server

1. Boot the server and confirm that the platform and storage meet your design.
2. Apply the base platform configuration: host name, management address, DNS, and time source.
3. Confirm that the server can reach the administration network and the distribution source of the installation package, or copy the package to the server.

### 4.2 Install the software

1. Copy the OCM 4.2 installation package to the server and verify its integrity.
2. Open a console session with administrative privileges.
3. Start the installer:

   ```
   ocm-installer --package <package-file>
   ```

4. Review the license terms and accept them to continue.
5. Choose **New installation** when prompted.
6. When asked for the deployment type, choose **Single node** (or **Cluster, first node** if this will become a cluster).
7. Enter the node name and the management address.
8. Enter the signaling address. Accept the default SIP signaling port, 5092, and the default secure SIP signaling port, 5481, unless your site design specifies others.
9. Confirm the management interface port. The default is 7419.
10. Set the initial administrator account and password.
11. Review the summary and select **Install**.
12. Wait for the installer to complete. It installs the OCM core, the Orion Registration Service, the Orion Backup Service, the health monitor, and the management interface.

**Warning:** Do not interrupt the installer. If it is interrupted, remove the partial installation as instructed in the installer log and start again.

### 4.3 First sign-in and initial configuration

1. From an administration workstation, browse to the management interface at the node's management address on port 7419.
2. Sign in with the initial administrator account.
3. Navigate to **System > Licensing > Install License** and upload the license file. Select **Apply**.
4. Navigate to **Security > Certificates** and install the certificate plan: generate a signing request, import the signed certificate and the issuing chain, and assign them to the management interface and the secure SIP listener.
5. Navigate to **Signaling > SIP > Listeners** and verify that the default listener uses port 5092 and the secure listener uses port 5481.
6. Navigate to **System > Backups > Destination** and configure the off-node destination for the Orion Backup Service. Then schedule backups per site policy.
7. Navigate to **System > Health > Settings** and confirm that the health-check interval is the default of 30 seconds, or the value recorded in your site baseline.
8. Navigate to **System > Users** and create individual administrator accounts for each administrator. Retire the initial account or restrict it per policy.
9. Navigate to **System > Notifications** and configure alarm destinations and log forwarding.

### 4.4 Services check

After installation, confirm the services are running:

```
ocmctl service status
```

Expect the OCM core, Orion Registration Service, Orion Backup Service, health monitor, and management interface all to report running.

## 5. Cluster Installation

### 5.1 Cluster design considerations

OCM 4.2 supports clusters of up to 4 nodes. Choose the node count in accordance with your site design for resilience. Install all nodes on identical platforms, at the same OCM release, and place them on networks with reliable connectivity.

Cluster-aware endpoint registration is new in OCM 4.2: once the cluster is formed, registration records are shared across nodes. You do not need to configure each endpoint with a specific node.

| Design item | Guidance |
|---|---|
| Node count | Up to 4 nodes |
| Release | Same OCM release on every node |
| Platform | Identical specification on every node |
| Time | Synchronized on every node |
| Network | Reliable connectivity between all nodes |
| Certificates | Plan whether the cluster shares a certificate or each node has its own |

### 5.2 Install the first node

Install the first node using Chapter 4, choosing **Cluster, first node** as the deployment type. Complete the initial configuration in 4.3. Validate the first node as a standalone system with the checks in Chapter 6 before adding others.

### 5.3 Install additional nodes

For each additional node:

1. Prepare the server as in 4.1.
2. Run the installer:

   ```
   ocm-installer --package <package-file>
   ```

3. Choose **New installation**, then **Cluster, additional node**.
4. Enter the node name and management address. Do not configure licensing or users on this node; they are inherited from the cluster.
5. Complete the installer.

### 5.4 Join the node to the cluster

1. On the first node, navigate to **System > Cluster > Add Node**.
2. Enter the new node's management address and select **Generate Join Token**.
3. On the new node, run:

   ```
   ocmctl cluster join --primary <first-node-address> --token <join-token>
   ```

4. On the first node, open **System > Cluster > Status** and wait until the new node reports a synchronized state.
5. Repeat for each additional node, one node at a time, up to a total of 4 nodes.

**Warning:** Do not add nodes in parallel. Join one node, wait for synchronization, and confirm health before starting the next.

### 5.5 Cluster configuration

1. Navigate to **Endpoints > Registration Policy** and confirm that cluster registration sharing is enabled.
2. Navigate to **Signaling > SIP > Listeners** and verify that each node's listeners use port 5092 and port 5481.
3. Confirm the cluster address or load-distribution arrangement that endpoints and gateways will use, as defined in your site design.
4. Navigate to **System > Health > Settings** and confirm that every node uses the same health-check interval; the default is 30 seconds.
5. Configure backup scheduling on the primary node through the Orion Backup Service.

### 5.6 Cluster failure test

Before putting a cluster into production, test its behavior in a controlled window.

1. Confirm that the cluster is healthy and that test endpoints are registered.
2. Drain a member node from **System > Cluster > Nodes** and verify that its registrations are served by other nodes and that test calls continue.
3. Return the node to service and wait for synchronization.
4. Repeat with a node restart if your acceptance plan requires it.
5. Record the results in the installation record.

## 6. Post-Installation Validation

### 6.1 Validation overview

Validate every installation before declaring it ready. The checks below apply to single-node systems and to each node of a cluster.

### 6.2 Service and listener validation

1. Run `ocmctl service status` and confirm that all services are running.
2. Run `ocmctl sip listeners` and confirm the listener on port 5092 and the secure listener on port 5481.
3. Browse to the management interface on port 7419 from the administration network and from OMC, if deployed. Confirm access from permitted sources, and confirm that access from a non-permitted network is refused.
4. Review **System > Health > Overview** and confirm every component is healthy.
5. Confirm that the health-check interval is the default of 30 seconds, or the value recorded in your site baseline.

### 6.3 Registration validation

1. Verify that your DHCP scopes supply option 188 to the endpoint networks.
2. Power on or reset a test EP9200 endpoint.
3. Navigate to **Endpoints > Registrations** and confirm that the endpoint appears.
4. In a cluster, confirm that the registration is visible regardless of the node from which you query, which demonstrates cluster-aware endpoint registration.
5. Place test calls between registered endpoints, and through each gateway and trunk.

### 6.4 Security validation

1. Open a secure SIP session on port 5481 from a test device that supports it and confirm that it establishes.
2. Confirm that security profiles are assigned as designed.
3. Confirm that certificate validity is reported as healthy.
4. Confirm that default or initial accounts have been handled per policy.

### 6.5 Backup validation

1. Run an on-demand backup with the Orion Backup Service.
2. Verify the backup from **System > Backups**.
3. Confirm that the backup landed at the off-node destination.
4. Schedule a test restore in a non-production environment.

### 6.6 Validation summary table

| Check | Expected result |
|---|---|
| All services running | OCM core, Orion Registration Service, Orion Backup Service, health monitor, management interface |
| SIP signaling listener | Port 5092 up |
| Secure SIP listener | Port 5481 up |
| Management interface | Port 7419 reachable from administration networks only |
| Health-check interval | 30 seconds (default) |
| Cluster size | Up to 4 nodes, all synchronized |
| Endpoint registration | Test endpoints visible; cluster-wide in a cluster |
| Backup | On-demand backup completes and verifies |

### 6.7 Handover

When validation passes:

1. Finalize the site baseline with the installed release, listener ports, health-check interval, certificate details, cluster membership, and backup schedule.
2. Hand the installation record to the operations team.
3. Direct the operations team to OCM-4.2-Administration-Guide and OCM-4.2-Maintenance-Guide.
4. Confirm that alarm routing and log forwarding reach the operations team.

## 7. Installation Troubleshooting

| Symptom | Likely cause | Action |
|---|---|---|
| Installer rejects the package | Package does not match the platform or is corrupt | Re-download and verify; confirm the platform |
| Management interface unreachable | Firewall or address problem | Check rules for port 7419 and the management address |
| Endpoints do not appear | DHCP option 188 missing, or signaling blocked | Check DHCP scopes and rules for port 5092 or 5481 |
| Secure SIP fails | Certificate or profile mismatch | Check the certificate chain and the security profile on the listener |
| Node will not join the cluster | Release mismatch or blocked inter-node traffic | Confirm the same release and permit inter-node traffic |
| Join token rejected | Token already used or from the wrong cluster | Generate a new token on the primary |
| License upload rejected | License does not match the platform identity | Contact your account representative |

If the cause is not apparent, collect logs as described in OCM-4.2-Maintenance-Guide, Chapter 7, review the current Technical Support Bulletins, and contact Technical Support.

## 8. Related Documents

| Document | Subject |
|---|---|
| OCM-4.2-Administration-Guide | Configuration and administration |
| OCM-4.2-Maintenance-Guide | Maintenance, backup, patching, certificate renewal |
| OCM-4.1-Administration-Guide | Archived guide for OCM 4.1 |
| GX500-4.2-Administration-Guide | Media gateway administration |
| EP9200-2.7-Administration-Guide | Endpoint discovery and registration behavior |
| OMC-4.2-Administration-Guide | Management console administration |
