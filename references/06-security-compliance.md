# 网络安全与合规

> 【何时加载】由 SKILL.md 条件加载指令指示读取。触发场景：ACL/防火墙/NAT/VPN/AAA 配置与基线核查，等保 2.0 与密码应用（密评）合规检查点，安全策略设计、影子规则清理、零信任落地规划，IPv6 安全对等配置。

---

## 06A 安全基线配置

来源：【国际标准】【厂商规范】【官方教材】【实战经验】

### 一、ACL 访问控制列表

#### 1. 三厂商编号体系

| 类型 | 华为 VRP V5/V8 | H3C Comware V5/V7 | 思科 IOS/IOS-XE | 过滤粒度 |
|------|----------------|-------------------|-----------------|----------|
| 基本/标准 ACL | 2000-2999 | 2000-2999 | 1-99、1300-1999 | 仅源 IP |
| 高级/扩展 ACL | 3000-3999 | 3000-3999 | 100-199、2000-2699 | 五元组（源/目的 IP、源/目的端口、协议） |
| 二层 ACL | 4000-4999 | 4000-4999 | 700-799（MAC ACL） | MAC 地址 |
| 用户自定义 ACL | 5000-5999 | 5000-5999 | 命名 ACL | 混合编号规则 |

> 华为/H3C 的"基本/高级"对应思科的"标准/扩展"；华为/H3C 编号区间一致，思科另有扩展编号段（1300-1999、2000-2699）。

#### 2. rule 步长（step）

- 华为 VRP V5/V8、H3C Comware V5/V7：编号 ACL 视图下 `rule` 默认步长为 5，可用 `step` 参数调整。步长的作用是预留编号间隙，便于在既有规则之间插入新规则而不打乱匹配顺序。
- 思科 IOS/IOS-XE：命名 ACL 使用 `sequence` 序号（默认增量 10），`ip access-list` 视图下可显式指定序号。

#### 3. 部署位置原则（高级靠源、基本靠目的）

- 高级 ACL（可精确到五元组）尽量**靠近源**部署，尽早丢弃非法流量，减少跨网带宽占用；
- 基本 ACL（只能按源 IP 过滤）尽量**靠近目的**部署，避免在源头就误伤非目标流量。

#### 4. 通配符掩码（反掩码）辨析与换算

- 通配符掩码（反掩码）：`0` 表示该位必须匹配，`1` 表示忽略该位；换算口诀：`反掩码 = 255.255.255.255 - 掩码`（逐字节相减）。
- 通配符可以**非连续**（如 `0.0.3.255`），用于"精确匹配某些位、忽略另一些位"的灵活场景；子网掩码必须**连续**。两者不可想当然互转——`0.0.3.255` 不是某个合法子网掩码的反码。

#### 5. 配置骨架（分厂商）

华为 VRP V5/V8（接口过滤关键字 `traffic-filter`）：

```
acl number 3000
 rule 5 permit tcp source 192.168.1.0 0.0.0.255 destination 192.168.2.0 0.0.0.255 destination-port eq 80
 rule 10 deny ip source any destination any

interface GigabitEthernet 0/0/1
 traffic-filter inbound acl 3000
```

H3C Comware V5/V7（接口过滤关键字 `packet-filter`）：

```
acl number 3000
 rule 5 permit tcp source 192.168.1.0 0.0.0.255 destination 192.168.2.0 0.0.0.255 destination-port eq 80
 rule 10 deny ip source any destination any

interface GigabitEthernet 0/0/1
 packet-filter 3000 inbound
```

思科 IOS/IOS-XE：

```
ip access-list extended WEB_ACCESS
 10 permit tcp 192.168.1.0 0.0.0.255 192.168.2.0 0.0.0.255 eq 80
 20 deny ip any any

interface GigabitEthernet0/1
 ip access-group WEB_ACCESS in
```

#### 6. ACL 语义二分

同一个 ACL 在不同引用场景下，`deny` 的含义完全不同：

| 引用场景 | deny / 未命中的含义 |
|---------|---------------------|
| traffic-filter / packet-filter（接口流量过滤） | 丢弃报文；且末尾隐含拒绝未匹配流量 |
| NAT 引用（nat outbound acl / nat-policy） | 不命中 = 不做该 NAT 转换，报文照常转发 |
| 策略路由 PBR / 路由策略引用 | 不命中 = 不应用该策略，进入下一策略或正常转发 |
| IPsec 感兴趣流（security acl） | 不命中 = 不进隧道，按普通流量转发 |
| QoS 流分类引用 | 不命中 = 不命中该类，按默认类处理 |

