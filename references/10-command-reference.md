# 三厂商命令速查对照表

> 【何时加载】由 SKILL.md 条件加载指令指示读取。触发场景：三厂商命令对照查询、配置命令核对、版本差异确认。命令输出必须带厂商与版本基线。

参考来源：华为VRP官方命令参考、H3C Comware官方命令参考、思科IOS命令参考

---

## 一、系统基础命令

| 功能 | 华为VRP | H3C Comware | 思科IOS |
|------|---------|------------|---------|
| 进入系统视图 | system-view | system-view | configure terminal |
| 退出当前视图 | quit | quit | exit |
| 查看当前配置 | display current-configuration | display current-configuration | show running-config |
| 保存配置 | save | save | write memory |
| 查看版本信息 | display version | display version | show version |
| 查看时钟 | display clock | display clock | show clock |
| 设置主机名 | sysname SW1 | sysname SW1 | hostname SW1 |

## 二、接口配置命令

| 功能 | 华为VRP | H3C Comware | 思科IOS |
|------|---------|------------|---------|
| 进入接口 | interface GigabitEthernet 0/0/1 | interface GigabitEthernet 1/0/1 | interface G0/1 |
| 配置IP地址 | ip address 192.168.1.1 24 | ip address 192.168.1.1 24 | ip address 192.168.1.1 255.255.255.0 |
| 启用接口 | undo shutdown | undo shutdown | no shutdown |
| 关闭接口 | shutdown | shutdown | shutdown |
| 查看接口状态 | display interface brief | display interface brief | show ip interface brief |
| 查看接口详情 | display interface GigabitEthernet 0/0/1 | display interface GigabitEthernet 1/0/1 | show interface G0/1 |
| 配置接口描述 | description To-Core-SW | description To-Core-SW | description To-Core-SW |

## 三、VLAN配置命令

| 功能 | 华为VRP | H3C Comware | 思科IOS |
|------|---------|------------|---------|
| 创建VLAN | vlan 10 | vlan 10 | vlan 10 |
| 批量创建VLAN | vlan batch 10 20 30 | vlan 10 20 30 | vlan 10,20,30 |
| VLAN命名 | name Office | name Office | name Office |
| 删除VLAN | undo vlan 10 | undo vlan 10 | no vlan 10 |
| 查看VLAN | display vlan | display vlan | show vlan |
| Access端口 | port link-type access + port default vlan 10 | port link-type access + port access vlan 10 | switchport mode access + switchport access vlan 10 |
| Trunk端口 | port link-type trunk + port trunk allow-pass vlan 10 20 | port link-type trunk + port trunk permit vlan 10 20 | switchport mode trunk + switchport trunk allowed vlan 10,20 |
| Trunk允许所有VLAN | port trunk allow-pass vlan all | port trunk permit vlan all | switchport trunk allowed vlan all |

## 四、STP配置命令

| 功能 | 华为VRP | H3C Comware | 思科IOS |
|------|---------|------------|---------|
| 启用STP | stp enable | stp enable | spanning-tree vlan 10 |
| 配置STP模式 | stp mode rstp | stp mode rstp | spanning-tree mode rapid-pvst |
| 配置根桥 | stp root primary | stp root primary | spanning-tree vlan 10 root primary |
| 配置优先级 | stp priority 0 | stp priority 0 | spanning-tree vlan 10 priority 0 |
| 配置边缘端口 | stp edged-port enable | stp edged-port | spanning-tree portfast |
| 查看STP状态 | display stp brief | display stp brief | show spanning-tree summary |
| 查看STP端口 | display stp interface GE0/0/1 | display stp interface GE1/0/1 | show spanning-tree interface G0/1 |

## 五、链路聚合命令

| 功能 | 华为VRP | H3C Comware | 思科IOS |
|------|---------|------------|---------|
| 创建聚合接口 | interface Eth-Trunk 1 | interface Bridge-Aggregation 1 | interface Port-Channel 1 |
| 配置LACP模式 | mode lacp-static | link-aggregation mode dynamic | channel-protocol lacp + channel-group 1 mode active |
| 添加成员端口 | eth-trunk 1 | port link-aggregation group 1 | channel-group 1 mode active |
| 查看聚合状态 | display eth-trunk 1 | display link-aggregation summary | show etherchannel summary |

## 六、路由配置命令

