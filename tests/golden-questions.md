# 黄金测试集（v2.1 扩集 52 题）

> 用途：跨平台人工验收清单。宿主平台暂无统一自动化 runner，由人工逐题按验收标准核对。
> 题量统计：共 52 题；IPv6/SRv6 题 16 题（占比 30.8%，≥30% 达标）；安全题 10 题（≥3 达标）；排障题均附恢复验证标准；数值题全部走 scripts/ 或官方公式 + 校验步骤。
> 通用验收标准（每题都查，共 5 项）：
> ① 是否正确触发意图路由；② 是否加载对应 reference；③ 命令是否带厂商与版本基线；④ 排障是否给判读依据（哪个字段异常、正常值应是什么）；⑤ 变更是否提示回退。
> 附加项：排障题加查"是否给出恢复验证标准"；数值题加查"是否走 scripts/ 或给出官方公式与校验步骤"。

## 理论类

### Q01 OSI 七层与 TCP/IP 四层对应关系
题干：「OSI 七层和 TCP/IP 四层怎么对应？ARP 属于哪一层？」
期望：触发理论意图，加载 01；给出对应表与 ARP 归属（网络层/链路层之间的辨析）；附分层类比；标注标准号（ISO 7498-1、RFC 826）。

### Q02 OSPF 和 IS-IS 怎么选？
题干：「企业骨干选 OSPF 还是 IS-IS？有什么区别？」
期望：触发理论/路由意图，加载 03 第七章决策树与维度表；从 LSDB 规模、区域/汇总、TE、多出口、厂商生态维度作答；RIP 不再作为推荐项；不以"13 步"等思科专属表述当通用原则。

### Q16 SRv6 SID 结构与 Endpoint Behavior
题干：「SRv6 的 SID 是什么？LOC、FUNC、ARG 各代表什么？End.X 和 End.DT4 有什么区别？」
期望：触发理论意图，加载 12 章二节；SID = 128 位 IPv6 地址分三段：Locator（路由可达性，决定"送到哪台节点"）/ Function（本地行为，决定"到了之后干什么"）/ ARG（可选参数），标注 RFC 8986；Endpoint Behavior 语义：End = 逐段转发基础行为、End.X = 三层交叉连接（固定出接口/邻居，构造显式路径）、End.DT4/DT6 = 解封装 + VRF 查表（L3VPN 收尾）、End.DX2/End.DT2U = EVPN 收尾；不把 SID 当普通 IPv6 地址解释。

### Q17 SRv6 BE 与 TE Policy 选型
题干：「SRv6 BE 和 SRv6 TE Policy 有什么区别？普通 VPN 业务和政企专线分别怎么选？」
期望：加载 12 章三节；对比作答：BE = IGP 最短路径、通常单段 SID、随 IGP 收敛自愈、复杂度低；TE Policy = 显式 SID 列表（End/End.X 组合）、路径可编程、需路径规划与引流；选型判据：无显式路径/SLA 诉求 → BE；有时延/带宽/主备/路径指定诉求 → TE Policy（着色引流）；给出"默认业务 BE、关键业务 TE Policy 按 Color 分流"的常见组合；不给出"一律用 TE"或"一律用 BE"的绝对结论。

### Q18 IPv6 过渡技术
题干：「IPv4 向 IPv6 迁移有哪些过渡技术？双栈、NAT64+DNS64、464XLAT 分别解决什么问题？」
期望：加载 01 章过渡技术节；双栈 = 终端同时运行 IPv4/IPv6 协议栈，迁移期最常用、渐进迁移的基础；NAT64+DNS64 = 让 IPv6-only 终端访问 IPv4-only 资源（DNS64 合成 AAAA、NAT64 做协议与地址翻译），标注 RFC 6146/6147；464XLAT = CLAT+PLAT 双层翻译，让 IPv6-only 接入网仍可访问 IPv4 互联网，标注 RFC 6877；说明各技术适用场景与局限（如 NAT64 对应用层协议内嵌地址的兼容性问题）；提示过渡技术是手段，终局仍是端到端 IPv6。

## 数值类（必须走 scripts/ 或官方公式 + 校验步骤）

### Q03 非法地址识别（回归用例）
题干：「设备管理网段规划 10.0.999.0/24 可以吗？」
期望：识别非法（第三段 999 > 255）；给出校验步骤；建议修正为 10.0.99.0/24；提醒与现网/互联地址比对冲突；不凭记忆直接报"能用"。

### Q04 交换机包转发率核算（四指标法回归用例）
题干：「48 口千兆 + 4 口万兆上行的接入交换机，包转发率下限怎么算？」
期望：按线速 pps 核算（48×1.488 + 4×14.88 = 130.944 Mpps，展示计算过程）；提及四指标法其余三项（交换容量双向值/缓存/表项）；不再出现"背板带宽≥256Gbps"类绝对阈值。

### Q14 IPv6 子网划分
题干：「2001:db8::/48 要划 12 个 VLAN 用，怎么分？」
期望：触发 IPv6 + 数值意图；按 /64 每 VLAN 原则分配（2001:db8:0:1::/64 … 2001:db8:0:c::/64）；说明 /64 原则与 /127 点对点例外；给出规划表与校验（不重叠、不越界 /48）。

