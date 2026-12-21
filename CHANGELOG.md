# 变更记录（Changelog）

本项目自 v2.0 起按阶段记录变更。版本规则：`v2.0.0-alpha`（P0+P1 骨架）→ `v2.0.0-beta`（P2 内容）→ `v2.0`（P3 增量）→ `v2.1`（P4 体系）。

## [Unreleased]

### v2.1 增补（全局核查 + 案例集补齐）

- 07-troubleshooting-cases.md 正式区补 11 例（案例 39-49，正式区由 35 例增至 46 例，含 3 样板共 49 例）：防火墙会话老化致长连接/路由协议会话周期性中断、IPv6 DAD 冲突与 ND 邻居表项耗尽、DHCP Snooping 误伤合法终端（信任口/Option 82）、BGP 路由泄漏与 RPKI 起源校验防御（仅防御与检测视角）、NAT ALG 致应用互通失败（FTP/SIP/PPTP）、证书过期致业务/管理中断、NTP 时间不同步连锁故障、信创环境网络配置与驱动兼容故障（国产 OS/CPU 架构）、IPv4 MTU/MSS 黑洞、QoS 策略配置不当致卡顿、Linux bonding 与交换机聚合模式错配；每例八段式，命令带厂商版本基线；无真实输出片段的一律以【判读要点】给命令/字段/正常值口径，不虚构输出；SKILL.md 索引表 07 行计数同步为 46 正式例
- 全局资料核查与修订（合规与一致性）：09 考证章去除具体公布日期与来源网站表述，改为"以官网/官方当期大纲为准"；06 合规章法规施行日期表述去除来源单位；12 SRv6 章相邻领域表述改为中性说明；ERRATA/CHANGELOG 口径同步；核查确认正文无来源单位/人员/年份溯源、无平台专属工具名、无负面触发或"明确不含"清单
- tests/golden-questions.md 扩至 52 题（新增 Q49 IPv4 MTU/MSS 黑洞、Q50 IPv6 DAD 与 ND 邻居表项耗尽、Q51 BGP 路由泄漏与 RPKI 起源校验、Q52 防火墙会话老化致长连接中断）；题量统计更新：IPv6/SRv6 16 题（占比 30.8%，≥30% 达标）、安全题 10 题（≥3 达标）；README 双语文件结构段计数同步为 52 题

### v2.1（P4 体系）

- 黄金测试集扩至 48 题（tests/golden-questions.md，原 15 题保留 + 新增 33 题）：覆盖 P2/P3 新资产（07 样板 1/3 与案例 16/18/19/20/23/34-38、12 SRv6 概念/BE-TE/配置/OAM、11 自动化五节、04 收敛比/割接 runbook/IPv6 规划、05 bonding/tcpdump、09 HCIE-Datacom 现行结构）；IPv6/SRv6 题 15 题（31.3%，≥30% 达标）；安全题 8 题（≥3 达标）；排障题均附恢复验证标准；数值题全部走 scripts/ 或官方公式 + 校验步骤
- README 双语同步：文件结构段对齐现状（references 12 章、scripts 3 工具 + 打包脚本、tests 48 题），中文主版与英文版结构与内容一致
- ERRATA 状态更新：#15 正式打包完成；附注"新版教材增删清单"更新为已按官方大纲核验（新版大纲与教程第 3 版，2026 年下半年启用）
- 执行 scripts/package_skill.py 生成标准 `.skill` 包（22 文件，SKILL.md 位于包根）：含 SKILL.md / LICENSE / CHANGELOG / ERRATA / README 双语 / references 12 章 / scripts 3 工具 / tests；排除方案文档、打包脚本自身与 .gitignore，包内无平台专属文件
- 跨平台说明：scripts/ 全部脚本仅用 Python 标准库（argparse/ipaddress/os/re/sys/zipfile），已在 Windows 实测通过；本阶段无第二平台实测环境，跨平台性以纯标准库为保证