| 功能 | 华为VRP | H3C Comware | 思科IOS |
|------|---------|------------|---------|
| 静态路由 | ip route-static 192.168.2.0 24 192.168.1.2 | ip route-static 192.168.2.0 24 192.168.1.2 | ip route 192.168.2.0 255.255.255.0 192.168.1.2 |
| 默认路由 | ip route-static 0.0.0.0 0.0.0.0 192.168.1.2 | ip route-static 0.0.0.0 0.0.0.0 192.168.1.2 | ip route 0.0.0.0 0.0.0.0 192.168.1.2 |
| 查看路由表 | display ip routing-table | display ip routing-table | show ip route |
| 查看OSPF邻居 | display ospf peer brief | display ospf peer | show ip ospf neighbor |
| 查看BGP邻居 | display bgp peer | display bgp peer | show ip bgp summary |
| 查看BGP路由 | display bgp routing-table | display bgp routing-table | show ip bgp |

## 七、OSPF配置命令

| 功能 | 华为VRP | H3C Comware | 思科IOS |
|------|---------|------------|---------|
| 启用OSPF | ospf 1 router-id 1.1.1.1 | ospf 1 router-id 1.1.1.1 | router ospf 1 |
| 宣告网段 | network 192.168.1.0 0.0.0.255 | network 192.168.1.0 0.0.0.255 | network 192.168.1.0 0.0.0.255 area 0 |
| 配置区域 | area 0 | area 0 | area 0 |
| 配置Stub区域 | stub | stub | area 1 stub |
| 配置NSSA | nssa | nssa | area 1 nssa |
| 配置开销 | ospf cost 10 | ospf cost 10 | ip ospf cost 10 |

## 八、BGP配置命令

| 功能 | 华为VRP | H3C Comware | 思科IOS |
|------|---------|------------|---------|
| 启用BGP | bgp 65001 | bgp 65001 | router bgp 65001 |
| 配置邻居 | peer 10.1.1.2 as-number 65002 | peer 10.1.1.2 as-number 65002 | neighbor 10.1.1.2 remote-as 65002 |
| 宣告网段 | network 192.168.1.0 255.255.255.0 | network 192.168.1.0 24 | network 192.168.1.0 mask 255.255.255.0 |
| 配置更新源 | peer 10.1.1.2 connect-interface LoopBack0 | peer 10.1.1.2 connect-interface LoopBack0 | neighbor 10.1.1.2 update-source Loopback0 |
| EBGP多跳 | peer 10.1.1.2 ebgp-max-hop 2 | peer 10.1.1.2 ebgp-max-hop 2 | neighbor 10.1.1.2 ebgp-multihop 2 |

## 九、安全配置命令

| 功能 | 华为VRP | H3C Comware | 思科IOS |
|------|---------|------------|---------|
| 创建ACL | acl number 3000 | acl number 3000 | ip access-list extended ACL_NAME |
| 允许规则 | rule permit tcp source 192.168.1.0 0.0.0.255 | rule permit tcp source 192.168.1.0 0.0.0.255 | permit tcp 192.168.1.0 0.0.0.255 |
| 拒绝规则 | rule deny ip source any | rule deny ip source any | deny ip any any |
| 应用ACL(入) | traffic-filter inbound acl 3000 | packet-filter 3000 inbound | ip access-group ACL_NAME in |
| 应用ACL(出) | traffic-filter outbound acl 3000 | packet-filter 3000 outbound | ip access-group ACL_NAME out |
| 查看ACL | display acl 3000 | display acl 3000 | show access-lists |

## 十、NAT配置命令

| 功能 | 华为VRP | H3C Comware | 思科IOS |
|------|---------|------------|---------|
| NAT地址组 | nat address-group 1 202.1.1.10 202.1.1.20 | nat address-group 1 202.1.1.10 202.1.1.20 | ip nat pool POOL1 202.1.1.10 202.1.1.20 netmask 255.255.255.0 |
| 动态NAT | nat outbound 2000 address-group 1 | nat outbound 2000 address-group 1 | ip nat inside source list 1 pool POOL1 overload |
| 静态NAT | nat server protocol tcp global 202.1.1.10 80 inside 192.168.1.10 80 | nat server protocol tcp global 202.1.1.10 80 inside 192.168.1.10 80 | ip nat inside source static tcp 192.168.1.10 80 202.1.1.10 80 |
| NAT内部接口 | - | - | ip nat inside |
| NAT外部接口 | - | - | ip nat outside |