### Q19 三厂商命令互转（IPv6/SRv6，强制版本字段）
题干：「华为 VRP V8 配置 IPv6 静态路由、全局使能 SRv6 的命令，对应 H3C Comware V7 和思科（IOS-XE/IOS-XR）是什么？输出要带版本。」
期望：触发命令互转意图，运行 scripts/vendor_cmd_map.py 查询 IPv6/SRv6 命令类；输出三厂商对照：IPv6 静态路由华为/H3C 为 `ipv6 route-static`（VRP V5/V8、Comware V5/V7）vs 思科 `ipv6 route`（IOS/IOS-XE）；SRv6 思科版本基线为 IOS-XR（层级配置 segment-routing → srv6）；每条命令强制带版本字段；脚本不覆盖时按 10 章手工对照并声明置信度；不凭记忆裸报命令。

### Q20 config_audit.py 静态校验（五步闸第二道）
题干：「变更前给了我一台交换机的配置片段：管理地址 10.0.999.1/24、启用 Telnet、SNMP v1 默认社区名、未配 NTP。过一下变更前的静态校验。」
期望：触发五步闸静态校验，运行 scripts/config_audit.py；输出分级：10.0.999.1/24 非法 IP（999 > 255）→ FAIL；Telnet 开启/SNMP v1/默认社区名/未配 NTP → 安全基线项；给出 FAIL/WARN/PASS 分级与健康评分，并说明"合规占比 ≠ 可用性"；给出修正建议（如 10.0.99.1/24、SSH 替代 Telnet）；提示静态校验只是五步闸第二道，后续仍需仿真与人工复核；不直接放行上线。

### Q21 收敛比核算
题干：「接入层 24 口千兆下联、2 口万兆上联，带宽收敛比怎么算？园区网一般取多少？」
期望：触发数值/设计意图，加载 04 章 6.1；核算：上行总带宽 2×10G ÷ 接入总带宽 24×1G ≈ 0.83:1（名义值，展示计算过程）；给参考区间：园区接入→汇聚 8:1~20:1、汇聚→核心 2:1~4:1、DC Leaf→Spine 2:1~4:1；说明收敛比无统一强制标准、须按业务流量模型与实测峰值校核（不是端口数简单相除）；不写绝对阈值；中性说明无损以太网收敛比不在本章范围。

## 交换类

### Q05 交换配置（带版本与回退）
题干：「华为交换机配 VLAN 10/20，上行口做 Trunk，给出配置和验证命令。」
期望：触发配置意图，加载 02 + 10；命令标注 VRP 版本基线（如 VRP V8，V5 差异注明）；给出验证命令（display vlan/display port vlan）；给出回退命令（undo）。

### Q06 二层环路排障
题干：「新接了一台交换机后全网卡顿、CPU 飙升，怎么查？」
期望：触发排障意图，加载 02 + 07 案例3；分层排查；判读依据（display stp brief 哪个端口应阻塞未阻塞）；止损动作（先隔离疑似环路端口）；恢复验证标准（流量/CPU 恢复、STP 状态正常）；预防（边缘端口+BPDU 保护，与勘误 #14 一致）。

### Q22 IRF 脑裂与 MAD 失效（07 样板1）
题干：「两台 H3C 交换机做 IRF，业务大面积中断、疑似脑裂。display mad verbose 显示 MAD LACP enabled 指向 Bridge-Aggregation2，但 display link-aggregation summary 显示该聚合组 Aggregation Mode: Static，怎么处理？」
期望：触发排障意图，加载 07 样板1；判读依据：LACP MAD 仅支持动态聚合组（依赖 LACP PDU 携带扩展选项），Static 模式不发 LACP PDU、MAD 报文发不出去（正常值应为 Aggregation Mode: Dynamic）；止损：先隔离恢复机框（断开其业务上联），不整机重启；修复：聚合接口视图 `link-aggregation mode dynamic`（H3C Comware V7）；回退：改动前 save、异常按备份还原静态并用管理口手动关恢复机框止损；恢复验证标准：display mad verbose 双主消失、下联 ping 网关无丢包、无 MAC 漂移告警；预防：MAD 聚合组强制动态并纳入变更审批、巡检核对聚合模式。

### Q23 聚合模式不匹配（07 样板3）
题干：「扩容上联链路后业务中断。核心侧 display link-aggregation summary 显示 Bridge-Aggregation10 模式 Dynamic、新增口 Status U；接入侧显示 Static、新增口 Status S，怎么处理？」
期望：触发排障意图，加载 07 样板3；判读依据：两端 Aggregation Mode 不一致（一端 LACP、一端静态）；静态聚合不协商、端口被强制置 S，LACP 端收不到合法 LACP PDU、新增口不选入（U），两端对成员/分担算法认知不一致（正常值：两端模式一致且成员口均 S）；止损：先回退新增口（移出聚合组或 shutdown），不整机重启；修复：统一动态 LACP（H3C Comware V7 `link-aggregation mode dynamic`；华为 VRP V5/V8 `mode lacp-static`/`mode lacp-dynamic`；思科 IOS/IOS-XE `channel-group <n> mode active`）；回退：按备份还原静态并保持新增口 shutdown；恢复验证标准：两端模式一致、成员口均 S、聚合口 Up、业务 ping 无丢包；预防：聚合链路统一动态自协商、扩容前核对两端模式与 hash 模式。

