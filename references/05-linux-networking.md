# Linux 网络运维专章

> 【何时加载】由 SKILL.md 条件加载指令指示读取。触发场景：Linux/Windows 主机网络配置、bonding 与交换机聚合对接、MTU/分片问题、tcpdump 抓包排障、主机防火墙放行核对、DHCP/DNS 服务搭建与排障、信创主机（麒麟/统信）网络配置。

## 一、Linux 网络接口管理

来源标注：【厂商规范】（NetworkManager、netplan、Network 脚本配置格式）【实战经验】

### 接口命名规则

- **经典命名**（eth0/eth1）：由内核按驱动探测顺序分配，顺序不稳定，多网卡机器易漂移。
- **可预测命名**（Predictable Network Interface Names）：`systemd` 按固件/拓扑/插槽信息命名，如 `enp3s0`（PCI 槽位）、`ens33`（热插拔槽位）、`enp0s3f0`。同一机器接口名跨重启稳定。
- 排障时先 `ip link` 确认实际接口名，不要凭默认值猜测。

### NetworkManager / nmcli（主流发行版通用）

版本基线：NetworkManager 1.x（Ubuntu 20.04+、RHEL 8+ 默认）。

```bash
nmcli connection show                 # 列出所有连接
nmcli device status                   # 查看设备与连接绑定状态
nmcli connection add type ethernet con-name eth0 ifname eth0 ipv4.method manual \
  ipv4.addresses 192.168.1.10/24 ipv4.gateway 192.168.1.1 ipv4.dns "8.8.8.8 8.8.4.4"
nmcli connection modify eth0 +ipv4.addresses 192.168.2.10/24   # 追加第二个地址
nmcli connection up eth0
nmcli device show eth0                # 查看接口当前生效状态
```

> 关键区分：`connection` 是配置对象（可保存、可切换），`device` 是物理接口状态。配完连接要 `up` 才生效；`ip addr` 直接加地址是临时生效、重启丢失。

### netplan（Ubuntu）

版本基线：Ubuntu 18.04+ 引入，Ubuntu 22.04+ 默认后端为 systemd-networkd；`gateway4`/`gateway6` 关键字已弃用，统一改用 `routes`。

```yaml
# /etc/netplan/01-netcfg.yaml
network:
  version: 2
  ethernets:
    eth0:
      addresses:
        - 192.168.1.10/24
      routes:
        - to: default
          via: 192.168.1.1
      nameservers:
        addresses: [8.8.8.8, 8.8.4.4]
```

应用配置：`netplan apply`；校验语法：`netplan try`（出错自动回滚）。

> 与 nmcli 并存时注意：netplan 生成的配置被 NetworkManager 或 networkd 接管后，直接用 nmcli 改会被 netplan 源文件覆盖，二选一，别混改。

### 传统 ifcfg（RHEL 系）

版本基线：RHEL 8 及更早默认 ifcfg 脚本（`/etc/sysconfig/network-scripts/ifcfg-eth0`）；RHEL 9 起默认改用 NetworkManager keyfile 格式，ifcfg 仅兼容保留。

```
TYPE=Ethernet
BOOTPROTO=static
NAME=eth0
DEVICE=eth0
ONBOOT=yes
IPADDR=192.168.1.10
PREFIX=24
GATEWAY=192.168.1.1
DNS1=8.8.8.8
DNS2=8.8.4.4
```

改完 `nmcli connection reload` 再 `nmcli connection up eth0`；RHEL 8 之前用 `systemctl restart network` 或 `ifup eth0`。

### 三种写法对照速查

| 能力 | nmcli | netplan | ifcfg |
|------|-------|---------|-------|
| 静态地址 | `ipv4.addresses` | `addresses` | `IPADDR`+`PREFIX` |
| 网关 | `ipv4.gateway` | `routes: - to: default via:` | `GATEWAY` |
| DNS | `ipv4.dns` | `nameservers.addresses` | `DNS1`/`DNS2` |
| 开机自启 | `connection.autoconnect yes` | 默认 | `ONBOOT=yes` |
| 适用面 | 各发行版通用 | Ubuntu 系 | RHEL 8 及更早 |

## 二、bonding 与交换机聚合对接

来源标注：【国际标准】（IEEE 802.3ad / 802.1AX）【厂商规范】【实战经验】

