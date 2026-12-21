# 故障诊断排查 — 排障方法论 + 案例集 2.0

> 【何时加载】由 SKILL.md 条件加载指令指示读取。触发场景：故障现象描述——ping 不通/断了/卡顿/丢包/邻居异常（OSPF Init、BGP Idle/Active）/业务中断/告警/翻车/脑裂（IRF·M-LAG 分裂）/聚合异常/光功率劣化等。按"根因假设排序 + 判读依据"输出，并给出恢复验证标准。

排查原则：严格遵循「现象→分层排查步骤→根因分析→解决办法→预防方案」闭环逻辑，从物理层到应用层逐层排查。

---

## 排障方法论（前置章）

> 本节为方法论层面的"面"上指导，与后文逐条案例的"点"上排查互为补充。主线是分层定位：**从物理层往上逐层排除，先证明哪层没坏，再往下一层钻**。

### 1. 分层定位方法论（物理 → 数据链路 → 网络 → 传输 → 应用）

| 层级 | 排查对象 | 关键命令（厂商/版本基线） | 关键判读字段与口径 |
|------|---------|--------------------------|-------------------|
| 物理层 | 接口/线缆/光模块/双工速率 | 华为 VRP V5/V8、H3C Comware V5/V7：`display interface`；思科 IOS/IOS-XE：`show interfaces` | `current state`/`Line protocol` 是否 UP；`CRC`/`Input errors` 计数；光模块 DOM 收发光功率 |
| 数据链路层 | VLAN/STP/聚合/MAC 学习/环路 | 华为 VRP：`display stp brief`；思科 IOS：`show spanning-tree summary`；H3C Comware：`display link-aggregation summary` | STP 端口 Forwarding/Blocking；聚合 `Aggregation Mode`（Static/Dynamic）；MAC 表项水位 |
| 网络层 | IP/路由/邻居状态机 | 华为 VRP、H3C Comware：`display ospf peer`、`display bgp peer`；思科 IOS：`show ip ospf neighbor` | OSPF `State`（Init/2-Way/ExStart…）、BGP `State`（Idle/Active）；路由 Age/下一跳 |
| 传输层 | TCP/UDP 会话与端口 | 抓包 + 华为 VRP：`display tcp status`；思科 IOS：`show tcp brief` | TCP 179(BGP)、UDP 67/68(DHCP)、UDP 1812/1813(RADIUS) 是否被拦；SYN/ACK 握手 |
| 应用层 | DNS/DHCP/AAA 服务 | 华为 VRP、H3C Comware：`display dhcp server statistics`、`display radius scheme` | 地址池使用率、认证方案可达性、服务状态 |

来源标注：【官方教材】（分层模型）【实战经验】（各层判读字段口径）

> 分层口诀：先 ping 网关再 ping 远端，通了说明下两层没事、往上找；不通则先查物理与链路。

### 2. 六大类故障分类框架

| 类别 | 典型子类 | 典型影响 |
|------|---------|---------|
| 链路故障 | 光纤中断 / 光纤质量劣化 | 单链路中断或双链路倒换；错包丢包致质量劣化 |
| 硬件故障 | 光模块 / 业务接口 / 供电模块 / 风扇 / 主控板 / 交换网板 / 业务板卡 / 整机 | 单点中断到整机宕机 |
| 软件故障 | 系统 BUG / 环路 / MAC·ARP·路由表空间耗尽 | 功能部分或全部丧失；广播风暴 |
| 配置故障 | 漏配 / 错配 | 环路、路由冲突、动态路由失效、通信中断 |
| 负载过高 | CPU / 内存 / 链路负载过高 | 拥塞、丢包 |
| 动力故障 | 外部供电故障 | 单电源宕机；冗余电源有中断风险 |

来源标注：【实战经验】

> 实战观察：光链路中断、外部供电故障较常出现；环路、路由冲突、设备通信中断、链路负载过高次之；核心设备整机故障较少见。

### 3. 流量暴涨六根因清单

发现某接口流量暴涨时，按下列顺序排查（从"最危险"到"正常现象"）：

1. **环路 → 广播风暴**：流量暴涨至物理端口极限通常是环路引起，结合近期操作（新接入线缆/改 STP/改聚合）排查。
2. **终端攻击报文**：向网络发送大量攻击报文，需尽快定位并切断源。
3. **单向数据流 + MAC 表未及时更新**：ARP 表正确但 MAC 表无对应表项，流量被泛洪复制到所有接口——典型于推流类业务接口未启用免费 ARP，需尽快刷新 MAC 表。
4. **业务倒换**：骨干链路中断引起业务倒换到其他接口，或上游互联链路倒换引起主备路流量变化（属正常现象）。
5. **聚合组负载分担不均**：新增链路或扩容后出现，需调整负载分担算法（如按标签均衡导致某条流过大）。
6. **业务驱动**：节假日 + 恶劣天气致用户集中上网（正常现象）。

来源标注：【实战经验】

### 4. 光链路判据（光模块 DOM 关键字段判读口径）

光模块 DOM（Digital Optical Monitoring）数字诊断提供收发光功率、温度、电压、电流等关键字段，判读时以各字段的 **告警阈值（Alarm High/Low）为基准，对比当前值（Current）是否越限**：

| DOM 字段 | 判读口径 | 越限含义 |
|---------|---------|---------|
| 接收光功率 RX power | 低于接收下限 → 光纤劣化/中断；经验上接收光功率 < -30 dBm 可判光纤中断（不同距离模块下限不同，以告警阈值为准） | 对端发光经光纤衰减后过弱 |
| 发射光功率 TX power | 偏低 → 光模块激光器故障或老化 | 本端发光能力下降 |
| 温度 Temperature | 高于上限 → 散热/环境异常 | 模块过热，加速劣化 |
| 电压 Voltage | 越限 → 供电或模块内部异常 | 供电不稳或模块损坏 |
| 偏置电流 Bias current | 越限 → 激光器老化/劣化 | 激光器接近寿命 |

**组合判读（关键经验）**：
- **发射功率正常 + 接收功率偏低 + 错包丢包 = 光纤衰减过大**（光纤脏污/弯折/劣化，清洗或更换光纤）；
- **发射功率偏低 + 对端错包丢包 = 光模块故障**（更换本端光模块）；
- 对接 OTN/波分时，光缆中断可能不影响光功率示值，但光口会 DOWN。

**读取命令（厂商/版本基线）**：
- 华为 VRP V5/V8：`display transceiver interface XGigabitEthernet x/x/x`（类型/波长/距离）、`display transceiver diagnosis interface XGigabitEthernet x/x/x`（DOM 功率 + 告警阈值）
- H3C Comware V5/V7：`display transceiver interface Ten-GigabitEthernet x/x/x`、`display transceiver diagnosis interface Ten-GigabitEthernet x/x/x`
- 思科 IOS/IOS-XE：`show interfaces <if> transceiver`、`show interfaces <if> transceiver detail`

来源标注：【厂商规范】（DOM 字段与阈值定义）【实战经验】（组合判读口径）

---

## 案例集 2.0 样板区（八段式模板示范）

> 本节为八段式模板样板，供后续批量重写原 15 案例时对齐格式。模板字段：环境 / 影响面+变更关联 / 现象 / 判读 / 故障时间线 / 根因 / 止损动作 / 修复 / 恢复验证标准 / 预防 /（附）抓包联动。命令输出均标注产生环境（模拟器版本或真实设备版本）。

### 样板 1：M-LAG / IRF 脑裂与 MAD 失效（IRF 分裂 MAD 不生效 + 堆叠分裂同族合并）

**环境**：H3C Comware V7 两台盒式交换机组成 IRF（堆叠），以 LACP MAD 做分裂检测（检测口经中间交换机透传扩展 LACP 选项）；拓扑角色为接入层双归上联的汇聚设备。

**影响面 + 变更关联**：IRF 分裂后 MAD 未生效，网络中出现两台配置相同的设备（双主），双归下联业务出现 MAC 漂移、地址重复、二层环路风险，整片接入业务中断。近期关联变更：为扩容将 MAD 检测聚合组由动态改为静态。

**现象**：用户侧表现为接入业务大面积中断、网关地址冲突。设备侧 `display mad verbose` 显示 MAD 检测配置，`display link-aggregation summary` 显示检测聚合组模式异常。

```text
[IRF] display mad verbose
Multi-active recovery state: No
Excluded ports (user-configured):
Excluded ports (system-configured):
MAD ARP disabled.
MAD ND disabled.
MAD LACP enabled.
  MAD LACP enabled.
  MAD LACP aggregate interface: Bridge-Aggregation2
MAD BFD disabled.
[IRF] display link-aggregation summary
Aggregate Interface: Bridge-Aggregation2
Aggregation Mode: Static
  Local:
    Port             Status  Priority Oper-Key  Flag
    XGE1/0/1         S       32768    1         {AC}
```
> 上述输出产生环境：HCL 模拟器（H3C Cloud Lab，Comware V7）。

**判读**：关键异常字段是 `Aggregation Mode: Static`。LACP MAD 依赖 LACP 报文携带扩展选项实现，**只有动态聚合组能用于 LACP MAD 检测**；静态聚合组不运行 LACP 协议、不发 LACP PDU，MAD 报文发不出去，分裂后检测不到对方，MAD 失效。正常值应为 `Aggregation Mode: Dynamic`。【厂商规范】

同族关联——**堆叠分裂-合并循环**：IRF 链路故障导致分裂，链路恢复后 IRF 会自动合并，合并时从设备重启（`display kernel reboot` 的 `Reason` 字段为 `0x7` 即 IRF 合并）；若 MAD 失效，分裂窗口内出现双主，与 M-LAG 脑裂同族（双活控制面冲突），且分裂-合并反复震荡。【厂商规范】

**故障时间线**：T0 变更窗口将聚合组改静态并 `save`；T0+2min IRF 物理口瞬断触发分裂；T0+3min 业务中断告警、双主出现；T0+10min 定位到 MAD 聚合模式为静态；T0+12min 聚合组改回动态、MAD 生效，恢复机框被隔离；T0+15min 业务恢复。此例为一次性（非间歇）故障，时间线用于锁定"变更 → 故障"的先后因果。

**根因**（按概率排序）：
1. LACP MAD 聚合组被改静态（概率最高，与变更时间吻合）——验证：`display link-aggregation summary` 显示 Static，与"LACP MAD 仅支持动态聚合"的约束冲突；
2. 中间设备不支持扩展 LACP 选项——验证：核对中间设备能否识别并透传扩展 LACP 报文；
3. 多个 IRF 域编号相同——验证：`display irf configuration` 核对 domain ID；
4. MAD 检测口被 shutdown——验证：`display interface` 看是否为 `DOWN ( Administratively )`。
确认根因：第 1 条成立，聚合模式静态导致 MAD 失效。【厂商规范】【实战经验】

**止损动作**：先不做整机重启（重启破坏分裂现场、也未必消除双主）。优先**隔离恢复机框**：断开恢复机框的业务上联，流量全部引到主用机框，先恢复业务；保留 `display mad verbose`、`display link-aggregation summary` 输出与日志作证据。

**修复**：
1. 聚合接口视图下把 MAD 聚合组改回动态：`link-aggregation mode dynamic`（H3C Comware V7）；
2. 验证：`display link-aggregation summary` 显示 `Aggregation Mode: Dynamic`、成员口 Status 为 `S`；`display mad verbose` 显示 MAD LACP enabled 且状态正常；
3. 回退预案：改动前已 `save`；若改动态后聚合协商异常，按备份还原静态并临时用管理口手动关闭恢复机框止损。

**恢复验证标准**：`display irf` 显示恢复机框重新并入 IRF；`display mad verbose` 显示 MAD 检测生效、双主消失（网络中只剩一个管理地址可达）；下联业务 ping 网关无丢包；无 MAC 漂移告警。

**预防**：
- 监控点：IRF 分裂/合并日志（`display trapbuffer`）、MAD 状态、聚合组模式变更告警；
- 配置基线：MAD 检测聚合组强制用动态聚合并纳入变更审批；每个 IRF 独立 MAD VLAN、独立域编号；MAD 检测口专用、不叠加其它协议；
- 巡检项：定期 `display mad verbose` + `display link-aggregation summary` 核对聚合模式未被改动。

**（附）抓包联动**：在中间设备镜像 MAD 检测链路，Wireshark 过滤 `lacp`，看是否持续有 LACP 报文（携带 MAD 扩展 TLV）；若只有普通 LACP 或无报文，说明静态模式或中间设备不透传扩展选项。关键字段：LACP PDU 的 Actor/Partner System ID、MAD 扩展 TLV 的域编号是否与两端一致。

### 样板 2：OSPF 邻居卡 Init 修错版

**环境**：华为 VRP V5/V8 三层交换机（命令行为一致），园区网汇聚-核心互联，OSPF 广播网络类型，双光纤上联。

**影响面 + 变更关联**：核心到汇聚的路由不通，经汇聚转发的业务中断。近期关联变更：为汇聚上联接口批量下发接口 ACL 过滤策略。

**现象**：用户侧表现为跨网段业务不通。设备侧 `display ospf peer` 邻居状态停在 Init（本端视角）：

```text
<SW> display ospf peer

         OSPF Process 1 with Router ID 10.0.0.2
                 Neighbors

 Area 0.0.0.0 interface 10.0.0.2(Vlanif10)'s neighbors
 Router ID: 10.0.0.1          Address: 10.0.0.1
   State: Init  Mode: Nbr is  Master  Priority: 1
   DR: None   BDR: None   MTU: 0
   Dead timer due in 35  sec
   Neighbor is up for 00:00:08
   Authentication Sequence: [ 0 ]
```
> 上述输出产生环境：eNSP 模拟器（华为 VRP V5）。

**判读**：按 RFC 2328，`State: Init` 的语义是"本端收到了对端 Hello，但对端 Hello 的邻居列表里看不到本端 Router ID"——即**本端发出的 Hello 对端收不到，本质是单向可达**。正常邻居应经 2-Way 最终进入 Full。判读字段：`State` 停在 Init（非 Down/2-Way），`DR: None / BDR: None` 说明 DR/BDR 选举未完成（邻居未双向）。方向性结论：**对端→本端单向通，本端→对端单向不通**。【国际标准】

**故障时间线**：T0 下发接口 ACL；T0+1min 邻居掉到 Init、业务中断；T0+5min 定位到 ACL 只放行一个方向；T0+8min 放行反向 OSPF，邻居回到 Full。此例为持续性故障，时间线锁定"变更后即断"的因果。

**根因**（按概率排序，均指向 Init 的单向可达本质）：
1. **单向链路/光纤单芯故障**（概率较高）——验证：`display interface` 看两端收发光功率，一端收正常、另一端收不到（单芯断裂或收发分离）；
2. **单向 ACL/防火墙过滤**（与本次变更吻合，概率最高）——验证：`display acl all` + 接口 `traffic-filter` 方向，比对是否只拦本端发出的 OSPF 报文（组播 224.0.0.5/224.0.0.6 或 IP 协议号 89）；
3. **silent-interface**（静默接口只收不发 Hello）——验证：`display current-configuration configuration ospf` 查 `silent-interface`；
4. **NBMA 未配静态 neighbor**（NBMA 不组播、需手工 peer）——验证：`display ospf interface` 看网络类型；
5. **双工不匹配**（一端全双工一端半双工）——验证：`display interface` 核对两端 Duplex 一致；
6. **组播被 IGMP snooping/组播策略误滤**——验证：核对组播过滤策略。
确认根因：第 2 条，ACL 只放行入方向、漏放出方向，本端 Hello 发不出去。【实战经验】

**止损动作**：先不重启 OSPF 进程（重启丢失邻居状态机与 LSDB 现场）。**优先回退可疑 ACL**：`undo traffic-filter` 或 `undo` 本次新增规则，观察邻居是否回升；保留 `display ospf peer`、ACL 命中计数作证据。

**修复**：
1. 放行双向 OSPF：ACL 补 `rule permit ospf`（华为 VRP V5/V8，等价放行协议号 89）或 `rule permit ip destination 224.0.0.5 0.0.0.6`，并在接口双向应用 `traffic-filter inbound/outbound`；若组播过滤，放行 224.0.0.5/224.0.0.6；
2. 验证：`display ospf peer` 状态按 Init → 2-Way → ExStart → Exchange → Loading → Full 演进；`display acl all` 命中计数增长符合预期；
3. 回退预案：改动前已 `save`；若放行后仍 Init，按备份还原 ACL 并转查单向链路（假设 1）。

**恢复验证标准**：`display ospf peer` 邻居 `State: Full`；`display ip routing-table protocol ospf` 恢复对应 OSPF 路由；业务 ping 对端网关通、无丢包；`display ospf peer` 稳定 5 分钟无震荡。

**预防**：
- 监控点：OSPF 邻居状态变化告警、接口 ACL 命中计数、光模块 DOM 收发光功率；
- 配置基线：OSPF 配置模板化（网络类型/认证/定时器/MTU 统一）；接口 ACL 变更前确认双向放行路由协议报文（组播 224.0.0.5/224.0.0.6、协议号 89）；
- 巡检项：新链路开通时双向 ping，并两端同时抓 OSPF Hello 确认双向可达。

**（附）抓包联动**：两端同时镜像抓包，Wireshark 过滤 `ospf`；关键字段判读——Hello 报文里的 **Active Neighbor 列表**：若对端 Hello 的 Neighbor 列表里没有本端 Router ID，则本端状态卡 Init；再对照对端是否根本没收到本端 Hello（`ospf.msg == 1` 的 Hello 计数），即可锁定单向方向。

### 样板 3：聚合模式不匹配致业务中断（一端静态 vs 一端 LACP）

**环境**：H3C Comware V7 汇聚交换机上联链路扩容（新增一条成员链路），核心侧与汇聚侧聚合组参数存在差异；拓扑角色为汇聚↔核心二层互联。

**影响面 + 变更关联**：扩容实施中意外出现计划外部分业务中断，核心节点间二层转发路由中断。近期关联变更：本次上联扩容（新增成员端口）即触发。

**现象**：用户侧表现为核心互联段业务瞬时中断。设备侧两端聚合模式不一致——一端 LACP、一端静态：

```text
[Core] display link-aggregation summary
Aggregate Interface: Bridge-Aggregation10
Aggregation Mode: Dynamic
  Local:
    Port             Status  Priority Oper-Key  Flag
    XGE1/0/1         S       32768    1         {ACDEF}
    XGE1/0/2         U       32768    1         {ACDEF}

[Access] display link-aggregation summary
Aggregate Interface: Bridge-Aggregation10
Aggregation Mode: Static
  Local:
    Port             Status  Priority Oper-Key  Flag
    XGE1/0/1         S       32768    1         {AC}
    XGE1/0/2         S       32768    1         {AC}
```
> 上述输出产生环境：HCL 模拟器（H3C Cloud Lab，Comware V7）复现；现场为真实设备 Comware V7，输出字段一致。

**判读**：关键异常字段 `Aggregation Mode`——两端不一致：核心侧 `Dynamic`（LACP 协商）、汇聚侧 `Static`（静态强制生效）。静态聚合**不自动协商同步接口参数**，端口被强制置为生效（Status `S`），即使对端不匹配也照常 UP；结果是 LACP 端因收不到合法 LACP 报文，新增成员口不选入聚合（Status `U`/Unselected），两端对"哪些口属于聚合组、按什么算法分担"认知不一致 → 报文被分到不同物理口或成环/丢包，业务中断。正常值应两端模式一致（同为 Static 或同为 Dynamic），且成员口 Status 均 `S`。【厂商规范】【实战经验】

**故障时间线**：T0 新增上联成员口；T0+1min 业务中断告警；T0+3min 定位到两端聚合模式不一致；T0+4min 回退新增口（禁止生效），业务恢复；T0+10min 统一两端聚合模式后重新纳入成员口。此例为持续性故障，时间线锁定"新增链路即断"。

**根因**（按概率排序）：
1. 两端聚合模式不一致（Static vs LACP，本次新增触发，概率最高）——验证：`display link-aggregation summary` 对比两端 `Aggregation Mode`；
2. 新增端口参数与对端不匹配（速率/双工/VLAN/接口类型）——验证：`display interface` 核对两端成员口参数；
3. 负载分担算法（hash 模式）不一致——验证：`display link-aggregation load-sharing mode` 对比两端。
确认根因：第 1 条，汇聚侧沿用静态聚合、核心侧为 LACP，新增口被静态端强制 UP 而 LACP 端不选入。【实战经验】

**止损动作**：**先回退新增口**（把新增成员口移出聚合组或 `shutdown`，禁止其生效），不整机重启、不改既有配置——保留现场便于确认两端模式差异。

**修复**：
1. 回退新增口：接口视图下 `undo port link-aggregation group` 或 `shutdown` 新增成员口，先恢复业务（H3C Comware V7）；
2. 统一聚合模式：将两端统一为动态 LACP——H3C 聚合接口视图 `link-aggregation mode dynamic`；华为 VRP V5/V8 用 `mode lacp-static` 或 `mode lacp-dynamic`；思科 IOS/IOS-XE 用 `channel-group <n> mode active`；
3. 重新纳入成员口并验证：`display link-aggregation summary` 两端模式一致、成员口 Status 均 `S`；
4. 回退预案：改动前已 `save`；若改 LACP 后协商异常，按备份还原静态并保持新增口 shutdown。

**恢复验证标准**：`display link-aggregation summary` 两端 `Aggregation Mode` 一致且成员口 `S`；`display interface Bridge-Aggregation10` 聚合口 Up；核心互联段业务 ping 通无丢包；`display counters` 观察无异常错包。

**预防**：
- 监控点：聚合组模式与成员状态变更告警、聚合口流量均衡度；
- 配置基线：**聚合链路一律采用动态自协商（LACP）**，避免接线/参数错误引发故障；两端 hash 模式统一并纳入基线；
- 巡检项：扩容前核对两端聚合模式/hash 模式/成员参数一致性。

**（附）抓包联动**：在新增成员链路上抓包，Wireshark 过滤 `lacp`——LACP 端会发送 LACP PDU，静态端不应答（无 LACP 报文回显），据此确认一端 LACP、一端静态。关键字段：LACP PDU 的 Actor/Partner System ID、Key、状态位（LACP_Activity/LACP_Timeout）。

## 案例集 2.0 正式区（八段式，46 例）

> 本区案例均按八段式模板编写（环境/影响面+变更关联/现象/判读/故障时间线/根因/止损动作/修复/恢复验证标准/预防/抓包联动）；命令输出标注产生环境；素材无完整输出的案例以【判读要点】给出判读口径（应看命令/字段/正常值），不虚构输出。

### 案例 4：同VLAN内两台电脑无法互通

**环境**：华为 VRP V5/V8 接入交换机（园区接入层），两台终端直连同一 VLAN 的两个接入端口。

**影响面 + 变更关联**：同网段两台终端互 ping 不通，局域网文件共享、打印等业务中断；若两台终端能各自 ping 通网关，可排除本机网卡与上联链路。近期关联变更：新接终端/跳线、更换端口、修改端口 VLAN 或隔离配置。

**现象**：用户侧"两台电脑互 ping 不通、但都能上网或 ping 通网关"。设备侧无对应格式化输出片段，按【判读要点】核对下列命令与字段：

- 华为 VRP V5/V8：`display interface GigabitEthernet x/x/x` 看 `current state` / `Line protocol current state` 是否 UP；`display mac-address` 看是否学到对端终端 MAC；`display stp brief` 看端口是否为 `DISCARDING`；`display port-isolate group` 看端口是否误入隔离组；`display vlan <id>` 看两端口是否都属该 VLAN。
- 思科 IOS：`show interfaces status`、`show mac address-table`、`show spanning-tree`、`show vlan`。
- H3C Comware V5/V7：`display interface brief`、`display mac-address`、`display stp brief`、`display port-isolate group`。

【判读要点】正常值：端口 UP；MAC 表能查到对端 MAC（学习到且未老化）；STP 端口为 FORWARDING（非 DISCARDING）；两端口同 VLAN 且未隔离；ARP 能解析到对端 IP。

**故障时间线**：此例通常为持续性故障（配好或接线后即不通），时间线用于锁定"最近一次端口/接线/配置变更 → 不通"的先后因果；若为间歇性（偶发 ping 通），需记录每次不通时 STP 端口状态与 MAC 表项是否老化漂移。

**根因**（按概率排序）：
1. 端口被 STP 阻塞（误成环触发，概率较高）——验证：`display stp brief` 端口为 `DISCARDING`；
2. 端口隔离/私 VLAN 误配（同隔离组内端口互不转发）——验证：`display port-isolate group` 看是否同组；
3. IP 配置错误（掩码错致实际不同网段、IP 重复）——验证：核对两端 `ipconfig`/`ifconfig`；
4. 物理链路/网线/网卡故障——验证：`display interface` 端口 DOWN 或 CRC 增长；
5. MAC 学习异常（MAC 表项老化/黑洞 MAC/攻击致泛洪异常）——验证：`display mac-address` 对照两端。

确认根因按上述验证逐项排除。【实战经验】

**止损动作**：不重启交换机（重启丢失 STP 状态与 MAC 表现场）。先 `display` 系列固化证据；若确认端口隔离误配，优先 `undo port-isolate`（华为 VRP V5/V8）或调整隔离组恢复业务，保留原配置备份作证据。

**修复**：
1. STP 阻塞：定位并消除物理环路后 `display stp brief` 确认端口恢复 FORWARDING；边缘口可 `stp edged-port enable`（华为 VRP V5/V8），但不得用关闭 STP 掩盖环路；
2. 端口隔离：华为 VRP V5/V8 `undo port-isolate enable`；H3C Comware V5/V7 同类 `undo port-isolate enable`；
3. IP 配置：修正掩码/去重，统一到同一网段；
4. 回退预案：改动前已 `save`；按备份还原端口 VLAN/隔离配置。

**恢复验证标准**：两台终端互 ping 通且无丢包；`display mac-address` 两端都学到对方 MAC；`display stp brief` 端口 FORWARDING；无 STP 拓扑变更告警。

**预防**：端口状态纳入巡检；开启环路检测（loopback-detection）；接入口配边缘端口 + BPDU 保护；端口隔离规划文档化、变更评审。

**（附）抓包联动**：在交换机镜像两接入端口，Wireshark 过滤 `arp`——A ping B 时若只有 ARP Request 无 Reply，说明请求未送达 B 或 B 未响应；再过滤 `icmp` 看 Echo 是否到达对端端口，定位丢在交换机（STP/隔离）还是终端（防火墙/网卡）。关键字段：ARP Request 的目标 IP、Echo 的源/目的 IP 与 MAC。

### 案例 5：跨VLAN无法通信

**环境**：华为 VRP V5/V8 三层交换机作 VLAN 网关（VLANIF），下联二层接入交换机，跨 VLAN 终端互访场景。

**影响面 + 变更关联**：不同 VLAN 间业务互访中断，各 VLAN 内部互通正常。近期关联变更：新建 VLAN、调整 VLANIF、下发接口 ACL、改路由。

**现象**：用户侧"A 网段访问 B 网段不通，但各自 VLAN 内互通、且都能 ping 通自己网关"。设备侧无对应格式化输出片段，按【判读要点】核对下列命令与字段：

- 华为 VRP V5/V8：`display vlan` 看目的 VLAN 是否存在；`display interface Vlanif <id>` 看 VLANIF 是否 UP 及 `Internet Address`；`display ip routing-table <目的网段>` 看是否有到目的网段路由及下一跳；`display acl all` + 接口视图 `display this` 看 traffic-filter 是否拦截；终端侧 `ipconfig` 核对默认网关是否指向本网段 VLANIF。
- 思科 IOS：`show vlan`、`show ip interface brief`、`show ip route`、`show access-lists`。
- H3C Comware V5/V7：`display vlan`、`display interface Vlan-interface <id>`、`display ip routing-table`、`display acl all`。

【判读要点】正常值：目的 VLAN 存在且两 VLAN 都有对应 VLANIF；VLANIF UP 且配置了正确网段 IP；路由表有到目的网段的（直连或经上层）路由；终端默认网关正确。

**故障时间线**：持续性故障（VLAN/VLANIF/ACL 变更后即断），时间线锁定"变更 → 不通"因果；间歇性场景需记录每次不通时路由表与 VLANIF 状态是否漂移。

**根因**（按概率排序）：
1. 目的 VLANIF 未创建/未配 IP/接口 DOWN（概率最高）——验证：`display interface Vlanif <id>`；
2. 终端默认网关配置错误——验证：终端 `ipconfig`/路由；
3. ACL 拦截跨 VLAN 流量——验证：`display acl all` 命中计数 + traffic-filter 方向；
4. 路由缺失（非直连网段缺静态/动态路由或下一跳不可达）——验证：`display ip routing-table`；
5. 二层问题（VLAN 未透传/端口未划入 VLAN/Trunk 放行缺失）——验证：`display vlan`、Trunk 口配置。

确认根因按上述验证逐项排除。【实战经验】

**止损动作**：不重启三层交换机；先区分"网关不可达"还是"网关可达但转发不通"缩小范围；若 ACL 可疑，优先回退本次 ACL 变更（`undo traffic-filter`），保留命中计数作证据。

**修复**：
1. VLANIF 缺失/无 IP：华为 VRP V5/V8 `interface Vlanif <id>` + `ip address <ip> <mask>`；H3C Comware V5/V7 `interface Vlan-interface <id>`；
2. 终端网关：修正为对应 VLANIF 地址；
3. ACL：`undo traffic-filter` 或补 permit；
4. 路由：补 `ip route-static` 或核对动态路由；
5. 回退预案：改动前已 `save`；按备份还原 VLANIF/ACL 配置。

**恢复验证标准**：跨 VLAN 终端互 ping 通；`display ip routing-table` 目的网段路由正确；traceroute 显示经网关一跳转发；无 ACL 误命中。

**预防**：VLAN/VLANIF 规划文档化；ACL 变更评审；网关配置模板化；监控 VLANIF 状态变化。

**（附）抓包联动**：在网关镜像，Wireshark 过滤 `icmp`，看 Echo 是否到达网关（到达则查路由/ACL 转发环节，未到达则查二层透传）；对照 `display acl all` 命中计数是否随测试增长。关键字段：Echo 的源/目的 IP、网关是否发出重定向/下一跳。

### 案例 6：STP环路导致广播风暴

**环境**：华为 VRP V5/V8 接入+汇聚交换机（或思科 IOS），二层网络未启用 STP 或 STP 被绕过。

**影响面 + 变更关联**：全网广播风暴，交换机 CPU 飙升、端口指示灯狂闪、业务大面积卡顿甚至中断。近期关联变更：新接网线、新上交换机、改 STP 配置、误关 STP。

**现象**：用户侧"网络极卡甚至中断、丢包严重"。设备侧无对应格式化输出片段，按【判读要点】核对下列命令与字段：

- 华为 VRP V5/V8：`display stp brief` 看端口角色与状态（正常应根端口/指定端口 Forwarding、非环路端口 Discarding；若全网端口都 Forwarding 且无 Discarding 说明 STP 未生效）；`display stp` 看 STP 是否 enabled 与根桥 ID；`display cpu-usage` 看 CPU（环路时转发/协议处理占用飙升）；`display interface` 看广播报文速率/`Last 300 seconds input rate` 接近线速。
- 思科 IOS：`show spanning-tree summary`、`show spanning-tree`、`show processes cpu`、`show interfaces`。
- H3C Comware V5/V7：`display stp brief`、`display stp`、`display cpu-usage`。

【判读要点】正常值：STP enabled；有唯一根桥；成环链路中有端口处于 Discarding/Blocking；CPU 在正常水位；广播速率不持续打满。

**故障时间线**：风暴通常为新接线/新设备上电后数分钟内爆发（持续性），时间线锁定"新增链路/设备 → 风暴爆发"因果；间歇性需记录每次爆发时 STP 端口状态与 CPU 趋势。

**根因**（按概率排序）：
1. STP 未启用（新接入交换机未开 STP，概率最高）——验证：`display stp` 是否 enabled、`display stp brief` 有无 Discarding 端口；
2. 物理环路未被 STP 阻断（BPDU 过滤误配致收不到 BPDU、边缘口误接成环）——验证：BPDU 过滤配置、成环链路两端 STP 状态；
3. 根桥选举异常（根桥位置/优先级不当，阻塞口不在预期位置，流量路径劣化）——验证：`display stp` 根桥 ID。