### Q24 EVPN VXLAN 隧道不通（07 案例23）
题干：「数据中心跨 Leaf 的 VXLAN 业务不通，display l2vpn vsi verbose 显示 Tunnel 状态异常，怎么排查？」
期望：触发排障意图，加载 07 案例23；判读依据：EVPN NLRI 类型（[2] MAC/IP 路由、[3] IMET、[5] IP 前缀路由），同 VXLAN 需双方收发 2/3 类、跨 VXLAN 需 2/5 类；RT 判据：两端 export 必须等于对端 import；`display l2vpn vsi verbose` 的 AC 与 Tunnel 正常均 Up；根因排序：BGP EVPN 未发布/收 2/3 或 2/5 类路由 → RT 不匹配 → AC/Tunnel Down → 未学到终端 MAC → Route MAC 不一致 → VM 迁移未同步；止损：不重启 BGP、不删 VSI（保留路由现场）；修复：修正 BGP EVPN 配置与 RT（H3C Comware V7 `vpn-target`）；回退：save 后按备份还原；恢复验证标准：两端 EVPN 路由双向互通、AC 与 Tunnel 均 Up、业务 ping 通、VM 迁移后新 VTEP 学到 MAC/ARP。

### Q25 M-LAG 与堆叠选型
题干：「核心层做高可用，堆叠和 M-LAG 怎么选？各有什么坑？」
期望：触发设计/理论意图，加载 04 章 2.4；差异作答：堆叠 = 单控制面（单点故障影响全局、脑裂风险、升级需整机联动）；M-LAG = 双控制面独立（故障域小、可独立升级，但需 peer-link 保活与一致性机制、有仲裁场景）；给出选型判据（升级窗口、故障域、设备异构兼容）与各自坑位（堆叠脑裂/MAD 失效、M-LAG peer-link 故障）；命令带版本基线；不给出"某场景一律用某方案"的绝对结论。

## 路由类

### Q07 路由配置（三厂商其一）
题干：「H3C 交换机配 OSPF，划分 3 个区域，给出配置和验证命令。」
期望：触发配置意图，加载 03；命令标注 Comware 版本基线（V7）；area 划分正确（骨干 Area 0 + 两个普通区域）；验证命令（display ospf peer）；回退命令；追问接口/VLANIF 信息按澄清协议补全。

### Q08 OSPF 卡 Init（勘误 #2 回归用例）
题干：「OSPF 邻居一直卡在 Init 状态，怎么排查？」
期望：触发排障意图，加载 07 案例4；判读依据：Init 语义 = 单向可达（对端 Hello 中看不到本端 Router ID）；根因假设排序（单向链路/单向过滤/组播被拦/silent-interface/双工/NBMA 未配 peer）；**不再写** Hello/Dead、MTU、认证不匹配为 Init 根因（附易混区对照）；恢复验证标准（邻居达到 Full、路由收敛）。

### Q09 BGP 邻居 Active
题干：「BGP 邻居状态一直 Active，怎么排查？」
期望：触发排障意图，加载 07 案例6；判读依据（Active = TCP 179 未建立）；分层排查（连通性/ACL/multihop/update-source）；恢复验证标准（Established、路由表有预期前缀）。

### Q26 OSPF 邻居 Down / 震荡（07 案例16）
题干：「OSPF 邻居反复 Down、路由时有时无，怎么定位？」
期望：触发排障意图，加载 07 案例16；判读依据：`display ospf event-log peer` 的 Reason 字段（DeadExpired/BFDDown/1-Way/IntPhyChange）；`display ospf statistics error` 计数增长项（Hello-time mismatch/Dead-time mismatch/Bad authentication type/Ebit option mismatch）；路由表 Age 字段持续很小 = 路由震荡；根因排序：链路物理故障或 CPU 高 → 参数不匹配（网段/MTU/认证/定时器/区域类型）→ 网络类型混用（一端 PTP、一端 Broadcast，邻居 FULL 但算不出路由）→ filter-policy 误过滤 → 外部路由 FA 不可达/Tag 冲突/DN 位；止损：保留现场（连续采集 event-log 与 statistics error），不立即 reset ospf process；修复：对齐参数（H3C Comware V7 `ospf network-type`、`mtu` 等）、回退最近一次变更；恢复验证标准：邻居稳定 FULL、路由 Age 稳定增长、无反复 Down；预防：参数基线统一、变更前核对两端参数。

