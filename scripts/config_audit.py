#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""网络设备配置审计工具（网工老司机 v2.0 P3 增量交付）

对华为 VRP / H3C Comware / 思科 IOS 三类设备的配置文件文本（display current-configuration /
show running-config 风格）做三层自动检查：

  A 结构正确性（FAIL 级）：IP 合法性、掩码合法性、IP 冲突、网络号/广播号误配、接口 shutdown
    残留、静态路由下一跳不在直连网段、VLAN 重复/超范围、明文密码；
  B 安全基线（FAIL 级）：弱口令、Telnet 开启、SNMP v1、日志未外发、VTY 无认证、SSH v1、
    SNMP 默认社区、AAA 缺失、NTP 未配置、闲置端口未关；
  C 工程规范（WARN 级）：description 缺失、hostname 缺失、banner 缺失、配置无版本标注。

仅依赖 Python 3 标准库，无第三方依赖。用法：
    python config_audit.py 审计 配置文件.txt
    python config_audit.py --file 配置文件.txt
    python config_audit.py --self-test
"""

import argparse
import ipaddress
import os
import re
import sys

# Windows 控制台兼容：优先以 UTF-8 输出，避免中文乱码（兼容不支持 reconfigure 的环境）。
try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass
try:
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass


# ---------------------------------------------------------------------------
# 常量定义
# ---------------------------------------------------------------------------

# 检查项清单：(编号, 层级, 等级, 检查项名)
CHECK_ITEMS = [
    ("A1", "A", "FAIL", "IP 合法性"),
    ("A2", "A", "FAIL", "掩码合法性"),
    ("A3", "A", "FAIL", "IP 冲突"),
    ("A4", "A", "FAIL", "网络号/广播号误配"),
    ("A5", "A", "FAIL", "接口 shutdown 残留"),
    ("A6", "A", "FAIL", "静态路由下一跳不在直连网段"),
    ("A7", "A", "FAIL", "VLAN 重复/超范围"),
    ("A8", "A", "FAIL", "明文密码"),
    ("B1", "B", "FAIL", "弱口令"),
    ("B2", "B", "FAIL", "Telnet 开启"),
    ("B3", "B", "FAIL", "SNMP v1"),
    ("B4", "B", "FAIL", "日志未外发"),
    ("B5", "B", "FAIL", "VTY 无认证"),
    ("B6", "B", "FAIL", "SSH v1"),
    ("B7", "B", "FAIL", "SNMP 默认社区"),
    ("B8", "B", "FAIL", "AAA 缺失"),
    ("B9", "B", "FAIL", "NTP 未配置"),
    ("B10", "B", "FAIL", "闲置端口未关"),
    ("C1", "C", "WARN", "description 缺失"),
    ("C2", "C", "WARN", "hostname 缺失"),
    ("C3", "C", "WARN", "banner 缺失"),
    ("C4", "C", "WARN", "配置无版本标注"),
]

# 常见弱口令（小写比对）
WEAK_PASSWORDS = {
    "", "123", "1234", "12345", "123456", "1234567", "12345678", "123456789",
    "1234567890", "admin", "admin123", "password", "passw0rd", "111111",
    "666666", "888888", "000000", "qwerty", "abc123", "cisco", "cisco123",
    "huawei", "h3c", "h3c123", "ruijie", "letmein", "welcome", "test",
    "test123", "root", "iloveyou", "1qaz2wsx", "a123456",
}

# 厂商识别关键字（小写子串计数）
HUAWEI_KEYS = [
    "sysname", "vlan batch", "ip route-static", "snmp-agent", "user-interface",
    "authentication-mode", "port link-type", "telnet server enable",
    "info-center", "local-user", "interface vlanif", "interface vlan-interface",
    "undo shutdown", "display current-configuration",
]
CISCO_KEYS = [
    "hostname", "service password-encryption", "snmp-server", "line vty",
    "transport input", "switchport", "aaa new-model", "no shutdown",
    "ip ssh version", "enable password", "username ",
]

# 正则
IFACE_RE = re.compile(r"^\s*interface\s+(\S+)", re.I)
IP_ADDR_RE = re.compile(r"^\s*ip\s+address\s+(\S+)\s+(\S+)", re.I)
PHYSICAL_RE = re.compile(
    r"^(GigabitEthernet|FastEthernet|Ethernet|TenGigabitEthernet|XGigabitEthernet"
    r"|TwentyFiveGigE|HundredGigE|FortyGigE|GE|XGE|10GE|25GE|40GE|50GE|100GE"
    r"|200GE|400GE)",
    re.I,
)
VER_RE = re.compile(r"\bversion\b|\bvrp\b|\bcomware\b|\bios-xe\b|\bios\b", re.I)
IPV4_TOKEN_RE = re.compile(r"^\d{1,3}(\.\d{1,3}){3}$")


# ---------------------------------------------------------------------------
# 数据模型
# ---------------------------------------------------------------------------

class Finding:
    """单条审计发现。line 为 0 时表示“全局”级（与具体行无关）。"""

    __slots__ = ("layer", "level", "item", "name", "line", "desc", "suggestion")

    def __init__(self, layer, level, item, name, line, desc, suggestion):
        self.layer = layer
        self.level = level
        self.item = item
        self.name = name
        self.line = line
        self.desc = desc
        self.suggestion = suggestion

    def render(self):
        loc = "全局" if self.line == 0 else f"第 {self.line} 行"
        return f"[{self.level}] {loc} · {self.name}：{self.desc} → 建议：{self.suggestion}"


class Parsed:
    """解析结果容器。"""

    def __init__(self):
        self.lines = []
        self.vendor = "通用"
        self.ifaces = []
        self.subnets = []
        self.static_routes = []
        self.vlan_ids = []
        self.passwords = []


# ---------------------------------------------------------------------------
# 解析
# ---------------------------------------------------------------------------

def detect_vendor(lines):
    """按关键字统计识别厂商：华为/H3C、思科，识别不出返回“通用”。"""
    text = "\n".join(lines).lower()
    h = sum(text.count(k) for k in HUAWEI_KEYS)
    c = sum(text.count(k) for k in CISCO_KEYS)
    if h > c and h > 0:
        return "华为/H3C"
    if c > h and c > 0:
        return "思科"
    return "通用"


def expand_vlan_tokens(text):
    """展开 vlan batch 的取值：10 20 4095、10 to 20、逗号/空格分隔、to 区间。"""
    tokens = [t for t in re.split(r"[\s,]+", text) if t]
    result = []
    i, n = 0, len(tokens)
    while i < n:
        t = tokens[i]
        if t.isdigit():
            start = int(t)
            if i + 2 < n and tokens[i + 1].lower() == "to" and tokens[i + 2].isdigit():
                end = int(tokens[i + 2])
                for v in range(start, end + 1):
                    result.append(v)
                i += 3
                continue
            result.append(start)
            i += 1
            continue
        i += 1
    return result


def parse_static_routes(lines, vendor):
    """提取静态路由：目的地址、掩码、下一跳 IP（若有）、行号。"""
    routes = []
    if vendor == "思科":
        re_route = re.compile(r"^\s*ip\s+route\s+(\S+)\s+(\S+)(.*)$", re.I)
    else:
        re_route = re.compile(r"^\s*ip\s+route-static\s+(\S+)\s+(\S+)(.*)$", re.I)
    for i, raw in enumerate(lines, 1):
        m = re_route.match(raw)
        if not m:
            continue
        dest, mask, rest = m.group(1), m.group(2), m.group(3)
        if re.search(r"\bvrf\b", rest, re.I):
            continue
        nexthop = None
        for tok in rest.split():
            if IPV4_TOKEN_RE.match(tok):
                nexthop = tok
                break
        routes.append({"dest": dest, "mask": mask, "nh": nexthop, "line": i})
    return routes


def parse_vlan_ids(lines):
    """提取 VLAN 创建命令中的 VLAN ID（vlan batch / vlan <id>）。"""
    ids = []
    single = re.compile(r"^\s*vlan\s+(\d+)\s*$", re.I)
    batch = re.compile(r"^\s*vlan\s+batch\s+(.+)$", re.I)
    for i, raw in enumerate(lines, 1):
        m = batch.match(raw)
        if m:
            for vid in expand_vlan_tokens(m.group(1)):
                ids.append((vid, i))
            continue
        m = single.match(raw)
        if m:
            ids.append((int(m.group(1)), i))
    return ids


def scan_passwords(lines, vendor):
    """扫描口令赋值行，返回 [(行号, 口令值, 是否明文)]。"""
    out = []
    hw_pw = re.compile(r"\bpassword\s+(simple|cipher|irreversible-cipher|irreversible|hash|sha256)\s*(\S*)", re.I)
    cisco_user = re.compile(r"^\s*username\s+\S+\s+password\s+(?:([0-7])\s+)?(\S+)", re.I)
    cisco_enable = re.compile(r"^\s*enable\s+password\s+(?:([0-7])\s+)?(\S+)", re.I)
    cisco_line = re.compile(r"^\s*password\s+(?:([0-7])\s+)?(\S+)\s*$", re.I)

    if vendor == "思科":
        for i, raw in enumerate(lines, 1):
            m = cisco_enable.search(raw)
            if m:
                typ, val = m.group(1), m.group(2)
                out.append((i, val, typ in (None, "0", "7")))
                continue
            m = cisco_user.search(raw)
            if m:
                typ, val = m.group(1), m.group(2)
                out.append((i, val, typ in (None, "0")))
                continue
            m = cisco_line.search(raw)
            if m and "service password-encryption" not in raw.lower():
                typ, val = m.group(1), m.group(2)
                out.append((i, val, typ in (None, "0")))
    else:
        for i, raw in enumerate(lines, 1):
            m = hw_pw.search(raw)
            if m:
                scheme, val = m.group(1).lower(), m.group(2)
                out.append((i, val, scheme == "simple"))
    return out


def parse(lines, vendor):
    """主解析：接口、子网、静态路由、VLAN、口令。"""
    parsed = Parsed()
    parsed.lines = lines
    parsed.vendor = vendor

    current = None
    for i, raw in enumerate(lines, 1):
        m = IFACE_RE.match(raw)
        if m:
            current = {
                "name": m.group(1),
                "line": i,
                "ip_lines": [],
                "shutdown": False,
                "up": False,
                "has_desc": False,
                "has_l2": False,
                "has_agg": False,
                "is_physical": False,
            }
            parsed.ifaces.append(current)
            continue
        if current is None:
            continue
        if re.search(r"\bip\s+address\b", raw, re.I):
            mm = IP_ADDR_RE.match(raw)
            if mm:
                current["ip_lines"].append((mm.group(1), mm.group(2), i))
            continue
        if re.search(r"^\s*undo\s+shutdown", raw, re.I):
            current["up"] = True
            continue
        if re.search(r"^\s*no\s+shutdown", raw, re.I):
            current["up"] = True
            continue
        if re.search(r"^\s*shutdown\b", raw, re.I):
            current["shutdown"] = True
            continue
        if re.search(r"^\s*description\b", raw, re.I):
            current["has_desc"] = True
            continue
        if (re.search(r"port\s+(link-type|default vlan|access vlan|trunk|link-aggregation|hybrid)", raw, re.I)
                or re.search(r"switchport", raw, re.I)
                or re.search(r"channel-group", raw, re.I)):
            current["has_l2"] = True
            continue
        if re.search(r"eth-trunk\b|channel-group\b|port-channel\b|link-aggregation\s+group", raw, re.I):
            current["has_agg"] = True
            continue

    # 物理口标记 + 直连子网收集（排除处于 shutdown 的接口）
    for ifc in parsed.ifaces:
        ifc["is_physical"] = bool(PHYSICAL_RE.match(ifc["name"]))
        if ifc["shutdown"] and not ifc["up"]:
            continue
        for ip_s, mask_s, _ln in ifc["ip_lines"]:
            try:
                net = ipaddress.IPv4Network(f"{ip_s}/{mask_s}", strict=False)
            except ValueError:
                continue
            parsed.subnets.append(net)

    parsed.static_routes = parse_static_routes(lines, vendor)
    parsed.vlan_ids = parse_vlan_ids(lines)
    parsed.passwords = scan_passwords(lines, vendor)
    return parsed


# ---------------------------------------------------------------------------
# 检查逻辑
# ---------------------------------------------------------------------------

def check_A(parsed, lines, vendor):
    """A 层：结构正确性（FAIL 级）。"""
    finds = []
    # A1/A2/A4：逐接口逐 IP
    for ifc in parsed.ifaces:
        for ip_s, mask_s, ln in ifc["ip_lines"]:
            try:
                ip = ipaddress.IPv4Address(ip_s)
            except ValueError:
                finds.append(Finding(
                    "A", "FAIL", "A1", "IP 合法性", ln,
                    f"接口 {ifc['name']} 配置了非法 IP 地址 {ip_s}",
                    "修正为合法 IPv4 地址（每个字节取值 0-255）"))
                continue
            if mask_s == "0.0.0.0":
                finds.append(Finding(
                    "A", "FAIL", "A2", "掩码合法性", ln,
                    f"接口 {ifc['name']} 掩码 0.0.0.0 无意义",
                    "改用合法子网掩码"))
                continue
            try:
                net = ipaddress.IPv4Network(f"{ip_s}/{mask_s}", strict=False)
            except ValueError:
                finds.append(Finding(
                    "A", "FAIL", "A2", "掩码合法性", ln,
                    f"接口 {ifc['name']} 掩码 {mask_s} 非法（非连续掩码）",
                    "改用连续子网掩码（如 255.255.255.0）"))
                continue
            if net.prefixlen <= 30:
                if ip == net.network_address:
                    finds.append(Finding(
                        "A", "FAIL", "A4", "网络号/广播号误配", ln,
                        f"接口 {ifc['name']} IP {ip_s} 是网段 {net} 的网络号",
                        "改用该网段内可用的主机地址"))
                elif ip == net.broadcast_address:
                    finds.append(Finding(
                        "A", "FAIL", "A4", "网络号/广播号误配", ln,
                        f"接口 {ifc['name']} IP {ip_s} 是网段 {net} 的广播号",
                        "改用该网段内可用的主机地址"))
    # A3：IP 冲突
    ipmap = {}
    for ifc in parsed.ifaces:
        for ip_s, _mask_s, ln in ifc["ip_lines"]:
            try:
                ipaddress.IPv4Address(ip_s)
            except ValueError:
                continue
            ipmap.setdefault(ip_s, []).append((ifc["name"], ln))
    for ip_s, occ in ipmap.items():
        if len(occ) >= 2:
            names = "、".join(n for n, _ln in occ)
            for _name, ln in occ:
                finds.append(Finding(
                    "A", "FAIL", "A3", "IP 冲突", ln,
                    f"IP {ip_s} 被多个接口重复配置（{names}）",
                    "为每个接口分配唯一 IP，删除重复配置"))
    # A5：接口 shutdown 残留
    for ifc in parsed.ifaces:
        if ifc["shutdown"] and not ifc["up"]:
            finds.append(Finding(
                "A", "FAIL", "A5", "接口 shutdown 残留", ifc["line"],
                f"接口 {ifc['name']} 仍处于 shutdown 状态",
                "确认无误后执行 undo shutdown / no shutdown 启用"))
    # A6：静态路由下一跳不在直连网段
    for r in parsed.static_routes:
        if not r["nh"]:
            continue
        try:
            nh = ipaddress.IPv4Address(r["nh"])
        except ValueError:
            continue
        if not any(nh in net for net in parsed.subnets):
            finds.append(Finding(
                "A", "FAIL", "A6", "静态路由下一跳不在直连网段", r["line"],
                f"静态路由 {r['dest']}/{r['mask']} 下一跳 {r['nh']} 不在任何直连网段",
                "核对下一跳地址，或改用直连接口作为出接口"))
    # A7：VLAN 重复/超范围
    seen = {}
    for vid, ln in parsed.vlan_ids:
        if vid < 1 or vid > 4094:
            finds.append(Finding(
                "A", "FAIL", "A7", "VLAN 重复/超范围", ln,
                f"VLAN {vid} 超出合法范围（1-4094）",
                "改为 1-4094 范围内的 VLAN ID"))
        if vid in seen:
            finds.append(Finding(
                "A", "FAIL", "A7", "VLAN 重复/超范围", ln,
                f"VLAN {vid} 重复创建（首次见第 {seen[vid]} 行）",
                "删除重复的 VLAN 创建命令"))
        else:
            seen[vid] = ln
    # A8：明文密码
    for ln, val, plain in parsed.passwords:
        if plain:
            finds.append(Finding(
                "A", "FAIL", "A8", "明文密码", ln,
                f"口令以明文形式存储（值：{val or '(空)'}）",
                "改用 cipher/secret/irreversible-cipher 等加密方式存储"))
    return finds


def check_B(parsed, lines, vendor):
    """B 层：安全基线（FAIL 级）。"""
    finds = []
    # B1：弱口令
    for ln, val, plain in parsed.passwords:
        if plain and val.lower() in WEAK_PASSWORDS:
            finds.append(Finding(
                "B", "FAIL", "B1", "弱口令", ln,
                f"检测到弱口令：{val or '(空)'}",
                "改用强口令（长度≥8，含大小写字母、数字、特殊字符）"))
    # B2：Telnet 开启
    if vendor == "思科":
        for ln, raw in enumerate(lines, 1):
            if re.search(r"transport\s+input\s+(telnet|all)\b", raw, re.I):
                finds.append(Finding(
                    "B", "FAIL", "B2", "Telnet 开启", ln,
                    "VTY 允许 Telnet 明文远程登录",
                    "改为 transport input ssh"))
    else:
        for ln, raw in enumerate(lines, 1):
            if re.search(r"telnet\s+server\s+enable", raw, re.I):
                finds.append(Finding(
                    "B", "FAIL", "B2", "Telnet 开启", ln,
                    "已开启 Telnet 服务",
                    "关闭 Telnet（undo telnet server enable），改用 SSH"))
            elif re.search(r"protocol\s+inbound\s+(telnet|all)\b", raw, re.I):
                finds.append(Finding(
                    "B", "FAIL", "B2", "Telnet 开启", ln,
                    "VTY 入站协议允许 Telnet",
                    "改为 protocol inbound ssh"))
    # B3：SNMP v1
    if vendor == "思科":
        has_comm = any(re.search(r"snmp-server\s+community", raw, re.I) for raw in lines)
        has_group = any(re.search(r"snmp-server\s+group", raw, re.I) for raw in lines)
        if has_comm and not has_group:
            ln = next((i for i, raw in enumerate(lines, 1)
                       if re.search(r"snmp-server\s+community", raw, re.I)), 0)
            finds.append(Finding(
                "B", "FAIL", "B3", "SNMP v1", ln,
                "仅配置社区串（SNMPv1/v2c），未启用 SNMPv3",
                "升级为 SNMPv3（snmp-server group + user）并加密认证"))
    else:
        for ln, raw in enumerate(lines, 1):
            m = re.search(r"snmp-agent\s+sys-info\s+version\s+(.+)", raw, re.I)
            if m:
                v = m.group(1).lower()
                if "v1" in v and "v3" not in v:
                    finds.append(Finding(
                        "B", "FAIL", "B3", "SNMP v1", ln,
                        "SNMP 仅启用 v1（明文社区串）",
                        "升级为 SNMPv3，或至少 v2c 并设置访问控制"))
    # B4：日志未外发
    if vendor == "思科":
        has_log = any(re.search(r"logging\s+(host\s+)?\d{1,3}\.", raw, re.I) for raw in lines)
    else:
        has_log = any(re.search(r"info-center\s+loghost", raw, re.I) for raw in lines)
    if not has_log:
        finds.append(Finding(
            "B", "FAIL", "B4", "日志未外发", 0,
            "未配置日志服务器外发（syslog）",
            "配置日志服务器（info-center loghost / logging host）"))
    # B5：VTY 无认证
    if vendor == "思科":
        has_vty = any(re.search(r"line\s+vty", raw, re.I) for raw in lines)
        login_lines = [i for i, raw in enumerate(lines, 1) if re.search(r"^\s*login\b", raw, re.I)]
        no_login_lines = [i for i, raw in enumerate(lines, 1) if re.search(r"^\s*no\s+login\b", raw, re.I)]
        if no_login_lines:
            for ln in no_login_lines:
                finds.append(Finding(
                    "B", "FAIL", "B5", "VTY 无认证", ln,
                    "VTY 明确配置了 no login，允许无认证登录",
                    "改为 login local 或 login authentication 并配置认证"))
        elif has_vty and not login_lines:
            finds.append(Finding(
                "B", "FAIL", "B5", "VTY 无认证", 0,
                "VTY 未配置 login 认证",
                "在 line vty 下配置 login local"))
    else:
        has_vty = any(re.search(r"user-interface\s+vty", raw, re.I) for raw in lines)
        has_auth = any(re.search(r"authentication-mode", raw, re.I) for raw in lines)
        none_lines = [i for i, raw in enumerate(lines, 1)
                      if re.search(r"authentication-mode\s+none", raw, re.I)]
        if none_lines:
            for ln in none_lines:
                finds.append(Finding(
                    "B", "FAIL", "B5", "VTY 无认证", ln,
                    "VTY 认证方式为 none，允许无认证登录",
                    "改为 authentication-mode aaa / password"))
        elif has_vty and not has_auth:
            finds.append(Finding(
                "B", "FAIL", "B5", "VTY 无认证", 0,
                "VTY 未配置 authentication-mode",
                "在 user-interface vty 下配置认证方式"))
    # B6：SSH v1
    if vendor == "思科":
        for ln, raw in enumerate(lines, 1):
            if re.search(r"ip\s+ssh\s+version\s+1\b", raw, re.I):
                finds.append(Finding(
                    "B", "FAIL", "B6", "SSH v1", ln,
                    "SSH 协议版本为 1（存在已知安全缺陷）",
                    "升级为 ip ssh version 2"))
    else:
        for ln, raw in enumerate(lines, 1):
            if (re.search(r"ssh\s+(server|protocol|client)[^\n]*version\s+1\b", raw, re.I)
                    or re.search(r"compatible-ssh1x", raw, re.I)):
                finds.append(Finding(
                    "B", "FAIL", "B6", "SSH v1", ln,
                    "SSH 服务启用 v1 版本（存在已知安全缺陷）",
                    "升级为 SSH v2，关闭 ssh1 兼容"))
    # B7：SNMP 默认社区
    for ln, raw in enumerate(lines, 1):
        if re.search(r"community.*\b(public|private)\b", raw, re.I):
            finds.append(Finding(
                "B", "FAIL", "B7", "SNMP 默认社区", ln,
                "使用了 SNMP 默认社区串 public/private",
                "改用自定义强社区串并配置 ACL 限制访问"))
    # B8：AAA 缺失
    if vendor == "思科":
        has_aaa = any(re.search(r"aaa\s+new-model", raw, re.I) for raw in lines)
    else:
        has_aaa = any(re.search(r"^\s*aaa\s*$", raw, re.I) for raw in lines)
    if not has_aaa:
        finds.append(Finding(
            "B", "FAIL", "B8", "AAA 缺失", 0,
            "未启用 AAA（认证/授权/计费）",
            "启用 AAA 并配置认证方案（aaa / aaa new-model）"))
    # B9：NTP 未配置
    if vendor == "思科":
        has_ntp = any(re.search(r"ntp\s+server", raw, re.I) for raw in lines)
    else:
        has_ntp = any(re.search(r"ntp-service", raw, re.I) for raw in lines)
    if not has_ntp:
        finds.append(Finding(
            "B", "FAIL", "B9", "NTP 未配置", 0,
            "未配置 NTP 时间同步",
            "配置 NTP 服务器（ntp-service unicast-server / ntp server）"))
    # B10：闲置端口未关
    for ifc in parsed.ifaces:
        if (ifc["is_physical"] and ifc["up"] and not ifc["shutdown"]
                and not ifc["has_desc"] and not ifc["ip_lines"]
                and not ifc["has_l2"] and not ifc["has_agg"]):
            finds.append(Finding(
                "B", "FAIL", "B10", "闲置端口未关", ifc["line"],
                f"接口 {ifc['name']} 已启用但无描述、无业务配置，疑似闲置端口",
                "确认闲置则 shutdown 关闭，缩小攻击面"))
    return finds


def check_C(parsed, lines, vendor):
    """C 层：工程规范（WARN 级）。"""
    finds = []
    if not any(re.search(r"^\s*description\b", raw, re.I) for raw in lines):
        finds.append(Finding(
            "C", "WARN", "C1", "description 缺失", 0,
            "全文未发现任何接口 description",
            "为关键接口补充描述，便于运维与排障"))
    if vendor == "思科":
        has_name = any(re.search(r"hostname", raw, re.I) for raw in lines)
    else:
        has_name = any(re.search(r"sysname", raw, re.I) for raw in lines)
    if not has_name:
        finds.append(Finding(
            "C", "WARN", "C2", "hostname 缺失", 0,
            "未配置主机名（hostname/sysname）",
            "配置规范、可识别的主机名"))
    if not any(re.search(r"banner|\bheader\s+(login|shell)\b", raw, re.I) for raw in lines):
        finds.append(Finding(
            "C", "WARN", "C3", "banner 缺失", 0,
            "未配置登录横幅/提示（banner/header）",
            "配置登录横幅，明确授权与审计要求"))
    if not any(VER_RE.search(raw) for raw in lines):
        finds.append(Finding(
            "C", "WARN", "C4", "配置无版本标注", 0,
            "全文未发现版本/软件版本标注",
            "在配置头部注明设备型号与软件版本"))
    return finds


# ---------------------------------------------------------------------------
# 审计入口与报告
# ---------------------------------------------------------------------------

def audit_config(text, vendor=None):
    """对配置文本执行三层检查，返回 (findings, vendor)。"""
    lines = text.splitlines()
    if vendor is None:
        vendor = detect_vendor(lines)
    parsed = parse(lines, vendor)
    findings = []
    findings.extend(check_A(parsed, lines, vendor))
    findings.extend(check_B(parsed, lines, vendor))
    findings.extend(check_C(parsed, lines, vendor))
    return findings, vendor


def render_report(findings, vendor, file_label, total_lines):
    parts = []
    parts.append("========== 网络设备配置审计报告 ==========")
    parts.append(f"配置来源：{file_label}（共 {total_lines} 行）")
    parts.append(f"厂商识别：{vendor}")
    if vendor == "通用":
        parts.append("提示：未能识别厂商，已按通用规则处理（部分厂商专属检查可能不适用）。")
    parts.append("")
    layer_titles = {
        "A": "一、结构正确性（A 层 · FAIL 级）",
        "B": "二、安全基线（B 层 · FAIL 级）",
        "C": "三、工程规范（C 层 · WARN 级）",
    }
    for layer in ("A", "B", "C"):
        fs = [f for f in findings if f.layer == layer]
        parts.append(layer_titles[layer])
        if not fs:
            parts.append("  （无问题）")
        else:
            for f in fs:
                parts.append("  " + f.render())
        parts.append("")
    # 汇总
    item_hits = {}
    for f in findings:
        item_hits[f.item] = item_hits.get(f.item, 0) + 1
    fail_n = sum(1 for f in findings if f.level == "FAIL")
    warn_n = sum(1 for f in findings if f.level == "WARN")
    passed = sum(1 for _iid, _layer, _level, _name in CHECK_ITEMS if item_hits.get(_iid, 0) == 0)
    total_items = len(CHECK_ITEMS)
    health = round(passed / total_items * 100, 1)
    parts.append("========== 审计汇总 ==========")
    parts.append(f"检查项总数：{total_items}（A 结构正确性 8 · B 安全基线 10 · C 工程规范 4）")
    parts.append(f"FAIL：{fail_n} 条（A+B 层问题）")
    parts.append(f"WARN：{warn_n} 条（C 层问题）")
    parts.append(f"PASS：{passed} 项（共 {total_items} 个检查项，无命中的检查项数）")
    parts.append(f"健康评分：{health}%（合规占比）")
    parts.append("提示：健康评分是合规占比，不等同于可用性。")
    return "\n".join(parts)


def read_config_file(path):
    """读取配置文件，优先 UTF-8，失败回退 GBK，最后替换式读取。"""
    for enc in ("utf-8-sig", "utf-8", "gbk"):
        try:
            with open(path, "r", encoding=enc) as fh:
                return fh.read()
        except (UnicodeDecodeError, UnicodeError):
            continue
    with open(path, "r", encoding="utf-8", errors="replace") as fh:
        return fh.read()


# ---------------------------------------------------------------------------
# 内置示例配置（自测用，故意埋入典型问题）
# ---------------------------------------------------------------------------

HUAWEI_SAMPLE = """#
sysname Core-SW
#
vlan batch 10 20 4095 20
#
interface Vlanif10
 ip address 10.0.0.1 255.255.255.0