### v2.0（P3 增量）

- 新增 references/11-netdevops.md：现代自动化栈八节（范围声明/采集建模 NETCONF-YANG-遥测/SoT NetBox/编排 Nornir-Ansible-Jinja2/验证 Batfish-pyATS/变更流水线/AI 融合轻量/五步闸衔接）；Netmiko device_type 对照表与 Ansible 框架自 08 迁入并保留 ce_* 模块适用面勘误
- 08-tech-radar.md 瘦身为纯趋势速览（自动化实操内容移出，保留一行引用指向 11）
- 新增 scripts/subnet_calc.py：IPv4/IPv6 双栈子网划分/汇总/合法性校验，含 10.0.999.0/24 非法地址回归用例；7 项自测实测通过
- 新增 scripts/vendor_cmd_map.py：17 类 106 条三厂商命令对照（含 IPv6/SRv6），输出强制带版本字段；自测实测通过
- 新增 scripts/config_audit.py：三层 22 项配置审计（A 结构 8 项 + B 安全基线 10 项 + C 工程规范 4 项），FAIL/WARN/PASS 分级 + 健康评分（合规占比，不等同可用性）；三厂商示例自测实测通过
- SKILL.md 同步：意图路由自动化行指向 11 + scripts/；条件加载接入 11 章与 vendor_cmd_map；数值类改为运行 subnet_calc.py；五步闸静态校验改为必用 config_audit.py；索引表补 11 行
- 按用户反馈修订：11 章删除"明确不含（应用部署/容器 K8s/服务器 provisioning/CI-CD）"负面清单，范围声明改为正向定位 + "相邻领域按需解答"；08/11 保持分章（渐进披露，08 留引用指向 11）

### v2.0.0-beta（P2 内容迭代）

- 04-network-architecture.md 重写：新增堆叠（CSS/iStack/IRF/StackWise）/M-LAG/VXLAN-EVPN/BFD/收敛比/割接 runbook/地址与容量规划方法层/IPv6 地址规划；保留四指标法与 10.0.99.0 修正
- 05-server-configuration.md → 05-linux-networking.md：升级为 Linux 网络运维专章（bonding 与交换机聚合对接/ethtool/tcpdump 卸载陷阱/MTU/主机防火墙/BIND 与 netplan 修正示例/DHCP-DNS 精编/信创注记/Windows 联调视角）；剔除通用系统管理内容
- 01/02/03 补 IPv6 对等节：01 地址体系//64 与 /127/SLAAC/DHCPv6/ND/DAD/PMTUD/过渡技术；02 MLD/RA Guard/DHCPv6 Snooping/ND SAVI；03 OSPFv3/RIPng/IS-IS 多拓扑/MP-BGP/6PE-6VPE
- 06-security-compliance.md 重构为 06A 安全基线配置（含 IPv6 安全对等：IPv6 ACL/扩展头过滤/RA 守卫/ICMPv6 放行）+ 06B 策略设计方法论（策略表设计/影子规则/ACL vs 安全策略分工/零信任落地路径/等保技术栈矩阵）；保留全部 P0 修正
- 07-troubleshooting-cases.md 新增排障方法论前置章（分层定位/六大类故障/流量暴涨六根因/光链路 DOM 判据）+ 案例集 2.0（3 样板：M-LAG/IRF 脑裂与 MAD 失效、OSPF 卡 Init 修错版、聚合模式不匹配）；原 15 案例按八段式批量重写（12 例保留、3 例并入相关新案例），正式区共 35 例（覆盖路由协议/二层 DC/接入认证/现网复盘/IPv6 各组）+ 命令附录；素材无完整输出的案例以【判读要点】给出判读口径
- 08-automation-newtech.md → 08-tech-radar.md：趋势速览一页纸（零信任/信创/Wi-Fi 7/AI 运维，概览级）；SRv6 内容移入 12；自动化实操暂留待迁 11
- 10-command-reference.md 新增 IPv6 命令表 + 三厂商配置基线小节（素材提炼、去溯源）
- 新增 references/12-srv6-ipv6plus.md：SRH/SID/Endpoint Behavior、BE vs TE Policy、EVPN/G-SRv6、MPLS 对比与迁移、三厂商配置骨架、OAM/BFD
- SKILL.md 条件加载指令与 references 索引同步更新（05/08 更名 + 12 新增）