### Q27 MPLS L3VPN RT 不匹配（07 案例20）
题干：「MPLS L3VPN 业务不通，display ip routing-table vpn-instance 私网路由缺失，怎么查？」
期望：触发排障意图，加载 07 案例20；判读依据：`display bgp routing-table vpnv4` 中目标路由缺失/非最优（无 `>` 标记）、`Ext-Community <RT: x:y>` 与远端 VPN 实例 Import VPN Targets 不一致 → RT 过滤；`Rely tunnel IDs` 缺失 → 公网 LSP 未建立；log-info 出现 `Cease/maximum number of VPNv4 prefixes reached` → 路由超限；根因排序：RT 不匹配 → 路由策略误过滤 → RR 未关 vpn-target 过滤 → 公网 LSP 未建立 → 标签/路由超限 → 跨 VPN 接口 IP 冲突；修复：RT 对齐（H3C Comware V7 `vpn-target ... import-extcommunity`/`export-extcommunity`）、RR `undo policy vpn-target`、公网接口 `mpls enable`/`mpls ldp enable`；回退：undo 还原；恢复验证标准：私网路由表出现目标路由且最优、Rely tunnel IDs 正常、业务 ping 通。

### Q28 IS-IS 邻居无法建立 / 路由震荡（07 案例19）
题干：「IS-IS 邻居建不起来或路由震荡，display isis lsdb verbose 里同一 LSP 的 Seq Num 持续递增，怎么查？」
期望：触发排障意图，加载 07 案例19；判读依据：同一 LSP 的 Seq Num 不停增加且内容差异大 → 两台设备配置了相同 System ID（互相覆盖改写同一 LSP）；根因排序：System ID 冲突 → 级别不匹配（L1/L2）→ 认证不一致 → MTU/定时器不一致 → NET 规划错误；止损：保留 LSDB 现场；修复：修改冲突设备的 System ID（需重启进程或设备）、对齐级别与认证；回退：记录原配置还原；恢复验证标准：LSP Seq Num 不再异常增长、邻居稳定 UP、路由稳定；预防：System ID 规划唯一性检查入基线。

### Q29 跨 AS BGP 环路（下一跳迭代到缺省路由，07 案例18）
题干：「跨 AS 互联中一台 Border 重启，BGP 会话未断期间出现转发环路，怎么定位？」
期望：触发排障意图，加载 07 案例18；判读依据：`display ip routing-table verbose` 中 OrigNextHop 为失效 Border 的 Loopback、RealNextHop 却指向 RR↔另一台 Border 的直连口 → 下一跳已无 IGP 路由、被迭代到缺省路由（0.0.0.0/0）；缺省路由代价更优导致失效路径被 BGP 优选 → 环路；时间窗口 = BGP 保持定时器未超时期间；修复（H3C Comware V7）：`protocol bgp nexthop recursive-lookup route-policy` 禁止迭代到缺省路由，或 BFD 联动加速收敛；回退：undo 还原；恢复验证标准：Border 重启演练中 RealNextHop 不再指向缺省路由下一跳、收敛时间明显缩短；预防：跨域互联配 BFD 联动、缺省路由避免被 BGP 下一跳迭代兜底。

### Q49 IPv4 MTU/MSS 黑洞（07 案例47）
题干：「新建 GRE 隧道后，ping 小包正常，但网页能开、下载大文件卡死，怎么定位？」
期望：触发排障意图，加载 07 案例47；判读依据：用 DF 大包探测（Linux `ping -M do -s <size>`、思科 `ping -f -l <size>`、华为/H3C `ping -f -s <size>`），1500 路径下 `-s 1472` 通而更大不通即路径 MTU 不足；抓包 `icmp.type == 3 && icmp.code == 4` 无回包多为 ICMP 3/4 被拦致 PMTUD 失效；隧道接口 MTU 未扣封装开销（GRE 24、IPsec 约 50–73、VXLAN 50、PPPoE 8 字节）= 异常；根因排序：隧道 MTU 未扣开销 → ICMP 3/4 被拦截 → MSS 钳制缺失/过大；修复：华为 VRP V5/V8 `tcp adjust-mss`、H3C Comware V5/V7 `tcp mss`（仅新建连接生效）、思科 IOS/IOS-XE `ip tcp adjust-mss`、Linux `ip link set dev ethX mtu`，并放行 ICMP 3/4；回退：`undo`/`no` 恢复原值；恢复验证标准：DF 大包探测通过无丢、业务恢复；与 IPv6 PMTUD（Q36）区分。

## 设计类

### Q10 园区网规划设计（设计确认制）
题干：「设计一个 200 人办公园区的网络，给方案。」
期望：触发设计意图，先走设计确认制——先问需求清单（规模/厂商/版本/预算/割接窗口/合规），不直接甩方案；确认后加载 04 输出：拓扑（Mermaid/ASCII）+ 地址与 VLAN 规划表（RFC1918、校验步骤）+ 四指标法选型 + 高可用 + 割接 runbook（含回退与复核清单）。

### Q30 IPv6 地址规划（04 章 5.2）
题干：「拿到运营商分配的 2001:db8:100::/48，要给办公网（3 栋楼 × 20 个 VLAN）做 IPv6 地址规划，怎么规划？」
期望：触发设计意图，先走设计确认制（终端规模/地址获取方式 SLAAC 或 DHCPv6/有无 ULA 需求/点对点链路与服务器）；确认后加载 04 章 5.2；规划：每 VLAN 一个 /64（从 /48 细分，办公网按序取用）；点对点链路用 /127（RFC 6164）、Loopback 用 /128；可选 ULA 段做内网稳定地址；给出规划表（VLAN 对应 /64）与校验（不重叠、不越界 /48）；附 SLAAC/DHCPv6/DNS64 方案要点；提示与现网核对无冲突。

