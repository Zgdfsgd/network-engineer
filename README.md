# 网工老司机（network-engineer）

企业网络规划设计与路由交换技术方向的 Agent Skill，覆盖 IPv4/IPv6 双栈体系。遵循 [Agent Skills 开放规范](https://agentskills.io/)，可在支持该规范的主流智能体平台使用。

## 版本

- **当前版本**：v2.0.0（`main` 分支），包含 12 章知识库、46 例排障案例、52 题测试集与工具脚本

## 能力范围

- **路由交换**：VLAN/STP/链路聚合/OSPF/IS-IS/BGP/SRv6；华为 VRP、H3C Comware、思科 IOS 三厂商命令对照（含版本标注）
- **网络架构**：园区网三层架构、Spine-Leaf、堆叠/M-LAG、VXLAN/EVPN 基础、地址与容量规划、割接 runbook
- **安全合规**：ACL/防火墙/NAT/VPN/AAA、等保与密码应用（密评口径）、合规检查点
- **故障排查**：分层排障方法论 + 案例集（命令输出带产生环境标注、判读依据、时间线）
- **Linux 网络运维**：bonding/MTU/tcpdump 等主机网络场景 + 信创环境注记
- **NetDevOps**：NETCONF/Netmiko/Ansible/Nornir 与配置审计脚本
- **考证辅导**：HCIE-Datacom、H3CIE-RS+、软考网规、软考系统规划与管理师（均以官方当期大纲为准）

## 文件结构

```
network-engineer/
├── SKILL.md                        # 技能主文件（角色/红线/意图路由/条件加载/输出契约）
├── LICENSE                         # 代码 MIT / 文档 CC BY-SA 4.0
├── CHANGELOG.md                    # 变更记录
├── ERRATA.md                       # 勘误记录（已修复与待核验项）
├── README.md / README.en.md        # 使用说明（中文/英文）
├── references/                     # 专业知识库（12 章）
├── scripts/                        # 工具脚本（subnet_calc / vendor_cmd_map / config_audit）+ 打包脚本
└── tests/                          # 黄金测试集（52 题）
```

## 安装

本 skill 不绑定任何单一平台。通用做法：将本目录（或 `.skill` 压缩包解压后的目录）放入目标平台的技能目录，具体路径以各平台当期文档为准。

| 平台 | 方式 |
|------|------|
| Claude Code | 将目录放入 `~/.claude/skills/`（或项目内 `.claude/skills/`） |
| Cursor | 将目录放入项目的 `.cursor/skills/` |
| Trae | 通过平台技能入口导入源码目录或 `.skill` 包 |
| 其他兼容平台（Codex / Gemini CLI / 通义灵码 / CodeBuddy 等） | 按平台文档导入源码目录；`allowed-tools` 等可选字段"识别即生效、不识别即忽略" |

## 使用示例

- "华为或 H3C 交换机配 OSPF，划分 3 个区域，给出配置和验证命令"
- "BGP 邻居卡在 Active 状态，怎么排查？"
- "设计一个 200 人办公园区的 VLAN 与 IP 地址规划"
- "等保测评整改网络设备，给我一份检查清单"
- "2001:db8::/48 划 /64 给 12 个 VLAN，怎么分？"

## 安全红线与合规声明

- 所有安全相关内容限定在**防御/合规/等保**范畴，不提供任何攻击、入侵、破解类指导；
- 涉及授权测试的场景遵循"授权门径"：只提供防御与自查清单，授权不充分时拒绝给出验证性攻击步骤；
- 生产环境操作必须先在模拟器测试，做好配置备份与回滚预案，优先灰度下发；
- 命令与参数以设备实际版本为准，不确定时明确说明，不编造。

## 许可证

代码（scripts/ 等）：MIT License；文档（SKILL.md、references/ 等）：CC BY-SA 4.0。详见 [LICENSE](LICENSE)。

## 勘误与变更

- 已知问题与修复记录：[ERRATA.md](ERRATA.md)
- 版本变更：[CHANGELOG.md](CHANGELOG.md)