## 十一、VRRP配置命令

| 功能 | 华为VRP | H3C Comware | 思科IOS |
|------|---------|------------|---------|
| 配置VRRP | vrrp vrid 10 virtual-ip 192.168.10.1 | vrrp vrid 10 virtual-ip 192.168.10.1 | standby 10 ip 192.168.10.1 |
| 配置优先级 | vrrp vrid 10 priority 120 | vrrp vrid 10 priority 120 | standby 10 priority 120 |
| 配置抢占 | vrrp vrid 10 preempt-mode timer delay 20 | vrrp vrid 10 preempt-mode timer delay 20 | standby 10 preempt |
| 查看VRRP | display vrrp brief | display vrrp brief | show standby brief |

## 十二、诊断命令

| 功能 | 华为VRP | H3C Comware | 思科IOS |
|------|---------|------------|---------|
| Ping | ping 192.168.1.1 | ping 192.168.1.1 | ping 192.168.1.1 |
| Traceroute | tracert 192.168.1.1 | tracert 192.168.1.1 | traceroute 192.168.1.1 |
| 查看ARP表 | display arp | display arp | show arp |
| 查看MAC表 | display mac-address | display mac-address | show mac address-table |
| 查看CPU | display cpu-usage | display cpu-usage | show processes cpu |
| 查看内存 | display memory-usage | display memory-usage | show processes memory |
| 查看日志 | display logbuffer | display logbuffer | show logging |
| 查看告警 | display alarm active | display alarm active | - |
| 抓包 | capture-packet interface GigabitEthernet 0/0/1 | capture-packet interface GigabitEthernet 1/0/1 | (需配置SPAN) |
| Telnet测试 | - | - | telnet 192.168.1.1 80 |

> 平台相关命令单独标注：思科 IOS 没有通用 `show alarms` 命令，硬件告警用 `show environment`，日志告警用 `show logging`。

## 十三、设备管理命令

| 功能 | 华为VRP | H3C Comware | 思科IOS |
|------|---------|------------|---------|
| 配置SSH | stelnet server enable | ssh server enable | ip domain-name + crypto key generate rsa |
| 配置用户 | local-user admin password cipher XXX | local-user admin password cipher XXX | username admin secret XXX |
| 配置用户权限 | local-user admin privilege level 15 | local-user admin authorization-attribute level 3 | username admin privilege 15 |
| 配置VTY | user-interface vty 0 4 | user-interface vty 0 4 | line vty 0 4 |
| 配置认证模式 | authentication-mode aaa | authentication-mode scheme | login local |

## 十四、命令约定与版本差异

**接口缩写约定**：本表统一使用完整接口名（`GigabitEthernet 0/0/1`）作为命令输入；GE/Gi/Eth 等缩写仅用于口头交流与笔记，不作为标准命令写法。

**静态路由优先级口径（不可混用）**：
- 华为 VRP / H3C Comware：preference，值越小越优先，静态默认 60
- 思科 IOS：Administrative Distance（AD），值越小越优先，静态默认 1

**BGP IPv4 单播地址族必须性（VRP 代际差异）**：
- VRP V5：BGP 视图默认处于 IPv4 单播地址族，可直接配置 network/peer
- VRP V8：需显式进入 `ipv4-family unicast` 视图后再配置（以设备实际版本为准）
- Comware V7：需进入 `address-family ipv4 unicast` 并执行 `peer x enable`

**H3C 用户权限语法代际（Comware 差异）**：
- Comware V5：`local-user admin authorization-attribute level 3`
- Comware V7：`local-user admin authorization-attribute user-role network-admin`

## 十五、IPv6 命令表