确认根因按上述验证逐项排除。【厂商规范】【实战经验】

**止损动作**：先定位环路并物理隔离（拔线/`shutdown` 可疑端口）比关闭 STP 优先；**整机重启可能因风暴持续而无法管理，避免作为首选**。保留 `display stp brief`、CPU、流量计数作证据。

**修复**：
1. 启用 STP：华为 VRP V5/V8 全局 `stp enable`；思科 IOS `spanning-tree mode rapid-pvst` / `spanning-tree vlan <n>`；H3C Comware V5/V7 `stp global enable`；
2. 指定根桥：华为 `stp root primary`（或 `stp priority 0`）；思科 `spanning-tree vlan <n> root primary`；H3C `stp root primary`；
3. 消除物理环路：拔除多余线缆，`display stp brief` 确认成环端口进入 Discarding；
4. 回退预案：改动前已 `save`；若启用 STP 后出现异常阻塞，按备份还原并继续定位环路源。

**恢复验证标准**：CPU 回落到正常水位；`display stp brief` 成环链路有端口 Discarding、唯一根桥；业务 ping 通无丢包；广播流量回落。

**预防**：接入口配边缘端口（华为 `stp edged-port enable` / 思科 `spanning-tree portfast`）+ BPDU 保护 + 根保护；开启环路检测；STP 状态纳入巡检与告警。

**（附）抓包联动**：镜像风暴端口，Wireshark 过滤 `stp`——收不到 BPDU 说明 STP 未启用或 BPDU 被过滤；大量同源 MAC 广播/ARP 泛洪可确认环路。关键字段：BPDU 的 Root Bridge ID、桥优先级。

### 案例 7：OSPF路由不收敛

**环境**：H3C Comware V7 多区域 OSPF（含 NSSA、外部路由引入），邻居已 FULL 但路由表缺预期路由。

**影响面 + 变更关联**：部分/全部经 OSPF 转发的跨网段业务不通。近期关联变更：改网络类型、加路由过滤、调区域规划、引入外部路由。

**现象**：用户侧"跨区域/跨网段业务不通"。设备侧邻居正常但路由缺失，输出片段（字段口径 H3C Comware V7）：

```text
<SW> display ospf peer
...（邻居 State 为 Full，排除邻居未建立）
<SW> display ip routing-table protocol ospf verbose
...（观察各 OSPF 路由的 Age 字段是否持续偏小/反复归零，即震荡）
<SW> display ospf lsdb
...（对照预期，查看缺 Router/Summary/ASE/NSSA 哪类 LSA）
<SW> display ospf abr-asbr
...（查看 ABR/ASBR 是否可达）
```
> 上述输出产生环境：HCL 模拟器（H3C Cloud Lab，Comware V7），字段口径与真实设备 Comware V7 一致。

**判读**：关键在"邻居 Full 但算不出路由"的三类可能——`display ip routing-table protocol ospf verbose` 的 Age 反复归零 → 路由震荡（LSA 频繁刷新），正常应稳定增长；`display ospf lsdb` 缺某类 LSA → 泛洪/生成环节缺失；`display ospf abr-asbr` 不可达 → 区域间/外部路由无法生成。另：P2P 与 Broadcast 网络类型混用可致邻居 Full 但路由算不出；`filter-policy import`/`filter import`/`filter export` 误过滤；Type-5/7 LSA 的 FA（转发地址）不可达或 Tag 冲突；私网 OSPF 的 DN 位置位（防环，正常不计算）。【厂商规范】【实战经验】

**故障时间线**：持续性故障（区域/过滤/网络类型变更后即缺路由），时间线锁定"变更 → 路由缺失"因果；若为震荡，记录 Age 归零的周期与触发事件。

**根因**（按概率排序）：
1. 区域规划错误（非骨干区域未与 Area 0 直连，概率较高）——验证：`display ospf lsdb` 缺 Summary LSA；
2. 路由过滤/策略误配——验证：`display current-configuration configuration ospf` 查 filter-policy/route-policy；
3. 网络类型不匹配（P2P vs Broadcast 混用）——验证：`display ospf interface` 两端 Network Type；
4. ABR/ASBR 不可达——验证：`display ospf abr-asbr`；
5. FA 不可达/Tag 冲突/DN 置位（外部路由/NSSA 场景）——验证：LSDB 的 ASE/NSSA LSA 字段。

确认根因按上述验证逐项排除。【厂商规范】【实战经验】

**止损动作**：不 reset OSPF 进程（丢 LSDB 现场）；先 `display ospf lsdb` + `display ip routing-table` 固化证据；过滤策略可疑则优先回退本次过滤变更。

**修复**：
1. 区域不连续：调整区域规划，或临时用虚链路（H3C Comware V7 `vlink-peer`）打通，长期规范区域设计；
2. 过滤误配：`undo filter-policy import`/`undo filter import`（H3C Comware V7）；
3. 网络类型：`ospf network-type broadcast|p2p`（H3C Comware V7）两端统一；
4. FA/Tag：核对外部路由 FA 可达性、Tag 一致性；
5. 验证：`display ospf lsdb` 预期 LSA 齐全、`display ip routing-table protocol ospf` 路由恢复、Age 稳定；
6. 回退预案：改动前已 `save`；按备份还原过滤/区域配置。

**恢复验证标准**：`display ip routing-table protocol ospf` 恢复预期路由且 Age 稳定增长；业务跨网段 ping 通；`display ospf peer` 仍 Full 无震荡。

**预防**：区域规划/网络类型/MTU/认证纳入基线模板；过滤策略变更评审；巡检 LSDB 完整性与路由 Age。

**（附）抓包联动**：镜像 OSPF 链路，Wireshark 过滤 `ospf`，看 LSU（Link State Update，类型 4）是否持续泛洪同一 LSA（震荡）；看 LSA 的 Link State ID、Advertising Router、FA 字段是否异常。

### 案例 8：BGP邻居建立失败(Idle/Active)

**环境**：H3C Comware V7（含 MP-BGP/EVPN 地址族），AS 间 EBGP 或 AS 内 IBGP 会话。

**影响面 + 变更关联**：BGP 路由无法交换，跨 AS/跨区域业务不通。近期关联变更：改对等体地址、加 ACL、改环回地址路由。

**现象**：`display bgp peer` 邻居卡在 Idle/Active/OpenSent，输出片段（字段口径 H3C Comware V7）：

```text
<SW> display bgp peer
...（State 字段停在 Active / Idle / OpenSent，非 Established）
<SW> display bgp peer verbose
...（查看上次 Down 原因 / Last error 字段）
```
> 上述输出产生环境：HCL 模拟器（H3C Cloud Lab，Comware V7），字段口径与真实设备 Comware V7 一致。

**判读**：状态机定位——`Idle`：BGP 未启动/配置错误（对等体地址配错、未使能邻居）；`Active`：正在尝试建立 TCP 连接但失败，即**三层不可达或 TCP 179 被 ACL/防火墙拦截**；`OpenSent`：TCP 已建立但 Open 报文协商未完成（AS 号/认证/版本参数不匹配）。正常应最终进入 `Established`，收发报文计数持续增长。【厂商规范】

**故障时间线**：持续性故障（对等体/ACL/路由变更后即断），时间线锁定"变更 → 会话 Down"因果；间歇性需记录每次 Down 原因与上游链路状态。

**根因**（按概率排序）：
1. 三层不可达/环回地址路由不可达（概率较高）——验证：`ping`/`tracert` 对端；
2. TCP 179 被 ACL/防火墙拦截——验证：`display acl` 命中、`display tcp status`；
3. 对等体地址配置错误——验证：`display current-configuration configuration bgp`；
4. EBGP 多跳未配（非直连）——验证：H3C Comware V7 `peer <ip> ebgp-max-hop`；
5. 地址族未激活/RT 不匹配（MP-BGP）——验证：address-family 配置。

确认根因按上述验证逐项排除。【厂商规范】【实战经验】

**止损动作**：不 reset BGP 进程（丢状态）；先 `display bgp peer verbose` 固化上次 Down 原因；ACL 可疑则优先回退。

**修复**：
1. 可达性：修复路由；环回地址需 IGP 通告；
2. ACL：放行 TCP 179；
3. 多跳：H3C Comware V7 `peer <ip> ebgp-max-hop <n>`；华为 VRP V5/V8 `peer <ip> ebgp-max-hop`；思科 IOS `neighbor <ip> ebgp-multihop <n>`；
4. update-source：IBGP 常用环回口——H3C Comware V7 `peer <ip> connect-interface LoopBack0`；华为 VRP V5/V8 `peer <ip> connect-interface`；思科 IOS `neighbor <ip> update-source`；
5. 验证：`display bgp peer` 进入 Established、收发计数增长；
6. 回退预案：改动前已 `save`；按备份还原 BGP/ACL 配置。

**恢复验证标准**：`display bgp peer` State 为 Established 且稳定；`display bgp routing-table` 收到对端路由；业务跨域 ping 通。

**预防**：BGP 邻居纳入监控（状态变化告警）；会话建立五要素 checklist（可达性/TCP 179/AS 号/对等体地址/地址族）。

**（附）抓包联动**：抓 TCP 179，Wireshark 过滤 `tcp.port == 179`，看 SYN 是否发出、有无 SYN-ACK 回显（Active 状态 → 只有 SYN 重传无回显，说明对端未响应或被拦截）。

### 案例 9：BGP路由不通

**环境**：华为 VRP V5/V8 / H3C Comware V7 BGP 邻居已 Established，但路由表缺 BGP 路由。

**影响面 + 变更关联**：BGP 邻居正常但业务不通。近期关联变更：改 network 宣告、加路由策略、调下一跳。

**现象**：`display bgp peer` 为 Established，但 `display ip routing-table` 无预期 BGP 路由，输出片段（字段口径 H3C Comware V7）：

```text
<SW> display bgp peer
...（State 为 Established，排除邻居问题）
<SW> display bgp routing-table ipv4
...（查看该前缀是否收到、是否优选、NextHop 字段）
<SW> display ip routing-table verbose
...（查看该前缀是否迭代成功、出接口、下一跳是否可达）
```
> 上述输出产生环境：HCL 模拟器（H3C Cloud Lab，Comware V7），字段口径与真实设备 Comware V7 一致。

**判读**：`display bgp routing-table` 收不到该前缀 → 对端未通告或路由策略过滤；收到但不优选/不安装 → NextHop 不可达（IBGP 默认不改下一跳，下一跳需 IGP 可达）。进阶场景：BGP 路由在下一跳 IGP 失效时**迭代到缺省路由 0.0.0.0/0**，因缺省路由 Metric 更优被优选 → 出接口错误甚至成环，需禁止迭代到缺省路由或配 BGP 与 BFD 联动。【厂商规范】【实战经验】

**故障时间线**：持续性故障（network/策略/下一跳变更后即缺路由），时间线锁定"变更 → 路由缺失"因果。

**根因**（按概率排序）：
1. network 宣告网段/掩码不精确匹配（概率较高）——验证：`display bgp routing-table`；
2. next-hop 不可达（IBGP 未配 next-hop-local / IGP 未通告下一跳）——验证：`display ip routing-table <下一跳>`；
3. 路由策略/前缀过滤误配——验证：route-policy/ip-prefix；
4. 下一跳迭代到缺省路由（进阶）——验证：`display ip routing-table verbose` 出接口异常；
5. BGP 同步问题（旧版 IGP 未同步）。

确认根因按上述验证逐项排除。【厂商规范】【实战经验】

**止损动作**：不 reset BGP；先 `display bgp routing-table` + `display ip routing-table verbose` 固化证据；策略误配则优先回退本次策略变更。

**修复**：
1. network 精确匹配：华为 VRP V5/V8 `network <网段> <掩码>`；思科 IOS `network <网段> mask <掩码>`；
2. 下一跳：IBGP 场景华为 VRP V5/V8 `peer <ip> next-hop-local`；思科 IOS `neighbor <ip> next-hop-self`；
3. 策略：undo 误过滤；
4. 迭代到缺省路由：禁止迭代到缺省路由或配 BGP+BFD 联动加速收敛；
5. 验证：`display bgp routing-table` 该前缀优选、`display ip routing-table` 安装成功；
6. 回退预案：改动前已 `save`；按备份还原策略。

**恢复验证标准**：`display ip routing-table` 出现预期 BGP 路由且下一跳可达；业务 ping 通；路由稳定无震荡。

**预防**：BGP 宣告网段与掩码纳入基线核对；IBGP 下一跳可达性检查；路由策略变更评审。

**（附）抓包联动**：抓 BGP UPDATE，Wireshark 过滤 `bgp.update`，看 NLRI/Withdrawn Routes/NextHop 字段；下一跳不可达时抓 IGP 报文核对 IGP 是否通告该下一跳。

### 案例 10：VRRP主备切换失败

**环境**：华为 VRP V5/V8 网关设备组成 VRRP 备份组（VRID 相同），拓扑角色为网关冗余。

**影响面 + 变更关联**：主设备故障/手动切换后备设备未接管虚拟 IP，网关不可达、业务中断。近期关联变更：改 VRRP 优先级/抢占/认证、加 ACL、改接口。

**现象**：用户侧"主设备故障后网络全断，虚拟网关 ping 不通"。设备侧无对应格式化输出片段，按【判读要点】核对下列命令与字段：

- 华为 VRP V5/V8：`display vrrp verbose` 看各接口 VRRP 状态（Master/Backup）、优先级、抢占模式（Preempt Mode 是否 Enabled）、虚拟 IP、VRID、认证类型；`display vrrp statistics` 看 VRRP 报文收发计数（备设备收不到 VRRP 通告则通告接收计数不增长）；`display arp` 看虚拟 IP 是否仍指向主设备 MAC。
- 思科 IOS：`show vrrp`、`show vrrp brief`。
- H3C Comware V5/V7：`display vrrp verbose`、`display vrrp statistics`。

【判读要点】正常值：主设备 Master、备设备 Backup；抢占模式 Enabled（主恢复后可回切）；两端 VRID/虚拟 IP/认证一致；备设备 VRRP 通告接收计数正常增长。

**故障时间线**：持续性故障（主备切换演练或主设备故障后暴露），时间线锁定"切换触发 → 未接管"因果；间歇性需记录每次未接管时两端状态与报文计数。

**根因**（按概率排序）：
1. 抢占模式未启用（主故障备接管后主恢复不能自动回切；或优先级低不抢占，概率较高）——验证：`display vrrp verbose` 的 Preempt Mode；
2. VRRP 认证不一致（两端认证类型/密钥不同，报文被丢弃）——验证：两端 `display vrrp verbose` 认证字段；
3. VRRP 报文被 ACL 拦截（组播 224.0.0.18 / IP 协议号 112）——验证：ACL 命中 + `display vrrp statistics`；
4. 优先级/VRID/虚拟 IP 配置错误——验证：两端 `display vrrp verbose`；
5. 接口状态联动（track 未配/检测失效）——验证：track 配置与接口状态。

确认根因按上述验证逐项排除。【厂商规范】【实战经验】

**止损动作**：不重启；先 `display vrrp verbose` + `display vrrp statistics` 固化证据；ACL 可疑则优先回退。

**修复**：
1. 抢占：华为 VRP V5/V8 `vrrp vrid <n> preempt-mode`；思科 IOS `vrrp <n> preempt`；
2. 认证：两端统一认证类型与密钥——华为 VRP V5/V8 `vrrp vrid <n> authentication-mode md5 <key>`；
3. ACL：放行组播 224.0.0.18 或协议号 112；
4. 参数对齐：`vrrp vrid <n> virtual-ip <ip>` + `vrrp vrid <n> priority <p>`（华为 VRP V5/V8）；
5. 验证：`display vrrp verbose` 主备状态正确、切换时备设备接管虚拟 IP；
6. 回退预案：改动前已 `save`；按备份还原 VRRP/ACL 配置。

**恢复验证标准**：主设备 `shutdown` 上联接口（演练）后备设备 `display vrrp verbose` 变 Master、虚拟 IP 可 ping 通；主恢复后按抢占策略回切；切换期间无明显丢包。

**预防**：VRRP 配置模板化（VRID/优先级/抢占/认证统一）；定期主备切换演练；VRRP 状态纳入告警。

**（附）抓包联动**：镜像 VRRP 链路，Wireshark 过滤 `vrrp`，看主设备是否周期性发 VRRP Advertisement（组播 224.0.0.18、VRID、优先级字段）；备设备收不到说明被 ACL 拦或认证不一致（报文被丢弃）。

### 案例 11：外网访问卡顿/丢包

**环境**：H3C Comware V7 出口/转发设备，内网正常、外网卡顿丢包。

**影响面 + 变更关联**：内网互通正常，访问互联网延迟高、丢包，业务体验差。近期关联变更：扩容/缩容出口、加 QoS、改路由、突发流量。

**现象**：用户侧"打开网页慢、视频卡顿、ping 外网丢包"。设备侧输出片段（字段口径 H3C Comware V7）：

```text
<SW> display packet-drop interface
...（观察 Packets dropped due to full GBP or insufficient bandwidth 计数是否持续增长）
<SW> display interface GigabitEthernet x/x/x
...（观察 ignored 字段是否增长：接收缓冲区不足丢包）
```
> 上述输出产生环境：HCL 模拟器（H3C Cloud Lab，Comware V7），字段口径与真实设备 Comware V7 一致。

**判读**：`display packet-drop interface` 按分类计数定位丢包类型——`Packets dropped due to full GBP or insufficient bandwidth`（GBP 满/带宽不足）→ 拥塞丢包；另含 FFP、STP 非转发态、限速、风暴抑制、单播/组播抑制、Tx aging 等分类；`display interface` 的 `ignored` 字段增长 → 接收缓冲区不足。正常值：丢包计数不持续增长、ignored 稳定。【厂商规范】

**故障时间线**：持续性（拥塞）或时段性（高峰期突发），时间线记录丢包计数增长与流量高峰的对应关系。

**根因**（按概率排序）：
1. 接口缓冲区不足/入向速率超带宽（拥塞，概率较高）——验证：`display packet-drop` 计数 + 接口流量；
2. 出口带宽占用高/NAT 会话接近上限——验证：带宽利用率、NAT 会话数；
3. 风暴/抑制配置误伤（误限速/风暴抑制阈值过低）——验证：抑制配置；
4. 外网链路质量差/路由非最优——验证：`ping`/`tracert` 外网、出口路由；
5. 异常流量（攻击/P2P 突发）——验证：流量构成。

确认根因按上述验证逐项排除。【厂商规范】【实战经验】

**止损动作**：不重启；先 `display packet-drop` + 流量计数固化证据；误伤抑制/限速则优先回退该策略。

**修复**：
1. 缓冲区不足：调整缓冲分配模式（如产品支持 burst-mode）；缩短统计间隔 `flow-interval 30`（H3C Comware V7）持续观察；
2. 拥塞：扩容/QoS 限速/分流；
3. 误伤：undo 误限速/风暴抑制；
4. NAT 会话：调大会话上限、优化会话老化；
5. 验证：`display packet-drop` 计数不再增长；外网 ping 丢包率下降；
6. 回退预案：改动前已 `save`；按备份还原 QoS/抑制配置。

**恢复验证标准**：外网 ping 延迟正常、丢包率低于阈值；`display packet-drop` 计数稳定；接口 `ignored` 不增长；带宽利用率回落。

**预防**：部署流量监控与丢包计数趋势告警；接口拥塞告警；NAT 会话上限告警；QoS 基线。

**（附）抓包联动**：镜像高负载接口，Wireshark 过滤 `tcp.analysis.retransmission` / `tcp.analysis.lost_segment` 看重传/丢包模式；分析瞬时突发与丢包点（入向还是出向）。

### 案例 12：IPsec VPN建立失败

**环境**：华为 VRP V5/V8 出口网关，站点间 IPsec VPN（IKEv1/IKEv2）。

**影响面 + 变更关联**：分支与总部 VPN 不通。近期关联变更：改预共享密钥、改 IPsec 提议、改感兴趣流 ACL、改 NAT。

**现象**：用户侧"VPN 隧道起不来，分支访问总部业务不通"。设备侧无对应格式化输出片段，按【判读要点】核对下列命令与字段：

- 华为 VRP V5/V8：`display ike sa`（第一阶段 IKE SA 是否建立）、`display ipsec sa`（第二阶段 IPsec SA 是否建立、SPI、感兴趣流）、`display ipsec statistics`（协商失败计数）；临时 `debugging ike all` 看协商过程（用完即关）。
- 思科 IOS：`show crypto isakmp sa`、`show crypto ipsec sa`、`debug crypto isakmp` / `debug crypto ipsec`。
- H3C Comware V5/V7：`display ike sa`、`display ipsec sa`。

【判读要点】正常值：`display ike sa` 有 IKE SA（第一阶段完成）、`display ipsec sa` 有 IPsec SA（第二阶段完成，两端 SPI 对称）。

**故障时间线**：持续性故障（密钥/提议/ACL 变更后即建不起来），时间线锁定"变更 → 隧道 Down"因果；间歇性需记录每次失败时的协商阶段与失败计数。

**根因**（按概率排序）：
1. IKE 第一阶段失败（预共享密钥不一致/加密认证 DH 组不匹配，概率最高）——验证：两端 IKE 提议一致；
2. 感兴趣流 ACL 不对称（两端镜像配置不一致）——验证：两端 security ACL 互为镜像；
3. IPsec 提议参数不匹配（加密/认证/DH/封装模式）——验证：两端 transform-set/proposal；
4. 路由未指向 VPN 隧道（流量不走隧道接口）——验证：路由；
5. NAT 影响 ESP/AH（未开 NAT-T）——验证：NAT-T 是否启用。

确认根因按上述验证逐项排除。【厂商规范】【实战经验】

**止损动作**：不反复触发协商；先固化 IKE/IPsec SA 状态与失败计数；密钥/提议可疑则核对两端配置差异。

**修复**：
1. 密钥/提议：两端统一预共享密钥与 IKE/IPsec 提议参数；
2. 感兴趣流：两端 ACL 写成镜像（源↔目的互反）；
3. NAT-T：华为 VRP V5/V8 全局 `nat traversal`（或 IKE 视图相关开关）；思科 IOS 自动协商/`crypto isakmp nat keepalive`；
4. 路由：确保去往对端私网的路由走 tunnel/出接口；
5. 验证：`display ike sa`、`display ipsec sa` 建立、`display ipsec statistics` 失败计数不再增长、分支 ping 总部通；
6. 回退预案：改动前已 `save`；按备份还原两端配置。

**恢复验证标准**：两端 `display ike sa`/`display ipsec sa` 均建立且 SPI 对称；加密流量经隧道转发（抓包可见 ESP）；业务 ping 通。

**预防**：VPN 参数表文档化、两端同步修改；配置变更前在模拟器验证；监控 IPsec SA 状态与失败计数。

**（附）抓包联动**：抓公网侧 UDP 500/4500（IKE/NAT-T），Wireshark 过滤 `isakmp`，看第一阶段 Main/Aggressive Mode 协商到第几个包失败（第 5 个包失败常为预共享密钥/ID 不匹配）；第二阶段失败过滤 `esp`/`isakmp` 看 Quick Mode 提议是否一致。

### 案例 13：DNS解析失败

**环境**：跨厂商通用（客户端 + DNS 服务器 + 可能的 DNS 中继/防火墙）。

**影响面 + 变更关联**：无法通过域名访问网站，但 IP 直连正常。近期关联变更：改 DNS 服务器地址、转发器、防火墙策略。

**现象**：用户侧"ping 域名不通但 ping IP 通、浏览器打不开网页"。设备侧无对应格式化输出片段，按【判读要点】核对下列命令与字段：

- 终端侧：`nslookup <域名>` / `dig <域名>`（逐级测试：直接查递归/权威服务器是否返回 A 记录）；`ipconfig /all`（Windows）/ `cat /etc/resolv.conf`（Linux）核对客户端 DNS 配置。
- 网络侧（设备做 DNS proxy/中继时）：华为 VRP V5/V8 `display dns server`、`display dns domain`；H3C Comware V5/V7 `display dns server`。
- 连通性：`ping <DNS服务器IP>`、确认 UDP 53 可达。

【判读要点】正常值：nslookup/dig 能返回域名对应 A 记录且响应时间正常；客户端 DNS 指向可达的 DNS 服务器；UDP 53 未被拦截。

**故障时间线**：持续性故障（DNS 服务器/转发器/防火墙变更后即解析失败），时间线锁定"变更 → 解析失败"因果。

**根因**（按概率排序）：
1. DNS 服务停止/故障（概率较高）——验证：DNS 服务器状态；
2. 转发器配置错误（转发到不可达/错误的上游）——验证：转发器配置；
3. 网络不通/防火墙拦截 UDP 53——验证：连通性与防火墙日志；
4. 客户端 DNS 配置错误（指向错误/失效 DNS）——验证：`ipconfig`/`resolv.conf`。

确认根因按上述验证逐项排除。【官方教材】【实战经验】

**止损动作**：不重启网络设备；先用 nslookup/dig 定位是"服务器不响应"还是"响应但解析错"；若防火墙拦 UDP 53 则优先放行。

**修复**：
1. DNS 服务：恢复 DNS 服务或切换主备 DNS；
2. 转发器：修正转发目标；
3. 防火墙：放行 UDP 53（及 TCP 53，用于大包/区域传输）；
4. 客户端：修正 DNS 配置；
5. 验证：nslookup/dig 正常返回 A 记录、浏览器域名访问恢复；
6. 回退预案：记录原 DNS/防火墙配置。

**恢复验证标准**：`nslookup <域名>` 返回正确 A 记录且延迟正常；域名访问恢复；主备 DNS 均可达。

**预防**：主备 DNS 配置；DNS 服务监控告警；启用本地/递归 DNS 缓存提升可用性。

**（附）抓包联动**：Wireshark 过滤 `dns`，看 DNS Query 是否发出、有无 Response；无 Response 则查 UDP 53 是否被拦（对照防火墙日志）；有 Response 但无 A 记录则查上游递归。

### 案例 14：ACL误拦截导致业务不通

**环境**：华为 VRP V5/V8（traffic-filter 接口流量过滤场景），思科 IOS（`ip access-group`）同类。

**影响面 + 变更关联**：配置 ACL 后正常业务被阻断。近期关联变更：本次 ACL 变更即触发。

**现象**：用户侧"配完 ACL 后某业务不通"。设备侧按【判读要点】核对：华为 VRP V5/V8 `display acl 3000` 看各 rule 命中计数（哪条规则命中即执行）、接口视图 `display this` 看 traffic-filter 应用方向（inbound/outbound）；思科 IOS `show access-lists` 看 matches 计数、`show running-config interface` 看 ip access-group 方向。

**判读**：命中计数增长需先确认 ACL 的**引用场景**，否则"deny 有命中"会被误判为"流量被丢弃"。核心是 ACL 语义二分——同一个 ACL 在不同引用场景下 deny 的含义完全不同：

| 引用场景 | deny 的含义 |
|---------|------------|
| traffic-filter / packet-filter（接口流量过滤） | 丢弃报文；且末尾隐含拒绝未匹配流量 |
| NAT 引用（nat outbound acl） | 不匹配 = 不做该 NAT 转换，报文照常转发 |
| 策略路由 PBR / 路由策略引用 | 不匹配 = 不应用该策略，进入下一策略或正常转发 |
| IPsec 感兴趣流（security acl） | 不匹配 = 不进隧道，按普通流量转发 |
| QoS 流分类引用 | 不匹配 = 不命中该类，按默认类处理 |

正常值：仅 traffic-filter/packet-filter 场景下 deny 才等于丢弃，且末尾隐含拒绝；其余引用场景 deny 仅表示"不匹配该策略"，报文继续走后续流程。【厂商规范】

**故障时间线**：持续性故障（ACL 下发后即断），时间线锁定"ACL 变更 → 业务阻断"因果。

**根因**（按概率排序）：
1. 规则顺序错误（命中即执行，deny 在前误拦，概率最高）——验证：`display acl 3000` 命中计数；
2. 通配符掩码错误（误匹配更多网段）——验证：规则掩码；
3. 应用方向错误（inbound/outbound 反了）——验证：接口 traffic-filter 方向；
4. 缺少 permit 规则（末尾隐含拒绝兜底）——验证：规则是否覆盖业务流量；
5. 忽略引用场景语义（NAT/PBR/IPsec 感兴趣流/路由策略里 deny ≠ 丢弃）——验证：ACL 的引用位置。

确认根因按上述验证逐项排除。【厂商规范】【实战经验】

**止损动作**：不重启；先 `display acl` 固化命中计数；确认本次 ACL 变更误拦则优先 `undo traffic-filter`（华为 VRP V5/V8）或 `undo` 本次规则恢复业务，保留原 ACL 备份作证据。

**修复**：
1. 顺序：把 permit 规则提前、deny 靠后；
2. 通配符：修正反掩码；
3. 方向：华为 VRP V5/V8 `traffic-filter inbound|outbound` 对齐；思科 IOS `ip access-group <acl> in|out`；
4. 缺 permit：补允许业务流量的规则；
5. 验证：`display acl 3000` 命中计数符合预期、业务恢复；
6. 回退预案：改动前已 `save`；按备份还原 ACL。

**恢复验证标准**：业务恢复；命中计数符合预期（被放行流量不再被 deny 规则命中）；无新增误拦告警。

**预防**：ACL 变更前在模拟器验证、配置后验证业务、记录命中计数基线；引用场景（流量过滤 vs 策略引用）纳入变更评审。

**（附）抓包联动**：Wireshark 无法直接看 ACL，需设备侧 `display acl` 命中计数与抓包对照——镜像接口抓 `tcp.port == <业务端口>`，确认报文到达接口（到达但仍被丢 → ACL 丢弃；未到达 → 上游问题）。

### 案例 15：服务器远程访问失败

**环境**：H3C Comware V7 设备作为 SSH 服务器 + Linux/Windows 服务器（SSH/RDP）。

**影响面 + 变更关联**：无法远程管理/访问服务器。近期关联变更：改 SSH 算法/版本、加 ACL、改防火墙。

**现象**：用户侧"SSH/RDP 连不上服务器"。设备侧输出片段（字段口径 H3C Comware V7）：

```text
<SW> display ssh server status
...（查看 Stelnet/SFTP/SCP/NETCONF 服务是否开启、SSH version）
% 日志：SSHS/6/SSHS_ALGORITHM_MISMATCH（算法不匹配）
% 日志：SSHS/6/SSHS_VERSION_MISMATCH（版本不兼容）
% 日志：SSHS/5/SSH_ACL_DENY（ACL 拦截）
% 日志：SSHS/6/SSHS_REACH_SESSION_LIMIT（会话达上限）
```
> 上述输出产生环境：HCL 模拟器（H3C Cloud Lab，Comware V7），字段口径与真实设备 Comware V7 一致。

**判读**：日志定位——`SSHS/6/SSHS_ALGORITHM_MISMATCH` → 客户端与服务端算法列表不匹配（如服务端禁 CBC、客户端只支持 CBC）；`SSHS/6/SSHS_VERSION_MISMATCH` → SSH 版本不兼容；`SSHS/5/SSH_ACL_DENY` → ACL 拦截；`SSHS/6/SSHS_REACH_SESSION_LIMIT` → 会话数达上限。通用侧：`ss -tlnp`（Linux）/ `netstat -an`（Windows）看服务端口是否监听。正常值：服务 Enabled、端口监听、无上述错误日志。【厂商规范】【实战经验】

**故障时间线**：持续性故障（服务停/算法改/ACL 改后即连不上），时间线锁定"变更 → 连接失败"因果。

**根因**（按概率排序）：
1. 服务未启动/端口未监听（概率较高）——验证：`ss`/`netstat`；
2. 算法/版本不匹配——验证：`display ssh2 algorithm`（H3C Comware V7）与客户端；
3. ACL 拦截——验证：SSH_ACL_DENY 日志/ACL；
4. 本地密钥对缺失——验证：public-key local 配置；
5. VTY/会话数达上限——验证：SSH_REACH_SESSION_LIMIT；
6. 认证失败/账户锁定（密码错/失败锁定/IP 白名单）。

