# 交换技术全解

> 【何时加载】由 SKILL.md 条件加载指令指示读取。触发场景：VLAN/Trunk/STP/LACP/端口安全等交换类配置，以及二层环路、TCN 泛洪、聚合不匹配等二层排障。

## 一、VLAN原理与配置

参考来源：IEEE 802.1Q标准、华为/H3C/思科官方配置手册

### VLAN核心概念

- **VLAN（虚拟局域网）**：将物理网络逻辑划分为多个广播域，隔离流量、提升安全
- **VLAN标签**：802.1Q在以太网帧中插入4字节Tag，其中12位VLAN ID（范围1-4094）
- **默认VLAN**：所有端口默认属于VLAN 1

### 端口类型

| 端口类型 | 说明 | 适用场景 |
|---------|------|---------|
| Access | 仅属于单个VLAN，收发不带Tag的帧 | 连接终端设备（PC/打印机） |
| Trunk | 承载多个VLAN流量，帧带Tag | 交换机互联 |
| Hybrid | 可灵活配置Tag/Untag | 华为/H3C特有，灵活场景 |

### 华为/H3C VLAN配置

```
# 创建VLAN
vlan batch 10 20 30

# Access端口配置
interface GigabitEthernet 0/0/1
 port link-type access
 port default vlan 10

# Trunk端口配置
interface GigabitEthernet 0/0/24
 port link-type trunk
 port trunk allow-pass vlan 10 20 30

# Hybrid端口配置
interface GigabitEthernet 0/0/2
 port link-type hybrid
 port hybrid tagged vlan 10 20
 port hybrid untagged vlan 30
 port hybrid pvid vlan 30
```

### 思科IOS VLAN配置

```
# 创建VLAN
vlan 10
 name Office_VLAN10

# Access端口
interface FastEthernet0/1
 switchport mode access
 switchport access vlan 10

# Trunk端口
interface FastEthernet0/24
 switchport mode trunk
 switchport trunk allowed vlan 10,20,30
```

### 常见报错

- Trunk两端端口模式不一致→跨交换机同VLAN不通
- Access端口接了Trunk对端→VLAN标签丢失
- VLAN未创建就配置端口→配置无效

## 二、STP生成树协议

参考来源：IEEE 802.1D(STP)、802.1w(RSTP)、802.1s(MSTP)

### STP核心作用

解决二层环路、防止广播风暴、避免MAC地址表震荡。

### STP端口状态

| 状态 | 说明 | 转发数据 | 学习MAC |
|------|------|---------|---------|
| Disabled | 端口关闭 | 否 | 否 |
| Blocking | 阻塞状态，仅接收BPDU | 否 | 否 |
| Listening | 侦听BPDU，选举根桥 | 否 | 否 |
| Learning | 学习MAC地址 | 否 | 是 |
| Forwarding | 正常转发 | 是 | 是 |

### STP选举规则

1. **根桥选举**：Bridge ID最小的交换机（优先级+MAC地址，优先级默认32768）
2. **根端口选举**：非根桥到根桥路径开销最小的端口
3. **指定端口选举**：每个网段到根桥开销最小的端口
4. **阻塞端口**：既非根端口也非指定端口的端口被阻塞

### RSTP改进（802.1w）

- 端口状态简化为3种：Discarding/Learning/Forwarding
- 收敛速度从50秒提升到秒级
- 引入边缘端口（Edge Port）概念，连接终端的端口可立即进入转发

### MSTP改进（802.1s）

- 支持多实例，不同VLAN可走不同路径
- 实现负载均衡

### 华为/H3C STP配置

```
# 启用STP
stp enable

# 配置STP模式
stp mode rstp

# 配置根桥（方法一：直接指定）
stp root primary

# 配置根桥（方法二：调整优先级）
stp priority 0

# 配置边缘端口
interface GigabitEthernet 0/0/1
 stp edged-port enable

# 边缘端口必须配套 BPDU 保护（全局使能，对所有边缘端口生效）
stp bpdu-protection
```

### 思科STP配置

```
# 启用RSTP
spanning-tree mode rapid-pvst

# 配置根桥
spanning-tree vlan 10 root primary

# 配置边缘端口
interface FastEthernet0/1
 spanning-tree portfast
 spanning-tree bpduguard enable
```

### 实战提示