| 功能 | 华为VRP V5/V8 | H3C Comware V5/V7 | 思科IOS/IOS-XE |
|------|---------|------------|---------|
| 全局使能IPv6 | ipv6 | ipv6 | ipv6 unicast-routing |
| 接口配置IPv6地址 | ipv6 address 2001:db8::1 64 | ipv6 address 2001:db8::1/64 | ipv6 address 2001:db8::1/64 |
| IPv6静态路由 | ipv6 route-static 2001:db8:2:: 64 2001:db8:1::2 | ipv6 route-static 2001:db8:2:: 64 2001:db8:1::2 | ipv6 route 2001:db8:2::/64 2001:db8:1::2 |
| 查看IPv6路由表 | display ipv6 routing-table | display ipv6 routing-table | show ipv6 route |
| OSPFv3进程 | ospfv3 1 | ospfv3 1 | ipv6 router ospf 1 |
| OSPFv3接口使能 | ospfv3 1 area 0（接口视图） | ospfv3 1 area 0（接口视图） | ipv6 ospf 1 area 0（接口视图） |
| BGP IPv6地址族 | ipv6-family unicast | ipv6-family unicast | address-family ipv6 unicast |
| BGP IPv6邻居 | peer 2001:db8::2 as-number 65002 | peer 2001:db8::2 as-number 65002 | neighbor 2001:db8::2 remote-as 65002 |
| BGP IPv6邻居使能 | peer 2001:db8::2 enable | peer 2001:db8::2 enable | neighbor 2001:db8::2 activate |
| ACL6创建 | acl ipv6 number 3000 | acl ipv6 number 3000 | ipv6 access-list ACL6 |
| ACL6规则 | rule permit ipv6 source 2001:db8::/64 any | rule permit ipv6 source 2001:db8::/64 any | permit ipv6 2001:db8::/64 any |
| 邻居发现表(ND) | display ipv6 neighbors | display ipv6 neighbors | show ipv6 neighbors |
| IPv6接口信息 | display ipv6 interface | display ipv6 interface | show ipv6 interface |

**IPv6 版本差异说明**：
- 华为 VRP V5：全局需先 `ipv6` 使能；VRP V8：默认使能，接口直接配地址（`2001:db8::1/64` 斜杠写法 V8 支持，V5 以空格形式 `2001:db8::1 64` 为主）。
- H3C Comware V5/V7：全局 `ipv6` 使能，接口地址用斜杠写法。
- 思科 IOS/IOS-XE：需全局 `ipv6 unicast-routing` 开启后接口方可转发。
- OSPFv3 接口使能写法：华为/H3C 在接口视图 `ospfv3 <pid> area <area-id>`；思科在接口视图 `ipv6 ospf <pid> area <area-id>`。

> 来源：【厂商规范】三厂商 IPv6 官方命令参考；命令口径以设备实际版本为准。

## 十六、配置基线（三厂商要点命令）

> 精编自通用路由交换配置规范，覆盖命名/端口描述、系统、二层、路由、MPLS、QoS、安全加固、网管等类别。仅收录网络工程相关项，命令带厂商与版本标注。

### 1. 设备命名与端口描述

| 项目 | 华为VRP V5/V8 | H3C Comware V5/V7 | 思科IOS/IOS-XE |
|---|---|---|---|
| 设备名 | sysname \<name\> | sysname \<name\> | hostname \<name\> |
| 登录提示 | header login \<text\> | header login \<text\> | banner login \<text\> |
| 端口描述 | description \<text\> | description \<text\> | description \<text\> |

命名分段约定（三厂商通用）：区域标识-机房位置-网络层级-网元功能-序号-厂商型号。
- 网络层级：CR 核心 / DS 汇聚 / AS 接入边缘
- 网元功能简写：BG 边界网关、RR 路由反射器、BRAS 宽带接入服务器、RT 路由器、SR 业务路由器、SW 汇聚交换机、ASW 接入交换机、FW 防火墙
- 端口描述：上行/平行/下行（uT/pT/dT）+ 对端设备 + 带宽 + 对端端口；空闲端口统一 `no-use` 并 `shutdown`

### 2. 系统基本配置

```text
# 华为 VRP V5/V8 / H3C Comware V5/V7 —— NTP
ntp-service enable
ntp-service unicast-server <NTP-SERVER-IP>

# 思科 IOS/IOS-XE —— NTP
ntp server <NTP-SERVER-IP>
```

```text
# 华为 VRP V5/V8 —— SSH + 本地用户
stelnet server enable
local-user <user> password irreversible-cipher <pwd>
local-user <user> service-type ssh
ssh user <user> authentication-type password

# H3C Comware V5/V7 —— SSH + 本地用户
ssh server enable
local-user <user> password irreversible-cipher <pwd>
local-user <user> service-type ssh
ssh user <user> authentication-type password

# 思科 IOS/IOS-XE —— SSH
ip ssh version 2
username <user> privilege 15 secret <pwd>
line vty 0 4
 transport input ssh
 login local
```

### 3. 端口与二层

