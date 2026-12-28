# Plan: Azure network, logging and Microsoft Sentinel

My lab is on-premises (Proxmox and OPNsense). This plan adds a small Azure environment that I can build, log, attack lightly, detect in a SIEM and write up. I already hold CCNA, CySA+ and AZ-104, so the aim is evidence of doing the work, not more theory. Each part ends with something I can show: a deployed resource, a query result or a report.

Status: 🔲 planned unless stated. The Bicep file compiles with the Bicep CLI (version 0.49.2); it has not been deployed yet.

## 1. Azure network, VM and identities

| Item | Detail |
|---|---|
| Resource group | One group, `rg-soc-lab`, deleted when I finish a session block |
| VNet | `10.70.0.0/16`, a separate block from my home lab (`10.10.0.0/16`) and the campus simulation (`10.60.0.0/16`) |
| Subnets | web `10.70.1.0/24`, app `10.70.2.0/24`, management `10.70.99.0/24` |
| NSGs | One per subnet, an explicit deny-all inbound rule at priority 4096, SSH allowed only from my public IP |
| VM | One small Ubuntu VM in the web subnet, key-only SSH, system-assigned identity, daily auto-shutdown |
| Identities | Three test users in a Microsoft Entra tenant: one standard user, one with a Reader role on the resource group, one admin-role user protected by MFA, plus a security group; no access without a role assignment |

The template is [`main.bicep`](../scripts/azure/main.bicep). Deployment steps are in the file header.

**Outbound internet access changed in 2026.** Microsoft's documentation says virtual networks created after 31 March 2026 default to private subnets, so a VM in one needs an explicit outbound method (a public IP on the VM, a NAT gateway or a firewall) to reach the internet and the Azure Monitor endpoints. My template gives the VM its own public IP and pins an older network API version (`2023-11-01`), so I expect outbound to work as written. I have not deployed it to confirm. If I later remove the public IP or move to a newer API version, I will add a NAT gateway and test that the monitoring agent still reports.

**Cost guard first.** Before deploying anything I create a budget with email alerts and tag every resource. Azure's free account currently offers a USD 200 credit for 30 days and 12 months of selected free services, including 750 hours a month of small burstable VMs; I will check the offer page on the day, because it changes.

## 2. Logging and monitoring

- A Log Analytics workspace with 30-day retention (in the Bicep file).
- The VM sends authentication logs (`auth` and `authpriv`) through Azure Monitor Agent and a data collection rule (in the Bicep file).
- Subscription Activity log sent to the workspace, so changes to NSGs and role assignments are queryable.
- Entra audit logs sent to the workspace. Sign-in log export needs Microsoft Entra ID P1 or P2, so I will check what my tenant licence allows before counting on it.
- Network flow logs: I will use **virtual network flow logs**. NSG flow logs cannot be created any more and retire on 30 September 2027, so I will not build on them.
- An Azure Monitor alert on a failed-SSH-login count, and an alert on NSG changes.

## 3. Microsoft Sentinel

- I will onboard Sentinel to the workspace and use it in the Microsoft Defender portal, because Microsoft is retiring the Sentinel experience in the Azure portal on 31 March 2027.
- Cost: a new workspace gets a 31-day trial that waives charges on the first 10 GB a day. After that I pay per GB ingested, so I will watch the daily volume, keep the workspace small and delete it or the whole resource group when finished. I will check the pricing page again before starting the clock.
- Sample data: the **Microsoft Sentinel Training Lab** solution in the Content hub loads about 20 MB of pre-recorded data and rules that raise incidents, so I can practise triage without waiting for real attacks.
- My own data: failed SSH logins from the VM (a few scans or wrong passwords from my own address), an NSG change and a role assignment, so that the queries in [`queries.kql`](../scripts/azure/queries.kql) run against events I caused and understand.
- Comparison: the same SSH failures in Wazuh in my home lab, to see how each tool presents the same evidence. 🔲

## 4. Network simulator practice

The [campus simulation](campus-simulation.md) already covers VLANs, trunks, OSPF, HSRP, STP and port security. I am adding ACL and troubleshooting exercises there:

| Exercise | Check |
|---|---|
| Standard and extended ACLs on the edge router, applied in the right direction | `show access-lists` hit counters, ping and TCP tests |
| A deliberate fault each: wrong trunk allowed-VLAN list, native VLAN mismatch, ACL applied the wrong way, wrong OSPF network statement | One [runbook-style](../runbooks/gateway-unreachable.md) diagnosis per fault, with the commands I used |

## 5. Incident reports

I write a report with the [incident report template](../reference/incident-report-template.md) for:

1. An alert from the Training Lab data.
2. The failed-SSH test against my own Azure VM.
3. One of my own faults from the lab (a worked example is already in the template page).

## Order of work and finish line

1. Budget alert and tags. 2. Deploy the Bicep file and confirm the NSG rules by testing from my own address (should work) and from a different public IP such as Azure Cloud Shell (should be refused). 3. Logging. 4. Sentinel and the Training Lab. 5. My own events and queries. 6. Reports. 7. Delete the resource group.

Done means: the NSG rules are proved by tests, at least three queries have run with results captured, one real Sentinel incident has a written report, and the resource group is deleted with the budget showing no unexpected cost.

## What I will not claim yet

Nothing in this plan has been run. I will record what I did in a debrief, with screenshots redacted for subscription IDs, tenant IDs, public IPs and user names.

## Related

- Where extended detection and cloud-and-hybrid monitoring fit, and which logs to export: [risk, supply chain, automation and AI](risk-supply-chain-automation-ai.md#4-extended-detection).
- Detection scripts that read exported sign-in logs: [detection and analysis](detection-and-analysis.md#6-account-attacks).
- Planned break to write up for the hybrid identity work: a sync conflict or duplicate user principal name, recording what the sync error actually said. Format: [evidence write-up](../reference/evidence-writeup.md).
- Hub-and-spoke and ExpressRoute design notes for the network side: [network operations](network-operations.md).
- Agent identities with short-lived read-only tokens, and agent audit logs: [securing AI systems](ai-security.md#6-identity-for-agents).
- Intune and Conditional Access in the same tenant: [endpoint management plan](endpoint-management-mdm.md).
- The Azure hub as part of the target design: [enterprise architecture plan](enterprise-architecture.md).