确认根因按上述验证逐项排除。【厂商规范】【实战经验】

**止损动作**：不重启服务端；先固化日志与监听状态；ACL 可疑则优先放行。

**修复**：
1. 服务：启动 sshd/RDP、放行端口；
2. 算法/版本：`display ssh2 algorithm` 查算法，`ssh2 algorithm cipher/key-exchange/mac` 增补（H3C Comware V7）；`ssh server compatible-ssh1x enable` 兼容老版本；
3. 密钥：`public-key local create rsa`（H3C Comware V7）；
4. 会话：`aaa session-limit ssh` 调大或释放会话；
5. 认证：修正密码/密钥、解锁账户、核对 IP 白名单；
6. 验证：客户端重连成功、`display ssh server status` 服务 Enabled；
7. 回退预案：记录原算法/版本/密钥配置。

**恢复验证标准**：SSH/RDP 客户端连接成功并登录；服务端口监听；无 SSHS 错误日志增长；主备服务器均可达。

**预防**：SSH 算法升级前先做客户端兼容性盘点；服务端口监听纳入监控；认证失败锁定与日志审计；IP 白名单。

**（附）抓包联动**：抓 SSH 握手（TCP 22），Wireshark 过滤 `tcp.port == 22`，看 KEX 算法协商失败的告警报文（`ssh.kex_algorithms` 字段）；RDP 过滤 `tcp.port == 3389` 看 TCP 握手是否完成（SYN 无 ACK → 端口未监听/被拦）。

---

### 案例 16：OSPF 邻居 Down / 震荡与学不到路由

**环境**：H3C Comware V7 交换机运行 OSPF / OSPFv3，多区域组网（含 NSSA、外部路由引入、绑定 VPN 实例场景），设备充当 ABR/ASBR。

**影响面 + 变更关联**：受影响的是该 OSPF 区域乃至跨区域的业务转发，用户侧表现为部分网段时通时断、访问抖动。此类故障常与近期接口 MTU、认证、区域类型、网络类型或过滤策略的配置变更相关，定位前先核对是否有上述变更。

**现象**：运维在设备上看到 OSPF 邻居反复 Down 或卡在非 FULL 状态，且部分 OSPF 路由学不到。关键命令输出片段如下（环境：H3C Comware V7，手册示例输出，示例 IP 已按 RFC1918 规范改写）：

`display ospf interface`（一端被改成 PTP、另一端仍为 Broadcast 的典型形态）：

```
OSPF Process 1 with Router ID 10.255.0.5
        Interfaces
Area: 0.0.0.1
IP Address      Type      State    Cost  Pri   DR              BDR
192.168.51.5    PTP       P-2-P    1     1     0.0.0.0         0.0.0.0
```

`display ip routing-table protocol ospf verbose`（观察 Age 判断是否震荡）：

```
Destination: 192.168.12.0/24
   Protocol: O_INTER
 Process ID: 1
       Age: 12h53m09s
      Cost: 2                  Preference: 10
     State: Active Adv
  RealNextHop: 192.168.51.1
  Interface: GigabitEthernet1/0/2
```

`display this`（OSPF 进程视图，发现 filter-policy 过滤）：

```
ospf 1
 import-route direct
 filter-policy 2000 import
 area 0.0.0.1
  network 192.168.51.0 0.0.0.255
  nssa
```

`display ospf 100 lsdb ase`（外部路由 FA 不可达的形态）：

```
Type      : External
LS ID     : 10.1.1.0
Adv Rtr   : 10.255.0.1
Net Mask  : 255.255.255.0
E Type    : 2
Forwarding Address : 192.168.51.5
Tag       : 1
```

**判读**：
- `display ospf event-log peer` 的 `Reason` 字段定位邻居 Down 原因：`DeadExpired`（失效定时器内未收到 Hello）、`BFDDown`（BFD 检测到链路故障）、`1-Way`（对端先 Down）、`IntPhyChange`（接口 Down 或 MTU 改变）。
- `display ospf statistics error`（v3 同名）看计数是否持续增长：`Hello-time mismatch`、`Dead-time mismatch` 增长=定时器不一致；`Bad authentication type` 增长=认证类型不一致；`Ebit option mismatch` 增长=区域类型不一致（一端普通区域、一端 Stub/NSSA）。
- 上面 `Type` 显示 `PTP` 而另一端是 `Broadcast`：邻居可达 FULL 但算不出路由，属典型"网络类型混用"。
- 路由表 `Age` 字段一直很小 = 该路由在震荡。
- `filter-policy import` 引用的 ACL/前缀列表/路由策略若误拒绝，直接导致学不到路由。
- 外部路由 `Forwarding Address` 不可达、或绑定 VPN 实例时 Tag 与 LSA 中 Tag 相同、或 DN 位置位（防环，正常不计算），都会导致 O_ASE/O_NSSA 路由不进表。

**故障时间线**：震荡型故障需记录时间线——T0 邻居首次 Down/路由开始抖动；T0+10min 用 `display ospf event-log peer` 抓取 Reason 字段并连续采集 `statistics error` 计数；T0+30min 锁定参数不匹配项并回退最近一次配置变更；T0+60min 邻居恢复 FULL、路由 Age 稳定增长。

**根因**（按概率排序）：① 链路/接口物理故障或 CPU/内存利用率过高导致协议报文收发异常；② 两端参数不匹配（IP 不同网段、MTU 不一致、认证不一致、定时器不一致、区域类型不一致、DR 优先级全 0）；③ 网络类型混用（一端 PTP、一端 Broadcast，邻居 FULL 但算不出路由）；④ `filter-policy import` / `filter import` / `filter export` 误过滤；⑤ 外部路由的 FA 不可达、Tag 冲突或 DN 位置位。验证过程：先看 Reason 字段区分物理故障与参数不匹配，再逐项核对 `display ospf interface`（网络类型、Pri）、`statistics error`（认证/定时器/区域类型），最后核对过滤策略与 LSDB。

**止损动作**：优先保留现场——连续采集 `event-log peer` 与 `statistics error` 计数、`display ospf lsdb`，不要立即 `reset ospf process` 破坏证据。若业务急需恢复，可先回退最近一次参数变更（如还原网络类型、撤销误配的 filter-policy），再做彻底对齐。

**修复**（H3C Comware V7）：
- 网络类型对齐：接口视图 `ospf network-type { p2p | broadcast | nbma | p2mp }`。
- MTU 对齐：接口视图 `mtu size`；如需忽略差异按需 `ospf mtu-ignore`。
- 撤销误过滤：`undo filter-policy 2000 import`（或修正所引用 ACL/前缀列表/路由策略）。
- 认证/定时器/区域类型对齐：接口视图 `ospf authentication-mode`、`ospf timer hello/dead`，区域视图 `stub`/`nssa`。
- 回退预案：变更前 `save` 并记录原始参数，失败时按原值还原。

**恢复验证标准**：`display ospf peer` 邻居稳定处于 `FULL`（DROther 之间为 `2-Way`）；`display ip routing-table` 已学到目标路由且 `Age` 稳定增长、不再时有时无；连续多次 `display ospf statistics error` 错误计数不再增长。

**预防**：OSPF 参数（区域/认证/定时器/网络类型/MTU）纳入配置基线、统一模板下发；过滤策略变更走评审；巡检 `display ospf peer` 邻居状态与 `statistics error` 计数趋势，纳入监控告警。

**（附）抓包联动**：Wireshark 过滤 `ospf`（v3 用 `ospfv3`）抓 Hello/DD 报文，核对 `HelloInterval`、`DeadInterval`、`Area ID`、`Authentication Type`、`Interface MTU`（DD 报文的 MTU 字段）是否与对端一致。

**来源**：【厂商规范】（H3C Comware 排障手册命令与字段）、【国际标准】（RFC 2328 OSPF 状态机与 LSA 类型）、【实战经验】（震荡型故障的先保现场再回退）。

---

### 案例 17：BGP 会话建立失败（TCP 179 被拦截 / MD5·keychain·IPsec 认证失败 / EBGP 多跳与 GTSM / 地址族未激活）

**环境**：H3C Comware V7 路由器/交换机运行 BGP，EBGP 直连或跨 Loopback，IBGP 经 Loopback 建立，部分场景启用 MD5 / keychain / IPsec 认证、GTSM、路由策略。

**影响面 + 变更关联**：BGP 会话建立失败直接导致该邻居的网段路由无法发布/接收，跨域或双出口场景会造成整片业务不可达或路由黑洞。常见关联变更：新加安全策略/ACL、启用认证、改造 EBGP 为跨跳建立、调整地址族激活配置。

**现象**：BGP 邻居卡在 Idle/OpenSent/OpenConfirm，或反复重连。关键输出片段（环境：H3C Comware V7，手册示例输出，示例 IP 已按 RFC1918 规范改写）：

`display tcp`（本端监听 179，但无与对端的 ESTABLISHED 条目，说明 TCP 未建立）：

```
Local Addr:port       Foreign Addr:port     State       PCB
0.0.0.0:179           192.168.12.2:0        LISTEN      0xffffffffffffff9d
```

`display acl all`（发现拦截 BGP 端口的规则）：

```
Advanced IPv4 ACL 3077, 2 rules,
 rule 1 deny tcp destination-port eq bgp
 rule 2 deny tcp source-port eq bgp
```

`debugging tcp packet`（认证失败的回显）：

```
*Feb  5 20:03:39:289 Sysname SOCKET/7/INET:
TCP Input: Failed to check md5, drop the packet.
```

（keychain 失败回显为 `Failed to check keychain`；IPsec 失败回显为 `Failed to get IPSEC profile`。）

`display bgp peer ipv4 unicast`（会话正常时的基准形态，用于对照）：

```
BGP local router ID: 192.168.12.1
Local AS number: 10
Total number of peers: 1    Peers in established state: 1
Peer         AS  MsgRcvd  MsgSent OutQ  PrefRcv Up/Down  State
192.168.12.2 20  3        3        0    0       00:00:25 Established
```

**判读**：
- `display tcp` 无对端 179 的 `ESTABLISHED` 条目 → TCP 握手失败，优先查 ACL/防火墙与三层可达性。
- `display acl all` 出现 `deny tcp destination-port eq bgp` → 会话报文被本端/中间设备过滤。
- `debugging tcp packet` 出现 `Failed to check md5/keychain` → 两端认证密钥/算法不一致；`Failed to get IPSEC profile` → IPsec 安全框架未正确应用。
- `display bgp peer` 的 `AS` 字段对端 AS 号写错 → 会话永远建立不起来。
- 其余需自查配置项：EBGP 跨 Loopback 或非直连未配 `peer ebgp-max-hop`；指定了 Loopback 但对端未配 `peer connect-interface`/`peer source-address`；GTSM（`peer ttl-security hops`）跳数配错；`peer route-limit` 前缀数超限导致会话被断开；`peer ignore`/`ignore all-peers`/`shutdown process` 禁止建会话；两端未在相同地址族下 `peer enable`。

**故障时间线**：T0 会话建立失败告警；T0+5min `display tcp` + `display acl all` 排除传输层拦截；T0+15min `debugging tcp packet` 定位认证失败；T0+30min 对齐密钥/撤销 ACL 后会话 Established。

**根因**（按概率排序）：① TCP 179 被 ACL/防火墙拦截（本端或中间链路）；② MD5/keychain/IPsec 认证失败（密钥、算法、key 标识符不一致）；③ EBGP 非直连或经 Loopback 建邻未配 `peer ebgp-max-hop`；④ GTSM 跳数检查不通过；⑤ 地址族下未 `peer enable`；⑥ `peer route-limit` 超限、`peer ignore`/`shutdown process` 等抑制配置。验证过程：先 `ping -a source-ip -s packet-size` 验可达与大报文，再 `display tcp` 看 TCP 是否建立，再按上述配置项逐项核对。

**止损动作**：保留现场（`display bgp peer log-info`、`display tcp`、`display acl all`），不要 `reset bgp` 破坏重连证据。急需恢复时，可临时撤销拦截 ACL（先记录原规则）或临时关闭认证，定位后再补齐安全配置。

**修复**（H3C Comware V7）：
- 撤销拦截：`undo rule`（删除 deny bgp 端口的 ACL 规则）。
- 认证对齐：BGP 视图 `peer <ip> password cipher <key>`（两端一致）；keychain 场景 `peer <ip> keychain <name>` 并保证 key 标识符、算法、密钥一致；IPsec 场景 `peer <ip> ipsec-profile <name>`。
- EBGP 跨跳：`peer <ip> ebgp-max-hop [ hop-count ]`（两端均配）。
- GTSM：`peer <ip> ttl-security hops <hop-count>` 按实际跳数修正。
- 地址族激活：进入对应地址族视图 `peer <ip> enable`。
- 回退预案：记录原始 ACL/认证/地址族配置，失败时按原值还原。

**恢复验证标准**：`display bgp peer` 的 `State` 变为 `Established`；`display tcp` 出现对端 179 的 `ESTABLISHED` 条目；`display bgp peer log-info` 无新增 Down 记录；业务路由能正常收发。

**预防**：BGP 会话建立五要素（可达性、ACL、AS 号、认证、地址族）纳入上线 checklist；邻居状态变化纳入监控告警；认证密钥纳入统一密钥管理，变更双人复核。

**（附）抓包联动**：Wireshark 过滤 `tcp.port == 179`，看 SYN 是否收到 SYN-ACK（判断拦截点）、是否有 RST 复位（安全策略拒绝）、TCP Option 中的 MD5 选项是否双方都携带；过滤 `bgp` 看 Open 报文的 `AS Number`、`Hold Time` 字段。

**来源**：【厂商规范】（H3C Comware 排障手册命令与字段）、【国际标准】（RFC 4271 BGP 会话建立、TCP MD5 选项）、【实战经验】（会话建立失败的传输层优先排查法）。

---

### 案例 18：跨 AS 数据中心互联 BGP 路由环路（下一跳迭代到缺省路由）

**环境**：H3C Comware V7，两个数据中心跨 AS 互联，RR1（BGP Router-ID 10.255.0.9）连本 DC 的 Border1/Border2 与对端 DC 的 Border3/Border4；`10.110.0.0/16` 由对端 DC 通告，Border1/Border2 向 RR1 通告缺省路由 `0.0.0.0/0`。

**影响面 + 变更关联**：对端 DC 的 Border3/Border4 重启期间，本 DC 无法访问 `10.110.0.0/16`，报文在 RR1 与 Border1/Border2 之间循环转发形成环路，占用链路带宽并导致业务超时。关联变更：对端 Border 设备计划内重启/割接，或承载下一跳 IGP 路由的链路抖动。

**现象**：Border4 重启后、会话保持定时器尚未超时前，RR1 仍保留来自 Border4 的 `10.110.0.0/16` 路由且被优选，但下一跳的 IGP 路由已失效。关键输出片段（环境：H3C Comware V7，手册示例输出，示例 IP 已按 RFC1918 规范改写）：

`display bgp routing-table ipv4`（Border4 重启后、会话断开前）：

```
BGP local router ID is 10.255.0.9
    Network            NextHop         MED        LocPrf     PrefVal Path/Ogn
* >i 0.0.0.0/0          192.168.11.1               100        0       i
*  i                    192.168.12.2               100        0       i
* >e 10.110.0.0/16      10.0.4.4       0                     0       20i
*  e                    10.0.3.3       0                     0       20i
```

`display ip routing-table 10.110.0.0/16 verbose`（真实下一跳已变成 RR1↔Border1 的直连口）：

```
Destination: 10.110.0.0/16
   Protocol: BGP instance default
      Cost: 0                  Preference: 255
    Neighbor: 10.0.4.4
 OrigNextHop: 10.0.4.4
 RealNextHop: 192.168.11.1
  Interface: GigabitEthernet1/0/1
```

**判读**：
- `display bgp routing-table ipv4` 中 `10.110.0.0/16` 的 `* >e` 表示 Border4 的路由被优选（best）。
- `display ip routing-table verbose` 中 `OrigNextHop: 10.0.4.4`（Border4 的 Loopback）但 `RealNextHop: 192.168.11.1`（RR1↔Border1 直连口）——说明该 BGP 路由的下一跳 `10.0.4.4` 已无对应 IGP 路由，错误迭代到了缺省路由 `0.0.0.0/0`（其下一跳正是 `192.168.11.1`）。
- 迭代到缺省路由后，该路径的 IGP 代价为 0，小于 Border3 路径的代价 1，BGP 反而优选这条"下一跳失效"的路由 → 转发环路。

**故障时间线**：T0 Border4 开始重启，下一跳 `10.0.4.4` 的 IGP 路由消失，但 BGP 会话保持定时器未超时；T0~T0+180s（保持时间窗口内）报文在 RR1↔Border1/Border2 间环路；T0+180s 会话超时、路由被撤销后环路解除。定位窗口就在这段"保持时间"内，须抢在会话超时前抓取上述路由表佐证。

**根因**：BGP 路由在下一跳 IGP 路由失效时，因本机存在缺省路由而被迭代到 `0.0.0.0/0` 兜底，且缺省路由代价更优导致被优选，形成临时环路。验证过程：Border4 重启后、会话断开前对比 `display bgp routing-table ipv4` 与 `display ip routing-table verbose`，确认 `RealNextHop` 指向缺省路由的下一跳。

**止损动作**：先保留现场（抓取上述两条路由表输出，越早越好）；环路属"保持时间窗口"内的临时现象，若需立即止损，可临时在 RR1 上使 BGP 下一跳不迭代到缺省路由（见修复），或临时摘除缺省路由使失效路径失去兜底。

**修复**（H3C Comware V7，二选一）：
- 禁止迭代到缺省路由：创建过滤缺省路由的 route-policy，在 RIB IPv4 地址族视图执行 `protocol bgp nexthop recursive-lookup route-policy <name>`，使 BGP 下一跳只能迭代到策略放行的路由。
- 加速收敛：`peer bfd` 配置 BGP 与 BFD 联动，Border 重启时 BFD 快速探测到链路故障、及时断开会话并撤销失效路由。
- 回退预案：记录原 RIB/联动配置，验证失败时 `undo` 还原。

**恢复验证标准**：Border 重启场景演练中，RR1 的 `10.110.0.0/16` 不再出现 `RealNextHop` 指向缺省路由下一跳的条目；路由收敛时间明显缩短；`display ip routing-table` 中该路由真实下一跳始终指向可达的 Border3/对端。

**预防**：跨 AS 互联部署 BFD 联动；监控 Border 设备重启/割接期间的路由收敛；缺省路由规划避免被 BGP 下一跳迭代兜底；将"禁止 BGP 迭代到缺省路由"纳入跨域互联配置基线。

**（附）抓包联动**：镜像 RR1↔Border1 链路抓取目的为 `10.110.0.0/16` 的报文，Wireshark 过滤 `ip.dst == 10.110.0.0/16`，观察同一报文在 RR1↔Border1 间往返、TTL 逐跳递减直至超时，印证环路。

**来源**：【厂商规范】（H3C Comware 排障手册该场景命令与字段）、【实战经验】（跨域互联收敛窗口内的环路形态）。

---

### 案例 19：IS-IS 邻居无法建立 / 路由震荡

**环境**：H3C Comware V7 设备运行 IS-IS（Level-1/Level-2，多区域）。

**影响面 + 变更关联**：IS-IS 邻居建立失败或震荡会导致区域内/区域间路由缺失或抖动，业务时断时续。关联变更：新增设备时 System ID 规划冲突、接口 MTU/认证/级别调整。

**现象**：IS-IS 邻居无法建立或反复震荡；随之出现路由震荡——路由时有时无、出接口或开销持续变化。关键判读命令（环境：H3C Comware V7）：

`display isis lsdb verbose` 中携带某路由的 LSP 的 `Seq Num` 字段不停增加、且每次更新前后 LSP 内容差异很大 → 网络中存在两台设备配置了相同的 System ID（改写了同一 LSP，互相覆盖，序号持续递增）。

**判读**：
- `display isis peer` 看邻居状态【判读要点】：正常应显示对端 System ID、状态 Up；无邻居信息则转查链路与 Hello 收发。
- `display ip routing-table <ip> verbose` 区分震荡类型【判读要点】：`TunnelID` 字段变化 → 查 MPLS LSP 是否震荡（`display mpls lsp verbose` 的 `Last Chg Time` 是否贴近当前时间）；`Cost`/`Interface` 字段变化 → 该路由路径上的 IS-IS 邻居在震荡；`Age` 字段一直很小（时有时无）→ 该路由在震荡。
- `display isis lsdb verbose lsp-id <id>` 的 `Seq Num` 持续递增 → System ID 冲突。
- `display isis interface verbose` 核对接口级别（Level-1/2）、认证方式、MTU【判读要点】：两端 Level 不匹配、认证不匹配、MTU 不一致、Level-1 邻接的两端区域地址不匹配、接口 IP 不同网段，都会导致邻居无法建立。

**故障时间线**：T0 邻居/路由开始震荡；T0+5min `display ip routing-table <ip> verbose` 连续采集定位震荡字段（TunnelID/Cost/Interface/Age）；T0+20min 定位到 System ID 冲突或参数不匹配；T0+40min 修正后邻居稳定、路由 Age 正常增长。

**根因**（按概率排序）：① 两台设备 System ID 相同（`Seq Num` 疯狂递增、LSP 互相覆盖）；② 接口 MTU 不一致或小于 Hello 报文长度；③ 认证方式不匹配、Level 不匹配、Level-1 邻接区域地址不匹配、IP 不同网段；④ 底层链路/设备故障导致 Hello 无法正常收发；⑤ 邻居震荡传导至路由震荡。验证过程：先看 `display isis peer` 有无邻居，再 `display isis interface verbose` 逐项核对级别/认证/MTU/区域地址，最后用 `display isis lsdb verbose` 的 `Seq Num` 判定 System ID 冲突。

**止损动作**：震荡型故障先保留现场（连续采集 `display ip routing-table verbose` 与 `display isis lsdb verbose`），不要直接 `reset isis` 破坏证据；急需恢复可先隔离冲突设备（临时 shutdown 其 IS-IS 接口）消除 LSP 互相覆盖。

**修复**（H3C Comware V7）：
- System ID 冲突：`isis [ process-id ]` 视图下修正 System ID 规划（保证全网唯一），`display isis brief` 核对。
- 级别/认证/MTU 对齐：接口视图 `isis circuit-level`、`isis authentication-mode`、`mtu size`。
- 回退预案：记录原始 System ID/接口参数，失败时还原。

**恢复验证标准**：`display isis peer` 邻居稳定 Up；`display isis lsdb verbose` 中该 LSP 的 `Seq Num` 不再异常持续递增；`display ip routing-table` 目标路由 Age 稳定增长、不再时有时无。

**预防**：System ID 全网唯一规划纳入基线；IS-IS 接口级别/认证/MTU 统一模板；巡检 `display isis peer` 邻居状态与 `display isis lsdb` 的 `Seq Num` 趋势。

**（附）抓包联动**：Wireshark 过滤 `isis` 抓 IIH/LSP 报文，核对 IIH 的 `System ID`、`Authentication`、`Circuit Type`、`MTU`（填充到 IIH 的接口 MTU 字段）是否与对端一致；LSP 的 `Sequence Number` 异常递增可作为 System ID 冲突的旁证。

**来源**：【厂商规范】（H3C Comware 排障手册命令与字段）、【国际标准】（ISO/IEC 10589 IS-IS 邻接状态）、【实战经验】（System ID 冲突的 LSP 序号递增特征）。

> 说明：本案例素材中"邻居无法建立"与"路由震荡"的完整分步处理流程原文不完整，已按素材给出的常见原因与判读字段缩量改写；缺失的命令输出片段以【判读要点】形式给出应看的命令、字段与正常值，未编造输出。

---

### 案例 20：MPLS L3VPN 业务不通（RT 不匹配 / RR VPN-Target 过滤 / 路由策略过滤 / 大包不通）

**环境**：H3C Comware V7 组成 MPLS L3VPN（PE/RR/CE），公网用 LDP 建 LSP，PE 间跑 MP-BGP（VPNv4），PE-CE 用 EBGP/静态路由等。

**影响面 + 变更关联**：私网流量中断，表现为 CE 间 ping 不通、跨站点无法访问；跨 VPN（配置相同 RT）互通失败也是典型形态。关联变更：RT 规划调整、路由策略（import/export）变更、RR 部署/配置变更、新增大量私网路由导致超限。

**现象**：CE 间私网不通。关键输出片段（环境：H3C Comware V7，手册示例输出，示例 IP 已按 RFC1918 规范改写）：

`display bgp routing-table vpnv4 <prefix>`（看最优与标签）：

```
BGP routing table information of 10.0.6.9/32:
From            : 10.0.3.9  (10.0.3.9)
Rely nexthop    : 192.168.20.1
Original nexthop: 10.0.3.9
OutLabel        : 24128
Ext-Community   : <RT: 100:1>
State           : valid, external, best
Rely tunnel IDs : 2
```

`display ip vpn-instance instance-name vpn1`（核对 RT）：

```
Route Distinguisher : 1:1
Export VPN Targets :
    1:1
Import VPN Targets :
    1:1
```

`display bgp peer vpnv4 <ip> log-info`（路由超限断开）：

```
06-Feb 22:54:42 Down  Send notification with error 6/1
                       Cease/maximum number of VPNv4 prefixes reached
```

**判读**：
- `display bgp routing-table vpnv4` 中目标路由缺失或非最优（无 `>` 标记）→ 转查发布/接收策略与隧道。
- 上例 `Ext-Community <RT: 100:1>` 与远端 VPN 实例 `Import VPN Targets` 不一致 → 路由被 RT 过滤，无法进入私网路由表。
- `Rely tunnel IDs` 缺失 → 公网 LSP/隧道未建立，VPNv4 路由迭代不到隧道。
- `log-info` 出现 `Cease/maximum number of VPNv4 prefixes reached`（error 6/1）→ 对端发布前缀数超过 `peer route-limit`，会话被断开。
- 跨 VPN 相同 RT 场景：`display ip interface brief` 若发现不同 VPN 实例接口配了相同 IP，BGP 只在两条同目的路由中优选一条，导致跨 VPN 流量走错接口。

**故障时间线**：T0 业务中断报障；T0+5min `display ip routing-table vpn-instance` 确认私网路由缺失；T0+15min `display bgp routing-table vpnv4` + `display ip vpn-instance` 定位 RT 不匹配；T0+30min 修正 RT 后恢复。

**根因**（按概率排序）：① Export RT 与 Import RT 不匹配；② 路由策略（`peer route-policy in/out`、`filter-policy` 等）误过滤；③ RR 缺省做 VPN-Target 过滤、未配 `undo policy vpn-target`，导致 RT 不匹配的路由被丢弃无法反射；④ 公网 LSP 未建立（接口未 `mpls enable`/`mpls ldp enable`）；⑤ 标签数量超限或路由数量超限；⑥ 跨 VPN 互通场景不同 VPN 实例接口 IP 冲突。验证过程：按"最优性→下一跳可达→路由策略→隧道迭代→RT→标签/路由超限"顺序逐步排除。

**止损动作**：保留现场（`display bgp routing-table vpnv4`、`display ip vpn-instance`、`display bgp peer vpnv4 log-info`）；急需恢复时，可临时修正 RT 或撤销误配的过滤策略，再做完整核对。

**修复**（H3C Comware V7）：
- RT 对齐：VPN 实例视图 `vpn-target <rt> import-extcommunity` / `vpn-target <rt> export-extcommunity`（保证本端 Import=对端 Export）。
- RR 关闭 VPN-Target 过滤：对应地址族视图 `undo policy vpn-target`。
- 撤销/修正过滤策略：`undo peer <ip> route-policy <name> import/export` 等。
- 公网隧道：连接远端 PE 的公网接口 `mpls enable`、`mpls ldp enable`。
- 路由超限：VPNv4 地址族视图 `peer <ip> route-limit <n>` 调大上限；标签不足时 VPN 实例视图 `apply-label per-instance`。
- 回退预案：记录原 RT/策略/隧道配置，失败时按原值还原。

**恢复验证标准**：`display ip routing-table vpn-instance <name>` 已出现远端 CE 网段路由；`display bgp routing-table vpnv4` 目标路由带 `>` 且 `Rely tunnel IDs` 有效；CE 间 ping 通（含大包）。

**预防**：RT 规划表统一维护（Export=对端 Import）；RR 部署明确是否关闭 VPN-Target 过滤；路由数/标签数纳入监控；VPN 实例接口 IP 全网唯一规划。

**（附）抓包联动**：Wireshark 过滤 `bgp.update` 抓 VPNv4 NLRI，看 `MP_REACH_NLRI` 中的 `Route Distinguisher`、`Route Target`（扩展团体属性）、`Label` 字段，核对 RT 是否匹配；`mpls` 过滤看数据面标签转发是否正常。

**来源**：【厂商规范】（H3C Comware 排障手册命令与字段）、【国际标准】（RFC 4364 MPLS L3VPN 的 RT/RD 机制）、【实战经验】（RT 不匹配与 RR 过滤是 L3VPN 最高频根因）。

---

### 案例 21：MPLS TE 隧道 Down / Up→Down / 路径计算失败

**环境**：H3C Comware V7 组成 MPLS TE（RSVP-TE），隧道经 OSPF/IS-IS 发布 TEDB，可能叠加热备份 CRLSP。

**影响面 + 变更关联**：TE 隧道 Down 会导致依赖该隧道的业务（如 TE 承载的 VPN、隧道选择策略流量）中断或切换。关联变更：链路割接、带宽/亲和属性调整、显式路径改动、BFD 配置变更。

**现象**：TE 隧道 Down，或由 Up 突变为 Down。关键输出片段（环境：H3C Comware V7，手册示例输出，示例 IP 已按 RFC1918 规范改写）：

`display interface tunnel 1`（隧道 Down）：

```
Tunnel1
Current state: DOWN
Line protocol state: DOWN
Maximum transmission unit: 1496
Internet address: 192.168.71.1/24 (primary)
Tunnel source unknown, destination 10.0.4.9
Tunnel protocol/transport CR_LSP
```

`display rsvp statistics`（判断 RSVP 消息是否超时/错误）：

```
Packet                 Received         Sent
  Path                 5                5
  Resv                 5                5
  PathError            0                0
  ResvError            0                0
```

**判读**：
- `display interface tunnel` 的 `Current state: DOWN`、`Tunnel protocol/transport CR_LSP` 确认是 RSVP-TE 隧道。
- `display rsvp statistics` 中发送 `Path` 与收到 `Resv` 个数不一致、收到 `Path` 与发送 `Resv` 不一致 → RSVP 消息超时；`PathError`/`ResvError` 计数非 0 → RSVP 报错，抓包看错误码（参照 RFC 2205/3209）。
- `display mpls te link-management bandwidth-allocation` 看各优先级剩余带宽【判读要点】：高优先级隧道抢占带宽会导致低优先级隧道 Down，链路剩余可用带宽应大于该优先级隧道需求。
- `display mpls bfd te tunnel <n>` 看隧道 BFD 状态；`display bfd session` 看 BFD down 原因。
- 路径计算失败【判读要点】：无 IGP 邻居（TE 需要 OSPF/IS-IS 邻居发布 TE 链路信息）、无 TEDB 信息、MPLS TE 配置错误（LSR ID 与 Router ID 不一致、未 `mpls te enable`、未 `rsvp`/`rsvp enable`、显式路径 strict/loose 节点地址写错）。
- 隧道环路：隧道经过的不同设备上配了相同 IP 地址（路径判定异常导致环路）。

**故障时间线**：T0 隧道 Down 告警；T0+5min `display interface tunnel` + `display rsvp statistics` 区分链路故障/配置错误/RSVP 报错；T0+20min 定位带宽抢占或 BFD down；T0+40min 修正后隧道 Up。

**根因**（按概率排序）：① 隧道所在链路 Down；② MPLS TE 配置错误或被删除（`mpls te enable`、`rsvp`/`rsvp enable`、LSR ID 与 Router ID 不一致、带宽/亲和属性/显式路径配置错误）；③ RSVP 消息超时或错误；④ 物理链路不满足隧道带宽（被高优先级隧道抢占）；⑤ 隧道或物理接口 BFD down；⑥ 路径计算失败（无 IGP 邻居/无 TEDB 信息）；⑦ 隧道经过设备存在相同 IP 导致环路。验证过程：先看隧道接口与所在链路状态，再核对 MPLS TE 配置，再查 RSVP 统计与带宽分配，最后查 BFD 与 TEDB。