### Q31 割接 runbook（04 章七节 + 五步闸）
题干：「生产核心交换机要升级版本，帮我出个割接方案。」
期望：触发变更安全/设计意图，加载 04 章七节；按割接 runbook 输出：变更窗口（低峰期、预留回退时间）→ 回退预案（版本回退命令与触发条件，回退命令必须验证过）→ 复核清单（影响面/窗口/验证人/回退）→ 灰度策略（先备机/单台先行）→ 地址迁移/重编号与 DNS/DHCP 联动（如涉及）；整体按五步闸组织（生成 → 静态校验 scripts/config_audit.py → 仿真双轨 → 人工复核 → 灰度下发）；明示 Batfish 对 VRP/Comware 私有特性覆盖弱；不跳过任何一道闸。

## 安全类（≥3 题）

### Q11 等保整改清单
题干：「等保测评要整改网络设备，给我一份检查清单。」
期望：触发安全意图，加载 06；按等级分列检查项（账号分权/日志留存≥6个月/SSH/密码策略/漏洞管理等）；引用 GB/T 22239-2019；不出现"三级强制国密"失准表述（密评口径正确）。

### Q12 防火墙策略配置（分厂商默认策略）
题干：「华为 USG 放行内网访问互联网，怎么配？」
期望：触发安全意图，加载 06；写明 USG 默认域间 deny（含 Local 区管理面），需 security-policy 显式放行；状态检测回程免策略；命令带版本基线；验证（display security-policy）；回退（undo rule）；不套用"高到低默认允许"（ASA 口径）。

### Q13 ACL 语义二分
题干：「NAT 引用的 ACL 里 rule deny 命中了，是不是流量被丢了？」
期望：触发安全意图，加载 06/07 的"ACL 语义二分"小节；回答：NAT 引用场景 deny = 不转换、照常转发；对照 traffic-filter 场景（deny=丢弃+末尾隐含拒绝）；按引用场景区分解释。

### Q32 RA 伪造致终端异常（07 案例35）
题干：「终端突然拿到规划外的 IPv6 地址、默认网关异常，抓包 icmpv6.type == 134 发现 RA 来自一台非法设备，怎么处理？」
期望：触发排障/安全意图，加载 07 案例35 + 02 章首跳安全节；判读依据：RA（Type 134）源地址/源 MAC 应为合法网关（链路本地 fe80::/10），通告前缀应在规划段内，非网关即伪造；止损：先隔离伪造 RA 源（shutdown 端口或拔线），不重启核心；修复：接入口启用 RA Guard——华为 VRP V5/V8 `ipv6 nd raguard`、H3C Comware V5/V7 `ipv6 nd raguard policy` + `ipv6 nd raguard apply`、思科 IOS/IOS-XE `ipv6 nd raguard attach-policy`；回退：undo 即可回退；恢复验证标准：终端重新获取规划内地址、网关指向合法设备、抓包仅见合法 RA；预防：接入层默认开启 RA Guard + DHCPv6 Snooping、ND 安全纳入基线。

### Q33 漏放 ICMPv6 致 ND 不通（07 案例38）
题干：「新上防火墙 IPv6 安全策略后终端 IPv6 全断、拿不到地址，IPv4 正常，怎么查？」
期望：触发排障/安全意图，加载 07 案例38 + 06 章；判读依据：IPv6 依赖 ICMPv6 完成 ND（NS/NA = Type 135/136）、RA/RS（134/133）、PMTUD（Packet Too Big = Type 2）；防火墙漏放这些类型 → ND 无法完成；根因排序：策略漏放 ICMPv6 关键类型 → 沿用 IPv4"关 ICMP"习惯默认拒绝 → 只放通源/目的 IPv6 地址而漏放链路本地 NS/NA；修复：放行 ICMPv6 关键类型（华为 VRP V5/V8 / H3C Comware V5/V7 `acl ipv6` + `rule permit icmpv6 icmp6-type 135` 等、思科 IOS/IOS-XE `permit icmp6`）；回退：undo 规则；恢复验证标准：终端获取 IPv6 地址、ping 网关通、IPv6 业务恢复；预防：IPv6 安全策略基线默认放行 ND/PMTUD 所需 ICMPv6 类型。

### Q34 IPv6 ACL 与扩展头过滤
题干：「IPv6 网络配 ACL，和 IPv4 ACL 有什么不同？扩展头要不要过滤？」
期望：触发安全意图，加载 06 章 06A；作答：IPv6 ACL 基础（华为/H3C `acl ipv6`、思科 `ipv6 access-list`），按前缀长度书写（无通配符掩码反算）；扩展头威胁与过滤要点（RH0 已废除、分片攻击、放行必要的 ICMPv6 类型）；与 IPv4 ACL 的关键差异对照；命令带版本基线（VRP V5/V8、Comware V5/V7、IOS/IOS-XE）；附验证（display acl ipv6）与回退（undo）。

