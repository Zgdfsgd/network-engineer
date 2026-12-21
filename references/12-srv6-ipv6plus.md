# SRv6 与 IPv6+（Segment Routing over IPv6）

> 【何时加载】由 SKILL.md 条件加载指令指示读取。触发场景：SRv6 / SRv6 BE / SRv6 TE Policy / SRv6 L3VPN / SRv6 EVPN 的配置与排障，SRH / SID / Locator / Function / Endpoint Behavior 等概念，G-SRv6 压缩 SID，SRv6 与 MPLS 选型与迁移，IPv6+ 承载（广域/城域/云网），SRv6 OAM / BFD 与故障定位，以及三厂商 SRv6 命令对照。

参考来源：【国际标准】RFC 8402（SR 架构）、RFC 8754 / RFC 8986（SRv6 网络编程与 Endpoint Behavior）、RFC 8200（IPv6）、RFC 9252（基于 SRv6 的 BGP 叠加业务）、RFC 9256（SR Policy 架构）、RFC 9259（SRv6 OAM）、RFC 4271（BGP）、RFC 7432（EVPN）、RFC 4364（BGP/MPLS IP VPN）、RFC 5880（BFD）；【厂商规范】华为 VRP V8、H3C Comware V7、思科 IOS-XR 官方配置指南；【官方教材】各厂商 SRv6 规划与部署资料；【实战经验】现网 SRv6 部署与排障通用方法。

---

## 一、SRv6 概述

SRv6（Segment Routing over IPv6）把"段路由（Segment Routing）"的源路由思想直接搬进 IPv6 数据面：路径由一组有序的 **SID（Segment Identifier，段标识）** 表达，封装在 IPv6 头之后新增的 **SRH（Segment Routing Header，段路由扩展头）** 里，沿途节点按 SID 逐段转发。控制面不再需要 LDP / RSVP-TE 这类独立信令协议，路由信息靠 IGP（IS-IS / OSPFv3）与 BGP 扩展传播。

一句话定位：**MPLS 用"标签"表达路径，SRv6 用"IPv6 地址（SID）"表达路径，且 SID 自带语义、可编程**。【国际标准】RFC 8402 / RFC 8754 / RFC 8986

关键特征：
- 数据面复用 IPv6（RFC 8200），无需 MPLS 标签栈，天然可跨非 MPLS 域；
- SID 同时承载"可达性（Locator）"与"本地动作（Function）"两层语义；
- 与 IGP/BGP 自然融合，端到端可编程（网络编程）。

---

## 二、SID、Locator、Function 与 SRH 报文结构

### 2.1 SID 结构：LOC : FUNC : ARG

一个 SID 就是一个 128 位 IPv6 地址，被划分为三段（【国际标准】RFC 8986）：

| 段 | 作用 | 说明 |
|----|------|------|
| **Locator（定位段）** | 路由可达性 | 像普通 IPv6 前缀一样被 IGP 通告，负责把报文"送到这台节点" |
| **Function（功能段）** | 本地行为 | 标识到达该节点后要执行的 Endpoint Behavior（如 End / End.DT4） |
| **ARG（参数段，可选）** | 行为参数 | 传给 Function 的可选参数，部分行为使用 |

```
|←—————— Locator ——————→|←—— Function ——→|←—— ARG ——→|
  128 位 IPv6 地址（SID）
```

> Locator 长度不固定，常见按 /64 或更短规划；Function 与 ARG 落在 Locator 前缀之后的低位。Locator 决定"到哪台节点"，Function 决定"到了之后干什么"——这是 SRv6 与"纯地址"最本质的区别。

### 2.2 SRH 报文结构

SRH 是 IPv6 的一种扩展头（IPv6 Next Header 值 43，Routing Type 4），定义见【国际标准】RFC 8754。报文结构示意（每行 32 位）：

