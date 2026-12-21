# NetDevOps 现代网络自动化栈

> 【何时加载】由 SKILL.md 条件加载指令指示读取。触发场景：网络自动化运维（Netmiko/Nornir/Ansible 批量配置与巡检、Jinja2 配置模板）、NETCONF/RESTCONF/gNMI 与 YANG 数据建模、streaming telemetry 遥测替代 SNMP 轮询、NetBox/Nautobot 作为 IPAM/DCIM 唯一事实源、Batfish/Suzieq 配置仿真预验证、pyATS/Genie 状态解析、配置变更流水线与自动回滚、AI 辅助告警降噪与根因分析。

> 参考来源：【国际标准】RFC 6241（NETCONF）、RFC 8040（RESTCONF）、RFC 7950（YANG 1.1）、RFC 6020（YANG 1.0）、RFC 7951（JSON 编码）；【厂商规范】华为 VRP V5/V8、H3C Comware V5/V7、思科 IOS/IOS-XE 官方编程接口与配置指南；【官方教材】各厂商网络自动化规划与部署资料；【实战经验】现网自动化运维通用方法。

---

## 一、范围声明

本文覆盖的是**网络基础设施的自动化运维**——用脚本、编排工具与智能体完成批量配置、巡检、变更仿真与状态验证，不需要新增专用硬件，现有设备配合普通执行环境即可落地。各技术在此语境下的定位：

- NETCONF / RESTCONF / gNMI / YANG —— 网络设备管理协议与数据建模；
- NetBox / Nautobot —— 网络 IPAM / DCIM（地址与设备资产的事实源）；
- Nornir / Ansible —— 面向交换路由设备的编排与配置下发；
- Batfish —— 网络配置仿真（变更前预验证）；
- 遥测（streaming telemetry）—— 网络可观测性（状态采集）；
- 五步闸 —— 网络变更管理流程。

相邻领域（应用部署、容器/K8s、CI/CD、服务器配置等）的问题按需解答即可，不作为本章主线。

---

## 二、采集与建模

### 2.1 管理协议三选一

来源标注：【国际标准】【厂商规范】

| 协议 | 定位 | 适用场景 |
|------|------|---------|
| **NETCONF**（RFC 6241） | 基于 SSH 的配置管理协议，事务化、可回滚 | 配置下发、候选配置 + 提交/回滚、配置比对；华为 VRP V8 / H3C Comware V7 / 思科 IOS-XE 均支持 |
| **RESTCONF**（RFC 8040） | 基于 HTTP/HTTPS + YANG 的 REST 接口，天然适配 Web 工具链 | 轻量配置读写、与 Web 平台/脚本集成；适合跨域与云网编排 |
| **gNMI** | 基于 gRPC 的配置与遥测订阅协议，流式高效 | 大规模 streaming telemetry 订阅、高性能状态采集；思科 IOS-XE 原生支持，部分厂商以自有 gRPC 接口提供等价能力 |

一句话分工：**NETCONF 管"配置"，RESTCONF 管"Web 友好访问"，gNMI 管"流式遥测"**。三者共享 YANG 模型作为数据契约。

### 2.2 YANG 数据建模

来源标注：【国际标准】RFC 7950 / RFC 6020；【厂商规范】

- **OpenConfig 模型**：跨厂商中立的开放模型，用于接口、路由、遥测等通用抽象，适合多厂商统一编程。
- **厂商原生模型**：各厂商自有 YANG 模型，覆盖私有特性最全；代价是跨厂商不一致，需按设备族分流处理。

选型建议：通用需求优先 OpenConfig，私有特性只能走厂商原生模型；混合场景按"通用字段 OpenConfig + 差异字段厂商原生"拆分。

### 2.3 streaming telemetry 替代 SNMP 轮询

来源标注：【厂商规范】【实战经验】

- SNMP 轮询是"拉模式"，周期长、粒度粗、高频轮询成本高。
- streaming telemetry 是"推模式"：设备按订阅持续推送状态变化，粒度可达亚秒级，适合流量、队列、转发表等高频状态。
- 落地要点：遥测订阅（gNMI/gRPC）+ 采集器存储时序数据 + 阈值/异常规则；SNMP 仍可作为存量设备的兜底通道，两者并存过渡。

---

## 三、SoT（唯一事实源）

来源标注：【官方教材】【实战经验】

**NetBox / Nautobot** 作为网络自动化体系的**唯一事实源（SoT）**，承载三类数据：

- **IPAM**：网段、IP 地址、VLAN、VRF 的权威登记与分配；
- **DCIM**：设备、机柜、接口、线缆等资产与物理位置；
- **意图数据**：设备角色、接口角色、路由策略意图等"想要网络长成什么样"的元数据。