**止损动作**：先保留现场（`display interface tunnel`、`display rsvp statistics`、`display mpls te link-management bandwidth-allocation`），不要直接 `undo` 隧道或重启进程破坏证据；急需恢复可临时切换到备份隧道/备份路径（如已配热备份 CRLSP）。

**修复**（H3C Comware V7）：
- 配置核对：IGP 区域与隧道经过接口 `mpls te enable`；全局与接口 `rsvp` / `rsvp enable`；LSR ID、Router ID 用同一 Loopback 地址。
- 带宽/亲和属性：隧道接口 `mpls te bandwidth`、出接口 `mpls te max-link bandwidth` / `mpls te max-reservable bandwidth`；`mpls te affinity-attribute` 与 `mpls te link-attribute` 匹配。
- 显式路径：`mpls te path` 的 strict 逐跳指定入接口 IP、loose 指定节点地址，核对正确。
- 目的地址被静态路由引用时，修改静态路由或隧道目的地址，避免冲突。
- 回退预案：记录原隧道参数，失败时按原值还原。

**恢复验证标准**：`display interface tunnel` 恢复 `UP`；`display rsvp statistics` 中 Path/Resv 收发匹配且无 PathError/ResvError；`display mpls te tunnel-interface` 隧道状态 Up、路径计算成功；承载业务恢复正常。

**预防**：TE 隧道纳入监控（Up/Down 告警）；带宽/亲和属性/显式路径纳入配置基线；隧道目的地址唯一、避免与静态路由冲突；热备份 CRLSP 作为关键隧道的容灾预案。

**（附）抓包联动**：Wireshark 过滤 `rsvp` 抓 Path/Resv 报文，看 `ERO`（显式路由对象，核对 strict/loose 节点）、`SENDER_TSPEC`（带宽需求）、亲和属性约束，以及 PathError/ResvError 的 `Error Code/Value`。

**来源**：【厂商规范】（H3C Comware 排障手册命令与字段）、【国际标准】（RFC 2205 RSVP、RFC 3209 RSVP-TE）、【实战经验】（带宽抢占与显式路径错误是 TE 隧道 Down 的常见诱因）。

> 说明：本案例素材中"路径计算失败"一节的处理步骤原文不完整，热备份 CRLSP 建立失败仅标题提及、无展开内容，已按素材给出的常见原因（无 IGP 邻居、无 TEDB 信息、配置错误）缩量改写；相关缺失命令输出以【判读要点】形式给出，未编造输出。

---

### 案例 22：M-LAG peer-link 接口无法 UP（peer-link 链路故障，区别于脑裂场景）

**环境**：两台 H3C Comware V7 盒式交换机组成 M-LAG 系统，peer-link 为二层聚合口 Bridge-Aggregation3（多成员链路），Keepalive 走独立管理链路；拓扑角色为数据中心接入层、下联服务器双归上联。

**影响面 + 变更关联**：peer-link 不 UP 时 M-LAG 处于未就绪态，下联双归端口无法形成双活（实际等价单挂），设备间无法同步 MAC/ARP 与状态，一旦主设备故障则下联业务整体中断。近期关联变更：更换 peer-link 其中一条成员链路的光纤，或对 peer-link 聚合组重新布线。

**现象**：配置完成后 M-LAG 长时间未形成。`display m-lag summary` 中关键字段显示 peer-link 未就绪（素材未提供完整输出块，此处仅引用关键字段与取值）：

```text
Peer-link interface state (cause): DOWN
```

> 产生环境：现场为 H3C Comware V7 真实设备；素材未随附完整 `display m-lag summary` 输出块，故本案例按【判读要点】给出字段口径，不虚构整段输出。

**判读**：【判读要点】重点看三个命令——
1. `display m-lag summary` 的 `Peer-link interface state (cause)` 字段（H3C Comware V7），cause 取值定位故障层级：
   - `Aggregate interface down` / `Tunnel interface down`：承载 peer-link 的聚合口或 Tunnel 口自身 DOWN，转查聚合成员物理链路；
   - `No correct DRCPDUs received`：收不到分布式可靠性控制协议（DRCP）报文，转查 M-LAG 系统参数（system-mac / system-number / system-priority）。
2. `display link-aggregation summary`：承载 peer-link 的聚合组与成员口状态，正常应 `UP`、成员口 Status 为 `S`（Selected）。
3. `display m-lag system`：核对 Local/Peer 的 system number / system MAC / system priority。**两端系统优先级与系统 MAC 必须相同、系统编号必须不同**，否则无法互认。【厂商规范】

**故障时间线**：T0 更换 peer-link 成员光纤/重新布线；T0+1min `display m-lag summary` peer-link 状态转 DOWN；T0+5min 定位到承载聚合口成员口未 Up；T0+8min 恢复成员口、peer-link 回归 UP，M-LAG 就绪。此例为持续性故障，时间线用于锁定"变更 → peer-link DOWN"的先后因果。

**根因**（按概率排序）：
1. 承载 peer-link 的聚合口/成员物理链路 DOWN（换纤/布线后成员口未 Up，与变更吻合，概率最高）——验证：`display link-aggregation summary` + `display interface` 看聚合成员口物理状态与 CRC；
2. M-LAG 系统参数不合规（两端系统优先级/系统 MAC 不一致、或系统编号相同）——验证：`display m-lag system` 逐字段对比 Local 与 Peer；
3. DRCPDU 收不到（peer-link 链路单向或中间透传问题）——验证：抓 peer-link 链路看是否持续交互 DRCP 报文。
确认根因：第 1 条成立，承载聚合口成员物理链路 DOWN 导致 peer-link 无法 UP。【厂商规范】【实战经验】

**止损动作**：不整机重启（重启不解决参数/链路问题，且破坏 DRCP 协商现场）。优先恢复 peer-link 物理链路（排查光纤/成员口、`undo shutdown`），保留 `display m-lag summary`、`display link-aggregation summary` 输出作证据。

**修复**：
1. 查承载聚合口：`display link-aggregation summary` + `display interface` 核对 peer-link 成员口物理 Up；H3C Comware V7 接口视图 `undo shutdown` 恢复成员口；
2. 核对系统参数：`display m-lag system` 核对 Local/Peer 的 system number / system MAC / system priority；不合规时在系统视图用 `m-lag system-mac`、`m-lag system-number`、`m-lag system-priority` 修正（两端 system-mac/priority 一致、system-number 不同）；
3. 验证：`display m-lag summary` 显示 peer-link UP、`display m-lag system` 两端参数符合约束；
4. 回退预案：改动前已 `save`；若参数修正后仍不 UP，按备份还原参数并转查链路单向（假设 3）。

**恢复验证标准**：`display m-lag summary` 显示 peer-link 状态 UP；`display m-lag system` 两端 system-mac/priority 一致、system-number 不同；下联双归端口恢复双活；业务 ping 网关无丢包、无 MAC 漂移告警。

**预防**：
- 监控点：peer-link 聚合口 Up/Down 告警、M-LAG 状态变化告警、DRCP 报文收发计数；
- 配置基线：M-LAG 部署 checklist——两端 system-mac 一致、system-number 不同、peer-link 聚合成员两端对称；peer-link 成员变更纳入审批；
- 巡检项：定期 `display m-lag summary` + `display link-aggregation summary` + `display m-lag system` 核对参数与链路状态。

**（附）抓包联动**：镜像 peer-link 链路抓包，确认两端是否持续交互 DRCP 报文（DRCP 为私有分布式可靠性控制协议，按链路承载的协议号过滤，无内置 Wireshark 解析器时以源/目的 MAC 与报文长度特征辅助识别）。关键字段：两端系统编号/MAC 是否互认；若一端收不到另一端 DRCPDU，锁定单向链路方向。

### 案例 23：EVPN VXLAN 隧道无法建立 / 二三层业务不通 / VM 迁移异常

**环境**：H3C Comware V7，Spine-Leaf 组网，EVPN VXLAN 分布式网关，Leaf 作为 VTEP；拓扑角色为数据中心 Spine-Leaf 的 Leaf 层，Server 双归/单归接入 VSI。

**影响面 + 变更关联**：跨 Leaf 的同 VXLAN（二层）与跨 VXLAN（三层）业务不通，或 VM 迁移后新位置业务中断。近期关联变更：新增 VSI / VPN 实例、调整 RT 规划，或 VM 迁移演练。

**现象**：同一 VXLAN 内或跨 VXLAN 的 VTEP 之间隧道无法建立，二/三层业务不通。设备侧先看本端向对端发布的 EVPN 路由：

```text
<Leaf1> display bgp l2vpn evpn peer 10.0.0.4 advertised-routes

 Total number of routes: 2

 BGP local router ID is 10.0.0.1
 Status codes: * - valid, > - best, d - dampened, h - history,
               s - suppressed, S - stale, i - internal, e - external,
               a - additional-path
               Origin: i - IGP, e - EGP, ? - incomplete

 Route distinguisher: 2:2
 Total number of routes: 2

     Network            NextHop         MED        LocPrf             Path/Ogn

* >  [2][0][48][0e86-19b6-0308][0][0.0.0.0]/104
                        0.0.0.0         0          100                i
* >  [3][0][32][10.0.0.1]/80
                        0.0.0.0         0          100                i
```

> 产生环境：H3C 交换机（Comware V7）真实采集输出；Router ID/VTEP 地址已按 RFC1918 归一化。

再看两端 RT 配置（VSI 视图）：

```text
[Sysname-vsi-aaa] display this
#
vsi aaa
 vxlan 10
 evpn encapsulation vxlan
  route-distinguisher 2:2
  vpn-target 1:1 export-extcommunity
  vpn-target 2:2 import-extcommunity
#
return
```

> 产生环境：H3C 交换机（Comware V7）真实采集输出。

**判读**：`Network` 列是 EVPN NLRI 类型字段——`[2]` 为 MAC/IP 发布路由（2 类）、`[3]` 为包含性多播路由 IMET（3 类）、`[5]` 为 IP 前缀路由（5 类）。同 VXLAN 内需双方收发 2/3 类路由、跨 VXLAN 需双方收发 2/5 类路由，隧道才能建立；缺路由转查 BGP EVPN 配置，有路由仍不通转查 RT。RT 判读：**两端 export target 必须等于对端 import target**，上例本端 export 1:1、import 2:2，若对端为 export 1:1 / import 1:1 则 import 侧不匹配，路由被 RT 过滤、隧道建不起来。【厂商规范】

业务不通的补充判读（二三层 + VM 迁移）：`display l2vpn vsi verbose` 看 VSI 下 AC 与 VXLAN Tunnel 状态（正常均 Up）；二层看 `display l2vpn mac-address` 是否有被访问终端 MAC；三层看 `display evpn routing-table` 的 Nexthop 与 `display arp` 的下一跳 MAC 是否为 Router MAC（`evpn global-mac` / VSI 虚接口 MAC）；VM 迁移后新 VTEP 学不到 MAC/ARP 时，看 `display l2vpn mac-address` 的 State 是否为 EVPN 表项、BGP EVPN 路由是否已同步且最优。

**故障时间线**：T0 变更窗口新增 VSI 并下发 RT；T0+2min 业务中断告警、跨 Leaf ping 不通；T0+6min 定位到本端未向对端发布 2/3 类路由（BGP EVPN 未激活对应地址族）；T0+10min 修正 BGP EVPN 配置、路由双向发布；T0+12min 隧道建立、业务恢复。此例为持续性故障，时间线锁定"变更后即断"。

**根因**（按概率排序）：
1. BGP EVPN 未发布/收到 2/3（同 VXLAN）或 2/5（跨 VXLAN）类路由——验证：`display bgp l2vpn evpn peer <对端> advertised-routes` 看两端路由收发；
2. RT（export/import）不匹配——验证：VSI 视图 / VPN 实例视图 `display this` 对比 export=对端 import；
3. AC 或 VXLAN 隧道 Down——验证：`display l2vpn vsi verbose` 看 AC/Tunnel State；
4. 未学到被访问终端 MAC（`mac-table limit` 打满或 `drop-unknown`）——验证：`display l2vpn mac-address` + VSI 视图 `display this`；
5. 三层 Route MAC 不一致——验证：`display arp` 下一跳 MAC 是否等于统一 Router MAC；
6. VM 迁移后 EVPN 路由未同步/非最优——验证：新 VTEP `display l2vpn mac-address`、`display arp`、`display bgp l2vpn evpn` 路由优选。
确认根因：第 1 条成立，本端 BGP EVPN 未发布 2/3 类路由导致对端无法建立隧道。【厂商规范】【实战经验】

**止损动作**：不重启 BGP、不删 VSI/VPN 实例（保留路由现场）。优先纯 display 定位路由收发与 RT；VM 迁移场景先在新 VTEP 主动 ping 触发 ARP 学习作为临时止损，低峰窗口再修 RT/BGP 配置。

**修复**：
1. 核对并修正 BGP EVPN 配置，确保同 VXLAN 场景 2/3 类、跨 VXLAN 场景 2/5 类路由双向发布；
2. 修正 RT：H3C Comware V7 VSI 视图 `vpn-target`；跨 VXLAN 场景在 `ip vpn-instance` 的 `address-family evpn` 下 `vpn-target`；
3. 修复 AC/隧道：按 AC 配置或隧道无法建立流程恢复；
4. MAC 表项：调大 `mac-table limit` 或删除 `mac-table limit drop-unknown`；
5. Route MAC 统一：`evpn global-mac` 统一全局 MAC；
6. 验证：`display bgp l2vpn evpn` 两端路由双向、`display l2vpn vsi verbose` AC/Tunnel 均 Up、业务 ping 通；
7. 回退预案：改动前已 `save`，记录原 RT/limit/global-mac 配置。

**恢复验证标准**：两端 `display bgp l2vpn evpn` 互通 2/3（同 VXLAN）或 2/5（跨 VXLAN）类路由；`display l2vpn vsi verbose` 的 AC 与 Tunnel 均 Up；被访问终端 MAC/ARP 学习到位；业务 ping 通无丢包；VM 迁移后新 VTEP 秒级内学到迁移 VM 的 MAC/ARP。

**预防**：
- 监控点：EVPN 路由收敛时间、VSI 的 AC/Tunnel 状态、MAC 表项水位；
- 配置基线：RT 规划表统一维护（export=对端 import）、Route MAC 全局统一、两端配置同一模板批量下发；
- 巡检项：定期 `display l2vpn vsi verbose` + `display bgp l2vpn evpn` 核对路由与状态。

**（附）抓包联动**：镜像 VTEP 侧抓 VXLAN 报文，Wireshark 过滤 `vxlan`（UDP 4789），看 VNI、内层 MAC/IP 封装是否正确；BGP EVPN 更新过滤 `bgp.update`，看 EVPN NLRI 的 Route-Type（2/3/5）与 RT 扩展团体；VM 迁移抓迁移瞬间的 GARP（`arp.opcode == 1`）或 NS（`icmpv6.type == 135`）与后续 BGP EVPN 更新。

### 案例 24：SSH 算法不匹配致管理会话失败

**环境**：H3C Comware V7 交换机作为 SSH 服务器（Stelnet），管理员使用第三方 SSH 客户端（旧版终端/堡垒机客户端）远程登录管理。

**影响面 + 变更关联**：管理员无法远程登录设备，影响日常运维与故障处置，极端情况下只能 console 本地登录。近期关联变更：为满足安全合规要求，在设备上收紧 SSH 加密算法列表（禁用 CBC 等弱算法）。

**现象**：SSH 客户端连接设备在握手阶段失败、无法登录。设备日志出现：

```text
SSHS/6/SSHS_ALGORITHM_MISMATCH: SSH client 192.168.30.117 failed to log in because of encryption algorithm mismatch.
```

> 产生环境：H3C 交换机（Comware V7）真实日志采集，客户端地址为 RFC1918 私有地址。

**判读**：【判读要点】`SSHS_ALGORITHM_MISMATCH` 明确指向算法协商失败——服务端（设备）算法列表与客户端支持的算法无交集。典型场景：设备禁用 CBC 加密算法后，仅支持 CBC 的旧客户端无法完成加密算法协商。应看命令：`display ssh2 algorithm`（H3C Comware V7）查看加密/密钥交换/MAC/公钥四类算法列表，正常值应为**该列表与客户端支持集合有交集**（如双方均支持 aes128-ctr/aes256-ctr 及兼容的 KEX、MAC）。同时 `display ssh server status` 核对 `SSH version` 字段，排除版本不兼容（对应日志 `SSHS_VERSION_MISMATCH`）。【厂商规范】

**故障时间线**：T0 变更窗口收紧 SSH 算法（禁用 CBC）；T0+1min 管理员批量登录失败、运维告警；T0+8min 定位到 `SSHS_ALGORITHM_MISMATCH` 日志与算法列表无交集；T0+12min 增补兼容算法后登录恢复。此例为持续性故障，时间线锁定"算法收紧后即失败"。

**根因**（按概率排序）：
1. 加密算法列表不匹配（设备禁用 CBC、客户端仅支持 CBC，与本次收紧吻合，概率最高）——验证：`display ssh2 algorithm` 对比客户端支持算法；
2. 其它算法族不匹配（KEX/MAC/公钥算法）——验证：`display ssh2 algorithm` 各子列表逐一对比；
3. SSH 版本不兼容（SSH1 客户端）——验证：`display ssh server status` 的 `SSH version` + 日志 `SSHS_VERSION_MISMATCH`；
4. 本地密钥对缺失——验证：`display public-key local public` 是否已有 DSA/ECDSA/RSA 密钥对。
确认根因：第 1 条成立，设备禁用 CBC 后与仅支持 CBC 的客户端算法无交集。【厂商规范】【实战经验】

**止损动作**：不重启设备（不解决问题，且会中断其它在线管理会话）。先让受影响管理员走 console 或经另一台算法兼容的跳板机登录，保留日志与 `display ssh2 algorithm` 输出作证据。

**修复**：
1. 查看算法列表：`display ssh2 algorithm`（H3C Comware V7）；
2. 增补兼容算法：系统视图下 `ssh2 algorithm cipher` / `ssh2 algorithm key-exchange` / `ssh2 algorithm mac` / `ssh2 algorithm public-key` 增加客户端支持的算法（如 aes128-ctr、aes256-ctr），或升级客户端使其支持服务端算法；
3. 若为 SSH1 老客户端：`ssh server compatible-ssh1x enable` 兼容；
4. 验证：客户端重新登录成功；`display ssh2 algorithm` 列表与客户端算法交集非空；
5. 回退预案：改动前记录原算法配置；安全合规允许时按记录还原。

**恢复验证标准**：客户端 Stelnet 登录成功；日志不再新增 `SSHS_ALGORITHM_MISMATCH`；`display ssh2 algorithm` 与服务端/客户端算法存在交集；受影响管理员全部恢复远程登录。

**预防**：
- 监控点：SSH 登录失败日志（`SSHS_ALGORITHM_MISMATCH` 计数）、会话数上限告警；
- 配置基线：算法收紧前先做客户端兼容性盘点（列出所有会登录的客户端及其支持算法）；密钥对统一部署 DSA/ECDSA/RSA（`public-key local create`）；
- 巡检项：`display ssh server status` + `display ssh2 algorithm` 纳入基线核对，算法变更走评审。

**（附）抓包联动**：抓 SSH 握手，Wireshark 过滤 `tcp.port == 22` 或 `ssh`，看 Key Exchange Init（SSH_MSG_KEXINIT）报文的算法协商——服务端与客户端 KEXINIT 的算法 name-list 无交集时，TCP 已建立但握手在算法协商阶段即中断（看不到 SSH_MSG_NEWKEYS）。关键字段：KEXINIT 中的 encryption / kex / mac / host key 算法 name-list。

### 案例 25：光模块 DOM 异常（接口 Down / 光功率劣化）

**环境**：H3C Comware V7 交换机万兆光口，本端与对端经光纤（可能经配线架/跳纤）直连；拓扑角色为汇聚↔核心万兆互联。

**影响面 + 变更关联**：互联光口 Down 或出现大量 CRC 错包丢包，业务中断或质量劣化。近期关联变更：更换跳纤/光模块，或机房施工导致光纤弯折、接头污染。

**现象**：用户侧业务中断或丢包。设备侧 `display interface` 显示端口 Down 或大量 CRC 错包：

```text
<Sysname> display interface gigabitethernet3/0/1
GigabitEthernet3/0/1
Current state: DOWN
Line protocol state: DOWN
Description: GigabitEthernet3/0/1 Interface
Bandwidth: 1000000 kbps
...
 Input (total):  2892 packets, 236676 bytes
          24 unicasts, 2 broadcasts, 2866 multicasts, 0 pauses
 Input:  0 input errors, 0 runts, 0 giants, 0 throttles
          3 CRC, 0 frame, - overruns, 0 aborts
          - ignored, - parity errors
```

> 产生环境：H3C 交换机（Comware V7）真实采集输出。

光模块 DOM 诊断与告警：

```text
<Sysname> display transceiver diagnosis interface gigabitethernet 1/0/1
GigabitEthernet1/0/1 transceiver diagnostic information:
  Current diagnostic parameters:
    Temp(°C)  Voltage(V)  Bias(mA)  RX power(dBm)  TX power(dBm)
    36        3.31        6.13      -35.64          -5.19
  Alarm thresholds:
           Temp(°C)   Voltage(V)  Bias(mA)  RX power(dBM)  TX power(dBM)
    High   50         3.55        1.44      -10.00         5.00
    Low    30         3.01        1.01      -30.00         0.00

<Sysname> display transceiver alarm interface gigabitethernet 1/0/1
GigabitEthernet1/0/1 transceiver current alarm information:
  RX loss of signal
  RX power low
```

> 产生环境：H3C 交换机（Comware V7）真实采集输出。

**判读**：对比 DOM 四字段的当前值（Current）与告警阈值（Alarm thresholds）——
- **接收光功率 RX power = -35.64 dBm，低于 Low 阈值 -30.00 dBm**，越下限，触发 `RX power low` 与 `RX loss of signal` 告警——这是核心异常字段，判为对端发光经光纤后衰减过大/链路中断；
- 发射光功率 TX power = -5.19 dBm，相对阈值区间偏低，需关注本端发光能力（激光器老化或模块异常）；
- 温度 36℃（阈值 30~50）、电压 3.31V（阈值 3.01~3.55）均在正常区间，排除散热与供电异常。
正常值：RX power 应落在 Low~High 阈值区间内，`display transceiver alarm` 无 RX loss of signal / RX power low。【厂商规范】经验判据：接收光功率明显低于接收下限 → 光纤脏污/弯折/劣化；发射正常而接收偏低并伴错包丢包 → 光纤衰减过大；发射偏低且对端错包 → 本端光模块故障。【实战经验】

**故障时间线**：T0 机房施工后跳纤被弯折/接头污染；T0+2min 端口 Down、业务中断告警；T0+5min `display transceiver diagnosis` 判得 RX power 越下限；T0+10min 清洗接头/重新插拔后 RX power 回到阈值内、端口 Up、业务恢复。此例为持续性故障，时间线锁定"施工/换纤后即劣化"。

**根因**（按概率排序）：
1. 光纤衰减过大/脏污/弯折（RX power 越下限，与施工/换纤吻合，概率最高）——验证：DOM RX power 低于 Low 阈值；
2. 光模块老化/故障（TX power 偏低）——验证：DOM TX power 偏低或越限，交叉验证换模块；
3. 光模块不兼容/非合法模块——验证：`display logbuffer` 看 OPTMOD 日志、`display transceiver interface` 核对类型/波长；
4. 对端发光异常——验证：对端 DOM TX power。
确认根因：第 1 条成立，光纤衰减过大致接收光功率越下限、端口 Down。【厂商规范】【实战经验】

**止损动作**：不急着重启/换模块破坏现场。先记录 DOM 与告警输出（换模块前记录序列号与诊断数据）；若为单链路先将流量切到备用链路隔离；需即时恢复时先做无损尝试（清洗光纤接头、重新插拔跳纤），无效再决定换光纤/光模块。

**修复**：
1. 读取诊断：H3C Comware V7 `display transceiver diagnosis interface` / `display transceiver alarm interface`；华为 VRP V5/V8 同名命令；思科 IOS/IOS-XE `show interfaces <if> transceiver detail`；
2. 按判读处理：RX 越下限 → 清洗/更换光纤、重新插拔跳纤；TX 偏低 → 更换本端光模块；做换端口/换光模块交叉验证定位；
3. 验证：`display interface` 端口 Up 且 CRC/Input errors 停止增长；`display transceiver diagnosis` RX power 回到阈值区间；
4. 回退预案：换模块前记录序列号与诊断数据，换回原模块可还原现场。

**恢复验证标准**：`display interface` 端口 Up 且 CRC/Input errors 停止增长；`display transceiver diagnosis` 的 RX power 回到 Low~High 阈值区间、`display transceiver alarm` 无 RX loss of signal / RX power low；业务 ping 通无丢包，持续观察 5 分钟无新 CRC。

**预防**：
- 监控点：光模块 DOM 告警（RX/TX power、Temperature 越限）、CRC 计数趋势；
- 配置基线：光模块纳入资产台账（序列号/类型/波长/距离），采购前确认兼容性列表；
- 巡检项：定期 `display transceiver diagnosis` 核对收发光功率在阈值内；光纤跳纤标签化管理，防误插/弯折。

**（附）抓包联动**：物理层故障，抓包定位意义有限——以光功率计/OTDR 测链路光衰辅助定位。若端口已 Up 但仍有 CRC，镜像抓包对照 `display interface` 的 CRC 计数增长，判断误码发生位置（本端收、对端发之间哪一侧引入）。

---

### 案例 26：802.1X/RADIUS 高级认证失败（动态 VLAN / Filter-Id 下发失败 + 认证方法不匹配）

**环境**：H3C Comware V7 接入交换机 + RADIUS 服务器（AAA 域认证），802.1X 认证采用 EAP 中继模式，服务器侧规划为上线用户动态下发授权 VLAN 与授权 ACL（Filter-Id）。

**影响面 + 变更关联**：用户认证能通过（端口认证成功），但拿不到授权 VLAN/ACL，被放入错误的 VLAN 或被错误的 ACL 限制，导致"认证成功却上不了网 / 访问不到业务网段"。近期关联变更：认证服务器升级，认证方式由 EAP 终结（PAP/CHAP）改为 EAP 中继，且新增了动态 VLAN、Filter-Id 授权策略。

**现象**：用户视角为"认证通过但无法访问内网业务资源"；部分用户反复掉线。设备侧先看认证方式与授权下发报文：

```text
<Access> display dot1x
 Global 802.1X parameters:
   802.1X authentication                      : Enabled
   DR member configuration conflict           : Unknown
   EAP authentication                         : Enabled
```
```text
*Aug  3 02:33:18:700 Access RADIUS/7/PACKET:
    Received a RADIUS packet
    Server IP       : 10.1.1.48
    NAS-IP          : 10.1.30.69
    VPN instance    : --(public)
    Server port     : 55805
    Type            : COA request
    Length          : 41
    Packet ID       : 34
    User-Name="user"
    Tunnel-Type:0=VLAN
    Tunnel-Medium-Type:0=IEEE-802
    Tunnel-Private-Group-Id:0="2"
```
> 上述输出产生环境：H3C 设备 RADIUS 报文调试信息样例字段（`debugging radius packet` 打开后打印，Comware V7）；`display dot1x` 为 HCL 模拟器（Comware V7）可复现字段。

**判读**：`EAP authentication: Enabled` 说明当前走 EAP 中继，与服务器的认证方式必须一致。RADIUS 下发动态 VLAN 必须**同时携带三个标准属性**——64 号 `Tunnel-Type`=VLAN（13）、65 号 `Tunnel-Medium-Type`=IEEE-802（6）、81 号 `Tunnel-Private-Group-Id`=具体 VLAN ID；缺任意一个，设备都无法正确执行动态 VLAN。若下发的是 ACL：`Filter-Id` 为纯数字表示 ACL 编号（设备上必须有同名同编号 ACL），不为纯数字且伴随 `H3c-ACL-Version`（1～4）表示 ACL 名称。正常值：COA/Access-Accept 报文中三属性齐全、VLAN 在设备上已创建、Filter-Id 指向的 ACL 已存在。【厂商规范】

**故障时间线**：T0 服务器升级并将认证方式切为 EAP 中继；T0+5min 出现"认证通过但上不了网"工单；T0+15min 通过 `debugging radius packet` 抓到 COA 报文，确认只下发了 `Tunnel-Type` 一项、缺后两项；T0+20min 服务器侧补齐属性；T0+25min 复测动态 VLAN 生效，业务恢复。此例为持续性故障，时间线锁定"服务器升级 → 授权属性缺失"因果。

**根因**（按概率排序）：
1. 认证方式不匹配（设备 EAP 中继 vs 服务器 EAP 终结，或反之）——验证：`display dot1x` 看 `EAP authentication` 与服务器侧是否一致；
2. 动态 VLAN 授权属性下发不完整（三属性缺项）——验证：`debugging radius packet` 打印 COA 报文，逐条比对 64/65/81 号属性；
3. 授权 VLAN 或 Filter-Id 指向的 ACL 在设备上不存在——验证：`display vlan brief` 查 VLAN、`display acl all` 查 ACL；
4. RADIUS DAE 服务未开启（在线用户动态变更 VLAN/ACL 需要 DAE）——验证：`display current-configuration | include radius` 查 `radius dynamic-author server` 配置。
确认根因：第 2 条，服务器下发的 COA 报文只带 `Tunnel-Type`、缺 `Tunnel-Medium-Type` 与 `Tunnel-Private-Group-Id`，设备无法执行动态 VLAN。【厂商规范】【实战经验】

**止损动作**：先不重启设备、不改服务器既有认证策略（重启丢失认证现场与在线用户表项）。**优先抓包留证**：`debugging radius packet` 复现一次授权下发并保存输出；同时把受影响用户临时手工划入业务 VLAN（`port access vlan <vlan-id>` 或授权 VLAN 手工下发）先恢复访问，再修服务器属性。

**修复**：
1. 核对认证方式一致：H3C `dot1x authentication-method eap`（EAP 中继）或 `dot1x authentication-method pap/chap`（EAP 终结），与服务器保持一致；
2. 若在线用户需动态变更授权，开启 DAE 服务（H3C Comware V7）：
   ```text
   [Access] radius dynamic-author server
   [Access-radius-da-server] client ip 10.1.1.1 key simple 123456
   [Access-radius-da-server] port 3798
   ```
3. 服务器侧补齐三属性（Tunnel-Type=13、Tunnel-Medium-Type=6、Tunnel-Private-Group-Id=VLAN ID）；Filter-Id 场景确保设备上 `acl number`/`acl name` 已创建；
4. 验证：`test-aaa user <用户名> password <密码> radius-scheme <方案>` 复测；`display dot1x connection` 看在线用户是否带授权 VLAN；
5. 回退预案：改动前 `save`；若修属性后仍异常，服务器回退到升级前认证方式与授权策略，设备侧还原 DAE 配置。

**恢复验证标准**：`display dot1x connection` 在线用户携带正确授权 VLAN；`display vlan brief` 中授权 VLAN 存在且对应用户已加入；`debugging radius packet` 打印的 COA 报文三属性齐全；用户能访问授权 VLAN 内的业务网段，且无掉线。

**预防**：
- 监控点：AAA 认证失败/授权失败日志（`display aaa online-fail-record` 的 `Online failure reason` 字段）、RADIUS 服务器可达性与响应时延；
- 配置基线：AAA 域统一模板（认证/授权/计费方案）；动态 VLAN、Filter-Id 授权属性内容纳入上线 checklist；认证方式变更走双端一致评审；
- 巡检项：定期 `display radius scheme` + `display domain` 核对域下方案；`test-aaa` 纳入例行认证健康检查。