```
 0                   1                   2                   3
 0 1 2 3 4 5 6 7 8 9 0 1 2 3 4 5 6 7 8 9 0 1 2 3 4 5 6 7 8 9 0 1
+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+
| Next Header   |  Hdr Ext Len  | Routing Type=4| Segments Left |
+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+
|  Last Entry   |     Flags     |              Tag              |
+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+
|                                                               |
|              Segment List[0] （128 位 IPv6 地址 = 末段 SID）     |
|                                                               |
|                                                               |
+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+
|                             ……                                |
+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+
|                                                               |
|             Segment List[n] （128 位 IPv6 地址 = 首段 SID）      |
|                                                               |
|                                                               |
+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+
|                                                               |
|           可选 TLV 对象（如 HMAC、Padding）—— 长度可变            |
|                                                               |
+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+
```

字段要点：
- **Segments Left（SL）**：剩余待处理段数，报文"指针"；
- **Last Entry**：Segment List 最后一个有效下标（= 段数 - 1）；
- **Segment List**：从下标 0 到 n 排列的 SID 列表，下标 0 是路径终点（末段 SID），n 是路径起点（首段 SID）；转发时外层 IPv6 目标地址（DA）始终指向"当前要处理的下一段 SID"；
- **Flags / Tag**：标记位与业务标签；
- **可选 TLV**：用于校验（HMAC）、填充等，可省略。

> 转发核心动作：节点收到报文，DA 命中本地 SID，执行对应 Endpoint Behavior；需继续转发时令 SL 减 1、把 DA 改写为 Segment List[SL]，再按新 DA 转发。SL=0 时到达末段，执行尾节点行为（如解封装查 VRF）。

### 2.3 Endpoint Behavior 语义表

Endpoint Behavior 定义节点收到本地 SID 后要执行的具体动作，由【国际标准】RFC 8986 统一规定。常用行为及语义：

| Behavior | 名称语义 | 动作 | 典型用途 |
|----------|---------|------|---------|
| **End** | 端点（基础转发） | SL 减 1，DA 改为下一 SID，按 DA 查表转发 | 路径中间节点逐段转发；SRv6 BE 的隐式动作 |
| **End.X** | 三层交叉连接 | 类似 End，但固定从指定出接口/邻居转发（不查表） | 邻接 SID，构造显式路径（TE） |
| **End.T** | 指定表查找 | 类似 End，但在指定路由表（VRF）中查表 | 特定转发表转发 |
| **End.DX4 / End.DX6** | 解封装 + 三层交叉连接 | 剥外层 IPv6+SRH，将内层 IPv4/IPv6 从指定邻接转发 | PE-CE 方向全局 IPv4/IPv6 接入 |
| **End.DT4 / End.DT6** | 解封装 + 指定表查找 | 剥外层，内层 IPv4/IPv6 在指定 VRF 表查找转发 | L3VPN 服务 SID（PE 收尾） |
| **End.DT46** | 解封装 + IPv4/IPv6 表查找 | 同上，同时支持双地址族 | 双栈 L3VPN |
| **End.DX2** | 解封装 + 二层交叉连接 | 剥外层，内层以太帧从指定出接口/邻居转发 | EVPN VPWS（点到点） |
| **End.DT2U / End.DT2M** | 解封装 + 二层表查找 | 剥外层，内层以太帧按 MAC 表单播/组播泛洪 | EVPN ELAN（多点到多点） |
| **End.B6.Encaps / End.B6.Encaps.Red** | 绑定 SRv6 Policy 的封装端点 | 把流量封装/绑定进指定 SRv6 Policy | Policy 引流与嵌套 |
| **End.OP** | OAM 端点 | 用于 SRv6 ping / traceroute 回显 | SRv6 OAM（RFC 9259） |

**口味（Flavor）**：对行为的可选修饰，最常见两种：
- **PSP（Penultimate Segment Pop，倒数第二段弹出）**：在倒数第二个 SID 节点就弹出 SRH，减轻尾节点处理负担；
- **USD（Ultimate Segment Decapsulation，末段解封装）**：尾节点解封装时剥掉 SRH。

> 记法：`End` 族是"沿路转发"，`End.DX/End.DT` 族是"到头解封装"（D = Decapsulation，X = cross-connect 交叉连接，T = table 查表）。L3VPN 收尾用 End.DT4/DT6，EVPN 收尾用 End.DX2 / End.DT2U。