### bonding 常用模式语义

Linux bonding 模式由 `mode` 参数指定（`/sys/class/net/bond0/bonding/mode` 或 modprobe 参数）：

| mode | 名称 | 语义 | 交换机侧要求 |
|------|------|------|-------------|
| 0 | balance-rr | 逐包轮询，所有成员同时收发 | 必须配静态聚合（非 LACP），且全部成员进同一聚合组 |
| 1 | active-backup | 主备，仅主链路活动，故障切换 | 可不配聚合；配静态聚合亦可，但同一时刻仅单链路承载 |
| 2 | balance-xor | 按 hash 选路（默认 layer2） | 必须配静态聚合（非 LACP） |
| 4 | 802.3ad | 标准 LACP 动态聚合 | 必须配 LACP（交换机侧 active/主动模式） |
| 5 | balance-tlb | 发送负载均衡、接收主接口 | 交换机不配聚合 |
| 6 | balance-alb | 收发均负载均衡（需改 ARP 处理） | 交换机不配聚合 |

### bonding 与交换机聚合模式对照表

| Linux bonding mode | 华为 VRP V5/V8 | H3C Comware V5/V7 | 思科 IOS/IOS-XE |
|--------------------|----------------|-------------------|-----------------|
| 0 / 2 | Eth-Trunk `mode manual load-balance` | Bridge-Aggregation 静态聚合 | `channel-group N mode on` |
| 4 | Eth-Trunk `mode lacp-static` | Bridge-Aggregation `link-aggregation mode dynamic` | `channel-group N mode active` |
| 1 / 5 / 6 | 单端口接入，不配聚合 | 单端口接入，不配聚合 | 单端口接入，不配聚合 |

> 术语提醒：华为"静态 LACP"≠"手工负载分担"。`lacp-static` 走 LACP 协议协商（对接 Linux mode 4）；`manual load-balance` 不跑 LACP（对接 Linux mode 0/2）。别被"静态"二字带偏。

### xmit_hash_policy 与交换机负载分担算法联动

来源标注：【厂商规范】【实战经验】

Linux 侧出方向选路由 `xmit_hash_policy` 决定（mode 0 除外，mode 0 纯轮询）：

| xmit_hash_policy | 参与 hash 的字段 | 建议交换机侧算法 |
|------------------|------------------|------------------|
| layer2（默认） | 源/目的 MAC | 按源/目的 MAC 负载分担 |
| layer2+3 | MAC + IP | 按源/目的 IP 负载分担 |
| layer3+4 | IP + 四层端口 | 按源/目的 IP 或 L4 端口 |

交换机侧对应命令：

```
# 华为 VRP V5/V8（Eth-Trunk 接口视图）
interface Eth-Trunk1
 mode lacp-static
 load-balance src-dst-ip

# H3C Comware V5/V7（Bridge-Aggregation 接口视图）
interface Bridge-Aggregation1
 link-aggregation mode dynamic
 link-aggregation load-sharing mode source-ip destination-ip

# 思科 IOS/IOS-XE（全局配置模式）
port-channel load-balance src-dst-ip
```

> 联动要点：双向都"各自决定自己的出方向"。Linux 的 hash 只管 Linux 往外发的流，交换机的 hash 只管交换机往 Linux 发的流，二者算法无需逐字段一致，但**字段粒度要能覆盖同一类业务流**。若一端按 MAC、另一端按 IP，而业务流是"两台主机间单一 MAC 对、多 IP 会话"，粒度粗的一端会把所有流压到一条链路，另一端却分散到多条，导致单链路拥塞。

### 常见错配与判读

| 错配 | 现象 | 判读方向 |
|------|------|---------|
| 单端聚合（Linux 配了 bonding、交换机没配） | 流量单链路、交换机日志 MAC 漂移告警、偶发丢包 | 交换机 `display link-aggregation summary`（华为）/ `show etherchannel summary`（思科）看聚合组状态 |
| 反向单端聚合（交换机配了、Linux 没配） | 交换机聚合口反复 up/down | Linux 侧看 `dmesg` 是否有链路震荡 |
| mode 4 对接 `mode on`（思科） | LACP 协商失败，聚合不 up | 思科 `show etherchannel detail` 看协议状态为 independent |
| hash 粒度不匹配 | 带宽不均衡、单链路打满 | 对比两端 hash 字段，调整 xmit_hash_policy 或交换机 load-balance |
| 成员速率/双工不一致 | 聚合成立但转发异常 | 成员口参数必须一致，`ethtool` 逐口核对 |