> 核心结论：只有在"接口流量过滤"场景下 `deny` 才等于"丢弃"；在 NAT/PBR/IPsec/路由策略等"引用"场景下，`deny` 只是"不匹配该策略"，报文仍可能被正常转发。

### 二、防火墙基础与安全策略

#### 1. 安全区域与安全级别

安全区域是防火墙的核心概念，接口必须加入安全区域后才能转发流量。常见区域（华为 USG / H3C Comware）：

| 区域 | 安全级别 | 说明 |
|------|---------|------|
| Trust | 85 | 内网可信区域（LAN 侧） |
| Untrust | 5 | 外网不可信区域（WAN/互联网侧） |
| DMZ | 50 | 隔离区（对外服务器） |
| Local | 100 | 防火墙自身（管理面） |

> 安全级别的高低仅用于描述区域的可信程度，其**是否自动产生放行规则取决于厂商实现**（见下），不能一概套用。

#### 2. 分厂商默认策略语义（务必分别核对，勿套用旧说法）

| 厂商/平台 | 默认域间行为 | 关键点 |
|-----------|-------------|--------|
| 华为 USG（V600/V800，security-policy 模型） | **默认拒绝** | 未命中安全策略的跨域流量一律丢弃；访问防火墙自身的 Local 区管理面流量也需显式放行 |
| 思科 ASA（IOS/ASA OS，注明 ASA 平台） | 按 security-level **隐式放行高→低** | 低→高默认拒绝；**接口一旦挂 ACL，隐式放行即失效**，改按 ACL 规则判定 |

- 华为 USG：默认域间 deny，需 `security-policy` 显式放行；同一会话的回程流量经状态检测自动放行，无需单独策略。
- 思科 ASA：`security-level` 隐式放行"高安全级别→低安全级别"方向（低→高默认拒绝）；接口挂 ACL 后隐式放行失效。此口径不能套用到 USG。

#### 3. 状态检测与回程免策略

防火墙基于会话表转发：首包命中安全策略后建立会话，后续报文（含回程）命中会话表快速转发，**回程流量无需再匹配安全策略**。修改策略不影响已建立的会话（需主动清除会话或等老化后才生效）。

#### 4. Local 区受默认策略约束

- 访问防火墙自身（管理登录、Ping 探测等）属 Local 区流量。华为 USG 默认策略同样作用于 Local 区——若未放行管理面访问源，远程管理会被拒，这是常见的"配完策略反而登录不上"根因。
- 落地建议：显式放行管理网段到 Local 的管理服务（HTTPS/SSH），并限制来源 IP。

#### 5. 现行 security-policy 模型（USG V600/V800）

```
security-policy
 rule name trust_to_untrust
  source-zone trust
  destination-zone untrust
  source-address 192.168.1.0 mask 255.255.255.0
  action permit
 # 默认拒绝为隐含行为，无需显式配置
```

匹配顺序：自上而下，命中即停止；精细策略靠前、宽泛策略靠后。

#### 6. 会话老化（高频排障点）

- 会话有老化时间（TCP 默认较长、UDP 较短）。
- TCP 长连接被中断的典型根因：会话老化时间小于业务心跳/空闲间隔，导致长连接（数据库、文件传输、即时通讯）空闲后被会话表清除，后续报文无法命中会话而被丢弃。
- 处理：为长连接业务配置长会话/会话保持，或调大对应协议的会话老化时间。

### 三、NAT 地址转换

#### 1. NAT 类型

| 类型 | 说明 | 适用场景 |
|------|------|---------|
| SNAT/源 NAT | 内网→外网，转换源地址 | 内网用户访问互联网 |
| DNAT/目的 NAT | 外网→内网，转换目的地址 | 服务器对外发布 |
| PAT/端口 NAT | 多对一，复用端口 | 节省公网 IP |

#### 2. nat-policy 现行模型（USG V600/V800）

```
nat address-group pool1
 section 0 202.100.1.10 202.100.1.20

nat-policy
 rule name snat_internet
  source-zone trust
  destination-zone untrust
  source-address 192.168.1.0 mask 255.255.255.0
  action source-nat address-group pool1
```

#### 3. 老语法（VRP V5 / Comware V5）

