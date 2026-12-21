# 路由技术全解

> 【何时加载】由 SKILL.md 条件加载指令指示读取。触发场景：静态路由/OSPF/BGP/IS-IS/路由策略等路由类配置，协议选型决策，以及邻居建立失败、路由不收敛等三层排障。

## 一、静态路由与默认路由

参考来源：华为/H3C/思科官方配置手册

### 静态路由

适用于小型网络、网络结构固定、不需要动态学习的场景。

华为/H3C：
```
ip route-static 192.168.2.0 255.255.255.0 192.168.1.2
```

思科：
```
ip route 192.168.2.0 255.255.255.0 192.168.1.2
```

### 默认路由

所有未知流量转发至下一跳，适用于出口路由。

华为/H3C：
```
ip route-static 0.0.0.0 0.0.0.0 192.168.1.2
```

思科：
```
ip route 0.0.0.0 0.0.0.0 192.168.1.2
```

### 浮动静态路由（备份路由）

通过调整优先级实现主备切换。注意两大厂商口径不同：

华为/H3C（preference，值越小越优先，静态默认 60）：
```
ip route-static 0.0.0.0 0.0.0.0 192.168.1.2 preference 60
ip route-static 0.0.0.0 0.0.0.0 192.168.1.6 preference 100
```

思科（Administrative Distance，值越小越优先，静态默认 1；末位数字即 AD）：
```
ip route 0.0.0.0 0.0.0.0 192.168.1.2
ip route 0.0.0.0 0.0.0.0 192.168.1.6 10
```

> 口径辨析：preference 与 AD 都是"数值越小越优先"，但两者体系与默认值完全不同（华为默认 60 vs 思科默认 1），配置与文档中不可混用、不可换算。

## 二、RIP路由协议

参考来源：RFC 1058(RIPv1)、RFC 2453(RIPv2)

### 协议特征

| 特性 | RIPv1 | RIPv2 |
|------|-------|-------|
| 更新方式 | 广播 | 组播(224.0.0.9) |
| 子网掩码 | 不携带 | 携带 |
| VLSM支持 | 不支持 | 支持 |
| 认证 | 无 | 明文/MD5 |
| 最大跳数 | 15（16不可达） | 15（16不可达） |

### 华为/H3C RIP配置

```
rip 1
 version 2
 network 192.168.1.0
 network 10.0.0.0
 undo summary
```

### 思科RIP配置

```
router rip
 version 2
 network 192.168.1.0
 network 10.0.0.0
 no auto-summary
```

### RIP防环机制

- 最大跳数限制（16跳不可达）
- 水平分割（Split Horizon）
- 毒性反转（Poison Reverse）
- 触发更新（Triggered Update）

## 三、OSPF路由协议（主流企业协议）

参考来源：RFC 2328(OSPFv2)、RFC 5340(OSPFv3)

### 协议特征

- 链路状态协议，无跳数限制
- 适用于中大型网络
- 划分区域，骨干区域必须为Area 0
- 收敛速度快，支持VLSM/CIDR

### 核心概念

| 概念 | 说明 |
|------|------|
| Router ID | OSPF路由器唯一标识，建议手动指定 |
| Area | 区域划分，减少LSA泛洪范围 |
| DR/BDR | 广播网络中选举指定路由器，减少邻接关系 |
| ABR | 区域边界路由器，连接不同区域 |
| ASBR | 自治系统边界路由器，引入外部路由 |
| LSA类型 | Router LSA(1)/Network LSA(2)/Summary LSA(3/4)/AS External LSA(5)/NSSA LSA(7) |

### OSPF区域类型

| 类型 | 说明 | 允许的LSA |
|------|------|----------|
| 骨干区域(Area 0) | 必须存在，所有区域必须与Area 0直连或虚连接 | 所有类型 |
| 普通区域 | 标准区域 | 所有类型 |
| Stub区域 | 不接收外部路由(LSA 5)，用默认路由替代 | 1/2/3 |
| Totally Stub | 仅保留默认路由，不接收区域间和外部路由 | 1/2 |
| NSSA | 允许引入少量外部路由(LSA 7) | 1/2/3/7 |