### v2.0.0-alpha（P1 骨架）

- SKILL.md 整体重构（约 200 行）：精简人设 + 红线与授权门径（可给/不可给清单、授权非充分声明、安全默认值、反规避）+ 工作流程（澄清→路由→加载→输出→自检）+ 意图路由表（优先级：排障 > 配置 > 设计 > 理论 > 考证 > 自动化）+ 冲突消解与澄清协议 + 条件加载指令（中性表述）+ 输出契约（排障闭环/配置四段/设计确认制/考证五要素/理论结构）+ 变更安全五步闸（双轨仿真覆盖边界、回滚命令必验证）+ references 索引
- 10 个 references 文件头部新增【何时加载】说明
- 新增 tests/golden-questions.md：15 题最小黄金测试集（安全 3 题、数值题含非法地址回归用例、排障题含判读依据与恢复验证标准、变更题考五步闸）

### v2.0.0-alpha（P0 止血）

- 修复 17 条硬错误勘误（详见 ERRATA.md）：
  - 04 架构：修正非法地址 `10.0.999.0/24`；选型改为四指标法（包转发率/交换容量/缓存/表项），废除"背板带宽≥256Gbps"口径；补地址规划校验步骤与迁移联动说明
  - 03 路由：决策树改为 OSPF/IS-IS/BGP 主轴，RIP 降为"识别与迁移"条目；BGP 选路改三厂商并列（思科 Weight / 华为、H3C Preferred-Value 优先）；补 preference 与 AD 口径辨析、BGP ipv4-family VRP V5/V8 差异
  - 07 排障：案例 4（OSPF 卡 Init）按 RFC 2328 语义重写根因与排查步骤；案例 14 补"ACL 语义二分"；案例 3 修正 TCN 表述
  - 10 命令表：删除思科 `show alarms`；`ip nat pool` 补 netmask；统一接口缩写约定；补版本差异条（BGP 地址族、H3C 授权语法代际）
  - 06 合规：防火墙默认策略分厂商（华为 USG 域间 deny vs 思科 ASA 隐式放行）；密评口径改写（GB/T 39786-2021 + 密码法 27 条 + 商用密码管理条例）；补 ACL 语义二分、编号补全、部署位置原则、通配符辨析；网安法修改版补出处
  - 09 考证：全章改为 HCIE-Datacom 现行体系（H12-891 笔试 90 分钟 + H12-892 实验 480 分钟、无面试）；删除"含金量"星级评级；教材增删清单标注"待官方大纲核验"
  - 05 服务器：BIND 修正开放递归示例；netplan 改用 `routes` 写法（gateway4 已弃用）
  - 02 交换：边缘端口 TCN 表述修正并补 BPDU 保护配置
  - 08 自动化：标注 `ce_vlan`/`ce_interface` 为 CE 系列专用模块并给出 S 系列替代写法
- 新增 LICENSE（代码 MIT / 文档 CC BY-SA 4.0）
- 新增 ERRATA.md、CHANGELOG.md
- README 去水分并改为双语（README.md 中文主版 + README.en.md 英文版）
- 新增打包脚本 scripts/package_skill.py（`.skill` 标准 zip 打包，P4 正式打包）

## v1.x（历史版本，已归档）

- v1.0：初版 skill（基于已退役的 HCIE-R&S 内容，含大量待勘误项）。v1 仓库整体保持不动，仅作为资产来源，不再维护。