```
nat address-group 1 202.100.1.10 202.100.1.20

interface GigabitEthernet 0/0/1
 nat outbound 2000 address-group 1

# 服务器映射（DNAT）
interface GigabitEthernet 0/0/1
 nat server protocol tcp global 202.100.1.10 80 inside 192.168.1.10 80
```

> `nat outbound`（老语法）与 `nat-policy`（新语法）是两套并存的配置模型，不同版本支持情况不同，**不要混用**。

#### 4. 思科 IOS/IOS-XE NAT

```
access-list 1 permit 192.168.1.0 0.0.0.255
ip nat inside source list 1 interface GigabitEthernet0/1 overload
ip nat inside source static tcp 192.168.1.10 80 202.100.1.10 80

interface GigabitEthernet0/0
 ip nat inside
interface GigabitEthernet0/1
 ip nat outside
```

### 四、VPN 技术

#### 1. IPsec 核心组件与模式

- IKE：密钥交换协议，负责协商安全参数；
- AH：认证头，提供完整性与来源认证；
- ESP：封装安全载荷，提供加密 + 认证。

| 模式 | 说明 | 适用场景 |
|------|------|---------|
| 传输模式 | 仅加密数据载荷 | 端到端加密 |
| 隧道模式 | 加密整个原始 IP 包 | 站点到站点 VPN |

#### 2. IPsec IKEv2 现行模型（USG V600/V800）

IKEv2 相对 IKEv1 的优势：协商轮次更少、抗伪造/中间人能力更强、支持 MOBIKE（移动场景地址切换）、可协商国密算法族（SM2/SM3/SM4）。

IKEv2 配置组件分层：`ikev2 proposal`（算法）→ `ikev2 policy`（绑定提议）→ `ikev2 profile`（对端认证与匹配）→ IPsec 部分（`ipsec proposal` + `ipsec policy` 引用 IKEv2 profile）。

```
# IKEv2 提议
ikev2 proposal 1
 encryption aes-256
 integrity hmac-sha2-256
 prf hmac-sha2-256
 dh group14

# IKEv2 策略
ikev2 policy 1
 proposal 1

# IKEv2 对等体 profile
ikev2 profile PROF1
 authentication-method pre-share
 pre-shared-key cipher XXXXXX
 match remote identity address 202.100.1.2

# IPsec 提议
ipsec proposal PROP1
 encapsulation-mode tunnel
 transform esp
 esp authentication-algorithm sha2-256
 esp encryption-algorithm aes-256

# IPsec 策略（引用 IKEv2 profile）
ipsec policy POL1 10 isakmp
 security acl 3000
 ikev2-profile PROF1
 proposal PROP1
```

> 参数以实际软件版本与规划为准；国密场景将 IKE 算法族替换为 SM 系列（设备需支持）。

#### 3. IKEv1 老模型（VRP V5 / Comware V5）

老版本沿用 `ike proposal` / `ike peer` / `ipsec policy ... isakmp` 语法，组件与 IKEv2 对应，但不支持 MOBIKE、协商轮次更多：

```
# 定义感兴趣流
acl number 3000
 rule permit ip source 192.168.1.0 0.0.0.255 destination 192.168.2.0 0.0.0.255

# IKE 提议 / 对等体
ike proposal 1
 encryption-algorithm aes-256
 dh group14
 authentication-algorithm sha2-256

ike peer PEER1
 pre-shared-key cipher XXXXXX
 remote-address 202.100.1.2

# IPsec 策略
ipsec policy POL1 10 isakmp
 ike-peer PEER1
 proposal PROP1
 security acl 3000
```

#### 4. SSL VPN

比 IPsec 更轻量，无需安装客户端、通过浏览器访问，适配远程办公场景。

### 五、AAA 认证

AAA = Authentication（认证）/ Authorization（授权）/ Accounting（计费）。

| 协议 | 端口 | 特点 |
|------|------|------|
| RADIUS | 1812/认证、1813/计费 | UDP 传输、仅加密密码、适合网络设备接入认证 |
| TACACS+ | 49 | TCP 传输、加密全部数据、适合管理员认证 |

配置要点（分厂商）：
- 华为 VRP V5/V8、H3C Comware V5/V7：`aaa` 视图下定义 `authentication-scheme`、`authorization-scheme`、`radius-server` 模板，再绑定到 `domain`，管理/接入用户通过 domain 引用。
- 思科 IOS/IOS-XE：`aaa new-model` 开启，`radius-server host` / `tacacs-server host` 定义服务器，`aaa authentication login` 定义登录认证列表。