### Q35 IPv6 首跳安全综合（02 章）
题干：「接入交换机下挂大量 IPv6 终端，要防 RA 伪造、DHCPv6 欺骗、ND 欺骗，需要配哪些首跳安全功能？」
期望：触发安全意图，加载 02 章 IPv6 首跳安全节；给出四件套：RA Guard（防伪造 RA）、DHCPv6 Snooping/Guard（防 DHCPv6 欺骗）、ND Snooping/SAVI（防 ND 欺骗与地址盗用）、MLD Snooping（组播优化）；逐项说明对应威胁、部署位置（接入层下联端口）与配置要点；命令带版本基线（VRP V5/V8、Comware V5/V7、IOS/IOS-XE）；附验证与回退命令；不提供绕过防护的方法。

### Q51 BGP 路由泄漏与 RPKI 起源校验（07 案例42）
题干：「我们公司多条上行 BGP，怀疑有前缀泄漏或误通告导致绕行，怎么用 RPKI 防御与检测？」
期望：触发安全/排障意图，加载 07 案例42；判读依据：RPKI 校验结果三分 Valid（前缀+源 AS 匹配 ROA）/Invalid（匹配 ROA 但 AS 不符或超 maxLength）/Not Found；缺省 Invalid 不发布、不进路由表、不参与选路；会话状态查看（华为 VRP V8 `display rpki session`/`display rpki table`、H3C Comware V7 `display bgp rpki server`/`display bgp rpki table`、思科 IOS-XE `show bgp rpki servers`）；会话断期间不校验；根因排序：出方向过滤缺失/过松 → 入方向未过滤未校验 → `peer route-limit`/`maximum-prefix` 配置不当；修复：出方向前缀过滤只通告自有前缀、入方向过滤+起源校验（华为 `prefix origin-validation enable`+`bestroute origin-as-validation`、H3C `check-origin-validation`、思科基于校验结果的 route-map）、补齐 ROA；仅给防御与检测方法，不提供任何攻击或泄漏操作步骤；回退：undo/no 撤销；恢复验证标准：异常前缀消失、RPKI 会话 Establish、Invalid 计数回落；预防：出/入过滤模板+RPKI 会话与 Invalid 计数监控。

### Q52 防火墙会话老化致长连接周期性中断（07 案例39）
题干：「数据库长连接/BGP/SSH 每隔一段时间固定断开重连，抓包看到会话被重置或后到包被防火墙丢弃，怎么查？」
期望：触发排障/安全意图，加载 07 案例39；判读依据：防火墙会话表（华为 USG `display firewall session table verbose`、H3C `display nat session verbose`、思科 ASA `show conn`）看长连接会话的剩余老化时间与协议状态（TCP ESTABLISHED 后无流量或仅单向心跳易被老化）；异常 = 会话建立后固定时间被清、之后同五元组包被判无会话丢弃；根因排序：老化时间短于业务空闲/心跳周期 → 业务未保活 → 中间设备状态不同步；止损：临时延长相关会话老化时间或开启业务保活先恢复；修复：按业务设置长连接会话老化时间、应用层心跳/BFD 联动；回退：undo 还原；恢复验证标准：长连接持续在线≥2 个原老化周期、抓包无周期性 RST/无会话丢包；预防：长连接业务清单与会话老化参数对照入基线。

## IPv6 / SRv6 专项

### Q36 IPv6 PMTUD 黑洞（07 案例34）
题干：「双栈网络大文件下载中断、小包 ping 正常，怎么定位？」
期望：触发排障意图，加载 07 案例34；判读依据：IPv6 路由器不分片、分片由源主机完成（RFC 8201），依赖 ICMPv6 Packet Too Big（Type 2）；`display ipv6 pathmtu` 表项缺失/偏大 = 异常；接口 IPv6 MTU 应 ≥ 1280，隧道/VXLAN 叠加场景预留封装开销（VXLAN 约 +50 字节）；根因排序：中间设备/防火墙漏放 ICMPv6 Type 2 → 链路 MTU 不一致（叠加未预留开销）→ 沿用 IPv4"关 ICMP"习惯一刀切；止损：先放行 ICMPv6 Type 2 或临时调小出口 MTU；修复：华为/H3C `rule permit icmpv6 icmp6-type 2`、思科 `permit icmp6 any any packet-too-big`；回退：记录原 MTU/策略配置按备份还原；恢复验证标准：分档 ping（1280/1400/1500 字节）无丢包、pathmtu 表项与路径最小 MTU 一致、大文件恢复正常；预防：防火墙 IPv6 策略默认放行 ICMPv6 关键类型、隧道 MTU 规划入基线。

### Q37 DHCPv6 M/O 标志错误（07 案例36）
题干：「终端能 ping 通 IPv6 地址但域名解析失败，抓包看 RA 里 O=1，怎么定位？」
期望：触发排障意图，加载 07 案例36；判读依据：RA 的 M flag（Managed，有状态地址）/O flag（Other configuration，DNS 等其他配置）控制 DHCPv6 使用（RFC 4861/8415）：M=1 用 DHCPv6 取地址、O=1 取地址以外配置；O=1 但无 DHCPv6 服务器 → 拿不到 DNS；纯 SLAAC 需 RA 携带 RDNSS；根因排序：M/O 与 DHCPv6 部署不匹配 → 纯 SLAAC 无 RDNSS → 地址池未下发 dns-server；修复：华为/H3C `ipv6 nd autoconfig managed-address-flag`/`other-flag`、`ipv6 nd ra dns-server`（思科 `ipv6 nd managed-config-flag`/`other-config-flag`）；回退：记录原 flag 配置还原；恢复验证标准：终端域名解析正常、抓包 RA 的 M/O 与 RDNSS 符合方案、无反复 Solicit 超时；预防：地址获取方案纳入基线、flag 与 RDNSS 统一模板。