---

## 三、SRv6 BE vs SRv6 TE / Policy

### 3.1 机制差异

| 维度 | SRv6 BE（Best Effort） | SRv6 TE / Policy |
|------|------------------------|------------------|
| 路径来源 | IGP 最短路径（自动） | 显式 SID 列表（控制器或人工指定） |
| SID 列表 | 通常仅 1 段（远端 PE 的服务 SID） | 多段（End / End.X 组合） |
| 沿途状态 | 中间节点无 per-flow 状态，仅按 Locator 前缀路由转发 | 沿途按 SID 列表逐段执行 End/End.X |
| 转发依据 | 外层 DA = 远端服务 SID，IGP 收敛自愈 | 外层 DA + SRH Segment List，路径可编程 |
| 等价类比 | 类似 MPLS 的 LDP 最优路径 L3VPN | 类似 MPLS-TE / SR-MPLS Policy |
| 复杂度 | 低，易部署 | 高，需路径规划与引流 |

### 3.2 适用场景

- **SRv6 BE**：绝大多数普通 VPN 业务，要求快速开通、随 IGP 自动选路与自愈，对时延/带宽无硬性 SLA 约束。典型为"L3VPN over SRv6 BE"。
- **SRv6 TE / Policy**：对时延、带宽、可靠性有明确 SLA 的关键业务（政企专线、金融骨干、云间高优先级流量），需要显式路径、流量调度、负载均衡、主备路径切换。

### 3.3 选型判据

```
业务有显式路径/SLA 诉求（低时延、带宽保障、路径指定、主备）？
├─ 否 → SRv6 BE（最短路径，随 IGP 收敛，运维最简）
└─ 是 → SRv6 TE Policy（显式 Segment List + 着色引流）
        常见组合：默认业务走 BE，关键/大客户业务走 TE Policy（按 Color 分流）
```

> 补充判据：可用性要求高、需要 BFD 快速故障切换时倾向 TE Policy；仅求"替代 MPLS LDP 的最优路径 VPN"，BE 即可满足。

---

## 四、SRv6 L3VPN / EVPN 与 G-SRv6

### 4.1 SRv6 L3VPN（数据面与控制面）

- **控制面**：PE 间沿用 MP-BGP（VPNv4 / VPNv6 地址族，【国际标准】RFC 4271 / RFC 4364 的 SRv6 扩展），VPN 路由携带两类关键信息：
  1. **下一跳**：远端 PE 的 Locator（可被 IGP 路由到达）；
  2. **服务 SID**：远端 PE 上为该 VPN 实例分配的解封装 SID（End.DT4 / End.DT6），经 BGP Prefix-SID 属性的 SRv6 L3 Service TLV 通告（【国际标准】RFC 9252）。
- **数据面**：外层 IPv6 头 DA = 远端 PE 的服务 SID，内层为用户原始 IPv4/IPv6 报文。沿途节点按 Locator 前缀普通 IPv6 路由转发，无需任何 VPN 状态；到达远端 PE 后命中 End.DT4/DT6，剥外层、在对应 VRF 查表转发给 CE。

> 要点：中间 P 节点完全无 VPN 感知，只做普通 IPv6 转发——这是 SRv6 相对 MPLS L3VPN 最直观的简化。

### 4.2 SRv6 EVPN（数据面与控制面）

- **控制面**：沿用 EVPN BGP 地址族（【国际标准】RFC 7432）的 RT/RD、以太网段、MAC/IP 通告机制，新增 SRv6 SID 扩展（【国际标准】RFC 9252），通告的服务 SID 为二层收尾行为：ELAN 用 End.DT2U / End.DT2M，VPWS 用 End.DX2。
- **数据面**：外层 IPv6 封装承载内层以太帧，SID 指示远端 VTEP 执行二层解封装与查表/泛洪。等价于"VXLAN-EVPN 的 SRv6 版"，Underlay 用 SRv6 替代 VXLAN/UDP。