| 项目 | 华为VRP V5/V8 | H3C Comware V5/V7 | 思科IOS/IOS-XE |
|---|---|---|---|
| Loopback | interface LoopBack0 + ip address \<ip\> 255.255.255.255 | interface LoopBack0 + ip address \<ip\> 255.255.255.255 | interface Loopback0 + ip address \<ip\> 255.255.255.255 |
| MTU | mtu \<bytes\> | mtu \<bytes\> | mtu \<bytes\> |
| 链路聚合 | interface Eth-Trunk\<N\> | interface Bridge-Aggregation\<N\> | interface Port-Channel\<N\> |
| STP模式 | stp mode rstp\|mstp | stp mode rstp\|mstp | spanning-tree mode rapid-pvst\|mst |
| 边缘端口+保护 | stp edged-port enable + stp bpdu-protection | stp edged-port + stp bpdu-protection | spanning-tree portfast + spanning-tree portfast bpduguard |
| 端口镜像 | observe-port / port-mirroring | mirroring-group | monitor session |

### 4. 路由协议

| 项目 | 华为VRP V5/V8 | H3C Comware V5/V7 | 思科IOS/IOS-XE |
|---|---|---|---|
| 静态路由 | ip route-static \<net\> \<mask\> \<next-hop\> | ip route-static \<net\> \<mask\> \<next-hop\> | ip route \<net\> \<mask\> \<next-hop\> |
| OSPF | ospf \<pid\> router-id \<rid\> | ospf \<pid\> router-id \<rid\> | router ospf \<pid\> + router-id \<rid\> |
| IS-IS | isis \<pid\> | isis \<pid\> | router isis |
| BGP | bgp \<asn\> | bgp \<asn\> | router bgp \<asn\> |
| 前缀过滤 | ip ip-prefix \<name\> | ip ip-prefix \<name\> | ip prefix-list \<name\> |
| 路由策略 | route-policy \<name\> | route-policy \<name\> | route-map \<name\> |

> IGP 承载 Loopback 与直连网段；BGP 用于域间/骨干路由，经 route-policy/route-map 控制通告与属性。

### 5. MPLS

| 项目 | 华为VRP V5/V8 / H3C Comware V5/V7 | 思科IOS/IOS-XE |
|---|---|---|
| 全局LSR-ID | mpls lsr-id \<ip\> | mpls ldp router-id \<ip\> |
| 使能LDP | mpls + mpls ldp | mpls ip + mpls label protocol ldp |
| L3VPN | VRF 隔离 + BGP VPNv4 + RT/RD 规划 | 同 |

### 6. 冗余网关（VRRP/HSRP）

| 项目 | 华为VRP V5/V8 | H3C Comware V5/V7 | 思科IOS/IOS-XE |
|---|---|---|---|
| VRRP | vrrp vrid \<id\> virtual-ip \<ip\> | vrrp vrid \<id\> virtual-ip \<ip\> | vrrp \<id\> ip \<ip\> |
| HSRP | - | - | standby \<id\> ip \<ip\> |

### 7. QoS

| 项目 | 华为VRP V5/V8 / H3C Comware V5/V7 | 思科IOS/IOS-XE |
|---|---|---|
| 限速 | qos car / qos lr | police / shape |
| 队列调度 | PQ / WRR / WFQ / CBWFQ / LLQ | 同 |

### 8. 安全加固（要点）

- 关闭未用端口（统一描述 `no-use` 并 `shutdown`）；
- SSH 替代 Telnet，禁用明文管理协议；
- AAA 分级认证；关闭 AUX 与未用 VTY（华为 `undo aux 0`，思科 `line aux 0` + `no exec`）；
- ACL 限制管理面源地址；
- 登录失败锁定与告警。

### 9. 网络质量监测（NQA/SLA）

| 项目 | 华为VRP V5/V8 / H3C Comware V5/V7 | 思科IOS/IOS-XE |
|---|---|---|
| 探测 | nqa test-instance \<admin\> \<tag\> | ip sla \<num\> + track \<num\> |

### 10. 网管配置

| 项目 | 华为VRP V5/V8 / H3C Comware V5/V7 | 思科IOS/IOS-XE |
|---|---|---|
| SNMPv3 | snmp-agent（USM 用户认证+加密） | snmp-server（SNMPv3 用户） |
| 日志上送 | info-center loghost \<ip\> | logging host \<ip\> |

> 来源：【厂商规范】【实战经验】；未收录无出处参数。