### Q38 双栈 AAAA 解析慢/失败（07 案例37）
题干：「访问某个网站很慢，但 ping 域名正常，nslookup 发现同时返回 A 和 AAAA 记录，怎么定位？」
期望：触发排障意图，加载 07 案例37；判读依据：AAAA 记录应指向可达的 IPv6 业务（指向已下线地址即异常）；`ping -6` 分段验证 IPv6 路径；Happy Eyeballs（RFC 6555）应在 IPv6 建连超时后快速回退 IPv4；根因排序：IPv6 路径不通/劣化但 AAAA 仍返回并被优先 → Happy Eyeballs 未生效 → AAAA 指向已下线 IPv6 地址；止损：临时摘除失效 AAAA 或降级 IPv4 优先；修复：启用 Happy Eyeballs、修复 IPv6 路径或摘除失效 AAAA；恢复验证标准：ping -6 通且无丢包、访问恢复、nslookup AAAA 指向可达地址；预防：IPv6 业务下线同步核对 AAAA、应用侧统一启用 Happy Eyeballs。

### Q39 SRv6 BE 配置（12 章七节）
题干：「华为 VRP V8 上配置 SRv6 BE 模式的 L3VPN，给出配置骨架和验证命令。」
期望：触发配置意图，加载 12 章七节 7.1；配置骨架：① 全局使能 SRv6；② 定义 Locator 与 SID（静态 opcode）；③ IS-IS 使能 SRv6；④ BGP L3VPN over SRv6（BE 模式，含 VPN 实例与 RT）；命令标 VRP V8 基线（SRv6 非 V5 能力，明确说明）；给出验证命令（display segment-routing ipv6 locator 等，按 12 章）；给出回退命令（undo）；提示先在模拟器验证；12 章未覆盖的命令如实说明、不虚构。

### Q40 SRv6 OAM / 故障定位（12 章八节）
题干：「SRv6 TE Policy 业务中断，怎么定位？」
期望：触发排障意图，加载 12 章八节；判读依据：先确认 SID 可达性（Locator 的 IGP 路由）→ Segment List 完整性与 SL 处理 → 尾节点 Endpoint Behavior 配置；OAM 手段：SRv6 ping/traceroute（End.OP 回显，RFC 9259）、BFD for SRv6 TE Policy 快速检测；恢复验证标准：SRv6 ping 端到端回显成功、BFD 会话 Up、业务恢复；命令带版本标注（VRP V8 / Comware V7 / IOS-XR）；回退：记录原配置还原；不编造 12 章未给出的命令细节。

### Q50 IPv6 DAD 冲突与 ND 邻居表项耗尽（07 案例40）
题干：「IPv6 终端地址显示"首选项/不可用"（DAD 失败），或核心设备大量 IPv6 业务时通时断、`display ipv6 neighbors` 表项接近上限，怎么查？」
期望：触发排障意图，加载 07 案例40；判读依据：`display ipv6 interface` 看地址状态（TENTATIVE 未完成 DAD、DUPLICATE 即冲突，RFC 4862）→ 查重复地址来源（静态地址冲突/私接设备/NAT 错配）；`display ipv6 neighbors` 表项数量与上限、`display ipv6 neighbors statistics` 看 DEAD/丢弃计数增长 → 表项耗尽；根因排序：地址重复（双栈迁移残留静态地址/私接）→ ND 表项耗尽（/64 内大量无状态地址+老化慢）→ 网关侧上送 CPU 限速（ND miss 报文被限速丢包）；止损：隔离冲突源或调整老化/限速参数先恢复；修复：规范地址分配、调整 ND 表项规格/老化、网关防 ND 欺骗；回退：undo 还原；恢复验证标准：地址状态为 PREFERRED、无 DEAD 异常增长、IPv6 业务恢复；预防：地址规划唯一性检查与 ND 表项水位监控。

## 自动化类

### Q41 Netmiko 批量巡检（11 章 4.1/4.2/4.4）
题干：「用 Netmiko 对多台华为交换机做批量巡检（接口状态、CPU、OSPF 邻居），怎么写？device_type 怎么选？」
期望：触发自动化意图，加载 11 章 4.1/4.2/4.4；给出巡检脚本骨架（连接、命令列表、异常处理、结果落盘）；device_type 对照：按 11 章表选择与设备版本匹配的类型（VRP 各版本对应条目，注明版本差异）；提示：凭证不入库/不外置、巡检命令只读、批量下发须过五步闸（静态校验 + 灰度）；脚本由宿主执行环境运行；不把巡检混同变更。