**（附）抓包联动**：镜像设备到 RADIUS 服务器链路，Wireshark 过滤 `radius`（UDP 1812/1813，DAE 用 3799/自定义 3798）。关键字段判读——`Access-Accept`/`COA-Request` 报文的 Code 与 AVP 列表：逐条确认 `Tunnel-Type`(64)=13、`Tunnel-Medium-Type`(65)=6、`Tunnel-Private-Group-Id`(81) 是否存在且值正确；`Filter-Id`(11) 值与设备 ACL 编号/名称对应。若 Access-Request 后返回 `Access-Reject`（Code 3），则转查认证方式/账号密码，与"授权失败"区分。

### 案例 27：交换机三层直连不通（锐捷 RGOS）

**环境**：锐捷 RGOS 接入交换机（软件版本以现场为准，命令适用于 RGOS 11.x/12.x 系）经三层口 g0/3 与其他网络设备直连，两侧配置同一网段 IP。

**影响面 + 变更关联**：交换机与其他网络设备三层口直连互 ping 不通，经该直连链路承载的路由/业务中断。近期关联变更：该接口新规划了网段并在对端安全设备上同步了策略。

**现象**：用户视角为两端互相 ping 不通、经此链路的路由不通。设备侧按"配置层 → 表项层 → 丢包层"三步核查，素材未附具体输出片段，判读要点见下（命令与字段以锐捷 RGOS 为准）。

**判读**【判读要点】：
- `show run int g0/3`：核对接口 IP 与掩码，两端是否同网段（同网段则 IP 配置无问题）；
- `show access-group`：查看全局/接口是否调用了 ACL，若有则检查 ACL 条目（ACE）是否拦截了 ICMP/ARP 报文；
- `show run | in <对端IP>`：是否配置了静态 ARP 绑定，若有需核对绑定表项里 MAC 是否为对端真实 MAC；
- `show arp detail | in <对端IP>`：是否学到对端 ARP 表项（有输出=正常学到，无输出=未学到）；
- `show cpu-protect`：查看 ARP 对应行最后一列 `total drop` 是否有数值——有数值说明 CPP（CPU 保护策略）对 ARP 有丢包。
正常值：两端同网段、无拦截 ACL、静态 ARP 的 MAC 正确、能学到对端 ARP、`total drop` 为 0。【厂商规范】

**故障时间线**：T0 完成网段规划与对端策略同步；T0+2min 发现直连 ping 不通；T0+10min 排查配置层（同网段、无 ACL 拦截）均正常；T0+20min 发现 `show arp` 学不到对端、`show cpu-protect` ARP 行 `total drop` 持续增长；T0+25min 定位 CPP 丢包并调整；T0+30min 业务恢复。

**根因**（按概率排序）：
1. 两端 IP 不同网段/掩码不一致——验证：`show run int g0/3` 比对两端地址；
2. ACL 拦截（接口或全局）——验证：`show access-group` + ACL 条目比对；
3. 静态 ARP 绑定 MAC 错误——验证：`show run | in <对端IP>` 核对绑定 MAC 与对端真实 MAC；
4. 对端（防火墙等安全设备）策略拦截——验证：联系对端工程师核对策略；
5. CPP 丢包（ARP 报文中止于 CPU 保护）——验证：`show cpu-protect` 看 ARP 行 `total drop` 是否有值。
确认根因：以验证结果为准；本类故障高频根因是 ACL/静态 ARP 绑定错与 CPP 丢包，需用快转 debug 二次确认丢包点。【厂商规范】【实战经验】

**止损动作**：先不回退已规划的网段与对端策略（避免二次变更扩大影响面），**优先确认丢包点再动作**。若确认为 ACL 误拦，先临时放行直连所需的 ICMP/ARP；若为 CPP 丢包，记录 `show cpu-protect` 计数后再调整。

**修复**：
1. 打开快转 debug 定位报文收发（锐捷 RGOS）：
   ```text
   ter monitor
   debug efmp packet etype arp dmac aaaa.bbbb.cccc smac dddd.eeee.ffff counter 5
   debug efmp packet ping sip 172.16.10.1 smac dddd.eeee.ffff dip 172.16.10.2 dmac aaaa.bbbb.cccc counter 5
   ```
   然后在本端 `ping 172.16.10.2 source 172.16.10.1`，等待 debug 打印完毕；
2. 依据 debug 输出判断报文在收方向还是发方向丢失；按需修正 ACL、静态 ARP 绑定 MAC，或调整 CPP 策略；
3. 验证：`show arp detail | in <对端IP>` 学到对端 ARP，两端互 ping 通；
4. 回退预案：排查结束执行 `ter no monitor` 关闭 debug；ACL/CPP 改动前记录原配置，异常时还原。

**恢复验证标准**：两端 `show arp` 相互学到对方 MAC；`ping` 双向通、无丢包；`show cpu-protect` ARP 行 `total drop` 不再增长；经该直连链路的路由恢复转发。

**预防**：
- 监控点：直连链路连通性探测、接口 `show cpu-protect` 计数趋势；
- 配置基线：三层直连部署前先核对"同网段 + ACL 放行 + 静态 ARP 绑定 MAC 正确"三件套；debug 用后即关；
- 巡检项：新链路开通双向 ping 并两端同步抓 ARP/ICMP 确认收发正常。

**（附）抓包联动**：镜像 g0/3 抓包，Wireshark 过滤 `arp || icmp`。关键字段判读——ARP 请求（Opcode 1）是否发出、对端是否回 ARP 应答（Opcode 2）且源 MAC 为对端真实 MAC；ICMP Echo Request/Reply 是否有去无回。对照快转 debug 输出判断报文在哪一侧、哪一环节（收/发/CPU 保护）丢失。

### 案例 28：核心路由器主控板阻塞致全网业务中断（双节点热备脱网）

**环境**：框式核心路由器 ×2 双节点热备，汇聚设备上行链路用 Smart-Link 防环；拓扑角色为核心↔汇聚互联。

**影响面 + 变更关联**：核心路由器 A 主控板阻塞，导致全网业务中断。此例为硬件/软件故障突发，无直接关联变更（近期无配置改动）。

**现象**：用户视角为全网业务中断。设备侧表现特殊——核心路由器 A **ping 不通、无法远程登录，但端口仍显示 UP，数据却无法转发**。素材未附具体命令输出片段，判读要点见下。

**判读**【判读要点】：
- 应看 `display device` 的主控板状态字段（Master/Standby/Normal/Absent/Fault），判断主控板是否异常；
- 应看 `display cpu-usage` / `display memory` 判断主控板是否被占满；
- 核心判据是现象本身：**端口 UP 但无法转发 + 控制面失联（无法登录、ping 不通）**——链路层仍 UP、转发平面与主控板已失效，即"主控板阻塞"。
正常值：`display device` 主控板为 `Normal`/`Master`，CPU/内存无持续 100%，端口 UP 时可正常转发与登录。【实战经验】

**故障时间线**：T0 用户上报业务中断、网管出现批量告警；T0+2min 发现核心路由器 A 无法登录、ping 不通；T0+5min 确认端口 UP 但数据不转发，判定主控板阻塞；T0+8min 决策脱网止损；T0+10min 将故障设备脱网、Smart-Link 切换、对端设备独立转发，业务恢复。

**根因**（按概率排序）：
1. 主控板阻塞（转发平面失效、控制面失联）——验证：端口 UP 但无法转发、无法登录、ping 不通（符合主控板失效特征）；
2. 主控板硬件故障——验证：`display device` 主控板状态、告警日志；
3. 交换网板/转发芯片故障——验证：板卡状态与转发计数。
确认根因：第 1 条，主控板阻塞导致无法转发；因端口仍 UP，汇聚侧 Smart-Link 检测不到链路 Down，**无法触发切换**，仍持续向故障设备发包，放大影响面。【实战经验】

**止损动作**：**为保留现场 + 现场无法收集信息，不重启**（重启会破坏主控板阻塞的现场证据，也未必恢复）。直接**将故障设备脱网**（断开其业务上联/下行），脱网后 Smart-Link 成功切换，对端设备独立转发，业务恢复。取舍：牺牲对故障设备的取证能力，换取业务快速恢复——主控板阻塞类故障优先脱网止损。

**修复**：
1. 脱网故障设备后，记录 `display device`、`display logbuffer`、`display diagnostic-information` 供后续故障归因；
2. 与厂商确认主控板是否需更换/复位，收集诊断信息后按维护窗口处理；
3. 验证：脱网后 Smart-Link 切换到备用路径，业务恢复；
4. 回退预案：本案例无配置变更回退；后续若复位主控板，需先在维护窗口确认双节点热备切换正常。

**恢复验证标准**：业务全网恢复（用户可正常访问）；Smart-Link 已切换到正常路径；故障设备脱网后不影响业务；对端设备独立转发无丢包。

**预防**：
- 监控点：主控板/交换网板/转发芯片状态告警、CPU/内存水位、`display device` 状态变化；
- 配置基线：双节点热备单台故障无法转发时，明确"可直接脱网"的应急预案；主营业务可评估**不采用 Smart-Link 防环**，改用按汇聚节点/接入区域划分业务 VLAN，避免"端口 UP 不触发切换"的盲区；
- 巡检项：定期巡检主控板状态、诊断信息；关注厂商补丁与新版本差异。

**（附）抓包联动**：在故障设备上联/下联镜像抓包，Wireshark 过滤目的为业务网段的报文。关键字段判读——若汇聚侧仍持续向故障设备转发业务报文而故障设备无任何回包（无响应、TTL 正常但无返回），印证"端口 UP、转发失效"；据此与"链路 Down"（报文根本到不了）区分。

### 案例 29：组播业务异常（PIM-SM 域内三层组播流量不通）

**环境**：H3C Comware V7 三层交换机组成 PIM-SM 组播域，静态 RP，接收者侧接口使能 IGMP；拓扑角色为核心/汇聚/接入三层组播转发。

**影响面 + 变更关联**：接收者收不到组播流（如视频、投屏业务），组播业务中断或画面卡顿。近期关联变更：组播源/RP 重新规划，静态 RP 地址做过调整。

**现象**：用户视角为组播节目点播不出画面、加入组播组后无流量。设备侧按"邻居 → 表项 → RPF → 边界/过滤"链路核查，素材未附具体命令输出片段，判读要点见下（命令与字段以 H3C Comware V7 为准）。

**判读**【判读要点】：
- `display pim neighbor`：是否存在 PIM 邻居（无邻居则三层组播转发生成不了表项）；
- `display pim rp-info`：是否为某组播组生成了 RP 表项，且 PIM-SM 域内所有设备上该组播组服务的 RP 地址**配置一致**；
- `display multicast rpf-info <源IP>`：是否存在到达组播源/RP 的 RPF 路由，`Referenced route type` 是组播静态路由还是单播路由，并与单播路由表一致；
- `display pim routing-table`：(S,G) 表项是否存在、下游接口列表是否包含到达组员的下游接口；
- `display multicast forwarding-table`：`Matched packets` 与 `Forwarded packets` 是否保持增长（停止增长=上游未转发组播数据）；
- `display igmp group` / `display igmp interface`：用户侧接口 IGMP 是否生效、是否有对应组播组。
正常值：PIM 邻居存在、RP 全域一致、有到达源/RP 的 RPF 路由、(S,G) 与组播转发表项生成且计数增长、IGMP 有对应组。【厂商规范】

**故障时间线**：T0 RP 重新规划并调整静态 RP；T0+10min 组播节目点播失败；T0+20min 发现部分设备 `display pim rp-info` 仍指向旧 RP、RP 配置不一致；T0+25min 统一静态 RP；T0+30min 组播表项重建、业务恢复。此例为持续性故障，时间线锁定"RP 变更 → 表项缺失"。

**根因**（按概率排序）：
1. RP 配置不一致（部分设备未同步新 RP，静态 RP 地址不统一）——验证：`display pim rp-info` 对比域内各设备 RP；
2. PIM 邻居未建立——验证：`display pim neighbor` + `display pim interface`；
3. 无到达组播源/RP 的 RPF 路由——验证：`display multicast rpf-info` 与 `display ip routing-table`；
4. 用户侧接口未使能 IGMP——验证：`display igmp interface` / `display igmp group`；
5. RPF 接口/邻居接口配置了组播转发边界（`display multicast boundary`）或组播数据过滤器（`source-policy`）——验证：`display this`（PIM 视图）与 `display multicast boundary`。
确认根因：以验证结果为准；本类高频根因是 RP 不一致与 RPF 路由缺失。【厂商规范】【实战经验】

**止损动作**：先不重启 PIM 进程（重启丢失组播表项、恢复慢且破坏现场）。**优先核对并统一 RP 配置**（配置类问题改动可即时生效）；若为源/RP 单播路由问题，先修单播路由恢复 RPF。

**修复**：
1. 统一静态 RP（H3C Comware V7，PIM 视图）：域内所有设备用同一命令下发相同 RP 地址：
   ```text
   [Device] pim
   [Device-pim] static-rp 10.1.1.1
   ```
2. 核对用户侧接口 IGMP：接口视图 `igmp enable`，确保 IGMP 版本与终端一致；
3. 核对 RPF 路由与单播路由一致（`display multicast rpf-info` / `display ip routing-table`）；
4. 若误配，删除组播边界/过滤器：`undo multicast boundary`、`undo source-policy`；
5. 验证：`display pim routing-table` 生成 (S,G) 表项，`display multicast forwarding-table` 的 `Forwarded packets` 持续增长；
6. 回退预案：RP 改动前记录原配置；统一 RP 后若表项仍不生成，回退 RP 并转查 RPF/单播路由。

**恢复验证标准**：`display pim routing-table` 有正确的 (S,G) 表项且含全部下游接口；`display multicast forwarding-table` 匹配与转发计数持续增长；接收者正常收到组播流、无卡顿；`display igmp group` 有对应组。

**预防**：
- 监控点：PIM 邻居状态、组播转发表项计数增长、RP 一致性；
- 配置基线：组播源/RP 规划表统一维护；静态 RP 地址全域一致并纳入模板；RPF 依赖的单播路由变更走评审；
- 巡检项：定期 `display pim rp-info` + `display pim neighbor` + `display multicast forwarding-table` 核对表项与 RP 一致。

**（附）抓包联动**：镜像源侧/接收者侧链路抓包，Wireshark 过滤 `pim`（协议号 103）与 `igmp`。关键字段判读——PIM Join/Prune 报文是否沿 RPF 路径向 RP/源发送、Register 报文是否携带正确的组地址与源地址；IGMP Membership Report 的组地址与版本是否与终端一致。据此判断"没表项"是下游没发加入、还是上游没转发。

### 案例 30：组播流量穿透接入设备导致 OSPF 震荡（现网复盘）

**环境**：生产网络 + 接入设备（三层接入），业务 VLAN 承载 PPPoE 单播业务；接入设备与生产网络间跑 OSPF。

**影响面 + 变更关联**：监控终端 ping 接入设备出现**不定时丢包**，OSPF peer 状态反复变化（震荡），严重节点业务故障。近期关联变更：无配置变更，故障由异常流量突发引起。

**现象**：用户视角为节点业务间歇性中断、监控 ping 接入设备不定时丢包、OSPF 邻居反复 Up/Down。素材未附具体命令输出片段，判读要点见下。

**判读**【判读要点】：
- `display ospf peer`：邻居状态是否反复震荡（Full → Down 循环）、`Dead timer` 频繁重置；
- `display cpu-usage`：设备 CPU 是否被异常流量占高（震荡 + 丢包 → CPU 被异常流量占用是典型特征）；
- `display counters`（inbound/outbound，Broadcast/Multicast 计数）：业务 VLAN 接口的组播/广播计数是否异常偏高（两次之差 ÷ 时间 = 组播速率）。
正常值：OSPF 邻居稳定 Full、CPU 水位正常、承载 PPPoE 单播业务的 VLAN 内组播计数应接近 0。【实战经验】

**故障时间线**：T0 业务 VLAN 出现异常组播报文；T0+1min 同 VLAN 下接入设备 CPU 开始升高；T0+3min OSPF peer 震荡、监控 ping 丢包；T0+8min 定位为组播流量穿透并占高 CPU；T0+10min 在边界 ACL 阻断组播、影响面得到控制；T0+15min 定位并隔离组播源，业务恢复。此例为间歇性故障，时间线用于区分"组播风暴 → CPU → OSPF 震荡"的因果链。

**根因**（按概率排序）：
1. 少量接入设备的业务 VLAN 出现较多组播报文，穿透接入设备进入生产网络，消耗接入设备 CPU，波及同 VLAN 下其他接入设备——验证：`display cpu-usage` 高 + `display counters` 组播计数异常 + OSPF peer 震荡三者同时出现；
2. 环路导致广播/组播风暴——验证：`display loopback-detection` / `display counters` 广播计数；
3. 终端/推流业务异常组播流量——验证：抓包定位组播源。
确认根因：第 1 条，承载 PPPoE 单播业务的 VLAN 不应有组播，属异常流量穿透导致 CPU 占用，进而影响 OSPF 报文处理与 ping 响应。【实战经验】

**止损动作**：先不重启 OSPF 进程（重启破坏邻居状态机现场，也压不住 CPU）。**优先在边界做 ACL 隔离阻断组播**，阻止影响面扩大——先止血（保 OSPF 稳定），再定位组播源。

**修复**：
1. 在汇聚/接入交换机边界配 ACL 阻断组播报文（华为 VRP V5/V8 用 `acl` + `traffic-filter` 拒绝组播目的地址，或 H3C Comware V5/V7 用高级 ACL 拒绝 224.0.0.0/4 目的），阻止组播穿透影响面扩大；
2. 抓包/查计数定位组播源，隔离或关断异常源端口；
3. 验证：`display cpu-usage` 回落、`display ospf peer` 稳定 Full、ping 无丢包；
4. 回退预案：ACL 阻断为临时止血，定位到组播源后按需保留边界过滤并纳入配置；若 ACL 误伤合法组播，`undo` 对应规则。

**恢复验证标准**：`display ospf peer` 邻居稳定 Full 且 5 分钟无震荡；`display cpu-usage` 回到正常水位；监控终端 ping 接入设备无丢包；业务 VLAN 组播计数回落至正常。

**预防**：
- 监控点：设备 CPU 水位、OSPF 邻居震荡告警、业务 VLAN 组播/广播计数趋势；
- 配置基线：**承载单播业务（PPPoE）的 VLAN 出现组播通常为异常**，在边界默认做 ACL 组播隔离；接入侧开启环路检测与风暴抑制；
- 巡检项：定期 `display counters` 核对业务 VLAN 广播/组播速率，异常即溯源。

**（附）抓包联动**：镜像接入设备上联/业务 VLAN 接口抓包，Wireshark 过滤 `ip.dst >= 224.0.0.0 && ip.dst <= 239.255.255.255`（或 `igmp`）。关键字段判读——组播报文的目的地址、源 MAC/源 IP、发送速率，判断组播来源是环路放大还是某终端/业务异常；据此与案例 29（组播业务本身表项/RPF 问题）区分：本例侧重点在**组播风暴对单播协议（OSPF）的连带影响**。

### 案例 31：拥塞 / 转发丢包（二三层流量不通）

**环境**：H3C Comware V7 交换机（汇聚/接入转发平面），高负载业务接口。

**影响面 + 变更关联**：业务卡顿、丢包，二三层流量不通或质量劣化。近期关联变更：新业务上线，某接口入向流量增大。

**现象**：用户视角为业务卡顿、丢包、页面/文件传输变慢。设备侧 `display packet-drop` 与 `display interface` 出现持续增长的丢包计数：

```text
<Device> display packet-drop interface gigabitethernet 1/0/1
GigabitEthernet1/0/1:
Packets dropped due to full GBP or insufficient bandwidth: 301
Packets dropped due to Fast Filter Processor (FFP): 261
Packets dropped due to STP non-forwarding state: 321
Packets dropped due to rate-limit: 143
Packets dropped due to broadcast-suppression: 301
Packets dropped due to unicast-suppression: 215
Packets dropped due to multicast-suppression: 241
Packets dropped due to Tx packet aging: 246
```
```text
<Device> display interface gigabitethernet 1/0/1
...
 Input  (total): 0 packets, 0 bytes
          0 unicasts, 0 broadcasts, 0 multicasts, - pauses
 Input  (normal): 0 packets, 0 bytes
          0 unicasts, 0 broadcasts, 0 multicasts, 0 pauses
 Input: 0 input errors, 0 runts, 0 giants, 0 throttles
          0 CRC, 0 frame, 2048 overruns, - aborts
          1024 ignored, - parity errors
 Output  (total): 0 packets, 0 bytes
...
 Output: 0 output errors, - underruns, - buffer failures
          0 aborts, 0 deferred, 0 collisions, 0 late collisions
          - lost carrier, - no carrier
```
> 上述输出产生环境：H3C Comware V7 设备 `display packet-drop` / `display interface` 统计字段（HCL 模拟器可复现同名字段；`ignored`/`overruns` 计数为手册示例值）。

**判读**：`Packets dropped due to full GBP or insufficient bandwidth`（GBP 满/带宽不足）持续增长是**拥塞丢包**的直接判据；`ignored` 字段表示**接收缓冲区不足**产生的丢包，`overruns` 表示**接收速率超出接口队列处理能力**。其余分类计数（FFP、STP 非转发态、限速、风暴抑制、单播/组播抑制、Tx aging）用于区分丢包类型，避免误判为拥塞。正常值：无拥塞时各计数不增长或增长极慢，`ignored`/`overruns` 为 0 或很小。【厂商规范】

**故障时间线**：T0 新业务上线、入向流量增大；T0+5min 业务卡顿；T0+10min 每隔 60 秒执行 `display packet-drop` 观察到 `full GBP or insufficient bandwidth` 计数持续增长；T0+15min 定位为拥塞丢包并评估扩容/优化；T0+30min 采取带宽扩容后计数不再增长、业务恢复。此例为持续性故障。

**根因**（按概率排序）：
1. 接口数据缓冲区不足，缓冲区占满后丢包——验证：`flow-interval 30` 缩短统计间隔后 `display interface` 看 `ignored` 是否增长；
2. 接收报文速率超过接口处理带宽——验证：`display interface` 看 `overruns` 是否增长；
3. 风暴/抑制配置误伤（广播/组播/单播抑制阈值过低）——验证：`display packet-drop` 看 `broadcast/unicast/multicast-suppression` 分类计数。
确认根因：以验证结果为准；本类高频根因是缓冲区不足与带宽不足，二者区分看 `ignored`（缓冲）与 `overruns`（速率）。【厂商规范】【实战经验】

**止损动作**：先不重启设备（重启清空统计、破坏丢包现场）。**优先缩短统计间隔持续观察**（`flow-interval 30`）锁定丢包类型；若为风暴/抑制误伤，先临时调高抑制阈值恢复业务；若为带宽不足，临时限速或分流。

**修复**：
1. 缓冲区不足：接口/系统视图下 `burst-mode enable` 开启数据缓冲区自动分配（H3C Comware V7，支持该功能的产品），提高报文缓存、降低丢包率；
2. 发送端速率过大：开启队列拥塞通知（需两端支持 ECN）——
   ```text
   [Device] qos wred queue table aaa
   [Device-wred-table-aaa] queue 2 ecn
   [Device-wred-table-aaa] quit
   [Device-GigabitEthernet1/0/1] qos wred apply aaa
   ```
   部分设备可用 `qos wred ecn enable` 全局开启；
3. 根本解决：优化网络、提升链路带宽、合理规划流量（以太网链路聚合扩带宽、ECMP 均衡分担）；
4. 验证：`display interface` 看 `ignored`/`overruns` 不再增长，`display packet-drop` 计数平稳；
5. 回退预案：`burst-mode`/WRED 改动前记录原配置；若开启后异常，`undo` 还原。

**恢复验证标准**：`display packet-drop interface` 的 `full GBP or insufficient bandwidth` 计数不再增长；`display interface` 的 `ignored`/`overruns` 回落；业务无卡顿、ping 无丢包；接口吞吐恢复至业务所需带宽。

**预防**：
- 监控点：`display packet-drop` 分类计数趋势、接口带宽利用率、拥塞告警；
- 配置基线：风暴抑制阈值纳入基线并避免过低误伤正常流量；业务流量规划时预留带宽余量；
- 巡检项：定期巡检高负载接口 `display packet-drop` 与 `display interface` 计数；扩容前评估带宽与缓冲区需求。

**（附）抓包联动**：镜像高负载接口抓包，分析瞬时突发与丢包点（配合 `display packet-drop` 分类计数）。Wireshark 看 TCP 重传（`tcp.analysis.retransmission`）、零窗口，以及流量突发的源/目的分布，判断是突发拥塞还是持续超带宽；据此与"错包/CRC"（物理层）区分。

### 案例 32：DHCP 上游故障（DHCP 服务器与接入设备通讯异常，联动 v1 案例 11）

**环境**：主备 DHCP 服务器 + 接入设备（跨网段部署，接入设备侧经 DHCP 中继转发）；主备服务器接在第三方网络，接入设备在自控生产网络。

**影响面 + 变更关联**：用户拿不到 IP 无法上网，接入区域批量终端无法上线。近期关联变更：无本地配置变更，故障点在 DHCP 服务器所在的上游第三方网络。

**现象**：用户视角为终端反复获取 IP 失败、无法上网。设备侧表现——DHCP 服务器本身状态正常，但主备服务器与接入设备通讯异常。素材未附具体命令输出片段，判读要点见下。

**判读**【判读要点】：
- 应看 DHCP 服务器自身服务状态与地址池（正常则排除服务器侧问题）；
- 应看接入设备到 DHCP 服务器的连通性：`ping` 服务器地址、DHCP 中继接口统计（华为 VRP V5/V8 用 `display dhcp relay statistics`，H3C Comware V5/V7 用 `display dhcp relay statistics` / `display dhcp server statistics`）；
- 关键判据：**DHCP 服务器正常但通讯异常 → 问题在服务器到接入设备之间的上游链路/上游设备**。
正常值：中继能收到 Discover、服务器能回 Offer，中继统计中收发包计数正常增长。【实战经验】

**与 v1 案例 11 联动**：v1 案例 11「DHCP 分配失败」覆盖的是接入设备本地侧排查——DHCP 服务状态、地址池是否耗尽、**DHCP 中继配置（跨 VLAN 场景）**、防火墙是否拦截 UDP 67/68、是否存在非法 DHCP 服务器。本例（32）是它的上游补充：当本地侧五项都正常时，故障点可能不在接入设备、而在 **DHCP 服务器所依赖的上游网络/设备**（中继/上游服务器场景），需把排查范围延伸到服务器所在网络。【实战经验】

**故障时间线**：T0 用户批量报无法获取 IP；T0+5min 确认接入设备本地 DHCP/中继配置正常、地址池未耗尽；T0+15min 确认 DHCP 服务器自身正常但主备均与接入设备通讯异常，指向上游链路；T0+20min 定位为服务器所在第三方网络的核心交换机故障；T0+40min 将 DHCP 服务器割接到自控生产网络，业务恢复。

**根因**（按概率排序）：
1. DHCP 服务器所在上游网络/设备故障（核心交换机故障），导致主备服务器都无法与接入设备通讯——验证：服务器正常但通讯异常、主备同时失效指向公共上游；
2. 跨网段路由不通/中继回程路径中断——验证：`ping` 服务器 + 中继统计；
3. 上游防火墙/ACL 拦截 DHCP（UDP 67/68）——验证：抓包看 Discover/Offer 是否跨越上游。
确认根因：第 1 条，主备 DHCP 服务器接在第三方网络，其核心交换机故障导致服务器无法与接入设备通讯。【实战经验】

**止损动作**：先不重启接入设备或 DHCP 服务器（重启不解决上游故障，且破坏现场）。**优先隔离故障第三方网络**：将 DHCP 服务器从故障上游网络**割接到自控生产网络**，脱离第三方依赖，尽快恢复 IP 分配。

**修复**：
1. 将主备 DHCP 服务器全部割接到自控生产网络，脱离故障第三方网络；
2. 核对割接后的路由与中继路径（`ping` 服务器、DHCP 中继统计收发包恢复增长）；
3. 验证：终端重新发起 DHCP，能正常获取 IP 并上网；
4. 回退预案：割接前记录服务器原网络拓扑与路由；若自控网络侧存在冲突，按记录回退并转修第三方核心交换机。

**恢复验证标准**：终端能正常获取 IP（Discover→Offer→Request→ACK 完整握手）；DHCP 中继统计收发包计数恢复正常；用户可正常上网；主备服务器在自控网络中均可被接入设备正常访问。

**预防**：
- 监控点：DHCP 服务器可达性、中继统计收发计数、地址池使用率；
- 配置基线：**关键服务（DHCP）部署在自控网络内，避免依赖第三方设备**；单点/第三方依赖是运维大忌，主备服务器避免接在同一第三方网络；
- 巡检项：定期核对 DHCP 服务器所在网络的健康度与路由可达性；接入设备 `display dhcp relay statistics` 纳入巡检。

**（附）抓包联动**：在接入设备与 DHCP 服务器之间镜像抓包，Wireshark 过滤 `bootp`（UDP 67/68）。关键字段判读——DHCP Discover 是否发出、Offer 是否跨过上游返回、中继代理 IP 字段（giaddr）是否正确；若 Discover 有去、Offer 无回，锁定上游链路丢包点；据此与"服务器/地址池/中继配置错误"（v1 案例 11 本地侧）区分。

### 案例 33：LDAP 认证性能不足致 DHCP 响应延时（现网复盘）

**环境**：全网 DHCP 系统 + LDAP 服务器（承担认证/授权，DHCP 请求需查 LDAP）；拓扑角色为集中式认证/授权 + 分布式 DHCP 前端。

**影响面 + 变更关联**：各区域 DHCP 系统多次触发机顶盒反复发送 DHCP 报文，用户无法使用业务。近期关联变更：用户/终端规模增长，LDAP 查询量上升。

**现象**：用户视角为机顶盒反复发 DHCP 报文、无法正常使用业务（点播/宽带业务异常）。设备侧表现——DHCP 响应慢，用户侧超时重发。素材未附具体命令输出片段，判读要点见下。

**判读**【判读要点】：
- 应监控 DHCP 端到端响应时延（Discover 到 Offer 的时间）；
- 应监控 LDAP 查询响应时延（`debugging ldap all` / LDAP 服务器侧统计），看绑定/搜索操作的平均与最大耗时；
- 关键判据：**DHCP 响应慢 → 上游 LDAP 处理慢 → 机顶盒超时重发 DHCP**，三者是同一因果链。
正常值：LDAP 绑定/搜索响应在毫秒级且稳定；DHCP 响应远低于终端超时阈值，不触发重发。【实战经验】

**故障时间线**：T0 用户规模增长、LDAP 查询量上升；T0+若干时段各区域 DHCP 系统开始出现机顶盒反复发 DHCP 报文；T0+排查确认 DHCP 响应慢、LDAP 处理响应时间不稳定且延时大；T0+决策替换高性能 LDAP；T0+割接新 LDAP 后响应恢复、重发现象消失。此例为容量/性能类间歇性故障，时间线用于区分"配置错误"与"性能不足"。

**根因**（按概率排序）：
1. LDAP 服务器性能不足，处理 DHCP 的 LDAP 请求响应时间不稳定、延时大——验证：LDAP 查询响应时延监控 + DHCP 响应时延关联分析；
2. LDAP 索引缺失/查询未优化导致慢查询——验证：LDAP 服务器慢查询日志；
3. DHCP 前端并发过高、连接池不足——验证：DHCP 系统并发与连接池监控。
确认根因：第 1 条，LDAP 服务器性能不足，响应延时大，连锁拖慢 DHCP 对终端的响应。【实战经验】

**止损动作**：先不重启 LDAP（重启期间认证/授权全部中断，且性能不足重启后仍会复发）。**优先扩容/替换**：新部署两台高性能 LDAP 服务器替换旧系统，提高响应速度；替换期间用主备逐步切换，避免全量中断。

**修复**：
1. 新部署两台高性能 LDAP 服务器，替换旧系统；
2. 将 DHCP 系统的 LDAP 指向逐步切换到新服务器，验证绑定/搜索响应时延；
3. 观察各区域 DHCP 系统，机顶盒重发 DHCP 现象消失、DHCP 响应恢复正常；
4. 回退预案：保留旧 LDAP 服务器作为回退，割接过程中若新服务器异常，回切旧服务器。

**恢复验证标准**：LDAP 绑定/搜索响应时延稳定且显著下降；DHCP 端到端响应恢复到正常范围；机顶盒不再反复发送 DHCP 报文、业务可正常使用；各区域无 DHCP 响应超时告警。