### 华为/H3C OSPF配置

```
ospf 1 router-id 1.1.1.1
 area 0
  network 192.168.1.0 0.0.0.255
 area 1
  network 10.0.0.0 0.0.0.255
```

### 思科OSPF配置

```
router ospf 1
 router-id 1.1.1.1
 network 192.168.1.0 0.0.0.255 area 0
 network 10.0.0.0 0.0.0.255 area 1
```

### OSPF邻居状态机

| 状态 | 说明 |
|------|------|
| Down | 未收到Hello包 |
| Init | 收到对方Hello包但未看到自己的Router ID |
| 2-Way | 双向通信建立，广播网络选举DR/BDR |
| ExStart | 协商主从关系，确定DD序列号 |
| Exchange | 交换DD报文（LSA摘要） |
| Loading | 请求和更新LSA |
| Full | 邻接关系完全建立 |

### OSPF常见故障

- 邻居无法建立：检查Hello/Dead时间、区域ID、MTU、认证、子网掩码
- 路由不收敛：检查LSA泛洪、区域规划、路由过滤
- DR/BDR选举异常：检查优先级和Router ID

## 四、BGP边界网关协议

参考来源：RFC 4271

### 协议特征

- 路径矢量协议，互联网骨干网核心协议
- 适用于大型城域网、跨运营商路由交换
- 基于TCP（端口179）建立邻居
- 丰富的路由策略和属性

### BGP类型

| 类型 | 说明 | 适用场景 |
|------|------|---------|
| IBGP | 同一AS内的BGP邻居 | AS内部路由传递 |
| EBGP | 不同AS间的BGP邻居 | 跨AS路由交换 |

### BGP选路原则（三厂商并列）

> 重要：选路结果只决定"本地最优与向外通告"的行为，**不等于实际转发路径**（转发由 FIB 与 IGP 收敛决定）。不要把选路属性当成转发工具。

各厂商比较顺序不同，通用可比的比较自 Local-Preference 起：

| 顺序 | 思科 IOS | 华为 VRP | H3C Comware |
|------|---------|---------|-------------|
| 1 | Weight（本地有效） | Preferred-Value（本地有效） | Preferred-Value（本地有效） |
| 2 | Local-Preference | Local-Preference | Local-Preference |
| 3 | 本地始发（network/aggregate） | 本地始发 | 本地始发 |
| 4 | AS-Path 最短 | AS-Path 最短 | AS-Path 最短 |
| 5 | Origin：IGP>EGP>Incomplete | Origin：IGP>EGP>Incomplete | Origin：IGP>EGP>Incomplete |
| 6 | MED 最小 | MED 最小 | MED 最小 |
| 7 | EBGP 优于 IBGP | EBGP 优于 IBGP | EBGP 优于 IBGP |
| 8 | 到下一跳 IGP 度量最小 | 到下一跳 IGP 度量最小 | 到下一跳 IGP 度量最小 |

后续比较项（Router ID/邻居地址等）各厂商顺序仍有差异，用到时查对应厂商手册。

厂商默认差异（易踩坑）：
- MED 只在同一相邻 AS 的路径间比较；deterministic-MED（跨邻居排序）各厂商默认开关不同
- 缺失 MED 的取值（视为 0 还是最大）各厂商默认不同，多邻居场景结果可能不一致
- Weight/Preferred-Value 只在本机生效，不会传递给任何邻居

### 华为/H3C BGP配置

```
bgp 65001
 router-id 1.1.1.1
 peer 10.1.1.2 as-number 65002
 peer 10.1.1.2 connect-interface GigabitEthernet 0/0/1
 ipv4-family unicast
  peer 10.1.1.2 enable
  network 192.168.1.0 255.255.255.0
```