原则：**所有配置生成都从 SoT 取数，不在脚本里硬编码设备信息**。IP 分配、VLAN 划分等"数据"与"代码（模板/编排）"分离，才能保证可审计、可复现。设备配置的真实状态与 SoT 需定期对账（reconciliation），发现漂移即告警。

---

## 四、编排与配置生成

来源标注：【厂商规范】【官方教材】【实战经验】

命令版本基线：本文自动化示例以华为 VRP V5/V8 命令为主（`display`、`interface`、`port link-type`、`port default vlan` 系列）；H3C Comware V5/V7 与思科 IOS/IOS-XE 的同类命令写法存在差异，对照见 references/10-command-reference.md。

### 4.1 Netmiko 基础模板（VRP V5/V8）

```python
from netmiko import ConnectHandler

device = {
    'device_type': 'huawei',      # 对应华为 VRP V5/V8
    'ip': '192.168.1.1',
    'username': 'admin',
    'password': '<password>',     # 示例占位，实际从密钥管理读取
    'port': 22,
}

connection = ConnectHandler(**device)
output = connection.send_command("display ip routing-table")   # VRP 命令
print(output)
connection.disconnect()
```

### 4.2 Netmiko 支持的 device_type

| 厂商 | device_type | 对应设备版本基线 |
|------|------------|----------------|
| 华为 | huawei | VRP V5 / V8 |
| H3C | hp_comware | Comware V5 / V7 |
| 思科 IOS | cisco_ios | IOS / IOS-XE |
| 思科 NX-OS | cisco_nxos | NX-OS（数据中心） |
| 锐捷 | ruijie_os | RGOS |

### 4.3 批量配置下发模板

```python
from netmiko import ConnectHandler
import csv

devices = []
with open('devices.csv', 'r') as f:
    reader = csv.DictReader(f)
    for row in reader:
        devices.append(row)

commands = [
    'interface GigabitEthernet 0/0/1',
    'description Configured_by_Netmiko',
    'port link-type access',
    'port default vlan 10',
]

for dev in devices:
    device = {
        'device_type': dev['device_type'],
        'ip': dev['ip'],
        'username': dev['username'],
        'password': dev['password'],
    }
    try:
        conn = ConnectHandler(**device)
        output = conn.send_config_set(commands)
        print(f"{dev['ip']}: {output}")
        conn.save_config()
        conn.disconnect()
    except Exception as e:
        print(f"{dev['ip']}: Error - {e}")
```

### 4.4 自动化巡检模板

```python
from netmiko import ConnectHandler
import datetime

device = {
    'device_type': 'huawei',
    'ip': '192.168.1.1',
    'username': 'admin',
    'password': '<password>',
}

check_commands = [
    'display cpu-usage',          # 以下均为华为 VRP 命令
    'display memory-usage',
    'display interface brief',
    'display ip routing-table',
    'display ospf peer brief',
    'display alarm active',
]

conn = ConnectHandler(**device)
timestamp = datetime.datetime.now().strftime('%Y%m%d_%H%M%S')
filename = f"check_{device['ip']}_{timestamp}.txt"

with open(filename, 'w') as f:
    for cmd in check_commands:
        f.write(f"{'='*50}\n")
        f.write(f"Command: {cmd}\n")
        f.write(f"{'='*50}\n")
        output = conn.send_command(cmd)
        f.write(output + '\n\n')

conn.disconnect()
print(f"Check report saved: {filename}")
```

### 4.5 Ansible Inventory 示例

```ini
[switches]
sw1 ansible_host=192.168.1.1
sw2 ansible_host=192.168.1.2

[switches:vars]
ansible_network_os=huawei
ansible_user=admin
ansible_password=<password>
ansible_connection=network_cli
```

### 4.6 Ansible Playbook 示例

```yaml
---
- name: Configure VLAN on switches
  hosts: switches
  gather_facts: no
  tasks:
    - name: Create VLAN 10
      ce_vlan:
        vlan_id: 10
        name: Office_VLAN10
    - name: Configure access port
      ce_interface:
        interface: GigabitEthernet0/0/1
        mode: access
        access_vlan: 10
```

> **模块适用面（重要）**：`ce_vlan`/`ce_interface` 是华为 CloudEngine（CE 系列数据中心交换机）专用模块，**不适用于 S 系列园区交换机**。S 系列及通用设备改用 `netmiko`（`send_config_set`）或 Ansible 通用模块 `ansible.netcommon.cli_command` 下发 CLI 配置。

### 4.7 Nornir 编排

