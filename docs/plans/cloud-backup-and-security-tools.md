# Plan: cloud VMs, backup and security tools

I want to run a small AWS environment, back it up and restore it, and practise the security tools used on endpoints and in the cloud. Status: 🔲 planned.

## AWS: VMs and backup

| Step | What I do | Status |
|---|---|---|
| 1 | Create an account, read its credit expiry date, set a **budget alert before anything else** | 🔲 |
| 2 | Launch a small Linux EC2 instance; stop and terminate it after each session | 🔲 |
| 3 | Take an EBS snapshot, restore it to a new volume, attach it and check the data | 🔲 |
| 4 | Create an AWS Backup plan with short retention; restore from it and write down the time | 🔲 |
| 5 | Compare that restore time with my Proxmox Backup Server restore ([roadmap](../roadmap.md)) | 🔲 |

New AWS accounts get a free plan with credits for a limited time, and a payment method is required. The free plan may ask me to upgrade to use some services; I will not upgrade without a budget alert.

## AWS: networking and security

| Step | What I do | Status |
|---|---|---|
| 1 | One VPC with a public and a private subnet | 🔲 |
| 2 | A security group that allows SSH only from my address, and a network ACL | 🔲 |
| 3 | VPC flow logs; read a rejected connection | 🔲 |
| 4 | A VPN to my lab (see [network labs](network-engineering-labs.md), project 10) | 🔲 |
| 5 | Repeat the two-subnet design in Azure and write down the differences | 🔲 |

## Security tools

| Tool | Role | Plan |
|---|---|---|
| Wazuh | Open-source endpoint detection and SIEM, runs permanently in the lab | Install, enrol the Windows and Linux VMs, read alerts |
| Microsoft Defender | Endpoint protection from my tenant | Use alongside the Intune compliance policy |
| CrowdStrike Falcon | Commercial endpoint detection | A 15-day trial is short, so I prepare first: a Windows and a Linux VM, and a written test list (install the sensor, a benign detection test, a host isolation test, a policy change, removing the sensor). I apply only when ready and describe myself accurately. Nothing else depends on it |
- A separate BACKUP zone and timed restore test: [enterprise architecture plan](enterprise-architecture.md).