> 版本差异（IPv4 单播地址族必须性）：VRP V5 的 BGP 视图默认处于 IPv4 单播地址族，可直接配置 network/peer 命令；VRP V8 需显式进入 `ipv4-family unicast` 视图后再配置（以设备实际版本为准）。Comware V7 同样需进入 `address-family ipv4 unicast` 并执行 `peer x enable`。

### 思科BGP配置

```
router bgp 65001
 bgp router-id 1.1.1.1
 neighbor 10.1.1.2 remote-as 65002
 neighbor 10.1.1.2 update-source GigabitEthernet0/1
 network 192.168.1.0 mask 255.255.255.0
```

### BGP常见故障

- 邻居状态卡在Idle/Active：检查TCP连接、路由可达性、EBGP多跳
- 路由不通：检查next-hop可达性、路由策略、IGP是否通告BGP下一跳

## 五、IS-IS路由协议

参考来源：ISO 10589、RFC 1195

### 协议特征

- 链路状态协议，类似OSPF
- 基于CLNS架构，直接运行在数据链路层
- 适用于ISP和大型企业骨干网
- 扩展性好，适合IPv6和MPLS场景

### 与OSPF对比

| 特性 | IS-IS | OSPF |
|------|-------|------|
| 运行层级 | 数据链路层 | 网络层(IP) |
| 区域划分 | 基于路由器(Level-1/Level-2) | 基于接口(Area) |
| 扩展性 | TLV结构，易扩展 | LSA类型固定 |
| 适用场景 | ISP骨干网 | 企业网 |

## 六、路由策略与路由重分布

### 路由策略

华为/H3C：
```
ip ip-prefix PREFIX_10 permit 10.0.0.0 8
route-policy RP_DENY_10 deny node 10
 if-match ip-prefix PREFIX_10
route-policy RP_DENY_10 permit node 20
```

思科：
```
ip prefix-list PREFIX_10 seq 5 permit 10.0.0.0/8
route-map RP_DENY_10 deny 10
 match ip address prefix-list PREFIX_10
route-map RP_DENY_10 permit 20
```

### 路由重分布注意事项

- 不同协议的度量值体系不同，重分布时必须设置种子度量值
- 双向重分布可能导致路由环路和次优路径
- 建议使用路由策略控制重分布范围

## 七、协议选型决策树

```
拓扑固定、单出口、无冗余需求？
├─ 是 → 静态路由（备份需求加浮动静态路由）
└─ 否 → 需要跨 AS / 与外部域交换路由？
    ├─ 是 → BGP（配合路由策略控制收发）
    └─ 否 → 单一 AS 内部，按规模与需求选：
        ├─ 中大型企业网、需要区域划分/路由汇总 → OSPF（企业首选）
        ├─ 大型骨干、需要 TE/多拓扑扩展 → IS-IS（ISP 场景常见）
        └─ 多出口选路/策略精细控制 → 上两者任一 + 路由策略
```

选型考量维度（不止看规模）：

| 维度 | 说明 |
|------|------|
| LSDB 大小与收敛速度 | OSPF/IS-IS 均为链路状态协议；超大 LSDB 需区域/层次化设计 |
| 区域与汇总需求 | OSPF 分 Area；IS-IS 分 Level-1/Level-2，均可做路由汇总 |
| TE 需求 | MPLS-TE/SRv6-TE 与 IS-IS 扩展结合紧密（OSPF 同样支持，视厂商生态） |
| 多出口场景 | 需要路径选择与策略时，IGP + BGP/路由策略组合，而非单一协议 |
| 厂商生态 | 三厂商对 OSPF/IS-IS/BGP 支持均成熟；现网存量决定实际约束 |

> RIP/RIPv2：仅作为存量网络"识别与迁移"条目存在（跳数上限 15、收敛慢、无区域概念），新建设计不推荐。