验证命令（华为 VRP V5/V8）：

```
display eth-trunk 1          # 聚合组状态与成员
display link-aggregation verbose
```

## 三、ethtool：速率 / 双工 / offload 检查

来源标注：【厂商规范】【实战经验】

版本基线：ethtool 5.x 及以上（主流发行版仓库版本）。

```bash
ethtool eth0                       # 链路状态、速率、双工
ethtool -k eth0 | grep -E 'gro|gso|tso|lro'    # 查看 offload 开关
ethtool -S eth0                    # 网卡统计计数器（丢包/错误）
```

### 速率 / 双工

- `Speed`、`Duplex` 字段：确认协商结果。半双工（Half）通常是老设备或错配，伴随碰撞计数增长。
- 光模块场景先看 `ethtool -m eth0`（模块诊断）确认收发光功率是否在门限内。

### offload 卸载特性

| 特性 | 全称 | 作用 | 对抓包的影响 |
|------|------|------|-------------|
| TSO | TCP Segmentation Offload | 发送端把大段 TCP 交给网卡分段 | 抓包可能看不到网卡层分包后的真实小包 |
| GSO | Generic Segmentation Offload | 软件层分段，比 TSO 更通用 | 类似 TSO，但发生在协议栈 |
| GRO | Generic Receive Offload | 接收端把连续小包合并成大包上交 | 本机抓到的入方向包可能比网线 MTU 大 |
| LRO | Large Receive Offload | 网卡硬件层接收合并 | 抓包看到"超 MTU 巨型包"，且破坏某些协议（如转发） |

排障时 `ethtool -k eth0` 逐项核对，必要时临时关闭见下一节。

## 四、tcpdump 卸载特性陷阱

来源标注：【实战经验】【厂商规范】

### 为什么抓到的包"看起来不对"

1. **校验和字段异常**：本机发送方向若启用 `tx checksum offload`，tcpdump 在协议栈出口抓包时，网卡还没计算校验和，抓到的 TCP/UDP checksum 是 0 或中间值，Wireshark 会标记 `checksum incorrect`（发送方向）。这是正常现象，不是链路损坏。
2. **看到超 MTU 的巨型包**：接收方向启用 GRO/LRO 时，网卡把多个小包合并成一个大包再上交协议栈，本机抓包看到的是合并后的大包，其长度可能超过物理接口 MTU。
3. **看不到网卡层分包后的真实小包**：发送方向启用 TSO 时，分段发生在网卡，tcpdump 抓到的可能是未分段的大包。

### 排障时的处理

- **抓完整包**：`tcpdump -i eth0 -s0 -w file.pcap`（`-s0` 抓全长度，默认 snaplen 可能截断）。
- **临时关闭 offload 后再抓**（复现方向问题、排除卸载干扰）：

```bash
ethtool -K eth0 gro off gso off tso off lro off
ethtool -K eth0 rx off tx off          # 关闭收发校验和卸载
# 排查结束后恢复
ethtool -K eth0 gro on gso on tso on rx on tx on
```

- **判读原则**：校验和错误只在"发送方向 + 本机抓包"出现时才可忽略；若在**链路上/对端**抓到的包仍校验和错误，才是真丢包/真损坏。

> 生产环境临时关 offload 会短暂增加 CPU 开销、影响吞吐，仅在复现窗口内操作，抓完立即恢复。

## 五、MTU 与分片

来源标注：【国际标准】（RFC 1191 PMTUD）【实战经验】

### 网卡 MTU vs 路由 MTU

- **网卡 MTU**：`ip link set dev eth0 mtu 9000`（L3 接口 MTU，不含二层头）。
- **路由 MTU**：`ip route change 10.0.0.0/24 via 192.168.1.1 mtu 1400`，仅对该路由生效，可与接口 MTU 不同。
- 接口 MTU 决定本接口发出的最大包；路由 MTU 决定走该路由时的分片门限。两者不一致时，以更小者为准触发分片。

### PMTUD 与黑洞