> 承载选择：DCI / 云网 / 新建 IPv6-only 网络可考虑 SRv6-EVPN；存量 VXLAN 网络若要统一 Underlay 为 SRv6 再逐步迁移（见第五章迁移路径）。

### 4.3 G-SRv6（压缩 SID）原理级概述

SRv6 的争议点是 SRH 开销：每个 SID 128 位，多段路径时 SRH 变长，影响转发效率与小包吞吐。**压缩 SID** 解决思路：把 SID 拆成"**公共前缀（Common Prefix）+ 可压缩 SID 单元**"，公共前缀只在头部出现一次，SRH 里用**一个 128 位容器装多个短 SID**。

- **G-SRv6（Generalized SRv6，广义压缩 SID）**：以 32 位 G-SID 为基本单元，一个 128 位容器承载多个 G-SID；
- **uSID（Micro-SID）**：以 16 位 micro-SID 为基本单元，容器内装更多短 SID；
- 配套行为：**COC（Continue of Compression，继续压缩）** 表示"沿用当前公共前缀、只换短 SID"，**NEXT-C-SID** 表示"跳到下一个容器"。

效果：SRH 长度显著压缩，缓解头开销，同时保留 SID 可编程性。压缩 SID 的规范见 IETF SPRING 工作组 Compressed SRv6 系列文档（具体 RFC 编号以当期 RFC 目录为准）。

---

## 五、与 MPLS 的对比与迁移路径

### 5.1 对比表

| 维度 | MPLS（LDP / RSVP-TE / SR-MPLS） | SRv6 |
|------|--------------------------------|------|
| 数据面 | 32 位标签栈（MPLS 头） | 128 位 SID 列表（IPv6 SRH 扩展头） |
| 控制面 | LDP / RSVP-TE 信令，或 IGP SR 扩展 | IGP（IS-IS / OSPFv3）+ BGP 扩展，无独立信令 |
| 承载 | 需链路 MPLS 使能，跨域受标签分发约束 | 纯 IPv6，可跨非 MPLS 域，天然跨域 |
| 可编程性 | 标签无语义，需控制器映射 | SID 自带 Locator+Function 语义，端到端可编程 |
| 头开销 | 标签小，开销低 | SRH 较大（可用压缩 SID 缓解） |
| 生态/存量 | 成熟、部署广、运维经验足 | 新兴、IPv6+ 与云网场景增长快 |

> 结论：SRv6 不是"全面取代 MPLS"的简单升级，而是"IPv6 演进 + 云网一体 + 可编程"场景下的新选择；存量 MPLS 网络与 SRv6 可长期共存、按需迁移。

### 5.2 迁移路径（MPLS → SRv6）

典型渐进路径，避免一次性推倒重建：

1. **规划先行**：统一 IPv6 Locator 规划（节点 /64 或更短前缀 + Function 段），Underlay IGP 升级到支持 SRv6 的版本；
2. **边界双栈**：核心/汇聚设备先开双栈，打通 IPv6 可达性与 SRv6 能力；
3. **SRv6 试点**：新开通的 VPN 业务直接采用 SRv6 BE（与存量 MPLS 业务并存）；
4. **关键业务上 Policy**：对 SLA 敏感业务引入 SRv6 TE Policy，替代原有 MPLS-TE；
5. **存量迁转**：存量 MPLS L3VPN 通过域内/域间过渡方案（如 SR-MPLS 与 SRv6 互通、6PE/6VPE 过渡）分批迁到 SRv6；
6. **收尾下线**：业务全部迁完后，逐步下线 LDP / RSVP-TE 信令，收敛为统一 SRv6 数据面。

> 迁移风险点：Locator 规划变更影响大（要重配 SID 并重通告），务必一次规划到位；迁移窗口内 SR-MPLS 与 SRv6 的互通/域间对接要提前在测试环境验证。

---

## 六、IPv6+ 承载场景

"IPv6+" 是行业对"基于 IPv6 的增强能力集合"的统称口径（【厂商规范】/【实战经验】），SRv6 是其中最核心的数据面技术，典型承载场景：