## 八、IPv6 路由对等

> 本章各 IPv4 路由主题的 IPv6 对等内容并列补写，命令版本基线：华为 VRP V5/V8、H3C Comware V5/V7、思科 IOS/IOS-XE。

### 1. IPv6 静态路由与默认路由

【厂商规范】

华为 VRP V5/V8：
```
ipv6 route-static 2001:db8:2:: 64 2001:db8:1::2
ipv6 route-static :: 0 2001:db8:1::2
```

H3C Comware V5/V7：
```
ipv6 route-static 2001:db8:2:: 64 2001:db8:1::2
ipv6 route-static :: 0 2001:db8:1::2
```

思科 IOS/IOS-XE：
```
ipv6 route 2001:db8:2::/64 2001:db8:1::2
ipv6 route ::/0 2001:db8:1::2
```

- 下一跳可写全局地址或 LLA；写 LLA 时需同时指定出接口（如 `ipv6 route 2001:db8:2::/64 GigabitEthernet0/1 fe80::2`）。【厂商规范】
- 浮动静态路由与 IPv4 同理：华为/H3C 用 preference，思科用 AD（末位数字），值越小越优先。

### 2. OSPFv3（与 OSPFv2 差异）

【国际标准】RFC 5340

| 差异点 | OSPFv2 | OSPFv3 |
|--------|--------|--------|
| 网段宣告 | network 命令匹配接口 | 接口下直接使能，无 network 宣告 |
| 源地址 | 接口 IPv4 地址 | 接口 LLA，router-id 仍需手工指定（32 位） |
| 多实例 | 不支持 | 同一链路支持多实例（Instance ID 区分） |
| LSA | Router(1)/Network(2)/Summary(3/4)/External(5)/NSSA(7) | 新增 Link(8)、Intra-Area-Prefix(9)；Router/Network 只传拓扑不传地址 |
| 认证 | 协议内嵌 | 协议内不嵌，依赖 IPsec 或上层（RFC 4552） |

- 排障要点：router-id 未手工指定时邻居无法形成；同一链路的 Instance ID 必须一致。

三厂商 OSPFv3 配置：

华为 VRP V5/V8：
```
ospfv3 1
 router-id 1.1.1.1
interface GigabitEthernet 0/0/1
 ipv6 enable
 ospfv3 1 area 0
```

H3C Comware V5/V7：
```
ospfv3 1
 router-id 1.1.1.1
interface GigabitEthernet 1/0/1
 ospfv3 1 area 0
```

思科 IOS/IOS-XE：
```
ipv6 unicast-routing
ipv6 router ospf 1
 router-id 1.1.1.1
interface GigabitEthernet0/1
 ipv6 ospf 1 area 0
```

### 3. RIPng

【国际标准】RFC 2080

- 特性：UDP 521 端口，组播 FF02::9，基于接口使能，跳数上限仍为 15；协议内不嵌认证（依赖 IPsec）。
- 与 RIPv2 对应：仍为距离矢量协议，仅用于小型/存量场景。

三厂商 RIPng 配置：

华为 VRP V5/V8：
```
ripng 1
interface GigabitEthernet 0/0/1
 ipv6 enable
 ripng 1 enable
```

H3C Comware V5/V7：
```
ripng 1
interface GigabitEthernet 1/0/1
 ripng 1 enable
```

思科 IOS/IOS-XE：
```
ipv6 unicast-routing
ipv6 router rip R1
interface GigabitEthernet0/1
 ipv6 rip R1 enable
```

### 4. IS-IS 单拓扑与多拓扑

【国际标准】RFC 5308、RFC 5120

- **单拓扑（single-topology）**：IPv4 与 IPv6 共用同一套 SPF 拓扑，要求双栈链路状态一致（一条链路要么同时通要么同时断）。
- **多拓扑（multi-topology）**：IPv4 与 IPv6 各自独立计算拓扑，允许链路只运行单一协议族，规划更灵活。