**预防**：
- 监控点：**认证/授权服务（LDAP/RADIUS）的响应时间纳入容量监控**（平均/最大时延），LDAP 慢查询；
- 配置基线：LDAP 容量规划随用户规模增长定期评估，索引与查询优化纳入运维；关键认证服务预留性能余量；
- 巡检项：定期复盘 LDAP/RADIUS 响应时延趋势，DHCP 前端到后端认证链路做端到端时延观测。

**（附）抓包联动**：镜像 DHCP 系统到 LDAP 服务器链路，Wireshark 过滤 `ldap`（TCP 389，或 LDAPS 636）。关键字段判读——LDAP Bind/搜索请求与其响应的**时间间隔**（`tcp.stream` 配对看 request-response 时延），统计平均/最大时延；据此判断是 LDAP 慢还是 DHCP 前端慢，锁定瓶颈在认证链路哪一环。

---

### 案例 34：IPv6 PMTUD 黑洞（源端不分片 + ICMPv6 Packet Too Big 被拦）

**环境**：双栈园区/企业网，中间为华为 VRP V5/V8 或 H3C Comware V5/V7 路由器，边界部署防火墙（华为 VRP V5/V8 / H3C Comware V5/V7 或思科 IOS/IOS-XE）；拓扑角色为接入→汇聚→核心→出口防火墙。

**影响面 + 变更关联**：Web 大响应、文件下载、邮件大附件等大包应用不通或卡住，小包（ping、DNS、小网页）正常，影响面为所有跨出口的大包业务。近期关联变更：新上线防火墙 IPv6 安全策略/ACL，或启用隧道/VXLAN 叠加封装（叠加后 MTU 变小）。

**现象**：用户侧表现为 ping 小包通，但大文件下载中断、部分网页资源加载失败或超时。本案例素材无真实设备输出片段，观察命令按【判读要点】给出：华为 VRP V5/V8、H3C Comware V5/V7 用 `display ipv6 pathmtu [ all | dynamic | static ]` 查看 PMTU 表项、`display ipv6 interface <接口>` 核对接口 IPv6 MTU；思科 IOS/IOS-XE 用 `show ipv6 interface <if>` 看接口 MTU。

**判读**：【判读要点】IPv6 路由器不执行分片，分片由源主机完成（RFC 8201），源主机依赖 PMTUD 协商路径最小 MTU。应看字段与正常值：① `display ipv6 pathmtu` 表项中目标地址对应的 PMTU 值应等于端到端最小 MTU，缺失或偏大即异常；② `display ipv6 interface` 的接口 IPv6 MTU 应 ≥ 1280（IPv6 最小 MTU），且隧道/VXLAN 叠加场景应预留封装开销（VXLAN 约 +50 字节）；③ 防火墙应放行 ICMPv6 Type 2（Packet Too Big）。若中间设备静默丢弃 Packet Too Big，源主机收不到反馈、仍按原 MTU 发大包 → 大包被持续丢弃 → MTU 黑洞。【国际标准】

**故障时间线**：T0 新上防火墙 IPv6 策略或启用隧道封装；T0+5min 用户报大文件下载卡住、小网页正常；T0+15min 定位到"小包通、大包不通"、疑似 MTU；T0+20min 抓包确认 Packet Too Big 被静默丢弃；T0+25min 放行 ICMPv6 Type 2、核对 MTU；T0+30min 大包恢复。此例为持续性故障，时间线锁定"策略/封装变更后即断"的因果。

**根因**（按概率排序）：
1. 中间设备/防火墙 ACL 漏放 ICMPv6 Packet Too Big（Type 2），源主机无法感知 MTU 受限——验证：抓包过滤 `icmpv6.type == 2`，看中间设备是否发出并放行该报文；
2. 中间链路 MTU 不一致（隧道/VXLAN 封装后 MTU 变小、未预留封装开销）——验证：`display ipv6 interface` 逐跳核对 IPv6 MTU；
3. 安全策略沿用 IPv4"关 ICMP"习惯、一刀切阻断 ICMPv6——验证：核对防火墙 IPv6 策略的 ICMPv6 类型放行。
确认根因：第 1 条，Packet Too Big 被静默丢弃，源端 PMTUD 无法收敛。【国际标准】【实战经验】

**止损动作**：先不重启设备。优先在中间设备/防火墙放行 ICMPv6 Type 2，或临时降低源侧出口 MTU（`ipv6 mtu` 调小）快速恢复大包；保留抓包与 `display ipv6 pathmtu` 现场作为证据。

**修复**：
1. 放行 ICMPv6 Type 2（Packet Too Big）：华为 VRP V5/V8 与 H3C Comware V5/V7 用 ACL6 `rule permit icmpv6 icmp6-type 2`；思科 IOS/IOS-XE 用 `permit icmp6 any any packet-too-big`，并在接口/安全策略应用；
2. 核对端到端 MTU：IPv6 最小 MTU 1280；华为 VRP V5/V8 接口视图 `ipv6 mtu <1280-9600>` 调整接口 IPv6 MTU，静态 PMTU 用 `ipv6 pathmtu <2001:db8::x> mtu <value>`（H3C Comware V5/V7 同名命令）；隧道/VXLAN 叠加场景预留封装开销；
3. 验证：`display ipv6 pathmtu` 表项正确，分档 ping（1280/1400/1500 字节）端到端无丢包；
4. 回退预案：改动前 `save`；记录原 MTU/PMTU 配置，异常时按备份还原。

**恢复验证标准**：分档 ping 端到端无丢包；`display ipv6 pathmtu` PMTU 值与路径最小 MTU 一致；大文件下载/网页资源恢复正常；`icmpv6.type == 2` 抓包确认 Packet Too Big 被正常透传。

**预防**：
- 监控点：接口 IPv6 MTU 与 PMTU 表项变化告警、大包业务成功率；
- 配置基线：防火墙 IPv6 策略默认放行 ICMPv6（ND + PMTUD 所需类型）；隧道 MTU 规划纳入基线；
- 巡检项：新增隧道/叠加链路时核对端到端 MTU 与封装开销预留。

**（附）抓包联动**：Wireshark 过滤 `icmpv6.type == 2`，看 Packet Too Big 报文携带的 MTU 值是否与源主机实际发送 MTU 一致、是否被中间设备透传；若抓不到该报文而大包持续超时，即为静默丢弃。

---

### 案例 35：RA 伪造致终端异常（RA Guard 缺失）

**环境**：IPv6 接入网络（园区/企业接入层），终端通过 SLAAC 获取地址；接入交换机为华为 VRP V5/V8 / H3C Comware V5/V7 / 思科 IOS/IOS-XE；拓扑角色为下联终端的二层/三层接入设备。

**影响面 + 变更关联**：终端获取异常/非法 IPv6 地址、无法上网、默认网关被劫持，影响面为接入端口下挂的所有 SLAAC 终端。近期关联变更：新接入一台误开启路由功能的终端/设备（无线 AP、工控设备、打印机等）。

**现象**：用户侧表现为终端拿到规划外前缀的 IPv6 地址，或默认网关指向非法设备，上网中断或流量异常。本案例素材无真实设备输出片段，观察命令按【判读要点】给出：抓包过滤 `icmpv6.type == 134`（RA）；华为 VRP V5/V8、H3C Comware V5/V7 用 `display ipv6 nd raguard policy` 或 `display ipv6 nd raguard` 查看 RA Guard 策略是否应用。

**判读**：【判读要点】SLAAC 依赖路由器通告（RA，RFC 4861）。应看字段与正常值：① RA 源 MAC/源地址应为合法网关（通常为网关的链路本地地址 fe80::/10），非网关即伪造；② RA 通告的前缀应在规划段内（示例文档段 2001:db8::/32 内合法段），规划外前缀即非法；③ 接入端口只应放行合法上行方向的 RA。若接入侧有非法设备发送伪造 RA，终端会以伪造前缀配置地址、把非法设备当默认网关。【国际标准】

**故障时间线**：T0 新接入非法设备；T0+2min 终端地址异常/上网中断；T0+8min 抓包定位到伪造 RA 源 MAC；T0+10min 隔离非法设备；T0+12min 下联端口启用 RA Guard，业务恢复。此例为持续性故障，时间线锁定"新接入设备后即异常"。

**根因**（按概率排序）：
1. 接入交换机未启用 RA Guard，未阻断接入端口的非法 RA——验证：核对端口是否应用 RA Guard 策略；
2. 非法设备（误开路由功能/恶意主机）持续发送伪造 RA——验证：抓包定位 RA 源 MAC；
3. ND Snooping/SAVI 未启用，无法过滤非信任接口的 ND 报文——验证：核对 ND 安全配置。
确认根因：第 1 条 + 第 2 条，RA Guard 缺失使伪造 RA 直达终端。【厂商规范】【实战经验】

**止损动作**：先隔离伪造 RA 源（shutdown 该接入端口或拔线），不重启核心/汇聚设备；保留抓包证据定位源 MAC 后再处理。

**修复**：
1. 接入交换机下联端口启用 RA Guard，只允许合法上行方向的 RA 通过：
   - 华为 VRP V5/V8：接口视图 `ipv6 nd raguard`；全局 `set nd packet filter enable`（ND 非法报文攻击防范）、`ipv6 nd mac-check enable`（校验 ND 报文源 MAC）；
   - H3C Comware V5/V7：`ipv6 nd raguard policy <名称>` 定义策略，接口视图 `ipv6 nd raguard apply` 应用，`ipv6 nd raguard log enable` 记录违规 RA；
   - 思科 IOS/IOS-XE：`ipv6 nd raguard policy <名称>` 定义策略，接口 `ipv6 nd raguard attach-policy <名称>` 应用；
2. 定位并隔离伪造 RA 源；
3. 验证：抓包确认非法 RA 不再到达终端、终端重新获取合法地址；
4. 回退预案：`undo` 对应 RA Guard 配置即可回退，回退后重新隔离伪造源。

**恢复验证标准**：终端重新获取规划内 IPv6 地址、默认网关指向合法设备；抓包 `icmpv6.type == 134` 仅见合法网关 RA；`display ipv6 nd raguard policy` 显示策略已应用、违规 RA 有 log 记录。

**预防**：
- 监控点：RA Guard 违规 log、接入端口 ND 报文异常计数；
- 配置基线：接入层默认开启 RA Guard + DHCPv6 Snooping，ND 安全（SAVI）纳入基线；
- 巡检项：接入端口禁止非授权"路由器"功能设备接入。

**（附）抓包联动**：Wireshark 过滤 `icmpv6.type == 134`，关键字段：RA 源链路本地地址、源 MAC、Prefix Information 选项通告的前缀、M/O flag；与合法网关 RA 对比，锁定伪造源。

---

### 案例 36：DHCPv6 M/O 标志配置错误

**环境**：双栈网络，终端通过 SLAAC + DHCPv6 组合获取地址与 DNS；路由器/三层交换机为华为 VRP V5/V8 / H3C Comware V5/V7 / 思科 IOS/IOS-XE，DHCPv6 服务器独立部署或设备集成；拓扑角色为下联终端的网关。

**影响面 + 变更关联**：终端有 IPv6 地址但无法解析域名（DNS 不可用）或无法获取额外配置（如 NTP、域搜索列表），影响面为下挂所有 SLAAC/DHCPv6 终端。近期关联变更：调整地址分配方案（SLAAC↔DHCPv6 切换、停用 DHCPv6 服务器）。

**现象**：用户侧表现为能 ping 通 IPv6 地址，但域名解析失败、依赖 DHCPv6 选项的应用配置缺失。本案例素材无真实设备输出片段，观察命令按【判读要点】给出：抓包过滤 `icmpv6.type == 134` 看 RA 的 M/O flag 与 RDNSS 选项；华为 VRP V5/V8、H3C Comware V5/V7 用 `display ipv6 nd interface <接口>` 看 RA 标志状态。

**判读**：【判读要点】RA 中的 M flag（Managed）与 O flag（Other configuration）控制终端是否使用 DHCPv6（RFC 4861/RFC 8415）。应看字段与正常值：M=1 终端用 DHCPv6 获取地址；O=1 终端用 DHCPv6 获取地址以外的配置（如 DNS）；M=0、O=0 为纯 SLAAC，DNS 只能靠 RA 携带的 RDNSS（Recursive DNS Server）选项。异常判据：O=1 但无 DHCPv6 服务器 → 终端拿不到 DNS；纯 SLAAC 但 RA 无 RDNSS → 终端无 DNS。正常值：M/O flag 与 DHCPv6 服务器部署一致，纯 SLAAC 时 RA 必须携带 RDNSS。【国际标准】

**故障时间线**：T0 调整地址分配方案（停用 DHCPv6 改纯 SLAAC 或反之）；T0+3min 用户报域名解析失败；T0+10min 抓包定位 M/O flag 与 RDNSS 缺失；T0+15min 修正 flag/RDNSS 配置；T0+20min 恢复。此例为持续性故障，时间线锁定"方案切换后即异常"。

**根因**（按概率排序）：
1. M/O flag 与 DHCPv6 部署不匹配（如 O=1 但无 DHCPv6 服务器）——验证：抓包看 RA 的 M/O flag，并确认是否收到 DHCPv6 Solicit/Advertise；
2. 纯 SLAAC 场景 RA 未配置 RDNSS → 终端无 DNS——验证：抓包看 RA 是否含 RDNSS 选项；
3. DHCPv6 地址池未下发 DNS 选项——验证：核对地址池 `dns-server` 配置。
确认根因：第 1 条或第 2 条。【厂商规范】【实战经验】

**止损动作**：先不改业务配置，临时在终端手工指定 IPv6 DNS，或临时切回原方案恢复域名解析；保留抓包现场。

**修复**：
1. 核对 M/O flag 与 DHCPv6 部署一致（华为 VRP V5/V8 接口视图）：
   - 使能发送 RA：`undo ipv6 nd ra halt`；
   - 有状态地址：`ipv6 nd autoconfig managed-address-flag`（M=1）；
   - 其他配置：`ipv6 nd autoconfig other-flag`（O=1）；
   - 纯 SLAAC 配 RDNSS：`ipv6 nd ra dns-server <2001:db8::53> [lifetime]`；
   - DHCPv6 有状态场景不发默认前缀：`ipv6 nd ra prefix default no-advertise`；
   - H3C Comware V5/V7 命令命名同华为（`ipv6 nd autoconfig managed-address-flag` / `ipv6 nd autoconfig other-flag` / `ipv6 nd ra dns-server`）；思科 IOS/IOS-XE 用 `ipv6 nd managed-config-flag` / `ipv6 nd other-config-flag` / `ipv6 nd ra dns server`；
2. DHCPv6 地址池核对 DNS 选项（`dns-server <2001:db8::53>`）已下发；
3. 验证：抓包确认 RA flag/RDNSS 正确、终端拿到 DNS；
4. 回退预案：记录原 flag/RDNSS 配置，异常时按备份还原。

**恢复验证标准**：终端能正常解析域名（nslookup 指定 IPv6 DNS 成功）；抓包 `icmpv6.type == 134` 看 M/O flag 与 RDNSS 符合方案；`dhcpv6` 过滤确认无反复 Solicit 超时重发。

**预防**：
- 监控点：终端 IPv6 DNS 解析成功率、DHCPv6 Solicit 超时计数；
- 配置基线：地址获取方案（SLAAC/DHCPv6/组合）纳入规划基线，M/O flag 与 RDNSS 统一模板；
- 巡检项：上线 checklist 校验 flag 与 RDNSS 配置一致。

**（附）抓包联动**：`icmpv6.type == 134` 看 RA 的 M/O flag、RDNSS 选项；`dhcpv6` 过滤看 Solicit/Advertise/Reply 交互是否完整、是否超时重发。

---

### 案例 37：双栈 DNS AAAA 解析慢/失败（Happy Eyeballs 相关）

**环境**：双栈（IPv4+IPv6）终端访问双栈网站；无特定网络设备，定位主要靠终端侧 nslookup/ping 与抓包；拓扑角色为端到端双栈访问路径。

**影响面 + 变更关联**：网站访问慢、卡顿或部分资源加载失败，但 ping 域名正常，影响面为访问特定双栈网站的终端。近期关联变更：IPv6 出口或服务器 IPv6 业务下线/劣化，但 DNS 仍返回 AAAA 记录。

**现象**：用户侧表现为访问某双栈网站慢或部分资源失败，IPv4 访问正常。本案例素材无真实设备输出片段，观察命令按【判读要点】给出：终端 `nslookup -type=AAAA <域名>` 看是否返回 AAAA 记录且指向已失效 IPv6 地址；`ping -6 <域名>` 分段验证 IPv6 路径是否通/劣化；核对终端/应用是否启用 Happy Eyeballs（RFC 6555）快速回退。

**判读**：【判读要点】终端解析域名会同时查询 A（IPv4）与 AAAA（IPv6）记录，并可能优先尝试 IPv6。应看字段与正常值：① `nslookup -type=AAAA` 返回的 AAAA 地址应指向可达的 IPv6 业务，指向已下线/失效地址即异常；② `ping -6` 应端到端通且无丢包、无明显劣化；③ Happy Eyeballs 应在 IPv6 建连超时后快速回退 IPv4。异常判据：AAAA 存在但 IPv6 路径不通/劣化，且 Happy Eyeballs 未生效；或 AAAA 记录指向已下线 IPv6 地址（端口可通但业务未发布是典型形态）。【国际标准】

**故障时间线**：T0 IPv6 出口/服务器业务下线或劣化；T0+2min 用户报访问慢；T0+10min nslookup 定位 AAAA 仍指向失效地址；T0+15min 摘除失效 AAAA 或修复 IPv6 路径；T0+20min 恢复。此例为持续性故障。

**根因**（按概率排序）：
1. IPv6 路径不通/劣化但 AAAA 记录仍被返回并优先使用——验证：`ping -6` 分段验证 IPv6 路径；
2. 未启用/未升级 Happy Eyeballs 快速回退——验证：核对终端/应用栈对 RFC 6555 的支持；
3. 双栈服务器 AAAA 记录指向已下线 IPv6 地址——验证：nslookup AAAA + 对 IPv6 地址做端口/服务探测。
确认根因：第 1 条或第 3 条，AAAA 记录与 IPv6 实际可达性脱节。【国际标准】【实战经验】

**止损动作**：临时摘除失效 AAAA 记录（DNS 侧操作）或临时降级为 IPv4 优先；保留 DNS 解析与 `ping -6` 现场。

**修复**：
1. 启用/升级 Happy Eyeballs 支持（终端/应用层，RFC 6555 快速回退）；
2. 修复 IPv6 路径（端到端可达），或临时摘除失效 AAAA 记录；
3. 核对 DNS AAAA 记录正确性（指向可达 IPv6 业务）；
4. 验证：`ping -6` 通、访问恢复；
5. 回退预案：重新发布 AAAA 记录即可回退（本案例无设备配置命令，主要是 DNS 与终端侧操作）。

**恢复验证标准**：`ping -6 <域名>` 通、无丢包；访问双栈网站恢复正常；nslookup AAAA 指向可达 IPv6 地址；IPv6 出口健康度监控恢复正常。

**预防**：
- 监控点：AAAA 记录与 IPv6 出口健康度、双栈业务 IPv6 可达性；
- 配置基线：双栈上线前验证 IPv6 端到端可达性；应用侧统一启用 Happy Eyeballs；
- 巡检项：IPv6 业务下线时同步核对/摘除 AAAA 记录。

**（附）抓包联动**：抓 DNS 查询（A/AAAA）与后续 TCP 建连，看终端优先尝试的地址族、IPv6 建连是否超时后回退 IPv4；Wireshark 过滤 `dns` 看 A/AAAA 应答，`ipv6.addr == 2001:db8::x` 看 IPv6 连接尝试与失败重试。

---

### 案例 38：漏放 ICMPv6 致 ND 不通（防火墙安全策略漏 ICMPv6）

**环境**：IPv6 网络部署防火墙/安全策略，设备为华为 VRP V5/V8 / H3C Comware V5/V7 防火墙，或思科 IOS/IOS-XE；拓扑角色为出口/分区防火墙（IPv6 安全边界）。

**影响面 + 变更关联**：终端无法获取 IPv6 地址、邻居不可达、IPv6 业务不通，但 IPv4 正常，影响面为防火墙 IPv6 策略覆盖的全部 IPv6 流量。近期关联变更：新部署 IPv6 安全策略/ACL（沿用 IPv4"关 ICMP"思路）。

**现象**：用户侧表现为终端拿不到 IPv6 地址、ping 网关不通、IPv6 全断，IPv4 正常。本案例素材无真实设备输出片段，观察命令按【判读要点】给出：华为 VRP V5/V8 `display acl ipv6 all`、H3C Comware V5/V7 `display acl ipv6 all`、思科 IOS/IOS-XE `show ipv6 access-list`，核对是否放行协议 58（ICMPv6）及关键类型；并核对防火墙安全策略是否只放通源/目的 IPv6 地址而未放通 NS/NA 协商报文。

**判读**：【判读要点】IPv6 依赖 ICMPv6 完成邻居发现（NS/NA = Type 135/136）、路由器通告（RA/RS = 134/133）、PMTUD（Packet Too Big = Type 2）（RFC 4861/RFC 4443）。应放行类型与正常值：NS 135、NA 136、RS 133、RA 134、Packet Too Big 2，以及 Echo 128/129（诊断）。异常判据：安全策略只放通源/目的 IPv6 地址而漏放 NS/NA 协商报文（其源/目的常为链路本地 fe80::/10 或网关地址，与普通业务流不同）。若防火墙默认拒绝 ICMPv6，ND 无法完成、地址无法获取、路径 MTU 无法协商 → IPv6 全面不通。【国际标准】

**故障时间线**：T0 部署 IPv6 安全策略；T0+3min 终端 IPv6 全断；T0+10min 定位到策略漏放 ICMPv6 关键类型；T0+15min 放行 ICMPv6；T0+18min 恢复。此例为持续性故障，时间线锁定"策略部署后即断"。

**根因**（按概率排序）：
1. 防火墙安全策略漏放 ICMPv6 关键报文（NS/NA/RS/RA/Packet Too Big）——验证：核对 ACL6/安全策略的 ICMPv6 类型放行；
2. 沿用 IPv4"关 ICMP"习惯，默认拒绝全部 ICMPv6——验证：核对默认策略；
3. 只放通源/目的 IPv6 地址而漏放 NS/NA（源/目的为链路本地或网关地址）——验证：抓包看被丢弃的 ND 报文类型。
确认根因：第 1 条/第 3 条。【厂商规范】【实战经验】

**止损动作**：先放行 ICMPv6 关键类型（ND/RA/RS/PMTUD）恢复业务；保留原策略现场备查，不整机重启。

**修复**：
1. 放行 ICMPv6 关键类型：
   - 华为 VRP V5/V8：`acl ipv6 number 3001` + `rule 5 permit 58`（放行全部 ICMPv6）或按类型 `rule permit icmpv6 icmp6-type 135`，接口 `traffic-filter ipv6 inbound acl ipv6 3001`；
   - H3C Comware V5/V7：`rule permit icmpv6 icmp6-type 135` 同理；
   - 思科 IOS/IOS-XE：`permit icmp6 any any nd-na`、`permit icmp6 any any nd-ns`、`permit icmp6 any any router-advertisement`、`permit icmp6 any any router-solicitation`、`permit icmp6 any any packet-too-big`；
2. 安全策略注意：NS/NA 协商报文源/目的常为链路本地或网关地址，需单独放通，不能只放通业务源/目的地址；
3. 验证：终端获取 IPv6 地址、ND 完成、业务通；
4. 回退预案：记录原策略/ACL，异常时按备份还原。

**恢复验证标准**：终端获取 IPv6 地址、ping 网关通；抓包 `icmpv6` 确认 NS/NA/RS/RA 正常交互；`display acl ipv6 3001` 命中计数增长合理；IPv6 业务恢复正常。

**预防**：
- 监控点：防火墙 ICMPv6 丢弃计数、终端 IPv6 地址获取成功率；
- 配置基线：IPv6 安全策略基线——默认放行 ICMPv6 邻居发现与 PMTUD 所需类型（与 IPv4"关 ICMP"习惯不同，IPv6 不能一刀切禁 ICMPv6）；
- 巡检项：新部署 IPv6 策略时 checklist 校验 ICMPv6 关键类型放行。

**（附）抓包联动**：Wireshark 过滤 `icmpv6` 看 ND/RS/RA/Packet Too Big 是否被防火墙丢弃；`icmpv6.type == 135 or icmpv6.type == 136` 看 NS/NA 交互是否中断、哪一侧未应答。

---

### 案例 39：防火墙会话老化致长连接/路由协议会话周期性中断

**环境**：出口或数据中心边界防火墙——华为 USG6000E（VRP V8）、H3C SecPath（Comware V7）或思科 ASA（9.x）；拓扑角色为业务区与数据库/中间件之间，或边界 EBGP 邻居跨防火墙。

**影响面 + 变更关联**：数据库连接、消息中间件等 TCP 长连接每隔固定时长闪断一次，应用报连接超时；或 EBGP 邻居（TCP 179）周期性断开、路由震荡。近期关联变更：新上线防火墙、更换安全策略、调整会话老化参数、链路改为非对称路径。

**现象**：用户侧表现为"每 N 分钟断一次、重连即恢复"。本案例无真实设备输出片段，按【判读要点】核对下列命令与字段：
- 华为 USG6000E（VRP V8）：`display firewall session aging-time [type {pre-defined|user-defined}]`、`display firewall session table verbose`、`display firewall session link-state`；
- H3C SecPath（Comware V7）：`display session aging-time state` 及会话表显示命令；
- 思科 ASA（9.x）：运行配置 `show running-config timeout`、`timeout conn|half-closed|embryonic`。

**判读**：【判读要点】核心是比对"应用心跳间隔"与"会话老化时间"：应用心跳间隔大于老化时间时，心跳之间会话表项被老化删除，后续报文未命中会话被防火墙静默丢弃。正常值口径：华为 USG6000E 预定义老化 `tcp` 1200s、`udp` 120s、`sqlnet` 14400s；H3C Comware V7 `TCP-EST` 3600s、`TCP-CLOSE`/`TIME-WAIT` 2s、`UDP-READY` 60s；思科 ASA `conn` 1:0:0（1 小时）、`half-closed` 10 分钟、`embryonic` 0:0:30。若会话表中长连接表项存活时长远低于心跳间隔，或 `link-state` 非对称路径下校验丢包，即命中本类根因。BGP 场景另查邻居 `Hold time` 与防火墙 TCP 老化的匹配关系。【厂商规范】【实战经验】

**故障时间线**：T0 上线防火墙/调整老化参数；T0+1 个心跳周期起业务闪断、BGP 邻居周期性 Down；T0+10min 对比老化时间与心跳间隔；T0+15min 配置长会话或调大老化并观察会话表；T0+20min 业务与邻居稳定。此例为周期性故障，规律性断点是关键特征。

**根因**（按概率排序）：
1. 应用心跳间隔 ≥ 防火墙 TCP 会话老化时间，表项被提前老化——验证：比对老化时间配置与心跳抓包间隔，看会话表项是否在心跳间隙消失；
2. 浓路径不对称，防火墙 `link-state check` 校验失败丢包（华为 USG 默认开启该检查，来回路径不一致时可能丢包）——验证：`display firewall session link-state` 与会话表状态；
3. BGP 等路由协议会话未配置长连接保护，Hold time 与老化不匹配——验证：BGP 邻居 Down 间隔是否与老化时间一致；
4. 安全策略命中异常或会话数超规格被提前淘汰——验证：会话数水位与策略命中计数。
确认根因：第 1 条，老化时间短于心跳间隔。【厂商规范】

**止损动作**：先不改网络拓扑。应急为受影响的安全策略规则启用长连接，或临时调大对应服务集/状态的老化时间，立即恢复业务；保留会话表与老化时间配置现场作证据。

**修复**：
1. 华为 USG6000E（VRP V8）：安全策略规则视图启用 `long-link enable` 并按需 `long-link aging-time <t>`（仅 TCP，上限受会话规格约束，不受全局老化时间影响）；
2. H3C SecPath（Comware V7）：对长连接网段 `session persistent acl <acl>`，或用 `session aging-time state tcp-est <t>` 调整 TCP 已建立老化时间；
3. 思科 ASA（9.x）：调整 `timeout conn` 等参数（`timeout 0` 表示禁用计时器，不是恢复默认，慎用）；
4. 回退预案：改动前 `save`；华为用 `undo long-link enable`、`undo firewall session aging-time ...`，H3C 用 `undo session persistent ...`，思科恢复原 `timeout` 值。

**恢复验证标准**：会话表中长连接表项连续存在时长超过原老化时间且不消失；应用心跳与业务正常；跨防火墙 BGP 邻居 `Uptime` 稳定跨越至少一个原老化周期；日志无对应会话丢弃。

**预防**：
- 监控点：长连接会话表项时长、BGP 邻居 Up/Down 计数、会话数水位；
- 配置基线：互联网关防火墙默认启用老化时间对照表，长连接业务统一走 `long-link`/持久会话；非对称路径场景评估关闭 `link-state check` 的影响；
- 巡检项：上线前用"心跳间隔 × 2 ≤ 老化时间"核对业务清单。

**（附）抓包联动**：在防火墙业务口抓包过滤 `tcp.port == <业务端口>`，观察心跳请求发出后是否有回包；若心跳之后应用侧重传 SYN 而防火墙无响应，说明会话已被老化删除。BGP 场景过滤 `tcp.port == 179` 看是否周期性出现 FSM 重建。

---

### 案例 40：IPv6 DAD 冲突与 ND 邻居表项耗尽

**环境**：IPv6 双栈园区或数据中心接入/汇聚层——华为 VRP V8、H3C Comware V7、思科 IOS/IOS-XE；终端以 SLAAC/DHCPv6 获取地址，网关开启 ND。

**影响面 + 变更关联**：部分终端 IPv6 地址长时间不可用（只有链路本地地址），或新终端大批量接入后丢包、时通时断。近期关联变更：新增 VLAN/地址规划、手工配置静态 IPv6 地址、调整 ND 老化或表项上限、批量上线终端。

**现象**：用户侧表现为"ping 不通网关、拿不到 IPv6 业务"。本案例无真实设备输出片段，按【判读要点】核对：
- 华为 VRP V8：`display ipv6 interface <接口>`（`ND DAD is enabled`、DAD attempts、ND reachable time、ND retransmit interval）、`display ipv6 neighbors [interface <接口>]`、`display ipv6 neighbors statistics {all|free-resource}`；
- H3C Comware V7：`display ipv6 neighbors {all|dynamic|interface <接口>} [verbose]`、`display ipv6 neighbors statistics all`、`display ipv6 nd user-ip-conflict record`；
- 思科 IOS/IOS-XE：`show ipv6 neighbors`、`show ipv6 interface <if>`。

**判读**：【判读要点】两类根因分开看字段：① DAD 失败——RFC 4862 规定重复地址不得分配给接口，地址停留在 tentative 状态，冲突可能来自手工重复配置、地址规划重叠或伪造的 NA 干扰；华为 `ipv6 nd dad attempts` 缺省 1（可增大提高检出率），H3C 用 `display ipv6 nd user-ip-conflict record` 看冲突记录中同 IP 不同 MAC。② ND 表项耗尽——`display ipv6 neighbors statistics all` 的回答表项数逼近规格上限或 `free-resource` 余量为零，此时新邻居无法学习/刷新，表现为丢包；正常值：表项数明显低于上限、无持续增长的冲突记录。华为 `ipv6 nd stale-timeout` 范围 60–172800s，缺省 1200s。【国际标准】【厂商规范】

**故障时间线**：T0 批量上线终端或修改地址配置；T0+2min 部分终端无法使用 IPv6；T0+5min 发现地址为 tentative 或邻居表项打满；T0+10min 隔离冲突源/调整上限与老化；T0+15min 终端恢复。此例为持续性故障。