| 场景 | 承载诉求 | SRv6 落点 |
|------|---------|----------|
| 广域网（骨干） | 跨域、跨厂商、源路由 TE、VPN 承载 | SRv6 TE Policy 做时延/带宽调度，L3VPN/EVPN 做业务承载 |
| 城域网 | 5G 承载、政企专线、家庭宽带业务聚合 | SRv6 L3VPN/EVPN + Policy 差异化 SLA |
| 云网 / 云网一体 | 云专线、云间互联（DCI）、上云入云 | SRv6 作为 Underlay/Overlay 统一承载，打通云内与云间 |

> "IPv6+" 还常聚合网络切片、随流检测（IFIT）、APN6、BIERv6、确定性网络等增强能力，但本章聚焦 SRv6 本身；其余增强能力与本章关系较弱，按需另行查阅。

---

## 七、三厂商配置骨架与验证命令

> 命令基线：华为 **VRP V8**、H3C **Comware V7**、思科 **IOS-XR**。命令树随设备型号（如 NE / CE / AR / 路由器平台）与具体小版本存在差异，拿不准处一律"以厂商当期文档为准"。示例 SID 均为文档演示地址，现网需按 Locator 规划替换。

### 7.1 华为 VRP V8

```text
# ① 全局使能 SRv6 与 IPv6
ipv6
segment-routing ipv6

# ② 定义 Locator 与 SID（静态 opcode）
segment-routing ipv6
 locator PE1 ipv6-prefix 2001:DB8:1::1 64 static 32
  opcode 1 end psp
  opcode 2 end.dt4 vpn-instance vpna        # 华为：行为用点号 end.dt4

# ③ IS-IS 使能 SRv6（直接在 isis 视图下）
isis 1
 cost-style wide
 network-entity 49.0001.0000.0000.0001.00
 ipv6 enable topology standard
 segment-routing ipv6 locator PE1

# ④ BGP L3VPN over SRv6（BE 模式）
bgp 100
 router-id 1.1.1.1
 peer 2001:DB8:0::2 as-number 100
 peer 2001:DB8:0::2 connect-interface LoopBack0
 ipv4-family vpn-instance vpna
  peer 10.1.1.2 as-number 65001
  segment-routing ipv6 locator PE1
  segment-routing ipv6 best-effort          # BE 模式关键字

# ⑤ SRv6 TE Policy
segment-routing ipv6
 srv6-te-policy locator PE1
 segment-list SL1
  index 5 sid 2001:DB8:2::2
  index 10 sid 2001:DB8:3::3
 srv6-te policy policy1 endpoint 2001:DB8:4::4 color 100
  candidate-paths
   preference 100
    explicit segment-list SL1
```

华为 VRP V8 验证命令：

```text
display segment-routing ipv6 locator           # 查看 Locator 与 SID 分配
display segment-routing ipv6 local-sid         # 查看本地 SID 表（End 行为）
display isis segment-routing ipv6 capability   # 查看 IS-IS SRv6 能力/邻居
display bgp ipv4 vpn-instance vpna routing-table
display srv6-te policy                         # 查看 SRv6 TE Policy
display srv6-te policy forwarding              # 查看 Policy 转发状态
```

### 7.2 H3C Comware V7

```text
# ① 全局使能 SRv6
segment-routing ipv6
 locator loc1 ipv6-prefix 2001:DB8:1::1 64 static 32
  opcode 1 end psp
  opcode 2 end-dt4 vpn-instance vpna        # H3C：行为用连字符 end-dt4

# ② IS-IS 使能 SRv6（在 IPv6 地址族视图下）
isis 1
 cost-style wide
 network-entity 49.0001.0000.0000.0001.00
 address-family ipv6 unicast
  segment-routing ipv6 locator loc1

# ③ BGP L3VPN over SRv6（BE）
bgp 100
 router-id 1.1.1.1
 peer 2001:DB8:0::2 as-number 100
 address-family vpnv4
  peer 2001:DB8:0::2 enable
 ip vpn-instance vpna
  route-distinguisher 100:1
  vpn-target 100:1 import-extcommunity
  vpn-target 100:1 export-extcommunity
 address-family ipv4 unicast
  segment-routing ipv6 locator loc1        # 通告 SRv6 SID

# ④ SRv6 TE Policy
segment-routing ipv6
 traffic-engineering
  segment-list SL1
   index 5 sid ipv6 2001:DB8:2::2
   index 10 sid ipv6 2001:DB8:3::3
  policy POLICY1
   color 100 end-point ipv6 2001:DB8:4::4
    candidate-paths
     preference 100
      explicit segment-list SL1
```

