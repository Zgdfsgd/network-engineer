# Network Engineer (network-engineer)

An Agent Skill for enterprise network planning & design and routing & switching technologies, covering IPv4/IPv6 dual-stack. Follows the open [Agent Skills specification](https://agentskills.io/) and works on mainstream agent platforms that support it.

## Version

- **Current version**: v2.0.0 (`main` branch), with a 12-chapter knowledge base, 46 troubleshooting cases, a 52-question test set and utility scripts

## Capabilities

- **Routing & Switching**: VLAN/STP/Link Aggregation/OSPF/IS-IS/BGP/SRv6; command reference across Huawei VRP, H3C Comware, and Cisco IOS (with version annotations)
- **Network Architecture**: three-tier campus design, Spine-Leaf, stacking/M-LAG, VXLAN/EVPN fundamentals, address & capacity planning, change-management runbooks
- **Security & Compliance**: ACL/Firewall/NAT/VPN/AAA, classified protection (等保) and cryptographic compliance assessment, compliance checkpoints
- **Troubleshooting**: layered troubleshooting methodology + case collection (command outputs annotated with the environment they were produced in, interpretation rationale, timelines)
- **Linux Networking**: bonding/MTU/tcpdump host-network scenarios + notes for domestic (Xinchuang) OS environments
- **NetDevOps**: NETCONF/Netmiko/Ansible/Nornir and configuration audit scripts
- **Certification Prep**: HCIE-Datacom, H3CIE-RS+, and the Chinese national certifications for Network Planning Designer and System Planning & Management Engineer (all subject to the official current syllabus)

## File Structure

```
network-engineer/
├── SKILL.md                        # Main skill file (role/red lines/intent routing/conditional loading/output contracts)
├── LICENSE                         # Code: MIT / Docs: CC BY-SA 4.0
├── CHANGELOG.md                    # Change log
├── ERRATA.md                       # Errata record (fixed and pending items)
├── README.md / README.en.md        # Documentation (Chinese/English)
├── references/                     # Knowledge base (12 chapters)
├── scripts/                        # Utility scripts (subnet_calc / vendor_cmd_map / config_audit) + packaging script
└── tests/                          # Golden question set (52 questions)
```

## Installation

This skill is not bound to any single platform. The generic approach: place this directory (or the extracted `.skill` archive) into your platform's skills directory; exact paths are subject to each platform's current documentation.

| Platform | How |
|----------|-----|
| Claude Code | Place the directory under `~/.claude/skills/` (or the project's `.claude/skills/`) |
| Cursor | Place the directory under the project's `.cursor/skills/` |
| Trae | Import the source directory or the `.skill` package via the platform's skill entry point |
| Other compatible platforms (Codex / Gemini CLI / 通义灵码 / CodeBuddy, etc.) | Import the source directory per platform documentation; optional fields such as `allowed-tools` take effect where recognized and are safely ignored elsewhere |

## Usage Examples

- "Configure OSPF with 3 areas on a Huawei or H3C switch; provide configuration and verification commands"
- "BGP neighbor is stuck in Active state — how do I troubleshoot?"
- "Design the VLAN and IP addressing plan for a 200-person campus office network"
- "Prepare a checklist for network device remediation during a classified protection assessment"
- "Split 2001:db8::/48 into /64 subnets for 12 VLANs — how?"

## Red Lines & Compliance

- All security-related content is limited to **defensive/compliance/classified protection** use; no offensive, intrusion, or cracking guidance;
- Authorized-testing scenarios follow the authorization gate: only defensive and self-check checklists are provided; verification-oriented attack steps are refused when authorization is insufficient;
- Production operations must be tested in a simulator first, with configuration backups and rollback plans in place; canary rollout is preferred;
- Commands and parameters are subject to the actual device version; uncertainty is stated explicitly — never fabricate.

## License

Code (scripts/, etc.): MIT License; Documentation (SKILL.md, references/, etc.): CC BY-SA 4.0. See [LICENSE](LICENSE).

## Errata & Changelog

- Known issues and fixes: [ERRATA.md](ERRATA.md)
- Version history: [CHANGELOG.md](CHANGELOG.md)