#
interface GigabitEthernet0/0/1
 port link-type access
 port default vlan 10
#
interface GigabitEthernet0/0/2
 undo shutdown
#
interface GigabitEthernet0/0/3
 ip address 10.0.999.0 255.255.255.0
#
interface GigabitEthernet0/0/4
 ip address 192.168.1.1 255.255.255.0
#
interface GigabitEthernet0/0/5
 ip address 192.168.2.0 255.255.255.0
#
interface GigabitEthernet0/0/6
 ip address 192.168.3.255 255.255.255.0
#
interface GigabitEthernet0/0/7
 ip address 192.168.1.1 255.255.255.0
#
interface GigabitEthernet0/0/8
 ip address 192.168.4.1 255.0.255.0
#
interface GigabitEthernet0/0/9
 shutdown
#
ip route-static 0.0.0.0 0.0.0.0 8.8.8.8
ip route-static 10.10.10.0 255.255.255.0 172.16.0.1
#
local-user admin password simple 123456
local-user guest password simple admin
#
telnet server enable
#
snmp-agent sys-info version v1
snmp-agent community read public
#
user-interface vty 0 4
 authentication-mode none
 protocol inbound telnet
#
ssh server version 1
#
"""

H3C_SAMPLE = """#
display current-configuration
#
vlan 100
vlan 200
#
interface Vlan-interface100
 ip address 192.168.10.1 255.255.255.0