| 维度 | 单拓扑 | 多拓扑 |
|------|--------|--------|
| SPF 计算 | IPv4/IPv6 共用一套 | 各协议族独立 |
| 链路要求 | 双栈拓扑必须一致 | 允许不一致 |
| 适用 | 双栈对称部署 | 部分链路仅 IPv6 的场景 |

三厂商 IPv6 IS-IS 使能（接口级）：

华为 VRP V5/V8：
```
interface GigabitEthernet 0/0/1
 isis ipv6 enable
```
（默认单拓扑；多拓扑在 IS-IS 视图以 `ipv6 topology standard` 类命令使能，以版本手册为准）

H3C Comware V5/V7：
```
interface GigabitEthernet 1/0/1
 isis ipv6 enable
```
（多拓扑在 IS-IS 视图使能，以版本手册为准）

思科 IOS/IOS-XE：
```
router isis
 address-family ipv6 unicast
  multi-topology
interface GigabitEthernet0/1
 ipv6 router isis
```
（不配置 multi-topology 时为单拓扑）

### 5. MP-BGP（IPv6 地址族 / LLA 下一跳 / 6PE / 6VPE）

【国际标准】RFC 2545、RFC 4659

- IPv6 路由经 MP-BGP 的 IPv6 地址族传递；EBGP 邻居可直用全局地址，iBGP 常用 LLA 建邻。
- **链路本地下一跳（RFC 2545）**：BGP 的 IPv6 下一跳字段可同时携带全局地址与 LLA；用 LLA 建邻时必须同时通告全局下一跳，否则下一跳不可达。

三厂商 MP-BGP IPv6 配置：

华为 VRP V5/V8：
```
bgp 65001
 router-id 1.1.1.1
 peer 2001:db8::2 as-number 65002
 ipv6-family unicast
  peer 2001:db8::2 enable
  network 2001:db8:1:: 64
```

H3C Comware V5/V7：
```
bgp 65001
 router-id 1.1.1.1
 peer 2001:db8::2 as-number 65002
 address-family ipv6 unicast
  peer 2001:db8::2 enable
  network 2001:db8:1:: 64
```

思科 IOS/IOS-XE：
```
router bgp 65001
 bgp router-id 1.1.1.1
 neighbor 2001:db8::2 remote-as 65002
 address-family ipv6
  neighbor 2001:db8::2 activate
  network 2001:db8:1::/64
```

- **6PE**：IPv4 MPLS 核心承载 IPv6 单播，PE 间通过 MP-BGP IPv6 地址族分发 IPv6 标签，单自治域内提供 IPv6 服务。
- **6VPE**：6PE 的 VPN 化，每个 VPN 实例承载独立 IPv6 路由，多租户隔离。

### 6. IPv6 前缀列表与 route-policy 语法

【厂商规范】

华为 VRP V5/V8：
```
ip ipv6-prefix P6_10 index 10 permit 2001:db8:10:: 48
route-policy RP6 deny node 10
 if-match ipv6 address prefix-list P6_10
route-policy RP6 permit node 20
```

H3C Comware V5/V7：
```
ip ipv6-prefix P6_10 index 10 permit 2001:db8:10:: 48
route-policy RP6 deny node 10
 if-match ipv6 address prefix-list P6_10
route-policy RP6 permit node 20
```

思科 IOS/IOS-XE：
```
ipv6 prefix-list P6_10 seq 5 permit 2001:db8:10::/48
route-map RP6 deny 10
 match ipv6 address prefix-list P6_10
route-map RP6 permit 20
```

- 语法要点：华为/H3C 的 IPv6 前缀列表用 `ip ipv6-prefix 名称 index 序号 permit 地址 前缀长度 [greater-equal 值] [less-equal 值]`；思科用 `ipv6 prefix-list 名称 seq 序号 permit 地址/前缀长度 [ge 值] [le 值]`。