H3C Comware V7 验证命令：

```text
display segment-routing ipv6 locator
display segment-routing ipv6 local-sid end
display isis process 1 segment-routing ipv6
display bgp routing-table ipv4 vpn-instance vpna
display segment-routing ipv6 traffic-engineering policy
```

### 7.3 思科 IOS-XR

```text
# ① 全局 SRv6：封装源地址 + Locator（行为在 locator 下以 behavior 指定）
segment-routing
 srv6
  encapsulation
   source-address 2001:DB8:1::1
  locators
   locator LOC1
    micro-segment behavior unode psp-usd     # 基础 End 行为
    prefix 2001:DB8:1::/64
!
# ② IS-IS 使能 SRv6
router isis 1
 is-type level-2-only
 net 49.0001.0000.0000.0001.00
 address-family ipv6 unicast
  metric-style wide
  segment-routing srv6
   locator LOC1
!
# ③ BGP L3VPN over SRv6
router bgp 100
 bgp router-id 1.1.1.1
 address-family vpnv4 unicast
  segment-routing srv6
   locator LOC1
   alloc mode per-ce
 neighbor 2001:DB8:0::2
  remote-as 100
  update-source Loopback0
  address-family vpnv4 unicast
!
# ④ SRv6 TE Policy
segment-routing
 traffic-eng
  segment-lists
   srv6
    path SL1
     index 5 sid 2001:DB8:2::2
     index 10 sid 2001:DB8:3::3
  policies
   policy POLICY1
    color 100 end-point ipv6 2001:DB8:4::4
     candidate-paths
      preference 100
       explicit segment-list SL1
```

思科 IOS-XR 验证命令：

```text
show segment-routing srv6 locator
show segment-routing srv6 sid
show isis segment-routing srv6                 # 以当期文档为准
show bgp vpnv4 unicast
show segment-routing traffic-eng policy
```

### 7.4 三厂商差异对照表

| 项目 | 华为 VRP V8 | H3C Comware V7 | 思科 IOS-XR |
|------|-------------|----------------|-------------|
| 全局使能 | `segment-routing ipv6` | `segment-routing ipv6` | `segment-routing` → `srv6` |
| Locator 定义 | `locator x ipv6-prefix ... static 32` | 同左 | `locator` + `micro-segment behavior` + `prefix` |
| End 行为指定 | `opcode N end psp` | 同左 | `micro-segment behavior unode psp-usd` |
| 服务 SID 关键字风格 | 点号 `end.dt4` / `end.dx4` | 连字符 `end-dt4` / `end-dx4` | 连字符行为名 `end-dt4` |
| IS-IS 使能位置 | isis 视图下直接 `segment-routing ipv6 locator` | IPv6 地址族视图下 | `address-family ipv6` → `segment-routing srv6` → `locator` |
| BGP 通告 SID | 地址族下 `segment-routing ipv6 locator` / `best-effort` | 地址族下 `segment-routing ipv6 locator` | `segment-routing srv6` → `locator` / `alloc mode` |
| TE Policy 配置入口 | `srv6-te-policy` / `srv6-te policy` | `traffic-engineering` → `policy` | `traffic-eng` → `policies` |
| 验证命令前缀 | `display segment-routing ipv6 ...` | `display segment-routing ipv6 ...` | `show segment-routing srv6 ...` |

> 华为与 H3C 同为 `display` 风格但行为关键字、IS-IS 使能位置、TE Policy 视图树不同；思科为 `show` 风格且 Locator 需显式 `behavior`。逐条差异以"以厂商当期文档为准"兜底。