### 六、等保 2.0 与密评口径

#### 1. 网络设备合规检查点（依据 GB/T 22239-2019）

| 检查项 | 要求 | 等级 |
|--------|------|------|
| 账号分权管理 | 不同管理员不同权限，避免共享账号 | 二级+ |
| 日志审计 | 开启操作日志，留存 ≥6 个月 | 二级+ |
| 远程访问限制 | 限制管理来源 IP，使用加密协议（SSH） | 二级+ |
| 密码策略 | 复杂度要求、定期更换、失败锁定 | 二级+ |
| 漏洞管理 | 定期安全扫描、及时修补漏洞 | 三级+ |
| 冗余设计 | 关键设备冗余、链路冗余 | 三级+ |
| 设备性能冗余 | 处理能力预留 30% | 三级+ |

#### 2. 商用密码算法（SM 系列）

| 算法 | 类型 | 对标国际算法 | 应用场景 |
|------|------|------------|---------|
| SM2 | 非对称加密/签名 | RSA/ECC | 数字证书、密钥交换 |
| SM3 | 哈希算法 | SHA-256 | 数据完整性校验 |
| SM4 | 对称加密 | AES-128 | 数据加密传输/存储 |

#### 3. 密评口径（避免误传）

- 等保 2.0（GB/T 22239-2019）引用密码相关国家标准，但**不直接规定"三级必须采用国密算法"**；
- 商用密码应用安全性评估（密评）依据 GB/T 39786-2021《信息安全技术 信息系统密码应用基本要求》，结合《密码法》第二十七条与《商用密码管理条例》执行；
- 是否强制采用 SM 系列算法，由行业主管要求与系统定级决定——设计前先向测评机构确认口径；
- SM2/SM3/SM4 均已纳入 ISO/IEC 国际标准（SM2：ISO/IEC 14888-3；SM3：ISO/IEC 10118-3；SM4：ISO/IEC 18033-3）；
- 多算法并存场景可采取"国密 + 国际算法"双证书策略过渡。

### 七、法律法规合规要点

#### 《网络安全法》（修改决定）

修改决定自 2026-01-01 起施行，新增第二十条人工智能相关条款。

- 网络运营者需落实网络安全保护责任；
- 禁止利用网络从事危害网络安全、非法入侵、数据窃取等行为；
- 网络日志留存时间不少于 6 个月；
- 新增人工智能条款。

#### 《数据安全法》

- 规范数据处理活动，保障数据安全；
- 明确数据出境安全评估制度；
- 涉及数据存储、传输的网络设计需满足合规要求。

#### 《个人信息保护法》

- 保护个人信息权益；
- 网络系统涉及用户数据的部分需落实保护措施。

#### 《网络数据安全管理条例》（2025-01-01 起施行）

- 规范网络数据处理活动；
- 日常运维中处理网络数据的行为准则。

#### 《关键信息基础设施安全保护条例》

- 针对政企、运营商等关键网络设施；
- 要求强化安全防护、定期安全测评、应急演练。

### 八、IPv6 安全对等

#### 1. IPv6 ACL

- 华为 VRP V5/V8、H3C Comware V5/V7：`acl ipv6 number 3000`（高级 IPv6 ACL，编号区间与 IPv4 一致，基本 2000-2999 / 高级 3000-3999）；接口下以 `traffic-filter`（华为）/ `packet-filter`（H3C）绑定，关键字带 ipv6。
- 思科 IOS/IOS-XE：IPv6 ACL 仅支持命名，`ipv6 access-list WEB6`，接口下 `ipv6 traffic-filter WEB6 in`。

```
# 华为 VRP V5/V8 / H3C Comware V5/V7
acl ipv6 number 3000
 rule 5 permit tcp source 2001:db8:1::/64 destination 2001:db8:2::/64 destination-port eq 80

# 思科 IOS/IOS-XE
ipv6 access-list WEB6
 permit tcp 2001:db8:1::/64 2001:db8:2::/64 eq 80
```

#### 2. 扩展头威胁与过滤

IPv6 扩展头链可能被滥用：

| 扩展头 | 风险 | 过滤建议 |
|--------|------|---------|
| 路由头类型 0（RH0） | 源路由攻击，放大探测面 | 丢弃含 RH0 的报文 |
| 分片头（Fragment） | 分片滥用绕过检测、分片重组攻击 | 限制分片数量/大小，边缘丢弃异常分片 |
| 逐跳选项头（HBH） | 强制逐跳处理，放大设备处理负担 | 按需放行，默认限制 |