- Nornir 用纯 Python 组织多设备并发任务，无额外服务端依赖，与 Netmiko/Napalm 等库天然组合。
- 适用场景：需要细粒度控制并发、失败处理、按组（site/role/厂商）筛选设备的批量任务。
- 与 Ansible 的取舍：Ansible 生态成熟、模块丰富，适合声明式模板下发；Nornir 更适合需要编程逻辑、动态决策的复杂编排。

### 4.8 Jinja2 配置模板

- 把 SoT 中的意图数据渲染成各厂商配置文本，实现"一份数据、多厂商输出"。
- 模板按设备族拆分（VRP / Comware / IOS 各自一套模板），同一意图数据喂给不同模板。
- 渲染产物必须经过静态校验与仿真（见第六、七节），不得直接下发。

---

## 五、验证（配置仿真与状态解析）

来源标注：【官方教材】【实战经验】

### 5.1 配置预验证（变更前仿真）

- **Batfish**：对全网配置做离线建模，回答"改完会不会通"——语法检查、路由计算、可达性、ACL/路由策略影响面分析，**在变更落地前**先仿真。
- **Suzieq**：侧重网络状态数据的采集、规范化与一致性分析（配置与状态比对、漂移发现、路径验证），与 Batfish 互补。

### 5.2 状态解析

- **pyATS / Genie**：把设备 `show` / `display` 输出解析成结构化 JSON，便于断言校验（如"变更后 OSPF 邻居数是否仍为 N"）。
- 典型用法：变更前采集基准快照 → 变更 → 变更后采集 → 结构化比对，自动判定是否偏离预期。

### 5.3 仿真覆盖边界（必须标注）

> **Batfish 对 VRP / Comware 私有特性覆盖较弱**，对标准/Cisco 特性覆盖较好。仿真绿灯 ≠ 真机通过——私有特性（如堆叠、M-LAG、部分厂商 QoS/安全策略语义）可能被仿真漏判，出现"假通过"。因此仿真结果只能作为前置过滤，最终仍需模拟器（eNSP/HCL）或真机 dry-run 复核。**假通过比不验证更危险。**

---

## 六、变更流水线（端到端）

来源标注：【实战经验】

标准流水线六步，每步要点如下：

1. **NetBox 取数**：从 SoT 拉取设备清单、接口、IP、VLAN、路由意图，作为渲染输入；禁止脚本内硬编码设备数据。
2. **Jinja2 渲染**：意图数据 → 各厂商配置片段（按设备族选模板），产物为文本配置，尚未下发。
3. **Batfish 预验证**：把渲染产物注入离线拓扑做仿真，检查语法、路由可达性、策略影响面；不通过即打回改模板/数据。
4. **Nornir 灰度下发**：先单台/单链路灰度，观察窗口无异常后再扩展；一步全量下发需明示风险。
5. **验证**：pyATS/Genie 结构化解析状态 + `display`/`show` 关键命令比对，自动判定是否偏离基准。
6. **自动回滚**：下发前备份原配置；验证失败或超时触发自动回退（NETCONF 事务回滚 / 恢复备份配置），回退命令必须事先验证过。

---

## 七、AI 融合（轻量）

来源标注：【官方教材】【实战经验】

不写成提示词大全，只给可落地的要点骨架：

- **告警降噪**：把海量告警按时间窗、拓扑邻居、相关性聚类去重，压缩为少量"根告警"再交人处理。
- **日志解读**：把 syslog / 设备日志片段交给 LLM，结合上下文解释含义与严重级别，输出结构化结论。
- **配置生成**：用意图描述生成配置草稿；**生成产物一律不得直接上线**，必须过静态校验（config_audit.py）+ 仿真 + 人工复核。
- **根因分析工作流骨架**：遥测流/告警 → 时序与拓扑相关性聚合 → LLM 结合拓扑与知识库输出**根因假设排序**（每条附判读依据）→ 人工确认 → 修复建议。LLM 输出只作假设来源，不作最终定论。

---

## 八、与变更安全五步闸的衔接

来源标注：【实战经验】

本文流水线与 SKILL.md「变更安全五步闸」一一对应：

| 五步闸 | 本文对应环节 |
|--------|-------------|
| 生成 | NetBox 取数 + Jinja2 渲染 + 配置草稿（或 LLM 生成草稿） |
| 静态校验 | config_audit.py 三层清单（结构正确性 / 安全基线 / 工程规范） |
| 仿真 | Batfish 预验证 + 模拟器/真机 dry-run 双轨（注意覆盖边界） |
| 人工复核 | 复核清单（影响面/窗口/验证人/回退）写入割接 runbook |
| 灰度下发 | Nornir 灰度（单台/单链路先行）+ 验证 + 自动回滚 |

任何一条流水线必须完整跑完五步闸才允许建议上线；跳过静态校验或仿真的"快通道"必须显式标注风险。