- 二层环路是企业内网高频故障，优先检查STP状态
- 接入口启用边缘端口（edged-port/portfast）：避免终端上下线引起的链路翻动触发 TCN 泛洪与 MAC 表频繁刷新
- 边缘端口必须同时配置 BPDU 保护（stp bpdu-protection / bpduguard）：否则边缘端口一旦收到 BPDU 会退化为普通 STP 端口，本身成为环路入口
- 使用`display stp brief`(华为)或`show spanning-tree summary`(思科)快速查看STP状态

## 三、LACP端口聚合

参考来源：IEEE 802.3ad

### 核心概念

- 将多个物理端口捆绑为一个逻辑端口，提升带宽、提供链路冗余
- LACP模式：主动(Active)/被动(Passive)，至少一端为Active才能协商

### 华为/H3C LACP配置

```
# 创建聚合组
interface Eth-Trunk 1
 mode lacp-static

# 添加成员端口
interface GigabitEthernet 0/0/1
 eth-trunk 1
interface GigabitEthernet 0/0/2
 eth-trunk 1

# 配置LACP优先级（指定主动端）
lacp priority 0

# 配置最大活动端口数
interface Eth-Trunk 1
 max active-linknumber 2
```

### 思科LACP配置

```
# 创建Port-Channel
interface range GigabitEthernet0/1-2
 channel-group 1 mode active
 channel-protocol lacp

# 配置LACP优先级
lacp system-priority 1
```

### 注意事项

- 聚合端口速率、双工、VLAN配置必须一致
- 建议先配置Eth-Trunk/Port-Channel，再加入物理端口

## 四、端口安全

### 华为/H3C端口安全配置

```
interface GigabitEthernet 0/0/1
 port-security enable
 port-security max-mac-num 2
 port-security protect-action shutdown
```

### 思科端口安全配置

```
interface FastEthernet0/1
 switchport port-security
 switchport port-security maximum 2
 switchport port-security violation shutdown
 switchport port-security mac-address sticky
```

### 保护动作对比

| 动作 | 华为/H3C | 思科 | 说明 |
|------|---------|------|------|
| 丢弃 | protect | protect | 丢弃违规帧，不告警 |
| 告警 | restrict | restrict | 丢弃违规帧，发送SNMP告警 |
| 关闭 | shutdown | shutdown | 端口关闭，需手动恢复 |

## 五、广播风暴抑制

```
# 华为/H3C
interface GigabitEthernet 0/0/1
 broadcast-suppression 5
 multicast-suppression 5
 unicast-suppression 5

# 思科
interface FastEthernet0/1
 storm-control broadcast level 5.00
 storm-control multicast level 5.00
 storm-control action shutdown

## 六、IPv6 二层与首跳安全

> 首跳安全：针对 IPv6 邻居发现（ND）与地址配置环节的攻击（伪造 RA、伪造 DHCPv6 服务器、伪造邻居）在接入层就近阻断。IPv4 对应机制是 ARP 与 DHCP 的防护；IPv6 因 ND 无认证、自动配置依赖 RA 而更需首跳防护。命令版本基线：华为 VRP V5/V8、H3C Comware V5/V7、思科 IOS/IOS-XE。【实战经验】

### 1. MLD Snooping

【国际标准】RFC 3810

- MLD 是 IPv6 的组播成员管理协议（对应 IPv4 的 IGMP）。MLD Snooping 让交换机侦听 MLD 报文，按需把组播流量只转发到有成员的端口，避免组播泛洪。
- 适用：园区二层组播（视频、镜像部署等）。

三厂商配置（全局）：

华为 VRP V5/V8：
```
mld-snooping enable
```

H3C Comware V5/V7：
```
mld-snooping enable
```

思科 IOS/IOS-XE：
```
ipv6 mld snooping
```

### 2. RA Guard（防伪造 RA）

- 攻击者伪造 RA 可下发假前缀/假网关，使终端配置错误或流量被牵引。RA Guard 只在指定端口（主机口）允许合法 RA、丢弃非法 RA。
- 主机口只应出现 RS/NS/NA，不应出现 RA；路由器口才允许 RA。

思科 IOS/IOS-XE（策略 + 端口挂接）：
```
ipv6 nd raguard policy HOST_ONLY
 device-role host
interface GigabitEthernet0/1
 ipv6 nd raguard attach-policy HOST_ONLY