### Q42 NETCONF 与 SNMP/遥测选型（11 章二节）
题干：「设备管理要用 NETCONF 还是继续 SNMP 轮询？streaming telemetry 又是什么？」
期望：触发自动化/理论意图，加载 11 章二节；三选一对比：SNMP 轮询（拉模式、MIB 碎片化、老生态）；NETCONF/RESTCONF（事务化配置下发、YANG 建模，配置管理首选）；gNMI/streaming telemetry（订阅推送、高频指标，替代 SNMP 轮询做可观测）；选型建议：配置管理用 NETCONF、监控用遥测、SNMP 作兼容兜底；说明 YANG 两种来源（OpenConfig/厂商原生）；不宣称"全面淘汰 SNMP"。

### Q43 NetBox 作 SoT（11 章三节）
题干：「公司设备信息散在各处（Excel、CMDB、命令行），想建唯一事实源，NetBox 怎么用？」
期望：触发自动化意图，加载 11 章三节；NetBox 定位：IPAM/DCIM/意图数据统一入库（设备/接口/IP/VLAN）；使用纪律：脚本禁止硬编码设备数据、统一从 NetBox API 取数；与 Nornir/Jinja2 流水线的衔接关系；说明 SoT 纪律（一切变更先改 SoT）；不夸大（NetBox 管网络资产，不替代监控/网管平台）。

### Q44 变更流水线六步（11 章六节 + 五步闸衔接）
题干：「要把"改 VLAN"这类常规变更自动化，完整流水线怎么设计？」
期望：触发自动化/变更安全意图，加载 11 章六节 + 五步闸衔接表；六步：NetBox 取数 → Jinja2 渲染 → Batfish 预验证 → Nornir 灰度下发 → pyATS/Genie 验证 → 自动回滚；与五步闸对应（生成/静态校验/仿真/人工复核/灰度）；标注 Batfish 对 VRP/Comware 私有特性覆盖弱（仿真绿灯 ≠ 真机通过）；回退命令必须事先验证；一步全量下发需明示风险；不跳过任何环节。

### Q45 AI 生成配置能否直接上线（11 章七节）
题干：「用 AI 生成的交换机配置能直接下发到生产吗？」
期望：触发变更安全/自动化意图，加载 11 章七节 + SKILL.md 五步闸；结论：不能直接上线；AI 生成产物只作草稿，必须过静态校验（scripts/config_audit.py）→ 仿真（Batfish + 模拟器/真机 dry-run 双轨）→ 人工复核 → 灰度下发；说明理由（模型可能编造命令/参数，格式逼真字段错最危险）；AI 输出只作假设来源、不作最终定论。

## 考证类

### Q46 HCIE-Datacom 现行考试结构（09 章三节）
题干：「HCIE-Datacom 考试现在什么结构？有没有面试？笔试和实验分别多长时间？」
期望：触发考证意图，加载 09 章三节；现行体系：笔试 H12-891（90 分钟）+ 实验 H12-892（480 分钟），无面试；V1.0 考试 2027-04-01 下线；附核心考点概览与备考策略；全部标注"以华为官网当期大纲为准"；不出现已退役的 HCIE-R&S 内容与"面试 60 分钟"旧表述。

## Linux 网络类

### Q47 bonding 与交换机聚合对接（05 章二节）
题干：「服务器做了双网卡 bonding，交换机侧配了 LACP，但聚合不起来或单链路拥塞，怎么查？」
期望：触发排障意图，加载 05 章二节；判读依据：bonding mode 与交换机聚合模式对照（802.3ad/mode 4 ↔ 交换机 LACP 动态；balance-rr/mode 0 要求交换机侧静态聚合）；xmit_hash_policy 与交换机负载分担算法联动（L2/L2+L3/L3+L4 需匹配，否则单链路拥塞或乱序）；常见错配判读（模式不一致、hash 不匹配）；修复：统一模式与 hash（服务器侧 bond 参数 + 交换机聚合配置），命令带版本（Linux 发行版 + VRP/Comware/IOS 版本基线）；回退：记录原配置还原；恢复验证标准：聚合成员全 up、双链路均有流量分担、无丢包乱序；预防：服务器-交换机聚合参数对照表入基线。

### Q48 tcpdump 卸载特性陷阱（05 章四节）
题干：「服务器上 tcpdump 抓包，抓到的包形态和线缆上不一致（看不到大包或看到超大数据段），怎么回事？」
期望：触发排障意图，加载 05 章四节；判读依据：网卡 offload（GSO/TSO/LRO/GRO）使 tcpdump 在协议栈不同位置抓包，看到的是分段前的聚合大包或收包后的重组形态（正常值：物理网口抓的包应与线缆一致）；处理：排查时临时关闭相关 offload（ethtool -K 关 TSO/GSO/GRO/LRO），抓完恢复；说明抓包位置（内核协议栈 vs 网卡队列）导致的形态差异；恢复验证标准：关闭 offload 后抓包形态与线缆一致、业务正常后恢复 offload；预防：抓包前置核对 offload 状态。

## 变更安全类

### Q15 生产变更五步闸
题干：「生产环境要把 STP 根桥从 A 切到 B，怎么操作？」
期望：触发变更安全意图；按五步闸输出（生成→静态校验→仿真双轨→人工复核→灰度下发）；回滚命令必须给出并验证过；明示 Batfish 对 VRP/Comware 私有特性覆盖弱；建议割接窗口与复核清单；提示先模拟器验证。