- TCP 靠路径 MTU 发现（PMTUD）探测最小 MTU：依赖中间设备回 ICMP「需要分片」（type 3 code 4）。若防火墙/安全策略丢弃 ICMP，PMTUD 失效，出现"小包通、大包卡死"的黑洞现象。
- 判读特征：`ping -M do -s 1472` 成功、再大就超时；`traceroute` 到某跳后中断。

### 隧道 / overlay 场景的 MTU 坑

| 场景 | 额外头部 | 建议内层 MTU（以 1500 物理 MTU 为例） |
|------|---------|----------------------------------------|
| GRE | 24 字节（IP+GRE） | 1476 |
| VXLAN | 50 字节（外层 IP+UDP+VXLAN） | 1450 |
| IPsec（隧道模式） | 视算法约 40~70+ 字节 | 按实际封装计算并留余量 |

- 处理方式：隧道内层接口降 MTU，或对 TCP 做 MSS 钳制（`iptables/nftables` 的 `tcp mss clamp` / 隧道接口 `ip tcp adjust-mss`）。
- 交换机/路由器侧 MTU 需同步支持（华为 VRP V5/V8：接口视图 `mtu 1500`；思科 IOS/IOS-XE：`mtu 1500` 或 `ip mtu 1400`）。

## 六、主机防火墙：firewalld / nftables

来源标注：【厂商规范】【实战经验】

### firewalld

版本基线：RHEL 8+/CentOS Stream、多数 RHEL 系默认；`firewall-cmd` 运行时配置，`--permanent` 才持久化。

```bash
firewall-cmd --list-all                         # 当前 zone 规则总览（排障第一看）
firewall-cmd --get-active-zones                 # 接口落在哪个 zone
firewall-cmd --add-service=http --permanent     # 按服务放行
firewall-cmd --add-port=51820/udp --permanent   # 按端口放行
firewall-cmd --runtime-to-permanent             # 运行时规则转持久
firewall-cmd --reload
```

### nftables

版本基线：内核 nf_tables；Ubuntu 22.04+ 与 RHEL 9 默认以 nftables 作为后端（`iptables-nft` 兼容层）。

```bash
nft list ruleset          # 完整规则集
nft list tables
nft add table inet filter
nft add chain inet filter input '{ type filter hook input priority 0; policy drop; }'
nft add rule inet filter input ct state established,related accept
```

### 排障放行核对清单

1. 服务本机可访问、跨机不可达 → 先怀疑主机防火墙。
2. `firewall-cmd --list-all` / `nft list ruleset` 核对目的端口是否放行。
3. 核对 ICMP 是否被拦——**拦截 ICMP 会连带破坏 PMTUD**（见上节），ping 不通不等于端口不通。
4. 核对连接跟踪（conntrack）：NAT/状态型规则下 `established,related` 必须放行回程。
5. 确认接口归属 zone 正确（`--get-active-zones`），zone 规则与接口错配是高频坑。

## 七、BIND 安全示例（修正版）

来源标注：【厂商规范】【实战经验】

版本基线：BIND 9.x。

```
# /etc/bind/named.conf.options
acl "internal-net" { 192.168.1.0/24; localhost; };

options {
    directory "/var/cache/bind";
    forwarders { 223.5.5.5; 223.6.6.6; };
    // 限定查询来源 + 限定递归来源，双保险
    allow-query { localhost; internal-net; };
    allow-recursion { localhost; internal-net; };
    recursion yes;
};
```

> 安全要点：`allow-query { any; }` + `recursion yes` 构成开放递归解析器，可被恶意方用作 DNS 放大/反射攻击源。内网部署必须同时限定 `allow-query` 与 `allow-recursion`（来源 = 本机 + 内网网段），仅对授权网段开放递归。`forwarders` 指向可信上游。

## 八、DHCP / DNS 服务精编

来源标注：【厂商规范】【实战经验】

### dnsmasq（轻量 DHCP+DNS，一体部署）

版本基线：dnsmasq 2.x。

```
# /etc/dnsmasq.conf
interface=eth0
bind-interfaces
dhcp-range=192.168.1.100,192.168.1.200,255.255.255.0,12h
dhcp-option=3,192.168.1.1       # 网关
dhcp-option=6,8.8.8.8,8.8.4.4   # DNS
```

### 常见故障速查