**根因**（按概率排序）：
1. 地址冲突（手工静态地址与动态分配重叠、多台终端生成相同接口标识）——验证：冲突记录/抓包看同一地址出现不同 MAC 的 NA；
2. ND 表项超限（表项上限配置过小、终端规模超规格）——验证：邻居表项计数与上限、`free-resource`；
3. 邻居老化/可达性参数不合理（stale-timeout 过短或可达时间过短，导致频繁重解析）——验证：`display ipv6 interface` 的 ND 参数；
4. 单向链路或 ICMPv6 NS/NA 被 ACL/安全策略拦截——验证：抓包看 NS 是否有对应 NA。
确认根因：以冲突记录或表项水位字段为准。【国际标准】

**止损动作**：先隔离冲突终端（关闭其端口或修正地址），不整机重启；表项打满时临时调大学习上限并清理无效邻居，恢复核心业务；保留邻居表、统计与冲突记录。

**修复**：
1. 冲突治理：定位并更正重复地址/静态地址，地址规划避免手工配置与 SLAAC 重叠；华为可调 `ipv6 nd dad attempts <n>`；
2. 容量治理：华为 VRP V8 三层口 `ipv6 nd neighbor-limit max-number <n>`、二层 `ipv6 nd neighbor-limit vlan <vlan-id> maximum <n>`，以及 `ipv6 nd stale-timeout <s>`；H3C Comware V7 `ipv6 neighbors max-learning-num <n>`（接口/全局）；思科 IOS-XE `ipv6 nd cache expire <s> [refresh]`，Catalyst FHS 场景 `ipv6 neighbor binding max-entries`；参数按硬件规格与终端规模核算；
3. 清理：必要时 `clear ipv6 neighbors`（思科）/ `reset ipv6 neighbors`（华为/H3C，以当期命令为准）后观察重学习；
4. 回退预案：改动前记录原上限/老化参数并 `save`，异常时 `undo` 恢复。

**恢复验证标准**：受影响终端完成 DAD 后地址状态为 preferred、可 ping 通网关；邻居表项数回落到上限以下且 `free-resource` 有余量；冲突记录不再增长；新增终端接入正常。

**预防**：
- 监控点：ND 表项水位（70%/85% 两级告警）、DAD 冲突日志；
- 配置基线：地址规划表含 IPv6 /64 与静态地址清单，严禁静态地址落入动态分配范围；ND 表项上限按终端规模预留；
- 巡检项：定期核对 `display ipv6 neighbors statistics` 与冲突记录；批量接入前做容量核算。

**（附）抓包联动**：Wireshark 过滤 `icmpv6.type == 135`（NS）与 `icmpv6.type == 136`（NA）；DAD 冲突表现为针对同一个目标地址出现两个不同源 MAC 的 NA；表项耗尽时可见网关对 NS 不再回复 NA。

---

### 案例 41：DHCP Snooping 误伤合法终端（信任口错配 / Option 82 不兼容）

**环境**：园区接入交换机——华为 VRP V5/V8、H3C Comware V7（V5 旧语法单列）、思科 Catalyst（IOS/IOS-XE）；DHCP 服务器位于核心或防火墙侧，可在接入与服务器之间经过中继。

**影响面 + 变更关联**：开启 DHCP Snooping 后，部分或全部终端无法获取地址、租约到期后无法续租，表现为"连上 Wi-Fi/网线拿不到 IP"。近期关联变更：新启用 DHCP Snooping、上联口未划为信任口、启用 Option 82 插入而上游服务器/中继不识别。

**现象**：终端侧 DHCP 获取超时或停留在 APIPA（169.254.x.x）。本案例无真实设备输出片段，按【判读要点】核对：
- 华为 VRP V5/V8：`display dhcp snooping global`、`display dhcp snooping interface <接口>`（含 `dhcp snooping enable`、`dhcp snooping trusted`、`dhcp-request total`、`dhcp-reply total` 等计数）、`display dhcp snooping user-bind all`；
- H3C Comware V7：`display dhcp snooping trust`（V5 旧命令为 `dhcp-snooping` / `dhcp-snooping trust`）；
- 思科 Catalyst（IOS/IOS-XE）：`show ip dhcp snooping`、`show ip dhcp snooping binding`、`show ip dhcp snooping statistics`。

**判读**：【判读要点】正常形态：连接 DHCP 服务器/中继的上联口为 `trusted`，终端接入口为 `untrusted`；绑定表出现合法终端条目；非信任口 `dhcp-reply` 丢弃计数不增长。异常判据：① 华为/H3C 开启 Snooping 后所有端口缺省为 Untrusted，非信任口收到的 DHCP Reply 直接丢弃——若上联口漏配 trust，`dhcp-reply total` 持续增长、绑定表无条目即为本因；② Option 82：华为策略 `append/keep/drop/replace`，服务器响应含 Option 82 时删除后再转发客户端；H3C `dhcp snooping information strategy` 同理；思科 Catalyst 缺省启用 Option 82，非信任口带 Option 82 的报文缺省被丢弃（需 `allow-untrusted` 或关闭插入）；上游服务器/中继不识别 Option 82 时会静默丢包，表现为 Discover 已到达服务器但无 Offer 回程。③ DHCPv6 Snooping 使用 Option 18/37 与 LDRA Relay-Forward/Relay-Reply 机制，不存在 Option 82，IPv4 的配置结论不可照搬。【厂商规范】【国际标准】

**故障时间线**：T0 变更启用 DHCP Snooping 或 Option 82；T0+1min 终端批量 DHCP 超时；T0+5min 查绑定表为空、确认丢弃计数增长；T0+10min 补配上联口 trust 或调整 Option 82 策略；T0+12min 终端获址恢复。此例为持续性故障，时间线锁定变更后即断。

**根因**（按概率排序）：
1. 上联口/中继方向端口未配置 `trusted`，DHCP Reply 在非信任口被丢弃——验证：`display dhcp snooping interface` 的 trust 状态与 `dhcp-reply total` / `show ip dhcp snooping statistics` 丢弃计数；
2. Option 82 不兼容：设备插入 Option 82 而上游服务器/中继丢弃带 Option 82 的报文——验证：在接入与服务器之间抓包比对是否带 Option 82，并临时关闭插入验证；
3. 设备位置不当：Snooping 与 DHCP Relay 处于不支持的串联位置（Snooping 适用于 client↔server 或 client↔relay 之间，位于 server↔relay 之间不工作；部分版本设备不能同时作 Server/Relay）——验证：核对设备角色与拓扑位置；
4. 信任口下挂私接小交换机/路由器（含 DHCP 服务）形成非法应答被正常丢弃而误判为"误伤"——验证：绑定表与端口 MAC 学习核对。
确认根因：第 1 或第 2 条。【厂商规范】

**止损动作**：先恢复上联口 `trusted` 或临时关闭 Option 82 插入/改为 `keep`，快速恢复终端获址；不建议整机关闭 Snooping（会失去防私接 DHCP 的安全能力）。保留绑定表、丢弃计数与抓包。

**修复**：
1. 华为 VRP V5/V8：全局 `dhcp snooping enable` → 接口 `dhcp snooping enable` → 上联口 `dhcp snooping trusted`；Option 82 按需 `dhcp option82 insert enable` / `dhcp option82 enable`（须配在用户侧）；
2. H3C Comware V7：`dhcp snooping enable` → 上联口 `dhcp snooping trust`；Option 82 用 `dhcp snooping information enable` 与 `dhcp snooping information strategy {append|drop|keep|replace}` 对齐上游能力；
3. 思科 Catalyst（IOS/IOS-XE）：`ip dhcp snooping` + 上联口 `ip dhcp snooping trust`；上游不支持 Option 82 时 `no ip dhcp snooping information option`，或按需 `ip dhcp snooping information option allow-untrusted`；
4. 回退预案：改动前 `save`；华为/H3C 用 `undo` 撤销相应 trust/Option 82 配置，思科用 `no` 形式恢复原值。

**恢复验证标准**：终端正常获取地址并续租成功；绑定表出现合法条目且 MAC/IP/端口/租约匹配；`dhcp-reply` 丢弃计数不再增长；抓包可见完整 Discover→Offer→Request→Ack 四步。

**预防**：
- 监控点：DHCP Reply 丢弃计数、绑定表条目数、终端获址成功率；
- 配置基线：上联/服务器方向端口 trust 纳入模板，终端口禁止手动 trust；Option 82 策略与上游服务器能力统一约定并记录；
- 巡检项：启用 Snooping 前后各做一轮终端获址抽检；核对设备在 DHCP 链路中的合法位置。

**（附）抓包联动**：Wireshark 过滤 `bootp`（DHCP），按 Discover→Offer→Request→Ack 逐跳定位中断点；展开 Option 82（Relay Agent Information）看是否被插入/被上游丢弃；对比信任口两侧抓包可确认丢弃发生在接入设备还是上游。

---

### 案例 42：BGP 路由泄漏与 RPKI 起源校验防御

**环境**：多宿主/跨域 EBGP 互联边界——华为 NetEngine（VRP V8）、H3C（Comware V7）、思科 IOS-XE（16.10 及以上支持 RPKI 相关命令）；部署 RPKI RTR 缓存服务器与 ROA 数据。仅从防御与检测视角展开。

**影响面 + 变更关联**：错误过滤或错误通告导致本域前缀越权扩散（路由泄漏）或被他人错误起源（劫持），流量被引向错误路径造成黑洞或绕行；或 max-prefix 阈值触发导致正常邻居被切断。近期关联变更：新增出方向路由策略、放宽前缀过滤、调整 route-limit/max-prefix、新接入 RPKI 校验。

**现象**：用户侧表现为部分网段时通时断、访问绕行、跨域丢包。本案例无真实设备输出片段，按【判读要点】核对：
- 华为 VRP V8：`rpki` 视图 `session <ip>`（`tcp port <n>`）后 `display rpki session <ip> verbose`、`display rpki table`；BGP 地址族 `prefix origin-validation enable`、`bestroute origin-as-validation`、`peer advertise origin-as-validation`、`peer origin-validation export`；`peer route-limit <n> [alert-only|idle-forever|idle-timeout]`；
- H3C Comware V7：BGP 视图 `rpki` 下 `server tcp <ip>`、`check-origin-validation`；`display bgp rpki server`（`State: Establish`）、`display bgp rpki table ipv4|ipv6`（`S`-stale、`U`-used）、`display bgp rpki server <ip>`；`peer route-limit`；
- 思科 IOS-XE：`bgp rpki server tcp <ip> port <n> refresh <s>`、`neighbor announce rpki state` + `send-community extended`、`show bgp rpki servers`、`show bgp rpki table`（具体语法以当期版本命令参考为准）、`neighbor maximum-prefix <max> [threshold] [restart <min>]`。

**判读**：【判读要点】RPKI 起源校验结果三分：`Valid`（前缀与 AS 匹配 ROA）、`Invalid`（匹配 ROA 但源 AS 不一致或掩码长度超过 maxLength）、`Not Found`（无匹配 ROA）。缺省 `Invalid` 不发布、不进路由表、不参与选路；优选顺序为 Valid > Not Found > Invalid；`Valid` 与 `Not Found` 可正常通告。RPKI 会话中断期间不执行校验（失败后按周期重试），多台服务器时取 SOVC 并集。正常形态：RPKI 会话 Establish/connected、序列号与 Session ID 正常刷新、Invalid 前缀占比低；异常判据：Invalid 大量出现（泄漏或 ROA 缺失/错配）、`peer route-limit`/`maximum-prefix` 超限触发邻居断开。【国际标准】【厂商规范】

**故障时间线**：T0 某邻接域误通告或本端调整过滤策略/RPKI 校验；T0+2min 路由表出现异常前缀或流量绕行；T0+10min 查 RPKI 表与 UPDATE、定位 Invalid 前缀来源；T0+20min 收紧出/入方向过滤并恢复；T0+30min 流量回正。此例为变更触发型，时间线锁定策略/通告变更与异常前缀出现的先后。

**根因**（按概率排序）：
1. 出方向过滤缺失或过松，误将非自有/超掩码前缀通告出去（本端即泄漏源）——验证：核对出方向前缀列表/route-policy 与 `display bgp routing-table` 通告前缀；
2. 入方向未做前缀/bogon 过滤且未启用起源校验，接受了错误起源——验证：RPKI 表中异常前缀为 `Invalid` 或 `Not Found`；
3. 对端误配置导致大面积前缀泄漏，本端被动接收——验证：核对对端 AS_PATH 与 ROA 数据；
4. 保护阈值配置不当：`route-limit`/`maximum-prefix` 过低误断正常邻居，或过高起不到保护作用——验证：邻居断开日志与阈值配置。
确认根因：以异常前缀对应的 RPKI 校验结果与出/入策略核对为准。【国际标准】

**止损动作**：先收敛受影响通告——在出方向用前缀过滤只放行自有前缀，在入方向拒绝 `Invalid` 或明显异常前缀（临时前缀列表），快速止血；对受影响邻居不整机重启；保留路由表、RPKI 表、日志。

**修复**：
1. 出方向：严格前缀过滤（只通告自有前缀、掩码不超过汇总长度），路由策略模板入基线；
2. 入方向：前缀/bogon 过滤 + 启用 RPKI 起源校验（华为 V8 `prefix origin-validation enable` + `bestroute origin-as-validation`；H3C V7 `check-origin-validation`；思科 IOS-XE 在地址族下配置基于校验结果的 route-map，语法以当期版本为准）；
3. 保护：华为 `peer route-limit <n>`（建议配合 `alert-only` 防止正常波动误断连）、H3C `peer route-limit`、思科 `neighbor maximum-prefix <max> threshold restart`；
4. 数据治理：缺失 ROA 的自有/合作前缀补齐 ROA，maxLength 与实际通告掩码一致；
5. 回退预案：改动前 `save`；华为/H3C 用 `undo check-origin-validation`/`undo prefix origin-validation enable` 等撤销，思科用 `no` 形式回退，保留原策略。

**恢复验证标准**：`display bgp routing-table` 中异常前缀消失或转为正确起源；RPKI 会话保持 Establish/connected、ROA 表序列号持续更新；Invalid 前缀计数回落到基线；受影响邻居 `Uptime` 稳定、无 max-prefix 告警。

**预防**：
- 监控点：RPKI 会话状态与 ROA 刷新序列号、Invalid 前缀计数、邻居前缀数（阈值 70%/85% 告警）；
- 配置基线：出方向前缀过滤模板+入方向过滤模板统一纳入基线；`peer route-limit` 先 `alert-only` 观察再决定是否断连；
- 巡检项：定期核对 `display rpki table` 与 `display bgp rpki table` 的 Valid/Invalid/Not Found 分布；自有前缀 ROA 有效期与 maxLength 检查。

**（附）抓包联动**：RPKI RTR 会话（TCP 323）抓包看 Prefix / Origin / List 三类 PDU 是否正常下发；BGP 抓包（TCP 179）看 UPDATE 中 NLRI 前缀与 AS_PATH 起源 AS 是否与 ROA 匹配；对异常前缀同时抓本端出方向与对端入方向，确认泄漏发生在哪一侧。

---

### 案例 43：NAT ALG 致应用互通失败（FTP / SIP / PPTP）

**环境**：出口 NAT 设备或边界防火墙——华为 USG6000E（VRP V8）或 NetEngine NAT 实例（V800 系列）、H3C SecPath（Comware V7）、思科 IOS/IOS-XE（NAT）；拓扑为内网客户端经 NAT 访问公网服务器（或公网访问内网发布）。

**影响面 + 变更关联**：FTP 能登录但列目录/传数据卡死；SIP 语音呼叫能建立但单通或无声；PPTP 拨号卡在验证阶段。近期关联变更：新上线 NAT、关闭/启用 ALG、安全策略收紧（未放行协议辅助端口）、更换网关型号或版本。

**现象**：用户侧表现为"控制面能通、数据面不通"或"呼叫建立后无媒体"。本案例无真实设备输出片段，按【判读要点】核对：
- 华为 USG6000E（VRP V8）：`display firewall session table verbose`、`display firewall interzone`；域间/安全域下 `detect ftp`、`detect sip tcp`（部分版本命令参考写作 `detect aspf ftp|rtsp|sip`），NetEngine NAT 实例视图用 `nat alg`；
- H3C SecPath（Comware V7）：`display nat session verbose`（或 `brief`）；
- 思科 IOS/IOS-XE：`show ip nat translations verbose`、`show ip nat statistics`；运行配置中的 `ip nat service` 条目。

**判读**：【判读要点】ALG（应用层网关）负责改写应用载荷中携带的地址/端口；ALG 未启用或载荷未被改写时，表现为控制通道正常、数据通道协商到私网地址而不可达。字段判据：① 会话/转换表应出现与数据通道关联的表项，且双向包计数都增长；H3C 会话 verbose 中 `Responder->Initiator ... 0 packets` 即回程未通；② 平台默认差异——华为 ASPF 缺省未使能（USG 上 NAT ALG 与 ASPF 共用部分配置入口）；H3C NAT ALG 对 DNS、FTP、ICMP 差错、RTSP、PPTP 默认开启，SIP 默认关闭；思科 SIP、H.323 默认启用，SIP 默认按 5060 端口识别（非 SIP 流量占用 5060 可能被误改写）；③ PPTP 除 ALG 外还需放行 GRE（IP 协议号 47）。正常值：ALG 策略与业务协议匹配、辅助端口放行、载荷地址为转换后的公网地址。【厂商规范】

**故障时间线**：T0 变更 NAT/ALG/安全策略；T0+1min 用户报"能登录不能传输/单通"；T0+5min 查会话表回程包计数为 0、抓包看载荷为私网地址；T0+10min 启用对应 ALG 并放行辅助端口；T0+12min 业务恢复。此例为持续性故障。

**根因**（按概率排序）：
1. 对应协议 ALG 未启用（或版本升级后默认策略变化）——验证：核对 ALG/ASPF 配置与默认开关；
2. 载荷中的地址未被改写（双向 NAT/多出口源 NAT 不一致）——验证：抓包看 FTP `PORT/PASV` 或 SIP SDP 中的 `c= IN IP4` 地址；
3. 辅助端口/协议被安全策略拦截（如 FTP 被动模式数据端口段、PPTP GRE）——验证：会话表与策略命中计数；
4. 端口识别误伤（如思科将非 SIP 的 5060 流量当作 SIP 改写）——验证：临时禁用对应 ALG 对比。
确认根因：以抓包中的载荷地址和会话回程计数为准。【厂商规范】

**止损动作**：应急启用对应 ALG 或临时放行辅助端口；FTP 可临时改用被动模式并放行端口段验证；不重启设备；保留会话表、转换表与抓包。

**修复**：
1. 华为：USG 安全策略/域间按需启用 ASPF 检测（`detect ftp`、`detect sip tcp`，以版本命令为准）；NetEngine NAT 实例视图 `nat alg { ftp | sip | pptp | rtsp | dns | all }`；
2. H3C SecPath（Comware V7）：`nat alg ftp` / `nat alg sip` 按需开启（SIP 默认关闭需显式开启）；
3. 思科 IOS/IOS-XE：`ip nat service ftp`、`ip nat service sip udp port 5060`，变更后必要时 `clear ip nat translation *` 清理旧表项；
4. 同步放行辅助端口（FTP 被动端口段、GRE 协议 47 等）；
5. 回退预案：改动前 `save`；华为/H3C 用 `undo nat alg ...` / `undo detect ...`，思科用 `no ip nat service ...` 恢复，并保留原策略。

**恢复验证标准**：FTP 列目录与上传下载正常；SIP 双向媒体通达（抓包可见双向 RTP）；PPTP 拨号通过；会话/转换表出现关联表项且双向包计数均增长。

**预防**：
- 监控点：NAT 会话/转换表回程零包计数、ALG 相关丢弃日志；
- 配置基线：常用 ALG 开关清单（FTP/SIP/PPTP/RTSP/DNS）与安全策略同步入基线，版本升级后复核默认值；
- 巡检项：业务上线前做"控制面+数据面"双向用例测试；变更涉及 ALG 时复核载荷地址。

**（附）抓包联动**：FTP 抓包过滤 `ftp`（控制端口 21）看 `PORT`/`PASV` 报文中的地址端口；SIP 过滤 `sip` 看 SDP 的 `c= IN IP4` 与 `m=` 端口；对比 NAT 内外两侧抓包可确认载荷地址是否被正确改写。

---

### 案例 44：证书过期致业务/管理中断（HTTPS / SSL VPN / 802.1X）

**环境**：设备管理证书、SSL VPN 网关、802.1X EAP-TLS 认证服务器或客户端证书——华为 VRP V5/V8、H3C Comware V7、思科 IOS/IOS-XE，以及国产 Linux 主机（麒麟/统信/openEuler，OpenSSL 1.1+/3.x）。

**影响面 + 变更关联**：HTTPS 管理页面提示证书不可信或无法建立；SSL VPN 无法登录；802.1X EAP-TLS 终端认证失败导致上不了网；调用方校验证书失败。近期关联变更：证书到期、更换证书/信任点、设备或认证服务器时间错误、更换域名。

**现象**：用户侧表现为"昨天还正常，今天管理页打不开/认证失败"。本案例无真实设备输出片段，按【判读要点】核对：
- 华为 VRP V5/V8：`display pki certificate { ca | local } realm <名>`、`pki validate-certificate { ca | local } realm <名>`、`pki set-certificate check-period`；
- H3C Comware V7：`display pki certificate domain <名> { ca | local | peer }`、`display pki certificate renew-status`、`display pki certificate request-status`；
- 思科 IOS/IOS-XE：`show crypto pki certificates`、`show crypto pki timers`；
- Linux（麒麟/统信/openEuler）：`openssl x509 -in cert.pem -noout -dates -subject -issuer`；`openssl s_client -connect <主机>:443 -servername <主机> </dev/null`。

**判读**：【判读要点】核心看有效期字段：华为/H3C 看 `Validity` 段的 `Not Before / Not After`；思科看 `Validity Date` 的 start date / end date / renew date；OpenSSL 看 `notAfter=` 与握手结果 `verify error:num=10:certificate has expired` / `Verify return code: 10 (certificate has expired)`。正常值：`Not After` 晚于当前系统时间且留有足够余量，证书链（根/中间/本地）均未过期，`openssl s_client` 返回 `Verify return code: 0 (ok)`，证书 `CN/SAN` 与访问域名一致。注意：H3C 自动申请的证书到期后不会自动重新申请，需人工续签或改用自动续签机制；设备时间错误会造成"证书未生效/已过期"的误判（与案例 45 联动）。【厂商规范】【国际标准】

**故障时间线**：T0 证书到达 Not After；T0+1min 管理页/认证报错；T0+5min 核对证书有效期字段确认过期；T0+15min 导入新证书并替换引用；T0+20min 验证恢复。此例为到期触发型。

**根因**（按概率排序）：
1. 本地/服务器证书已过 Not After——验证：`display pki certificate` / `openssl x509 -dates`；
2. 证书链中间 CA 或客户端证书过期——验证：`openssl s_client` 看整条链与 `verify error` 编号；
3. 系统时间错误（掉电后时钟回退、NTP 未同步）——验证：`display clock` / `date` 与证书有效期区间比对；
4. 替换后引用未更新或主机名不匹配（新证书 CN/SAN 与访问地址不一致）——验证：核对证书主题与业务绑定配置。
确认根因：第 1 或第 2 条。【厂商规范】

**止损动作**：优先导入/启用有效的新证书恢复业务；若是时间错误先校准时间；不改动无关 PKI 信任点；保留原证书与配置用于回退。

**修复**：
1. 华为 VRP V5/V8：重新申请/导入本地证书并替换业务引用（以当期命令为准），可用 `pki set-certificate check-period` 配置到期检查周期；
2. H3C Comware V7：`display pki certificate renew-status` 查续签状态，改为自动续签流程（到期前申请新证书并替换），可用 `pki certificate logging local-will-expire days <n>` 开启到期前提醒（默认到期前 30 天内提醒）；
3. 思科 IOS/IOS-XE：`crypto pki enroll` / `crypto pki import` 重新注册并绑定 trustpoint；
4. 证书链与客户端：同步更新中间 CA 与客户端证书；EAP-TLS 场景核对认证服务器信任链；
5. 回退预案：改动前导出原证书与信任点配置；新证书绑定异常时恢复旧配置（旧证书未过期前提下）。

**恢复验证标准**：新旧证书 `Not After` 晚于当前时间且链完整；`openssl s_client` 返回 `Verify return code: 0 (ok)`；HTTPS 管理页正常登录；SSL VPN 拨入正常；802.1X EAP-TLS 终端上线成功。

**预防**：
- 监控点：证书到期日（90/60/30/7 天多级提醒）、设备与服务器时间偏差；
- 配置基线：证书清单（设备管理、SSL VPN、802.1X、业务 HTTPS）登记到期时间与责任人；优先自动续签；
- 巡检项：定期 `display pki certificate` / `show crypto pki timers` 核对剩余有效期；变更前确认时间同步正常。

**（附）抓包联动**：Wireshark 过滤 `tls.handshake.type == 11`（Certificate）与 `tls.alert_message`，看服务端证书 `notAfter` 与 `certificate_expired` 告警；`openssl s_client -showcerts` 可导出整条链逐级核对有效期。

---

### 案例 45：NTP 时间不同步连锁故障（认证失败 / 日志错乱 / 审计异常）

**环境**：企业网多台网络设备（华为 VRP V5/V8、H3C Comware V7、思科 IOS/IOS-XE）+ 服务器（Linux：麒麟/统信/openEuler，chrony）+ 认证或审计系统；NTP 客户端向上游时钟源同步。

**影响面 + 变更关联**：证书校验失败、Kerberos/802.1X 认证失败（如 MIT krb5 默认允许时钟偏差仅 300 秒）、日志与审计时间错乱无法关联定位、双机或主备日志时间不一致。近期关联变更：新增安全策略拦截 UDP 123、更换上游 NTP 服务器、设备掉电后时钟回退、未配置任何时钟源。

**现象**：用户侧表现为"认证突然大面积失败、日志时间戳对不上"。本案例无真实设备输出片段，按【判读要点】核对：
- 华为 VRP V5/V8：`display ntp-service status`、`display ntp-service sessions`、`display ntp-service trace`、`display clock`；
- H3C Comware V7：`display ntp-service status`、`display ntp-service sessions [verbose]`；
- 思科 IOS/IOS-XE：`show ntp status`、`show ntp associations [detail]`；
- Linux（麒麟/统信/openEuler）：`chronyc tracking`、`chronyc sources -v`、`timedatectl`。

**判读**：【判读要点】正常形态：华为 `clock status: synchronized`、`clock stratum` 小于 16、`clock offset` 在可接受范围（内网一般毫秒级到数十毫秒）；H3C `Clock status` 正常、`System peer` 存在、会话表 `reach` 非 0、`stra` 小于 16；思科 `Clock is synchronized, stratum N, reference is ...`；chrony `Leap status: Normal`、`Last offset` 接近 0（正值为本地时间超前）。异常判据：华为 `unsynchronized`、stratum 16、`reference clock ID: none`；H3C 会话 `reach` 为 0（不可达）、`stra` 为 16、`INIT`（未建立）；chrony `Leap status` 非 Normal、Stratum 16。排查优先核对上游可达性与 UDP 123 是否被安全策略或 ACL 拦截；另核对各设备时钟源层级是否统一（各自把本地时钟当权威源会各自漂移）。【厂商规范】【国际标准】

**故障时间线**：T0 策略收紧拦截 UDP 123 或上游变更；T0+5min 起设备时钟逐渐漂移；T0+30min 认证/证书校验开始失败、日志时间错乱；T0+40min 定位到 NTP 未同步；T0+50min 放行 UDP 123 并重新同步；T0+60min 认证恢复。此例为渐进型连锁故障，时间偏移是共同上游。

**根因**（按概率排序）：
1. 通往时钟源方向 UDP 123 被安全策略/ACL 拦截，或上游 NTP 服务器不可达——验证：`display ntp-service sessions` 的 reach/状态、策略命中计数；
2. 设备未配置时钟源或仅配置 `refclock-master` 自建权威源，导致无统一基准——验证：核对 NTP 配置层级；
3. 上游时钟源本身异常（层级错误、源地址限制未放行本设备）——验证：`display ntp-service trace` 逐跳看同步路径；
4. 设备时钟大步跳变/回退（掉电、误改时间），触发证书"未生效/已过期"、认证票据失效——验证：比对设备时间与证书有效期、认证服务器时间；
5. 认证系统对时间偏差阈值敏感（如 Kerberos 300 秒）——验证：偏移量与报错记录。
确认根因：第 1 条。【厂商规范】

**止损动作**：先放行 UDP 123 恢复同步链路；若认证已大面积失败且偏差大，可在维护窗口用 `chronyc makestep`（Linux）或手动校时快速对齐，再恢复常规同步；避免业务高峰期大步回拨造成日志断裂；保留 NTP 状态输出与策略现场。

**修复**：
1. 华为 VRP V5/V8：`ntp-service unicast-server <时钟源IP>`（核心设备可作层级源，`ntp-service refclock-master <stratum>` 仅用于本机作为权威源的场景，需明确层级设计）；
2. H3C Comware V7：`ntp-service enable`、`clock protocol ntp`、`ntp-service unicast-server <时钟源IP>`；
3. 思科 IOS/IOS-XE：`ntp server <时钟源IP> [prefer]`、`ntp update-calendar`；
4. Linux（麒麟/统信/openEuler）：修改 `/etc/chrony.conf` 指向内网时钟源并重启 chronyd；偏差过大时用 `chronyc makestep` 步进对齐（常规运行为渐进 slewing）；
5. 安全策略同步放行设备与服务器到时钟源的 UDP 123；
6. 回退预案：改动前备份 NTP 配置；若新时钟源异常，恢复原时钟源配置并观察 offset 收敛。

**恢复验证标准**：华为/H3C/思科设备显示 synchronized 且 stratum < 16；chrony `Leap status: Normal`、`Last offset` 收敛；各设备 `display clock`/`date` 与标准时间偏差在阈值内；证书校验与 802.1X/Kerberos 认证恢复正常；审计日志时间一致。

**预防**：
- 监控点：NTP 同步状态、stratum、offset 超阈值告警、设备与标准时间偏差；
- 配置基线：NTP 分层设计（核心指向上游权威源，汇聚/接入指向核心），安全策略显式放行 UDP 123；服务器统一指向内网时钟源；
- 巡检项：定期比对全网设备与关键服务器时间；变更安全策略时核对是否影响 NTP。

**（附）抓包联动**：Wireshark 过滤 `ntp`（UDP 123），看设备是否发出请求、上游是否应答、Stratum 与 Reference ID 是否合理；认证失败场景可同步抓 Kerberos（UDP/TCP 88）看是否因时钟偏差返回时钟错误。

---

### 案例 46：信创环境网络配置与驱动兼容故障（国产 OS / CPU 架构）

**环境**：国产化主机——银河麒麟高级服务器 V10 SP1、统信 UOS 20、openEuler 22.03 LTS SP4（aarch64 或 x86_64 架构），搭配国产网卡/加速卡；主机接入园区或数据中心网络，部分场景涉及 OVS+DPDK 或 bond 对接交换机。

**影响面 + 变更关联**：按常规教程配置网络不生效（命令不存在、配置被覆盖）；系统或内核升级后网卡不识别、速率异常、DPDK 绑定失败；bond 对接交换机聚合异常。近期关联变更：系统上线/迁移到国产 OS、内核升级、更换网卡或固件、启用 DPDK/虚拟化。

**现象**：用户侧表现为"配置写了但地址不生效、重启后丢失、网卡不见或性能异常"。本案例无真实设备输出片段，按【判读要点】核对（按发行版区分）：
- 银河麒麟高级服务器 V10 SP1：默认使用 NetworkManager，核对 `/etc/NetworkManager/NetworkManager.conf`（如 `no-auto-default=` 影响自动生成连接）；
- openEuler 22.03 LTS SP4：`nmcli connection add/modify/up`，或编辑 `/etc/sysconfig/network-scripts/ifcfg-<网卡>`（字段 `TYPE/BOOTPROTO/IPADDR/PREFIX/GATEWAY/ONBOOT` 等）；
- 统信 UOS 20：`/etc/network/interfaces`（`auto` / `iface <网卡> inet static` 写法）；配置 bond 需 `apt install ifenslave`、`modprobe bonding`、停用 NetworkManager，或用 `nmcli c add ... slave-type bond master bond1`；
- 通用硬件与驱动：`uname -m`（aarch64/x86_64）、`lspci -nnk`（看 `Kernel driver in use`）、`ethtool -i <网卡>`（driver/version/firmware-version）、`ethtool -l` / `ethtool -S`；
- OVS+DPDK：需 `modprobe vfio` / `vfio-pci`，用 `dpdk-devbind.py --bind=vfio-pci <PCI>` 绑定（VFIO 需 BIOS 开启 SMMU/IOMMU；部分国产网卡驱动如 hns3 同时支持 igb_uio 与 vfio_pci）；OVS+DPDK 对 OS 版本与网卡型号有明确兼容清单（不同平台/版本的支持范围不同，需按所用平台的兼容清单核对，如部分平台限定特定 openEuler 版本且仅支持特定机型网卡）。