#### 3. RA 守卫（RA Guard）

- 风险：非法设备伪造 RA，劫持默认网关/前缀，引发中间人风险。
- 落地：在接入交换机端口配置 RA Guard，仅允许可信端口转发 RA；华为 VRP V5/V8、H3C Comware V5/V7、思科 IOS/IOS-XE 均有对应 RA 抑制/守卫能力，命令形态以实际版本为准。

#### 4. IPsec / IKEv2 over IPv6

站点到站点 IPv6 隧道沿用 IKEv2 模型，算法协商与 IPv4 一致，仅地址族替换为 IPv6；感兴趣流用 `acl ipv6` 定义。

#### 5. 安全策略 IPv6 对等条目（易踩坑）

放行业务 IPv6 流量时，**务必同步放行 ICMPv6（NS/NA/RS/RA）**，否则邻居发现（ND）不通，导致地址无法解析、邻居不可达——这是 IPv6 双栈上线"能配通但业务不通"的常见根因。华为 USG security-policy、思科 ASA 均需为 ICMPv6 单独放行。

---

## 06B 策略设计方法论

来源：【厂商规范】【官方教材】【实战经验】

### 一、安全策略表设计

| 设计维度 | 要点 |
|---------|------|
| 分区 | 按业务/信任域划分 zone（Trust/Untrust/DMZ/管理区），先定区域边界再写策略 |
| 命名 | rule name 语义化，如 `trust_to_untrust_web`、`dmz_to_untrust_backup`，见名知意 |
| 顺序 | 精细策略靠前、宽泛策略靠后；默认拒绝兜底 |
| 收敛合并 | 同源/同目的/同服务的相邻条目合并；用地址组、服务组、时间组减少条目数 |

落地模板：策略表以"序号 + 名称 + 源 zone/地址 + 目的 zone/地址 + 服务 + 动作 + 备注"列呈现，评审后再下发。

### 二、影子规则识别与清理

- 影子规则：被前面更宽泛规则完全覆盖、永远无法命中的规则（冗余且误导）。
- 识别：逐条比对源/目的/服务的包含关系，前条覆盖后条即影子；可借助策略审计工具或人工矩阵核对。
- 清理：删除影子规则；合并重叠规则；保留默认拒绝兜底；定期（如季度）策略审计。

### 三、ACL vs 安全策略分工边界

| 维度 | ACL | 防火墙安全策略（security-policy） |
|------|-----|----------------------------------|
| 作用层 | 接口流量过滤、NAT/PBR/IPsec/QoS/路由过滤引用 | 防火墙域间访问控制 |
| 状态 | 无状态（逐包匹配） | 有状态（会话化，回程免策略） |
| 能力 | 五元组过滤 | 五元组 + 应用/URL/用户识别 |
| 典型位置 | 交换机/路由器 | 防火墙 |

分工：交换机/路由器用 ACL 做流量过滤与引用；防火墙域间统一走 security-policy；ACL 在防火墙上主要作为 NAT/PBR/IPsec 的引用对象，不做域间主控。

### 四、零信任落地路径（渐进式）

不推翻重来，分三阶段推进：

1. **网络分段**：先按业务/信任域划 zone 与 VLAN，收紧默认拒绝，收敛攻击面；
2. **微隔离**：段内再细分，工作负载/主机间东西向策略精细化，最小权限互通；
3. **动态策略**：引入基于身份/设备/上下文的动态授权，策略随风险实时调整。

每一阶段都以前一阶段的资产清点与策略基线为前提，避免一步到位导致业务中断。

### 五、等保技术栈矩阵（三级通用要求 → 技术措施 → 章节映射）

| 等保三级通用要求 | 对应技术措施 | 本 skill 相关章节 |
|-----------------|-------------|------------------|
| 安全物理环境 | 机房/设备物理防护、供电冗余 | 04 |
| 安全通信网络 | VLAN/子网分段、链路冗余、通信加密（IPsec/TLS） | 02/04/06A |
| 安全区域边界 | 防火墙安全策略、ACL、NAT、边界防护 | 06A |
| 安全计算环境 | 主机加固、身份鉴别、AAA | 05/06A |
| 安全管理中心 | 集中日志审计、告警、策略集中管理 | 06A/08 |