#
interface GigabitEthernet1/0/1
 port access vlan 100
#
interface GigabitEthernet1/0/2
 undo shutdown
 description Uplink
#
interface GigabitEthernet1/0/3
 ip address 192.168.20.1 255.0.255.0
#
ip route-static 0.0.0.0 0.0.0.0 192.168.10.254
#
local-user admin password simple 123
#
snmp-agent community read private
#
telnet server enable
#
user-interface vty 0 4
 authentication-mode password
 set authentication password simple 123
#
info-center loghost 10.0.0.5
ntp-service unicast-server 10.0.0.6
#
"""

CISCO_SAMPLE = """!
version 15.2
service password-encryption
!
hostname R1
!
interface GigabitEthernet0/0
 ip address 192.168.100.1 255.255.255.0
 no shutdown
!
interface GigabitEthernet0/1
 ip address 192.168.100.1 255.255.255.0
 no shutdown
!
interface FastEthernet0/0
 ip address 10.0.999.1 255.255.255.0
 shutdown
!
ip route 0.0.0.0 0.0.0.0 9.9.9.9
!
username admin password 0 admin
enable password cisco
!
line vty 0 4
 transport input telnet
 no login
!
ip ssh version 1
!
snmp-server community public RO
!
"""

SAMPLES = [
    ("华为示例", HUAWEI_SAMPLE),
    ("H3C示例", H3C_SAMPLE),
    ("思科示例", CISCO_SAMPLE),
]


# ---------------------------------------------------------------------------
# 自测
# ---------------------------------------------------------------------------

def run_self_test():
    failures = []
    all_text = []
    for name, text in SAMPLES:
        findings, vendor = audit_config(text)
        a = [f for f in findings if f.layer == "A"]
        b = [f for f in findings if f.layer == "B"]
        c = [f for f in findings if f.layer == "C"]
        all_text.append("\n".join(f.render() for f in findings))
        print(f"[自测] {name}: 厂商={vendor}，命中 A={len(a)} / B={len(b)} / C={len(c)}")
        if len(a) < 2:
            failures.append(f"{name}: A 层命中 {len(a)} 条，少于 2 条")
        if len(b) < 2:
            failures.append(f"{name}: B 层命中 {len(b)} 条，少于 2 条")
        if len(c) < 1:
            failures.append(f"{name}: C 层命中 {len(c)} 条，少于 1 条")
    # 关键问题点全局断言（跨 3 份示例至少各命中一次）
    joined = "\n".join(all_text)
    for marker in ["999", "4095", "明文密码", "Telnet 开启", "弱口令", "public",
                   "下一跳", "VLAN 重复/超范围", "SSH v1", "网络号", "广播号"]:
        if marker not in joined:
            failures.append(f"关键检查项未命中：{marker}")
    # 厂商识别断言
    v0 = audit_config(HUAWEI_SAMPLE)[1]
    v1 = audit_config(H3C_SAMPLE)[1]
    v2 = audit_config(CISCO_SAMPLE)[1]
    if not v0.startswith("华为"):
        failures.append(f"华为示例厂商识别错误：{v0}")
    if not v1.startswith("华为"):
        failures.append(f"H3C示例厂商识别错误：{v1}")
    if v2 != "思科":
        failures.append(f"思科示例厂商识别错误：{v2}")

    if failures:
        print("\n自测未通过：")
        for msg in failures:
            print(f"  - {msg}")
        return 1
    print("\n自测全部通过")
    return 0


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

def build_parser():
    parser = argparse.ArgumentParser(
        prog="config_audit.py",
        description="网络设备配置审计工具：对华为/H3C/思科配置文件做三层检查"
                    "（A 结构正确性 / B 安全基线 / C 工程规范）。",
        epilog="示例：\n"
               "  python config_audit.py 审计 设备配置.txt\n"
               "  python config_audit.py --file 设备配置.txt\n"
               "  python config_audit.py --self-test",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument("command", nargs="?", default=None,
                        help="子命令，支持：审计（audit）；省略时按审计处理")
    parser.add_argument("file", nargs="?", default=None,
                        help="配置文件路径")
    parser.add_argument("--file", dest="file_opt", default=None, metavar="路径",
                        help="配置文件路径（与位置参数等价）")
    parser.add_argument("--self-test", action="store_true",
                        help="运行内置自测（3 份示例配置 × 三层检查断言）")
    return parser


def main(argv=None):
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.self_test:
        return run_self_test()
    path = args.file or args.file_opt
    if not path:
        print("错误：未提供配置文件路径。")
        parser.print_help()
        return 2
    if not os.path.exists(path):
        print(f"错误：文件不存在：{path}")
        return 2
    text = read_config_file(path)
    findings, vendor = audit_config(text)
    print(render_report(findings, vendor, path, len(text.splitlines())))
    return 0


if __name__ == "__main__":
    sys.exit(main())