---

## 八、SRv6 OAM / BFD 与故障定位要点

### 8.1 SRv6 ping / tracert

SRv6 OAM 依据【国际标准】RFC 9259，用 ICMPv6 报文携带 SRH 完成链路/路径探测，端点行为 End.OP：

- **SRv6 ping**：向目标 SID 发 ICMPv6 Echo Request（携带 SRH），验证某段 SID / 整条路径的可达性；
- **SRv6 tracert**：沿 SID 列表逐段探测，定位具体哪一段（哪个节点/邻接）丢包或不可达。

三厂商均提供 SRv6 ping / tracert 类命令（如 `ping` / `tracert` 的 SRv6 扩展形态），**具体命令语法与参数以各厂商当期文档为准**。

### 8.2 BFD for SRv6 TE Policy

对 SRv6 TE Policy 做快速故障检测（毫秒级），触发主备路径切换，遵循 BFD 基础（【国际标准】RFC 5880）与 SR Policy 架构（【国际标准】RFC 9256）：

- 在 SRv6 TE Policy 的候选路径上使能 BFD 检测，检测点探测 Policy 端到端连通性；
- 检测失败即触发候选路径/Policy 切换，实现快速收敛，弥补 IGP 收敛偏慢的短板；
- 三厂商均在 Policy 配置内提供 BFD 使能子命令，具体参数（检测倍数/间隔/判别子标识等）以厂商当期文档为准。

### 8.3 故障定位要点

排查 SRv6 问题遵循"**分层定位，逐层排查**"，从数据面可达性 → 控制面通告 → 转发行为逐层看：

| 排查层 | 检查点 | 判读依据 |
|--------|--------|---------|
| IPv6 Underlay 可达性 | IPv6 路由表 / ping 远端 Locator | Locator 前缀是否被 IGP 正确通告、路由是否收敛 |
| IS-IS SRv6 能力 | 邻居 SRv6 能力协商 | 两端是否都宣告 SRv6 能力、Locator 是否一致下发 |
| 本地 SID | local-sid 表 | 服务 SID（End.DT4 等）是否已生成、Function 是否正确 |
| BGP 通告 | VPN 路由 / EVPN 路由 | 路由是否带 SRv6 SID、下一跳（远端 Locator）是否可达 |
| 数据面转发 | SRv6 ping/tracert、抓包看 SRH | SID 列表、SL 计数、外层 DA 是否逐段正确变化 |
| Policy 状态 | Policy 转发状态 / BFD | Segment List 是否有效、是否有可用的候选路径 |

> 高频误区：① Locator 未在 IGP 通告，导致外层 DA 不可达、VPN 不通；② 服务 SID 的 Function 配错（如把 L3VPN 的 End.DT4 配成 End），报文到达尾节点后查不到 VRF；③ BGP 未开启 SRv6 SID 通告，路由缺 SID 属性；④ PSP/USD 口味两端不一致导致 SRH 处理异常。

---

## 九、范围边界（中性表述）

- **本章范围**：SRv6 本身，包括 SRH/SID/Endpoint Behavior、SRv6 BE / TE Policy、SRv6 L3VPN / EVPN、G-SRv6 压缩 SID、与 MPLS 对比与迁移、IPv6+ 承载场景、三厂商配置与 OAM/BFD——含 SRv6 在数据中心承载（DCI、云网）的应用。
- **相邻领域**：RoCEv2 无损以太网（PFC / ECN / DCQCN）及 rail-optimized 组网、超节点、训推流量特征等智算无损网络内容不在本章范围，问答中遇到可按需说明其与 SRv6 承载的衔接。

> 三处易混淆口径提示：① EVPN/VXLAN 控制面基础概念在架构章覆盖，本章只写其 SRv6 承载形态，不重复 EVPN 原理；② 光模块 DOM 运维、收敛比等通用运维/规划内容见对应章节，本章不展开；③ SRv6 的 DC 承载（Underlay/Overlay）属本章，无损以太网属另一专题、按需另行展开。