**判读**：【判读要点】看三类字段：① 配置是否生效——`nmcli device status`、`ip addr` 是否显示连接 up 且地址正确，重启后是否保持；② 配置管理权是否冲突——手工改 ifcfg/interfaces 而 NetworkManager 仍在接管，会出现"改了被覆盖/不生效"；③ 驱动与固件——`ethtool -i` 的 driver/version/firmware-version 与厂商兼容列表不符即不兼容；`lspci -nnk` 无 `Kernel driver in use` 表示驱动未加载。正常值：驱动/固件在兼容列表内、`Kernel driver in use` 有对应模块、链路 up、协商速率与预期一致。注意：不同发行版网络管理工具不同（netplan 属 Ubuntu 体系，国产 OS 上通常不存在），不可照搬教程；x86 与 ARM 的差异主要体现在网卡驱动、队列/中断亲和与平台固件，不宜以"内核接口行为差异"泛化归因。【厂商规范】【实战经验】

**故障时间线**：T0 系统迁移/升级内核或更换网卡；T0+1min 网络不通或配置丢失；T0+5min 查 `ip addr`/`ethtool -i`/`lspci -nnk`；T0+15min 补装匹配驱动或改用发行版原生工具重配；T0+20min 网络恢复。此例为环境差异型故障。

**根因**（按概率排序）：
1. 发行版网络管理工具差异（照搬其他发行版写法：netplan/ifcfg/NetworkManager 混用）——验证：`nmcli device status` 与配置文件位置核对；
2. NetworkManager 与手工配置冲突导致配置被覆盖或重启丢失——验证：查 NM 是否接管该设备及 `no-auto-default` 等配置；
3. 网卡驱动/固件未加载或不在兼容列表（内核升级后模块缺失、固件版本不匹配）——验证：`lspci -nnk`、`ethtool -i`、`dmesg` 驱动加载日志；
4. DPDK/OVS 绑定失败（未开 SMMU/IOMMU、未加载 vfio 模块、网卡型号不在支持清单）——验证：`dpdk-devbind.py --status`、`ovs-vsctl show`；
5. UOS 场景 bond 依赖缺失（未装 ifenslave、未加载 bonding 模块、NM 未停用）——验证：模块与包安装状态。
确认根因：以 `ethtool -i` 与 `lspci -nnk` 字段为准。【厂商规范】

**止损动作**：先恢复业务连通（切回可用网卡/临时用 `ip addr add` 加地址验证），不急于反复重装内核；保留 `lspci -nnk`、`ethtool -i`、`dmesg` 与配置文件用于定位。

**修复**：
1. 按发行版选择唯一管理方式：麒麟 V10 SP1/openEuler 用 `nmcli connection add/modify/up` 或对应 ifcfg（二者择一，避免冲突）；统信 UOS 20 用 `/etc/network/interfaces` 或 `nmcli`（绑定场景 `slave-type bond master bond1`），并按要求停用 NetworkManager；
2. 驱动兼容：安装厂商兼容列表内的驱动/固件版本，用 `modprobe <驱动>` / 重启加载，`ethtool -i` 复核；
3. DPDK/OVS：开启 BIOS SMMU/IOMMU，加载 `vfio`/`vfio-pci`，`dpdk-devbind.py --bind=vfio-pci <PCI>` 绑定，按兼容清单核对 OS 版本与网卡型号；
4. 回退预案：改前备份原网络配置与驱动版本；UOS 停用 NetworkManager 的可用 `systemctl enable/start NetworkManager` 恢复；DPDK 场景用 `dpdk-devbind.py --bind=<内核驱动> <PCI>` 解绑回内核驱动。

**恢复验证标准**：`nmcli device status` / `ip addr` 显示连接 up 且地址正确，重启后配置保持；业务 ping 通、包计数正常；`ethtool -i` 驱动/固件与兼容清单一致；DPDK 场景 `dpdk-devbind.py --status` 显示绑定成功、ovs 正常转发；bond 场景 `/proc/net/bonding/bondX` 与交换机侧聚合成员均正常。

**预防**：
- 监控点：网卡链路状态、驱动加载失败日志（dmesg）、bond/OVS 端口状态；
- 配置基线：建立"CPU 架构 + OS 版本 + 内核 + 网卡型号 + 驱动/固件版本"兼容矩阵；每类 OS 固定一种网络管理方式并写入基线；
- 巡检项：内核升级前验证驱动兼容；DPDK/OVS 升级前核对支持清单；变更前备份配置。

**（附）抓包联动**：配置修复后用 `tcpdump -ni <网卡> -c 10` 验证收发双向包；bond 场景在物理成员口分别抓包确认流量按预期分担；性能异常时结合 `ethtool -S <网卡>` 看队列丢包与速率协商。

---

### 案例 47：IPv4 MTU/MSS 黑洞致大包不通（小包通、传数据卡死）

**环境**：跨广域/隧道/PPPoE/Overlay 互联——华为 VRP V5/V8、H3C Comware V5/V7、思科 IOS/IOS-XE、Linux 主机（RHEL 8/9、Ubuntu 22.04 的 iputils）。与案例 34（IPv6 PMTUD）、案例 20（大包不通类故障）互为参照，本节聚焦 IPv4 分片与 PMTUD 失效。

**影响面 + 变更关联**：小包（如 ping 小包、DNS 查询、网页首屏）正常，大包不通；TCP 三次握手成功，但传数据时卡死或速率极低。近期关联变更：新增 GRE/IPsec/VXLAN/PPPoE 隧道、调整接口 MTU、防火墙新增拦截 ICMP 策略、更换 MTU 不一致的广域链路。

**现象**：部分业务（HTTPS 大文件、数据库同步、视频）卡在传输中途，而 ping 小包正常。本案例无真实设备输出片段，按【判读要点】核对：
- 华为 VRP V5/V8：`ping -f -s <size>`、`display interface GE x/y`（关注接口 MTU 字段）；
- H3C Comware V5/V7：`display interface`、`ping -f -s <size>`（以版本命令参考为准）；
- 思科 IOS/IOS-XE：`ping -f -l <size>`、`show interfaces`；
- Linux（RHEL 8/9、Ubuntu 22.04）：`ping -M do -s <size>`（置 DF 位，超 PMTU 时内核直接拒绝发送并提示 message too long）、`ip link show dev ethX`、`tcpdump -ni any 'icmp[0]=3 and icmp[1]=4'`。

**判读**：【判读要点】关键阈值：`ping -s 1472`（1500 − 20 IP 头 − 8 ICMP 头）通过而更大尺寸不通，即路径实际 MTU 小于 1500 的典型特征。PMTUD 机制：中转设备对 DF=1 且超过下一跳 MTU 的报文丢弃并回送 ICMP type 3 code 4（低 16 位携带下一跳 MTU）；若该 ICMP 被防火墙过滤，源端永远学不到更小 MTU，形成黑洞。正常值：链路最小路径 MTU 与隧道接口 MTU 一致（隧道口应扣除封装开销），DF 大包探测能收到 code 4 或直接通过；异常判据：① 隧道/PPPoE 接口 MTU 与物理口同为 1500 未扣开销；② 抓包完全无 code 4 回包，多为被过滤；③ MSS 钳制值大于"最小路径 MTU − 40 字节"参考值。常用封装开销参考：GRE 24 字节、IPsec 约 50–73 字节、VXLAN 50 字节、PPPoE 8 字节。【国际标准】

**故障时间线**：T0 新建隧道/调整 MTU/策略拦截 ICMP；T0+2min 用户报"网页能开但下载卡死"；T0+10min 用 DF 大包探测复现并抓包确认无 code 4；T0+15min 钳制 MSS 并放行 ICMP 3/4；T0+20min 业务恢复。此例为配置/策略触发型。

**根因**（按概率排序）：
1. 隧道/封装接口 MTU 未扣除开销（仍为 1500），实际可用载荷超过路径能力——验证：`display interface`/`ip link` 看隧道口与物理口 MTU、结合抓包；
2. ICMP type 3 code 4 被防火墙/ACL 拦截，PMTUD 失效——验证：`tcpdump -ni any 'icmp[0]=3 and icmp[1]=4'` 无回包；
3. 端口未做 MSS 钳制，或钳制值过大（未低于最小路径 MTU 40 字节）——验证：核对 `tcp adjust-mss`/`tcp mss`/`ip tcp adjust-mss` 配置；
4. 链路两端 MTU 不一致（如广域/PPPoE 侧 1492、内网 1500）——验证：逐跳 `ping -f -s` 逐步逼近最小路径 MTU。
确认根因：第 1 或第 2 条。【厂商规范】

**止损动作**：在隧道/边界接口立即钳制 TCP MSS（保守值用 1200 或按"最小路径 MTU − 40"），同时放行 ICMP type 3 code 4；H3C 的 `tcp mss` 仅对配置后新建 TCP 连接生效，需等待旧连接老化或业务侧重连；保留抓包与接口配置现场。

**修复**：
1. 华为 VRP V5/V8：接口视图 `tcp adjust-mss <值>`（取值范围 128–2048），必要时调整接口 MTU；回退 `undo tcp adjust-mss`；
2. H3C Comware V5/V7：接口视图 `tcp mss <值>`（仅对新建 TCP 连接生效）与 `ip mtu <值>`；回退 `undo tcp mss`、`undo ip mtu`；
3. 思科 IOS/IOS-XE：接口视图 `ip tcp adjust-mss <值>`、`ip mtu <值>`；回退 `no ip tcp adjust-mss`；
4. Linux：`ip link set dev ethX mtu <值>` 调整（如 1400），记录原值以便恢复；
5. 调整隧道接口 MTU 与实际封装开销匹配（如物理 1500、GRE 隧道 1476）；
6. 安全策略放行 ICMP type 3 code 4（属必要控制面报文，不应一刀切拦截）；
7. 回退预案：改动前 `save`/备份；恢复原 MSS 与 MTU 值；Linux 恢复原 MTU。

**恢复验证标准**：DF 大包探测（如 `ping -f -s 1472` 或按实际路径 MTU 对应尺寸）通过且无丢包；抓包不再看到因 code 4 触发的重传卡顿；HTTPS 大文件/数据库同步等业务恢复；接口 MTU 数值与路径最小 MTU 一致。

**预防**：
- 监控点：接口 MTU 配置基线、路径 MTU 探测（定期 DF 探测）、ICMP 3/4 放行策略核对；
- 配置基线：建立"封装开销对照表"（GRE/IPsec/VXLAN/PPPoE）与隧道接口 MTU/MSS 推荐值，新上线隧道按表配置；
- 巡检项：变更防火墙策略后验证 ICMP 3/4 可达；跨域链路更换时复核最小路径 MTU。

**（附）抓包联动**：Wireshark 过滤 `icmp.type == 3 && icmp.code == 4` 看中转设备是否回送及携带的下一跳 MTU；业务侧过滤 `tcp.analysis.retransmission` 与超大包，对比两端抓包判断黑洞发生在哪一跳。

---

### 案例 48：QoS 策略配置不当致业务卡顿（限速过紧 / 队列丢包 / DSCP 标记丢失）

**环境**：园区出口或广域跨域边界设备——华为（VRP V5/V8）、H3C（Comware V7）、思科（IOS/IOS-XE）；涉及流分类/流行为/流策略、CAR 限速、队列调度与 DSCP 重标记。与案例 11（外网拥塞粗排查）互为参照，本节聚焦策略自身配置问题。

**影响面 + 变更关联**：接口利用率不高但业务卡顿、抖动；限速后实际速率低于预期；语音/视频等关键业务在拥塞时与普通业务同样卡（DSCP 被清零或未重标记，全部进入默认 BE 队列）；配置大量流策略后设备 CPU 高。近期关联变更：新部署/调整 QoS 策略、CAR 限速阈值、跨域信任边界重标记。

**现象**：用户侧表现为"带宽没用满却卡"。本案例无真实设备输出片段，按【判读要点】核对：
- 华为 VRP V5/V8：`display qos queue statistics interface GE1/0/0`（Queue、Passed/Dropped、Pass Rate/Drop Rate；官方建议查询间隔 60 秒对比增量）、`display port-queue statistics interface GE x/y outbound`（Drop tail / Wred discard rate）、`display traffic policy statistics interface GE x/y inbound verbose`（Matched/Passed/Dropped/Filter/CAR 及 `Current status`）、`display cpu-usage`；
- H3C Comware V7：`display qos queue-statistics interface GE1/0/1 outbound`（Forwarded/Dropped、各队列、Current queue length）、`display qos policy interface GE1/0/1 inbound`（CAR 的 CIR/CBS/EBS、Green/Yellow/Red 动作与包数）；
- 思科 IOS/IOS-XE：`show policy-map interface <接口> [input|output]`（packets/bytes、5 minute offered rate、drop rate、tail drops、queue size/queue limit）、`show interfaces`（output drops）。

**判读**：【判读要点】注意命令归属：`display qos policy interface` 是 H3C 命令，华为对应为 `display traffic policy statistics`。正常形态：Dropped / Drop Rate 为 0 或不持续增长，`Current status: OK!`，CPU 正常。异常判据：① Dropped 持续增长且时段与卡顿吻合 = 拥塞或限速过紧；② H3C CAR 统计中 Red packets 增长 = 流量超 CIR 被丢弃；③ 华为 Dropped 需细分 Filter（ACL 丢弃）与 CAR（限速丢弃）；④ 端口 output drops 增长而队列统计无丢 → 排查整形/调度；⑤ 跨域后关键业务 DSCP 变为 0 或未按映射入队 → 信任边界未重标记或中间设备清零。【厂商规范】

**故障时间线**：T0 调整 QoS 策略/CAR 阈值/信任边界；T0+2min 业务卡顿、限速后速率偏低；T0+10min 查队列与策略统计确认 Dropped/Red 增长；T0+20min 放宽阈值或补做重标记；T0+25min 业务恢复。此例为策略变更触发型。

**根因**（按概率排序）：
1. CAR 的 CIR/CBS 设置过小，限速低于业务实际需求——验证：CAR 统计 Red 包增长、`show policy-map` drop rate 与 offered rate 对比；
2. 队列长度/调度权重/WRED 配置不当，缓存不足导致 tail drop——验证：队列 Dropped / tail drops、Current queue length；
3. 跨域 DSCP 被清零或信任边界未重标记，关键业务全部落入默认 BE 队列——验证：跨域两侧抓包看 DSCP 字段（`ip.dsfield.dscp`）与队列分类统计；
4. 流策略过多/匹配过细导致软转发、设备 CPU 升高——验证：`display cpu-usage`、策略数量与命中计数；
5. 上联带宽本身不足（非策略问题，但被策略统计放大暴露）——验证：拥塞时段与接口利用率。
确认根因：第 1 或第 3 条。【厂商规范】

**止损动作**：临时放宽 CAR 阈值（增大 CIR/CBS）或调整队列/权重；跨域标记问题先在信任边界补做 DSCP 重标记；若为当日变更导致，直接回退最近一次 QoS 变更；保留队列统计、策略统计与抓包。

**修复**：
1. 华为 VRP V5/V8：流行为下调整 CAR 参数，接口应用/回退用 `traffic-policy <策略名> inbound` 与 `undo traffic-policy <策略名> inbound`；
2. H3C Comware V7：调整 `qos policy` 中 CAR 的 CIR/CBS/EBS 与动作，应用/回退用 `qos apply policy <策略名> inbound` 与 `undo qos apply policy <策略名> inbound`；
3. 思科 IOS/IOS-XE：在 policy-map 中调整 `police`/`shape`/队列，接口 `service-policy` 应用，回退用 `no service-policy`；
4. 信任边界重标记：华为/H3C 用 `remark dscp`，思科用 `set dscp`，在接入/信任边界统一标记，核心透传；
5. 优化策略复杂度：合并/精简流分类，避免大量细粒度 ACL 造成 CPU 升高；
6. 回退预案：改动前 `save`/导出配置；恢复原策略参数；接口应用级 `undo`/`no` 形式可完整撤销。

**恢复验证标准**：策略统计 Dropped/CAR Red/端口 output drops 不再增长；关键业务队列有转发且卡顿消失；跨域抓包 DSCP 值与设计一致；设备 CPU 回落至正常；限速业务实测速率符合配置预期。

**预防**：
- 监控点：队列丢弃、CAR Red 包、端口 output drops、设备 CPU、策略命中；
- 配置基线：QoS 设计文档统一 DSCP 标记映射与信任边界；CAR 阈值按业务带宽评估后配置并留余量；
- 巡检项：变更后定时对比 `display qos queue statistics`/`show policy-map interface` 增量（建议 60 秒间隔采样）；新增流策略前评估设备性能。

**（附）抓包联动**：跨域两侧抓包查看 IP 头 DSCP 字段（`ip.dsfield.dscp`）是否被清零或改写；Wireshark `ip.dsfield.dscp != 0` 统计关键业务标记；拥塞时段对比抓包与队列统计定位丢包点。

---

### 案例 49：Linux bonding 与交换机链路聚合模式错配（带宽不升反降 / 丢包乱序）

**环境**：服务器双口 bond 对接接入/核心交换机——Linux（RHEL 7/8/9、Ubuntu 20.04/22.04 的 bonding 驱动）、华为 VRP V5/V8、H3C Comware V7、思科 IOS/IOS-XE。与样板 3、Q47 互为参照。

**影响面 + 变更关联**：双口绑定后总带宽不升反降、丢包抖动、出现乱序；拔掉一根线业务中断（本应冗余）；`/proc/net/bonding` 里 slave 物理口 up 但聚合未真正生效，交换机侧成员口 Unselect/suspended。近期关联变更：新上线服务器 bond、交换机聚合模式改动、更换网卡/驱动、调整 hash 策略。

**现象**：单流速度被压在单口水平甚至更差，多连接分布不均，偶发丢包。本案例无真实设备输出片段，按【判读要点】核对：
- Linux：`cat /proc/net/bonding/bond0`（关注 `Bonding Mode`、`Transmit Hash Policy`、`MII Status`、`LACP rate`、`Aggregator ID`、每个 slave 的 `Link Failure Count`、`Details actor/partner` 中的 lacp pdu 字段如 `system priority`、`system mac address`、`port key`、`port priority`、`port number`、`port state`）、`ethtool bond0`、`ethtool ethX`、`ip -s link show bond0`、`cat /sys/class/net/bond0/bonding/{mode,xmit_hash_policy}`；
- 华为 VRP V5/V8：`display eth-trunk 1`（`WorkingMode`；Local/Partner 的 ActorPortName/Status/PortType/PortPri/PortNo/PortKey/PortState；LACP 模式看 Selected/Unselect，手工模式看 Up/Down）；
- H3C Comware V7：`display link-aggregation verbose`（Creation Mode、Aggregation Mode Static/Dynamic、Local Actor/Remote Partner 的 Priority/Oper-Key/Flag；Port Status：`S`=Selected、`U`=Unselected、`I`=Individual）；
- 思科 IOS/IOS-XE：`show etherchannel summary`（`P`=bundled、`I`=stand-alone、`s`=suspended、`D`=down、`S`=Layer2、`U`=in use；协议 LACP/PAgP/static；Port-channel 状态 SU/RU）、`show lacp neighbor`。

**判读**：【判读要点】正常形态：Linux 为 `mode 4`（802.3ad）时各 slave `MII Status: up`，actor/partner 信息成对且 `port state` 含 Collecting/Distributing，所有 slave 的 `Aggregator ID` 相同；交换机侧成员口全部 `Selected`（华为）/`S`（H3C）/`(P)` bundled（思科），对端聚合状态一致。异常判据：① Linux 侧重 `802.3ad` 而交换机侧是静态聚合（或反之），交换机口显示 `Unselect`/`U`，静态侧会把 LACPDU 当数据——典型错配；② 思科摘要显示 `(I)` 表示对端未运行 LACP（对端为 on/static）；③ `xmit_hash_policy` 默认 `layer2` 仅按 MAC 哈希，单一流始终落一条链路导致"带宽不升"，改 `layer3+4` 按 IP/端口哈希可改善多连接分布（单条 TCP 流仍只能落一条链路）。匹配规则：Linux mode 4 ↔ 交换机动态/LACP；mode 0/1/2/5/6 ↔ 交换机静态/手工（mode 6 不能对接 LACP）；mode 0（balance-rr）还可能引起乱序。【厂商规范】

**故障时间线**：T0 服务器 bond 与交换机聚合模式配置不一致；T0+1min 带宽异常或丢包；T0+10min 对照两侧聚合状态发现 Unselect/Individual；T0+15min 统一模式；T0+18min 业务恢复。此例为配置错配型。

**根因**（按概率排序）：
1. 两侧聚合模式不匹配（Linux mode 4 对交换机手工/静态，或反之）——验证：`/proc/net/bonding` 是否有 partner 信息、交换机 Port Status 是否 Selected；
2. hash 策略导致单流单链路，误判为"绑定无效"——验证：`xmit_hash_policy` 与 `ip -s link` 各 slave 流量分布；
3. 交换机成员口配置不一致（端口优先级/key/vlan 不同、成员口未加入聚合）——验证：`display eth-trunk`/`display link-aggregation verbose`/`show etherchannel summary` 逐口核对；
4. 服务器侧 slave 未正确加入 bond 或 `Link Failure Count` 增长（网线/光模块/对端协商问题）——验证：`ethtool ethX`、`Link Failure Count`、交换机端口计数；
5. 选用了 mode 0/1 等不支持 LACP 的模式却对接动态聚合。确认根因：第 1 条。【厂商规范】

**止损动作**：先将两侧统一为同一模式（保业务优先：统一切静态或统一切 LACP），恢复冗余与带宽；拔线测试前确认已验证冗余；保留两侧聚合状态输出。

**修复**：
1. 统一模式：主机 LACP（mode 4）时，华为 `interface eth-trunk 1` 下 `mode lacp-static`（旧版本为 `mode lacp`）；H3C `interface bridge-aggregation 1` 下 `link-aggregation mode dynamic`；思科 `channel-group 1 mode active`；若坚持静态聚合，则主机用 mode 0/1/6 并配交换机手工模式（华为 `mode manual load-balance`、思科 `mode on`）；
2. 主机侧：RHEL 在 ifcfg-bond0 中设 `bond-mode 802.3ad`、`xmit_hash_policy layer3+4`；Ubuntu 在 netplan 中配置 `bond-mode: 802.3ad` 与 `xmit-hash-policy: layer3+4`；
3. 交换机成员口统一：端口优先级/key/VLAN 一致并全部加入聚合；
4. 回退预案：改动前 `save`；恢复原 bond mode，华为 `undo mode` 后改回 `mode manual load-balance`，H3C `undo link-aggregation mode dynamic`，思科改回 `mode on`；主机恢复原配置文件。

**恢复验证标准**：两侧成员口全部 Selected（华为）/`S`（H3C）/`(P)` bundled（思科）；各 slave 均有 Actor 与 Partner 信息且 `MII Status: up`；多流压测总吞吐约为 N×单口（hash 策略合理）；逐根拔线时业务不中断、聚合状态正常降级与恢复。

**预防**：
- 监控点：聚合成员状态（Selected/Unselect）、`Link Failure Count`、各 slave 流量分布、bond 与聚合状态一致性；
- 配置基线：服务器 bond 与交换机聚合模式对照表纳入交付模板（mode 4↔LACP、mode 0/1/6↔manual/on）；hash 策略默认选 `layer3+4`；
- 巡检项：上线前做冗余拔线演练与多流压测；换网卡/驱动后复核 bonding 参数。

**（附）抓包联动**：LACP 场景抓包过滤 `lacp`（慢协议组播 01:80:c2:00:00:02），看 LACPDU 是否双向收发、Actor/Partner 字段是否对齐；数据面用 `tcpdump -ni bond0 -c 20` 或对流抓包确认 hash 分布与是否乱序。

---

## 命令附录：常用检查命令速查

> 本附录汇总硬件与排障常用检查命令，按检查对象分组、按厂商分列，命令均标注厂商版本基线（华为 VRP V5/V8、H3C Comware V5/V7、思科 IOS/IOS-XE）。判读口径（哪个字段异常、正常值是什么）随表给出。
>
> 来源标注：光模块、环路检测、电源/风扇/板卡、诊断收集命令以 H3C Comware V5/V7 为完整示例；接口状态、光模块的三厂商命令与 07 章排障方法论基线一致；CPU/内存、表项水位的华为/思科命令按厂商通用命名列出，字段级细节以对应厂商版本手册为准。【实战经验】【厂商规范】

### 1. 接口状态与错包

| 检查项 | 华为 VRP V5/V8 | H3C Comware V5/V7 | 思科 IOS/IOS-XE |
|---|---|---|---|
| 接口状态/协议 | `display interface` | `display interface` | `show interfaces` |
| 收发统计 | `display counters inbound/outbound interface` | `display counters inbound/outbound interface` | `show interfaces <if> counters` |
| 丢包分类 | `display packet-drop interface` | `display packet-drop interface` | `show platform qos interface ... statistics`（平台相关） |

**判读要点**：`current state` / `Line protocol` 是否 UP；`CRC`、`Input errors` 计数是否持续增长；`ignored` 字段反映接收缓冲区不足（丢包）；`display packet-drop` 分类计数定位丢包类型（缓冲区满/带宽不足/限速/风暴抑制）。【实战经验】

### 2. 光模块检查（类型 / 制造信息 / DOM）

| 检查项 | 华为 VRP V5/V8 | H3C Comware V5/V7 | 思科 IOS/IOS-XE |
|---|---|---|---|
| 类型/波长/距离 | `display transceiver interface XGigabitEthernet x/x/x` | `display transceiver interface Ten-GigabitEthernet x/x/x` | `show interfaces <if> transceiver` |
| 制造信息（SN/日期/厂商） | `display transceiver manuinfo interface XGigabitEthernet x/x/x` | `display transceiver manuinfo interface Ten-GigabitEthernet x/x/x` | `show idprom interface <if>` / `show interfaces <if> transceiver detail` |
| DOM 光功率 + 告警阈值 | `display transceiver diagnosis interface XGigabitEthernet x/x/x` | `display transceiver diagnosis interface Ten-GigabitEthernet x/x/x` | `show interfaces <if> transceiver detail` |

**判读要点**（光模块 DOM 三字段）：
- `RX power`（接收光功率）低于接收下限 → 光纤劣化/中断（经验上 < -30 dBm 可判光纤中断，以模块告警阈值为准）；
- `TX power`（发射光功率）异常 → 光模块激光器故障或老化；
- `Alarm thresholds` 的 High/Low 是判读基准，对比 `Current` 当前值判断是否越限。

**组合判读**：发射功率正常 + 接收功率偏低 + 错包丢包 = 光纤衰减过大；发射功率偏低 + 对端错包丢包 = 光模块故障。【实战经验】

**常见光模块指标参考（H3C Comware，波长/光纤模式/距离/光功率）**：

| 对外型号 | 波长(nm) | 光纤模式 | 距离 | 输出光功率(dBm) | 接收光功率(dBm) |
|---|---|---|---|---|---|
| SFP-XG-SX-MM850-D | 850 | MMF 50/125 | 300m | -7.3～-1 | -9.9～+0.5 |
| SFP-XG-LX-SM1310-D | 1310 | SMF 9/125 | 10km | -8.2～+0.5 | -14.4～+0.5 |
| SFP-XG-LH40-SM1550-D | 1550 | SMF 9/125 | 40km | -4.7～+4 | -15.8～-1 |
| SFP-XG-LH80-SM1550-D | 1550 | SMF 9/125 | 80km | 0～+4 | -24～-7 |

### 3. CPU / 内存 / 温度 / 电源 / 风扇 / 板卡

| 检查项 | 华为 VRP V5/V8 | H3C Comware V5/V7 | 思科 IOS/IOS-XE |
|---|---|---|---|
| CPU 利用率 | `display cpu-usage` | `display cpu-usage` | `show processes cpu` |
| 内存 | `display memory-usage` | `display memory` | `show memory` |
| 电源 | `display power` | `display power`（`State: Normal/Absent/Fault`） | `show power` / `show environment power` |
| 风扇 | `display fan` | `display fan`（`Fan Frame State`） | `show environment fans` |
| 温度 | `display environment` | `display environment` | `show environment temperature` |
| 板卡/槽位 | `display device` | `display device`（槽位/板卡类型/状态 Master/Standby/Normal/Absent） | `show module` / `show inventory` |
| 设备制造信息（报修用） | `display device manuinfo` | `display device manuinfo`（序列号/制造日期/厂商） | `show inventory` / `show version` |

**判读要点**：CPU/内存持续高位（如 CPU 长期 > 80%、内存持续增长）结合近期操作排查环路/攻击/路由震荡；电源 `State` 非 `Normal`、风扇 `State` 非正常、板卡 `Absent` 均为硬件异常，需报修或更换。【实战经验】

### 4. 表项水位（MAC / ARP·ND / 路由）

| 检查项 | 华为 VRP V5/V8 | H3C Comware V5/V7 | 思科 IOS/IOS-XE |
|---|---|---|---|
| MAC 表水位 | `display mac-address count` | `display mac-address count` | `show mac address-table count` |
| ARP 表 | `display arp` | `display arp` | `show ip arp` |
| IPv6 邻居表（ND） | `display ipv6 neighbors` | `display ipv6 neighbors` | `show ipv6 neighbors` |
| 路由表 | `display ip routing-table` | `display ip routing-table` | `show ip route` |

**判读要点**：表项水位接近上限（如 `mac-table limit` 打满）会导致新表项学不进来、未知单播泛洪或丢包；ARP/ND 表缺失对应表项会直接导致对应地址不可达。巡检时关注各表项计数是否接近规格上限、是否存在异常增长。【实战经验】

### 5. 环路检测

| 检查项 | 华为 VRP V5/V8 | H3C Comware V5/V7 | 思科 IOS/IOS-XE |
|---|---|---|---|
| 环路检测 | `loopback-detect enable` + `loopback-detect action shutdown` | 见下方 V5/V7 命令 | `spanning-tree bpduguard enable` + errdisable（环路防护） |

**H3C Comware 环路检测命令**：

```text
# V5 系统
loopback-detection enable                      # 全局开启
loopback-detection interval-time 5             # 检测间隔 5 秒
interface Ten-GigabitEthernet X/X/X
 loopback-detection enable                     # 接口开启
 loopback-detection action shutdown            # 检测到环路后关闭接口

# V7 系统
loopback-detection global enable vlan all      # 全局开启（记录日志，不动作）
interface Ten-GigabitEthernet X/X/X
 loopback-detection enable vlan all
 loopback-detection action shutdown

# 查看
display loopback-detection                     # No loopback is detected = 正常
display counters outbound/inbound interface    # Broadcast(pkts) 两次之差÷时间 = 广播速率
```

**判读要点**：`display loopback-detection` 输出 `No loopback is detected` 为正常；出现环路告警时结合广播速率（两次 `display counters` 差值÷时间）定位广播风暴源。【厂商规范】

### 6. 诊断信息收集（报障前打包）

| 检查项 | 华为 VRP V5/V8 | H3C Comware V5/V7 | 思科 IOS/IOS-XE |
|---|---|---|---|
| 一键诊断 | `display diagnostic-information` | `display diagnostic-information` | `show tech-support` |
| 保存日志缓冲 | `logfile save` | `logfile save` | `show logging` |

**判读要点**：`display diagnostic-information` 选 Y 保存到文件 / N 直接显示；`logfile save` 保存日志缓冲到 logfile，之后用 FTP/TFTP 下载诊断文件与日志文件，作为报障附件。【厂商规范】