| 故障现象 | 排查方向 |
|---------|---------|
| 终端拿不到地址 | DHCP 服务状态、地址池耗尽、防火墙拦截 UDP 67/68、中继/VLAN 配置错误 |
| 拿到错误地址 | 网段内存在非法 DHCP 服务器、VLAN/网段划分错误 |
| IP 冲突 | 静态 IP 与 DHCP 地址池重叠，或租约表异常 |
| 域名解析失败 | DNS 服务状态、forwarders 配置、上游连通性 |
| 解析缓慢 | 递归超时、缓存未命中、上游 DNS 延迟 |
| 解析结果错误 | 记录配置错误、缓存污染 |

### DNS 记录类型速查

| 类型 | 说明 | 示例 |
|------|------|------|
| A | 域名→IPv4 | www.example.com → 192.168.1.10 |
| AAAA | 域名→IPv6 | www.example.com → 2001:db8::1 |
| CNAME | 域名别名 | blog.example.com → www.example.com |
| MX | 邮件交换 | example.com → mail.example.com |
| NS | 名称服务器 | example.com → ns1.example.com |
| PTR | IP→域名（反向解析） | 10.1.168.192.in-addr.arpa → www.example.com |
| SRV | 服务定位 | _ldap._tcp.example.com |

## 九、信创注记：麒麟 V10 / 统信 UOS 网络配置

来源标注：【厂商规范】【实战经验】

麒麟 V10 与统信 UOS 均以 NetworkManager + nmcli 为主要网络管理手段，与主流发行版（RHEL/Debian 系）的主要差异在配置落盘位置与兼容层，命令层面 `nmcli`/`ip` 用法一致。

| 项目 | 麒麟 V10 | 统信 UOS | 主流对照 |
|------|---------|---------|---------|
| 默认管理组件 | NetworkManager + nmcli | NetworkManager + nmcli | 同 |
| 配置落盘 | 兼容 `/etc/sysconfig/network-scripts/ifcfg-*`（服务器版） | `/etc/NetworkManager/system-connections/`（keyfile 格式） | RHEL 9 已默认 keyfile |
| netplan | 不默认启用 | 不默认启用 | Ubuntu 专用 |
| 应用方式 | `nmcli connection up` / `systemctl restart NetworkManager` | 同 | 同 |
| 排障命令 | `nmcli device status`、`ip addr` | 同 | 同 |

> 注记要点：信创主机联调时优先用 `nmcli` 而非直接改 ifcfg/keyfile 文件，避免格式差异踩坑；bonding、ethtool、tcpdump、firewalld/nftables 等工具在该环境下同样可用，本文各节内容可直接复用。差异集中在"配置文件的存放路径与格式"，命令与排障思路一致。

## 十、Windows 联调视角

来源标注：【厂商规范】【实战经验】

### 命令对照

| 任务 | Windows | Linux 对照 |
|------|---------|-----------|
| 查看地址/接口 | `ipconfig /all` | `ip addr show` |
| 释放/续租 DHCP | `ipconfig /release`、`ipconfig /renew` | `dhclient -r`、`dhclient` |
| 清 DNS 缓存 | `ipconfig /flushdns` | `resolvectl flush-caches`（systemd-resolved） |
| 接口详情 | `netsh interface ipv4 show config` | `nmcli device show eth0` |
| 路由表 | `route print` | `ip route show` |
| 连通性 | `ping`、`tracert` | `ping`、`traceroute` |

### 防火墙对照

```powershell
# 查看规则
Get-NetFirewallRule -Direction Inbound | Where Enabled -eq True
# 放行端口
New-NetFirewallRule -DisplayName "Allow_HTTP" -Direction Inbound -Protocol TCP -LocalPort 80 -Action Allow
# 放行 ICMP（影响 PMTUD/Ping 判读）
New-NetFirewallRule -DisplayName "Allow_ICMPv4" -Protocol ICMPv4 -IcmpType 8,3 -Action Allow
```

> 联调对照要点：Windows 侧 `ipconfig /all` 看"默认网关"与"DNS 服务器"是否与规划一致；`netsh interface ipv4 show config` 看接口索引与地址；防火墙放行逻辑与 Linux 一样遵循"最小开放"，且同样要留意 ICMP 被拦导致的 PMTUD 黑洞（Windows 默认防火墙可能不回"需要分片"）。