```

华为 VRP V5/V8、H3C Comware V5/V7：通过 ND Snooping 实现等价防护（见下），端口侧抑制非法 ND/RA 报文；具体端口角色以对应版本手册为准。【厂商规范】

### 3. DHCPv6 Guard（防伪造 DHCPv6 服务器）

- 攻击者在接入侧起伪造 DHCPv6 服务器下发恶意地址/DNS。DHCPv6 Guard 只放行信任口上的服务器应答。

思科 IOS/IOS-XE：
```
ipv6 dhcp guard policy TRUSTED
 match server access-list DHCPV6_SERVERS
interface GigabitEthernet0/1
 ipv6 dhcp guard attach-policy TRUSTED
```

华为 VRP V5/V8、H3C Comware V5/V7：以 DHCPv6 Snooping 的 trust 端口机制实现等价防护（仅信任口可收服务器报文，见下）。【厂商规范】

### 4. DHCPv6 Snooping

【厂商规范】

- 在二层建立"端口—客户端"绑定表，只允许信任口收 DHCPv6 服务器报文，非信任口丢弃服务器类报文，并形成绑定表供 SAVI/ND 检测引用。

华为 VRP V5/V8：
```
dhcpv6 snooping enable
interface GigabitEthernet 0/0/24
 dhcpv6 snooping trust
```

H3C Comware V5/V7：
```
ipv6 dhcp snooping enable
interface GigabitEthernet 1/0/24
 ipv6 dhcp snooping trust
```

思科 IOS/IOS-XE：
```
ipv6 dhcp snooping
interface GigabitEthernet0/24
 ipv6 dhcp snooping trust
```

> 版本提示：DHCPv6 Snooping 在华为 VRP V5 支持有限，完整功能建议 V8；H3C Comware 建议 V7。具体以设备手册为准。【厂商规范】

### 5. ND SAVI（源地址合法性校验）

- SAVI 依据 DHCPv6 Snooping / ND Snooping 建立的绑定表，对入向报文的源地址做合法性校验，丢弃源地址与绑定不一致的报文，防源地址欺骗。【国际标准】RFC 7039
- 与 IPv4 的 IP Source Guard 对应。

华为 VRP V5/V8（VLAN 视图）：
```
vlan 10
 savi enable
```

H3C Comware V5/V7（VLAN 视图）：
```
vlan 10
 ipv6 savi enable
```

思科 IOS/IOS-XE（依赖绑定表）：
```
interface GigabitEthernet0/1
 ipv6 source guard
```

> 提示：SAVI 生效前提是已开启 DHCPv6 Snooping 或 ND Snooping 以生成绑定表；各厂商参数与视图以手册为准。【实战经验】

### 6. ND Snooping 与 ND 表项/老化

【国际标准】RFC 4861

- **ND Snooping**：交换机侦听 NS/NA/RA，建立"地址—MAC—端口"绑定并抑制非法 ND 报文，是 RA Guard/SAVI 的基础数据源。
- **ND 表项状态机**（邻居缓存条目）：INCOMPLETE（请求中）→ REACHABLE（可达）→ STALE（超时未确认）→ DELAY（等待重传）→ PROBE（主动探测）；超时未响应则删除。

华为 VRP V5/V8：
```
vlan 10
 nd snooping enable
display ipv6 neighbors
```

H3C Comware V5/V7：
```
vlan 10
 ipv6 nd snooping enable
display ipv6 neighbors
```

思科 IOS/IOS-XE：
```
show ipv6 neighbors
```

### 7. IPv6 管理面配置要点

- 管理地址：建议使用独立 GUA 或 LLA 作带内/带外管理地址，与业务地址分离，避免业务链路故障影响管理。【实战经验】
- 管理接入：管理 VLAN 与业务 VLAN 分离；SSH 优先于 Telnet；用 ACL 限制可管理的源地址。
- 管理服务：SNMP 用 v3、日志走 syslog、时间用 NTP，均约束在管理面，不在用户侧接口开放管理服务。
- 首跳联动：管理端口不开启 SLAAC/RA 服务，避免被自动配置干扰；对管理 VLAN 关闭 RA 下发或按需抑制。

三厂商关闭接口 RA 下发：

华为 VRP V5/V8：
```
interface GigabitEthernet 0/0/1
 ipv6 nd ra halt
```

H3C Comware V5/V7：
```
interface GigabitEthernet 1/0/1
 ipv6 nd ra halt
```

思科 IOS/IOS-XE：
```
interface GigabitEthernet0/1
 ipv6 nd ra suppress
```
```
