#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""三厂商网络命令互转查询工具（网工老司机 skill v2.0）

支持华为 VRP / H3C Comware / 思科 IOS 三大体系命令互查与对照。
所有命令条目均强制带厂商与版本基线（VRP V5/V8、Comware V5/V7、IOS/IOS-XE），
版本相关差异单独标注。

用法：
    python vendor_cmd_map.py 类别                 # 列出全部命令类别
    python vendor_cmd_map.py 华为 ospf            # 列出华为体系 OSPF 相关命令
    python vendor_cmd_map.py 对照 vlan            # 输出三厂商 VLAN 命令对照表
    python vendor_cmd_map.py --self-test          # 内置自测（抽查版本字段与 P0 修正）

数据来源：references/10-command-reference.md（含 P0 修正）与 12-srv6-ipv6plus.md：
    - 思科无通用 show alarms（硬件告警 show environment，日志告警 show logging）
    - 思科 ip nat pool 必须带 netmask
    - 静态路由优先级口径：VRP/Comware preference 默认 60 vs 思科 AD 默认 1
    - BGP ipv4-family：VRP V5 默认 IPv4 单播地址族，VRP V8 需显式进入
    - H3C 用户权限：Comware V5 用 level 3，V7 用 user-role network-admin
    - 接口统一使用完整接口名（GigabitEthernet 0/0/1），GE/Gi/Eth 仅口头交流
"""

import argparse
import sys

# ---------------------------------------------------------------------------
# 厂商标识
# ---------------------------------------------------------------------------
VENDORS = {
    "huawei": "华为 VRP",
    "h3c": "H3C Comware",
    "cisco": "思科 IOS",
}

# 厂商别名 -> 规范 key
VENDOR_ALIAS = {
    "华为": "huawei", "huawei": "huawei", "hw": "huawei", "hua": "huawei",
    "vrp": "huawei", "华为vrp": "huawei",
    "h3c": "h3c", "华三": "h3c", "comware": "h3c", "h3": "h3c", "cw": "h3c",
    "思科": "cisco", "cisco": "cisco", "ios": "cisco", "cs": "cisco",
    "思科ios": "cisco", "思科ios-xe": "cisco",
}

# ---------------------------------------------------------------------------
# 命令对照数据集（数据来源：references/10-command-reference.md、12-srv6-ipv6plus.md）
# 每条命令均为 {"cmd": 命令文本, "ver": 版本基线, "note": 版本差异/备注（可选）}
# ---------------------------------------------------------------------------
CATEGORIES = {
    "system": {
        "name": "系统基础",
        "desc": "进入/退出视图、查看与保存配置等系统基础命令。",
        "entries": [
            {"feature": "进入系统视图",
             "huawei": {"cmd": "system-view", "ver": "VRP V5/V8"},
             "h3c": {"cmd": "system-view", "ver": "Comware V5/V7"},
             "cisco": {"cmd": "configure terminal", "ver": "IOS/IOS-XE"}},
            {"feature": "退出当前视图",
             "huawei": {"cmd": "quit", "ver": "VRP V5/V8"},
             "h3c": {"cmd": "quit", "ver": "Comware V5/V7"},
             "cisco": {"cmd": "exit", "ver": "IOS/IOS-XE"}},
            {"feature": "查看当前配置",
             "huawei": {"cmd": "display current-configuration", "ver": "VRP V5/V8"},
             "h3c": {"cmd": "display current-configuration", "ver": "Comware V5/V7"},
             "cisco": {"cmd": "show running-config", "ver": "IOS/IOS-XE"}},
            {"feature": "保存配置",
             "huawei": {"cmd": "save", "ver": "VRP V5/V8"},
             "h3c": {"cmd": "save", "ver": "Comware V5/V7"},
             "cisco": {"cmd": "write memory", "ver": "IOS/IOS-XE"}},
            {"feature": "查看版本信息",
             "huawei": {"cmd": "display version", "ver": "VRP V5/V8"},
             "h3c": {"cmd": "display version", "ver": "Comware V5/V7"},
             "cisco": {"cmd": "show version", "ver": "IOS/IOS-XE"}},
            {"feature": "查看时钟",
             "huawei": {"cmd": "display clock", "ver": "VRP V5/V8"},
             "h3c": {"cmd": "display clock", "ver": "Comware V5/V7"},
             "cisco": {"cmd": "show clock", "ver": "IOS/IOS-XE"}},
            {"feature": "设置主机名",
             "huawei": {"cmd": "sysname SW1", "ver": "VRP V5/V8"},
             "h3c": {"cmd": "sysname SW1", "ver": "Comware V5/V7"},
             "cisco": {"cmd": "hostname SW1", "ver": "IOS/IOS-XE"}},
        ],
    },

    "interface": {
        "name": "接口",
        "desc": "接口配置命令。接口缩写约定：统一使用完整接口名（如 GigabitEthernet 0/0/1），"
               "GE/Gi/Eth 等缩写仅用于口头交流与笔记，不作为标准命令写法。",
        "entries": [
            {"feature": "进入接口",
             "huawei": {"cmd": "interface GigabitEthernet 0/0/1", "ver": "VRP V5/V8"},
             "h3c": {"cmd": "interface GigabitEthernet 1/0/1", "ver": "Comware V5/V7"},
             "cisco": {"cmd": "interface G0/1", "ver": "IOS/IOS-XE"}},
            {"feature": "配置IP地址",
             "huawei": {"cmd": "ip address 192.168.1.1 24", "ver": "VRP V5/V8"},
             "h3c": {"cmd": "ip address 192.168.1.1 24", "ver": "Comware V5/V7"},
             "cisco": {"cmd": "ip address 192.168.1.1 255.255.255.0", "ver": "IOS/IOS-XE"}},
            {"feature": "启用接口",
             "huawei": {"cmd": "undo shutdown", "ver": "VRP V5/V8"},
             "h3c": {"cmd": "undo shutdown", "ver": "Comware V5/V7"},
             "cisco": {"cmd": "no shutdown", "ver": "IOS/IOS-XE"}},
            {"feature": "关闭接口",
             "huawei": {"cmd": "shutdown", "ver": "VRP V5/V8"},
             "h3c": {"cmd": "shutdown", "ver": "Comware V5/V7"},
             "cisco": {"cmd": "shutdown", "ver": "IOS/IOS-XE"}},
            {"feature": "查看接口状态",
             "huawei": {"cmd": "display interface brief", "ver": "VRP V5/V8"},
             "h3c": {"cmd": "display interface brief", "ver": "Comware V5/V7"},
             "cisco": {"cmd": "show ip interface brief", "ver": "IOS/IOS-XE"}},
            {"feature": "查看接口详情",
             "huawei": {"cmd": "display interface GigabitEthernet 0/0/1", "ver": "VRP V5/V8"},
             "h3c": {"cmd": "display interface GigabitEthernet 1/0/1", "ver": "Comware V5/V7"},
             "cisco": {"cmd": "show interface G0/1", "ver": "IOS/IOS-XE"}},
            {"feature": "配置接口描述",
             "huawei": {"cmd": "description To-Core-SW", "ver": "VRP V5/V8"},
             "h3c": {"cmd": "description To-Core-SW", "ver": "Comware V5/V7"},
             "cisco": {"cmd": "description To-Core-SW", "ver": "IOS/IOS-XE"}},
        ],
    },

    "vlan": {
        "name": "VLAN",
        "desc": "VLAN 创建、端口类型与允许通过 VLAN 配置。",
        "entries": [
            {"feature": "创建VLAN",
             "huawei": {"cmd": "vlan 10", "ver": "VRP V5/V8"},
             "h3c": {"cmd": "vlan 10", "ver": "Comware V5/V7"},
             "cisco": {"cmd": "vlan 10", "ver": "IOS/IOS-XE"}},
            {"feature": "批量创建VLAN",
             "huawei": {"cmd": "vlan batch 10 20 30", "ver": "VRP V5/V8"},
             "h3c": {"cmd": "vlan 10 20 30", "ver": "Comware V5/V7"},
             "cisco": {"cmd": "vlan 10,20,30", "ver": "IOS/IOS-XE"}},
            {"feature": "VLAN命名",
             "huawei": {"cmd": "name Office", "ver": "VRP V5/V8"},
             "h3c": {"cmd": "name Office", "ver": "Comware V5/V7"},
             "cisco": {"cmd": "name Office", "ver": "IOS/IOS-XE"}},
            {"feature": "删除VLAN",
             "huawei": {"cmd": "undo vlan 10", "ver": "VRP V5/V8"},
             "h3c": {"cmd": "undo vlan 10", "ver": "Comware V5/V7"},
             "cisco": {"cmd": "no vlan 10", "ver": "IOS/IOS-XE"}},
            {"feature": "查看VLAN",
             "huawei": {"cmd": "display vlan", "ver": "VRP V5/V8"},
             "h3c": {"cmd": "display vlan", "ver": "Comware V5/V7"},
             "cisco": {"cmd": "show vlan", "ver": "IOS/IOS-XE"}},
            {"feature": "Access端口",
             "huawei": {"cmd": "port link-type access + port default vlan 10", "ver": "VRP V5/V8"},
             "h3c": {"cmd": "port link-type access + port access vlan 10", "ver": "Comware V5/V7"},
             "cisco": {"cmd": "switchport mode access + switchport access vlan 10", "ver": "IOS/IOS-XE"}},
            {"feature": "Trunk端口",
             "huawei": {"cmd": "port link-type trunk + port trunk allow-pass vlan 10 20", "ver": "VRP V5/V8"},
             "h3c": {"cmd": "port link-type trunk + port trunk permit vlan 10 20", "ver": "Comware V5/V7"},
             "cisco": {"cmd": "switchport mode trunk + switchport trunk allowed vlan 10,20", "ver": "IOS/IOS-XE"}},
            {"feature": "Trunk允许所有VLAN",
             "huawei": {"cmd": "port trunk allow-pass vlan all", "ver": "VRP V5/V8"},
             "h3c": {"cmd": "port trunk permit vlan all", "ver": "Comware V5/V7"},
             "cisco": {"cmd": "switchport trunk allowed vlan all", "ver": "IOS/IOS-XE"}},
        ],
    },

    "linkagg": {
        "name": "链路聚合",
        "desc": "链路聚合接口创建、LACP 模式与成员端口加入。",
        "entries": [
            {"feature": "创建聚合接口",
             "huawei": {"cmd": "interface Eth-Trunk 1", "ver": "VRP V5/V8"},
             "h3c": {"cmd": "interface Bridge-Aggregation 1", "ver": "Comware V5/V7"},
             "cisco": {"cmd": "interface Port-Channel 1", "ver": "IOS/IOS-XE"}},
            {"feature": "配置LACP模式",
             "huawei": {"cmd": "mode lacp-static", "ver": "VRP V5/V8"},
             "h3c": {"cmd": "link-aggregation mode dynamic", "ver": "Comware V5/V7"},
             "cisco": {"cmd": "channel-protocol lacp + channel-group 1 mode active", "ver": "IOS/IOS-XE"}},
            {"feature": "添加成员端口",
             "huawei": {"cmd": "eth-trunk 1", "ver": "VRP V5/V8"},
             "h3c": {"cmd": "port link-aggregation group 1", "ver": "Comware V5/V7"},
             "cisco": {"cmd": "channel-group 1 mode active", "ver": "IOS/IOS-XE"}},
            {"feature": "查看聚合状态",
             "huawei": {"cmd": "display eth-trunk 1", "ver": "VRP V5/V8"},
             "h3c": {"cmd": "display link-aggregation summary", "ver": "Comware V5/V7"},
             "cisco": {"cmd": "show etherchannel summary", "ver": "IOS/IOS-XE"}},
        ],
    },

    "stp": {
        "name": "STP",
        "desc": "生成树协议使能、模式、根桥与边缘端口配置。",
        "entries": [
            {"feature": "启用STP",
             "huawei": {"cmd": "stp enable", "ver": "VRP V5/V8"},
             "h3c": {"cmd": "stp enable", "ver": "Comware V5/V7"},
             "cisco": {"cmd": "spanning-tree vlan 10", "ver": "IOS/IOS-XE"}},
            {"feature": "配置STP模式",
             "huawei": {"cmd": "stp mode rstp", "ver": "VRP V5/V8"},
             "h3c": {"cmd": "stp mode rstp", "ver": "Comware V5/V7"},
             "cisco": {"cmd": "spanning-tree mode rapid-pvst", "ver": "IOS/IOS-XE"}},
            {"feature": "配置根桥",
             "huawei": {"cmd": "stp root primary", "ver": "VRP V5/V8"},
             "h3c": {"cmd": "stp root primary", "ver": "Comware V5/V7"},
             "cisco": {"cmd": "spanning-tree vlan 10 root primary", "ver": "IOS/IOS-XE"}},
            {"feature": "配置优先级",
             "huawei": {"cmd": "stp priority 0", "ver": "VRP V5/V8"},
             "h3c": {"cmd": "stp priority 0", "ver": "Comware V5/V7"},
             "cisco": {"cmd": "spanning-tree vlan 10 priority 0", "ver": "IOS/IOS-XE"}},
            {"feature": "配置边缘端口",
             "huawei": {"cmd": "stp edged-port enable", "ver": "VRP V5/V8"},
             "h3c": {"cmd": "stp edged-port", "ver": "Comware V5/V7"},
             "cisco": {"cmd": "spanning-tree portfast", "ver": "IOS/IOS-XE"}},
            {"feature": "查看STP状态",
             "huawei": {"cmd": "display stp brief", "ver": "VRP V5/V8"},
             "h3c": {"cmd": "display stp brief", "ver": "Comware V5/V7"},
             "cisco": {"cmd": "show spanning-tree summary", "ver": "IOS/IOS-XE"}},
            {"feature": "查看STP端口",
             "huawei": {"cmd": "display stp interface GE0/0/1", "ver": "VRP V5/V8"},
             "h3c": {"cmd": "display stp interface GE1/0/1", "ver": "Comware V5/V7"},
             "cisco": {"cmd": "show spanning-tree interface G0/1", "ver": "IOS/IOS-XE"}},
        ],
    },

    "ospf": {
        "name": "OSPF",
        "desc": "OSPF 路由协议进程、宣告网段、区域与开销配置。",
        "entries": [
            {"feature": "启用OSPF",
             "huawei": {"cmd": "ospf 1 router-id 1.1.1.1", "ver": "VRP V5/V8"},
             "h3c": {"cmd": "ospf 1 router-id 1.1.1.1", "ver": "Comware V5/V7"},
             "cisco": {"cmd": "router ospf 1", "ver": "IOS/IOS-XE",
                       "note": "思科 router-id 需在 router ospf 视图下用 router-id 1.1.1.1 单独配置"}},
            {"feature": "宣告网段",
             "huawei": {"cmd": "network 192.168.1.0 0.0.0.255", "ver": "VRP V5/V8"},
             "h3c": {"cmd": "network 192.168.1.0 0.0.0.255", "ver": "Comware V5/V7"},
             "cisco": {"cmd": "network 192.168.1.0 0.0.0.255 area 0", "ver": "IOS/IOS-XE"}},
            {"feature": "配置区域",
             "huawei": {"cmd": "area 0", "ver": "VRP V5/V8"},
             "h3c": {"cmd": "area 0", "ver": "Comware V5/V7"},
             "cisco": {"cmd": "area 0", "ver": "IOS/IOS-XE"}},
            {"feature": "配置Stub区域",
             "huawei": {"cmd": "stub", "ver": "VRP V5/V8"},
             "h3c": {"cmd": "stub", "ver": "Comware V5/V7"},
             "cisco": {"cmd": "area 1 stub", "ver": "IOS/IOS-XE"}},
            {"feature": "配置NSSA",
             "huawei": {"cmd": "nssa", "ver": "VRP V5/V8"},
             "h3c": {"cmd": "nssa", "ver": "Comware V5/V7"},
             "cisco": {"cmd": "area 1 nssa", "ver": "IOS/IOS-XE"}},
            {"feature": "配置开销",
             "huawei": {"cmd": "ospf cost 10", "ver": "VRP V5/V8"},
             "h3c": {"cmd": "ospf cost 10", "ver": "Comware V5/V7"},
             "cisco": {"cmd": "ip ospf cost 10", "ver": "IOS/IOS-XE"}},
            {"feature": "查看OSPF邻居",
             "huawei": {"cmd": "display ospf peer brief", "ver": "VRP V5/V8"},
             "h3c": {"cmd": "display ospf peer", "ver": "Comware V5/V7"},
             "cisco": {"cmd": "show ip ospf neighbor", "ver": "IOS/IOS-XE"}},
        ],
    },

    "ospfv3": {
        "name": "OSPFv3",
        "desc": "OSPFv3（IPv6 路由）进程与接口使能。",
        "entries": [
            {"feature": "OSPFv3进程",
             "huawei": {"cmd": "ospfv3 1", "ver": "VRP V5/V8"},
             "h3c": {"cmd": "ospfv3 1", "ver": "Comware V5/V7"},
             "cisco": {"cmd": "ipv6 router ospf 1", "ver": "IOS/IOS-XE"}},
            {"feature": "OSPFv3接口使能",
             "huawei": {"cmd": "ospfv3 1 area 0（接口视图）", "ver": "VRP V5/V8"},
             "h3c": {"cmd": "ospfv3 1 area 0（接口视图）", "ver": "Comware V5/V7"},
             "cisco": {"cmd": "ipv6 ospf 1 area 0（接口视图）", "ver": "IOS/IOS-XE"}},
        ],
    },

    "bgp": {
        "name": "BGP",
        "desc": "BGP 路由协议命令。IPv4 单播地址族代际差异：VRP V5 默认处于 IPv4 单播地址族，"
               "可直接配置 network/peer；VRP V8 需显式进入 ipv4-family unicast；"
               "Comware V7 需进入 address-family ipv4 unicast 并执行 peer x enable。",
        "entries": [
            {"feature": "启用BGP",
             "huawei": {"cmd": "bgp 65001", "ver": "VRP V5/V8"},
             "h3c": {"cmd": "bgp 65001", "ver": "Comware V5/V7"},
             "cisco": {"cmd": "router bgp 65001", "ver": "IOS/IOS-XE"}},
            {"feature": "配置邻居",
             "huawei": {"cmd": "peer 10.1.1.2 as-number 65002", "ver": "VRP V5/V8"},
             "h3c": {"cmd": "peer 10.1.1.2 as-number 65002", "ver": "Comware V5/V7"},
             "cisco": {"cmd": "neighbor 10.1.1.2 remote-as 65002", "ver": "IOS/IOS-XE"}},
            {"feature": "宣告网段",
             "huawei": {"cmd": "network 192.168.1.0 255.255.255.0", "ver": "VRP V5/V8"},
             "h3c": {"cmd": "network 192.168.1.0 24", "ver": "Comware V5/V7"},
             "cisco": {"cmd": "network 192.168.1.0 mask 255.255.255.0", "ver": "IOS/IOS-XE"}},
            {"feature": "配置更新源",
             "huawei": {"cmd": "peer 10.1.1.2 connect-interface LoopBack0", "ver": "VRP V5/V8"},
             "h3c": {"cmd": "peer 10.1.1.2 connect-interface LoopBack0", "ver": "Comware V5/V7"},
             "cisco": {"cmd": "neighbor 10.1.1.2 update-source Loopback0", "ver": "IOS/IOS-XE"}},
            {"feature": "EBGP多跳",
             "huawei": {"cmd": "peer 10.1.1.2 ebgp-max-hop 2", "ver": "VRP V5/V8"},
             "h3c": {"cmd": "peer 10.1.1.2 ebgp-max-hop 2", "ver": "Comware V5/V7"},
             "cisco": {"cmd": "neighbor 10.1.1.2 ebgp-multihop 2", "ver": "IOS/IOS-XE"}},
            {"feature": "进入IPv4单播地址族",
             "huawei": {"cmd": "ipv4-family unicast", "ver": "VRP V8",
                        "note": "VRP V5 默认处于 IPv4 单播地址族，可直接配置 network/peer；VRP V8 需显式进入本视图"},
             "h3c": {"cmd": "address-family ipv4 unicast", "ver": "Comware V7",
                     "note": "进入后需执行 peer x enable 使能邻居"},
             "cisco": {"cmd": "address-family ipv4 unicast", "ver": "IOS/IOS-XE",
                       "note": "思科默认 IPv4 单播地址族已激活，跨地址族场景才需 neighbor x activate（以当期文档为准）"}},
            {"feature": "查看BGP邻居",
             "huawei": {"cmd": "display bgp peer", "ver": "VRP V5/V8"},
             "h3c": {"cmd": "display bgp peer", "ver": "Comware V5/V7"},
             "cisco": {"cmd": "show ip bgp summary", "ver": "IOS/IOS-XE"}},
            {"feature": "查看BGP路由",
             "huawei": {"cmd": "display bgp routing-table", "ver": "VRP V5/V8"},
             "h3c": {"cmd": "display bgp routing-table", "ver": "Comware V5/V7"},
             "cisco": {"cmd": "show ip bgp", "ver": "IOS/IOS-XE"}},
        ],
    },

    "isis": {
        "name": "IS-IS",
        "desc": "IS-IS 路由协议进程、网络实体 NET 与开销样式配置。",
        "entries": [
            {"feature": "启用IS-IS进程",
             "huawei": {"cmd": "isis 1", "ver": "VRP V5/V8"},
             "h3c": {"cmd": "isis 1", "ver": "Comware V5/V7"},
             "cisco": {"cmd": "router isis 1", "ver": "IOS/IOS-XE"}},
            {"feature": "配置网络实体NET",
             "huawei": {"cmd": "network-entity 49.0001.0000.0000.0001.00", "ver": "VRP V5/V8"},
             "h3c": {"cmd": "network-entity 49.0001.0000.0000.0001.00", "ver": "Comware V5/V7"},
             "cisco": {"cmd": "net 49.0001.0000.0000.0001.00", "ver": "IOS/IOS-XE"}},
            {"feature": "开销样式wide",
             "huawei": {"cmd": "cost-style wide", "ver": "VRP V5/V8",
                        "note": "承载 SRv6 / 宽度量需 wide 样式"},
             "h3c": {"cmd": "cost-style wide", "ver": "Comware V5/V7"},
             "cisco": {"cmd": "metric-style wide", "ver": "IOS/IOS-XE"}},
            {"feature": "查看IS-IS邻居",
             "huawei": {"cmd": "display isis peer", "ver": "VRP V5/V8", "note": "以厂商当期文档为准"},
             "h3c": {"cmd": "display isis peer", "ver": "Comware V5/V7", "note": "以厂商当期文档为准"},
             "cisco": {"cmd": "show isis neighbors", "ver": "IOS/IOS-XE", "note": "以厂商当期文档为准"}},
        ],
    },

    "static": {
        "name": "静态路由",
        "desc": "静态/默认路由与路由表查看。优先级口径（不可混用）：华为 VRP / H3C Comware 用 "
               "preference（值越小越优先，静态默认 60）；思科 IOS 用 Administrative Distance"
               "（AD，值越小越优先，静态默认 1）。",
        "entries": [
            {"feature": "静态路由",
             "huawei": {"cmd": "ip route-static 192.168.2.0 24 192.168.1.2", "ver": "VRP V5/V8"},
             "h3c": {"cmd": "ip route-static 192.168.2.0 24 192.168.1.2", "ver": "Comware V5/V7"},
             "cisco": {"cmd": "ip route 192.168.2.0 255.255.255.0 192.168.1.2", "ver": "IOS/IOS-XE"}},
            {"feature": "默认路由",
             "huawei": {"cmd": "ip route-static 0.0.0.0 0.0.0.0 192.168.1.2", "ver": "VRP V5/V8"},
             "h3c": {"cmd": "ip route-static 0.0.0.0 0.0.0.0 192.168.1.2", "ver": "Comware V5/V7"},
             "cisco": {"cmd": "ip route 0.0.0.0 0.0.0.0 192.168.1.2", "ver": "IOS/IOS-XE"}},
            {"feature": "查看路由表",
             "huawei": {"cmd": "display ip routing-table", "ver": "VRP V5/V8"},
             "h3c": {"cmd": "display ip routing-table", "ver": "Comware V5/V7"},
             "cisco": {"cmd": "show ip route", "ver": "IOS/IOS-XE"}},
            {"feature": "配置路由优先级",
             "huawei": {"cmd": "ip route-static 192.168.2.0 24 192.168.1.2 preference 60", "ver": "VRP V5/V8",
                        "note": "preference 值越小越优先，静态默认 60"},
             "h3c": {"cmd": "ip route-static 192.168.2.0 24 192.168.1.2 preference 60", "ver": "Comware V5/V7",
                     "note": "preference 值越小越优先，静态默认 60"},
             "cisco": {"cmd": "ip route 192.168.2.0 255.255.255.0 192.168.1.2 1", "ver": "IOS/IOS-XE",
                       "note": "尾随数值为 AD（Administrative Distance），静态默认 1，非 preference 口径"}},
        ],
    },

    "acl": {
        "name": "ACL",
        "desc": "ACL 创建、规则与在接口上的应用。",
        "entries": [
            {"feature": "创建ACL",
             "huawei": {"cmd": "acl number 3000", "ver": "VRP V5/V8"},
             "h3c": {"cmd": "acl number 3000", "ver": "Comware V5/V7"},
             "cisco": {"cmd": "ip access-list extended ACL_NAME", "ver": "IOS/IOS-XE"}},
            {"feature": "允许规则",
             "huawei": {"cmd": "rule permit tcp source 192.168.1.0 0.0.0.255", "ver": "VRP V5/V8"},
             "h3c": {"cmd": "rule permit tcp source 192.168.1.0 0.0.0.255", "ver": "Comware V5/V7"},
             "cisco": {"cmd": "permit tcp 192.168.1.0 0.0.0.255", "ver": "IOS/IOS-XE"}},
            {"feature": "拒绝规则",
             "huawei": {"cmd": "rule deny ip source any", "ver": "VRP V5/V8"},
             "h3c": {"cmd": "rule deny ip source any", "ver": "Comware V5/V7"},
             "cisco": {"cmd": "deny ip any any", "ver": "IOS/IOS-XE"}},
            {"feature": "应用ACL(入)",
             "huawei": {"cmd": "traffic-filter inbound acl 3000", "ver": "VRP V5/V8"},
             "h3c": {"cmd": "packet-filter 3000 inbound", "ver": "Comware V5/V7"},
             "cisco": {"cmd": "ip access-group ACL_NAME in", "ver": "IOS/IOS-XE"}},
            {"feature": "应用ACL(出)",
             "huawei": {"cmd": "traffic-filter outbound acl 3000", "ver": "VRP V5/V8"},
             "h3c": {"cmd": "packet-filter 3000 outbound", "ver": "Comware V5/V7"},
             "cisco": {"cmd": "ip access-group ACL_NAME out", "ver": "IOS/IOS-XE"}},
            {"feature": "查看ACL",
             "huawei": {"cmd": "display acl 3000", "ver": "VRP V5/V8"},
             "h3c": {"cmd": "display acl 3000", "ver": "Comware V5/V7"},
             "cisco": {"cmd": "show access-lists", "ver": "IOS/IOS-XE"}},
        ],
    },

    "vrrp": {
        "name": "VRRP",
        "desc": "VRRP 冗余网关配置。注意：思科 standby 组号 ip 为 HSRP 语法，"
               "原生 VRRP 用 vrrp 组号 ip（以第十六节口径为准）。",
        "entries": [
            {"feature": "配置VRRP",
             "huawei": {"cmd": "vrrp vrid 10 virtual-ip 192.168.10.1", "ver": "VRP V5/V8"},
             "h3c": {"cmd": "vrrp vrid 10 virtual-ip 192.168.10.1", "ver": "Comware V5/V7"},
             "cisco": {"cmd": "vrrp 10 ip 192.168.10.1", "ver": "IOS/IOS-XE",
                       "note": "思科 HSRP 用 standby 10 ip，此处为原生 VRRP 语法"}},
            {"feature": "配置优先级",
             "huawei": {"cmd": "vrrp vrid 10 priority 120", "ver": "VRP V5/V8"},
             "h3c": {"cmd": "vrrp vrid 10 priority 120", "ver": "Comware V5/V7"},
             "cisco": {"cmd": "vrrp 10 priority 120", "ver": "IOS/IOS-XE"}},
            {"feature": "配置抢占",
             "huawei": {"cmd": "vrrp vrid 10 preempt-mode timer delay 20", "ver": "VRP V5/V8"},
             "h3c": {"cmd": "vrrp vrid 10 preempt-mode timer delay 20", "ver": "Comware V5/V7"},
             "cisco": {"cmd": "vrrp 10 preempt", "ver": "IOS/IOS-XE"}},
            {"feature": "查看VRRP",
             "huawei": {"cmd": "display vrrp brief", "ver": "VRP V5/V8"},
             "h3c": {"cmd": "display vrrp brief", "ver": "Comware V5/V7"},
             "cisco": {"cmd": "show vrrp brief", "ver": "IOS/IOS-XE"}},
        ],
    },

    "aaa": {
        "name": "用户与AAA",
        "desc": "SSH、本地用户、VTY 与认证模式配置。H3C 用户权限代际差异：Comware V5 用 "
               "authorization-attribute level 3；Comware V7 用 authorization-attribute "
               "user-role network-admin。",
        "entries": [
            {"feature": "配置SSH",
             "huawei": {"cmd": "stelnet server enable", "ver": "VRP V5/V8"},
             "h3c": {"cmd": "ssh server enable", "ver": "Comware V5/V7"},
             "cisco": {"cmd": "ip domain-name + crypto key generate rsa", "ver": "IOS/IOS-XE",
                       "note": "思科还需 ip ssh version 2、username ... secret、line vty transport input ssh"}},
            {"feature": "配置用户",
             "huawei": {"cmd": "local-user admin password cipher XXX", "ver": "VRP V5/V8"},
             "h3c": {"cmd": "local-user admin password cipher XXX", "ver": "Comware V5/V7"},
             "cisco": {"cmd": "username admin secret XXX", "ver": "IOS/IOS-XE"}},
            {"feature": "配置用户权限",
             "huawei": {"cmd": "local-user admin privilege level 15", "ver": "VRP V5/V8"},
             "h3c": {"cmd": "local-user admin authorization-attribute level 3", "ver": "Comware V5",
                     "note": "Comware V7 改为 local-user admin authorization-attribute user-role network-admin"},
             "cisco": {"cmd": "username admin privilege 15", "ver": "IOS/IOS-XE"}},
            {"feature": "配置VTY",
             "huawei": {"cmd": "user-interface vty 0 4", "ver": "VRP V5/V8"},
             "h3c": {"cmd": "user-interface vty 0 4", "ver": "Comware V5/V7"},
             "cisco": {"cmd": "line vty 0 4", "ver": "IOS/IOS-XE"}},
            {"feature": "配置认证模式",
             "huawei": {"cmd": "authentication-mode aaa", "ver": "VRP V5/V8"},
             "h3c": {"cmd": "authentication-mode scheme", "ver": "Comware V5/V7"},
             "cisco": {"cmd": "login local", "ver": "IOS/IOS-XE"}},
        ],
    },

    "nat": {
        "name": "NAT",
        "desc": "NAT 地址转换命令。思科 ip nat pool 必须带 netmask。"
               "华为/H3C 无需显式标记内外接口（在 nat outbound / nat server 中直接指定）。",
        "entries": [
            {"feature": "NAT地址组",
             "huawei": {"cmd": "nat address-group 1 202.1.1.10 202.1.1.20", "ver": "VRP V5/V8"},
             "h3c": {"cmd": "nat address-group 1 202.1.1.10 202.1.1.20", "ver": "Comware V5/V7"},
             "cisco": {"cmd": "ip nat pool POOL1 202.1.1.10 202.1.1.20 netmask 255.255.255.0", "ver": "IOS/IOS-XE",
                       "note": "思科地址池必须带 netmask"}},
            {"feature": "动态NAT",
             "huawei": {"cmd": "nat outbound 2000 address-group 1", "ver": "VRP V5/V8"},
             "h3c": {"cmd": "nat outbound 2000 address-group 1", "ver": "Comware V5/V7"},
             "cisco": {"cmd": "ip nat inside source list 1 pool POOL1 overload", "ver": "IOS/IOS-XE"}},
            {"feature": "静态NAT",
             "huawei": {"cmd": "nat server protocol tcp global 202.1.1.10 80 inside 192.168.1.10 80", "ver": "VRP V5/V8"},
             "h3c": {"cmd": "nat server protocol tcp global 202.1.1.10 80 inside 192.168.1.10 80", "ver": "Comware V5/V7"},
             "cisco": {"cmd": "ip nat inside source static tcp 192.168.1.10 80 202.1.1.10 80", "ver": "IOS/IOS-XE"}},
            {"feature": "NAT内部接口",
             "huawei": {"cmd": "（无此命令，接口视图直接配 nat outbound/nat server）", "ver": "VRP V5/V8"},
             "h3c": {"cmd": "（无此命令，接口视图直接配 nat outbound/nat server）", "ver": "Comware V5/V7"},
             "cisco": {"cmd": "ip nat inside", "ver": "IOS/IOS-XE"}},
            {"feature": "NAT外部接口",
             "huawei": {"cmd": "（无此命令，接口视图直接配 nat outbound/nat server）", "ver": "VRP V5/V8"},
             "h3c": {"cmd": "（无此命令，接口视图直接配 nat outbound/nat server）", "ver": "Comware V5/V7"},
             "cisco": {"cmd": "ip nat outside", "ver": "IOS/IOS-XE"}},
        ],
    },

    "ipv6": {
        "name": "IPv6基础",
        "desc": "IPv6 全局使能、接口地址、静态路由、BGP IPv6 地址族、ACL6 与邻居发现。",
        "entries": [
            {"feature": "全局使能IPv6",
             "huawei": {"cmd": "ipv6", "ver": "VRP V5/V8",
                        "note": "VRP V5 需先 ipv6 使能；VRP V8 默认使能"},
             "h3c": {"cmd": "ipv6", "ver": "Comware V5/V7"},
             "cisco": {"cmd": "ipv6 unicast-routing", "ver": "IOS/IOS-XE"}},
            {"feature": "接口配置IPv6地址",
             "huawei": {"cmd": "ipv6 address 2001:db8::1 64", "ver": "VRP V5/V8",
                        "note": "VRP V5 以空格写法为主（2001:db8::1 64），VRP V8 支持斜杠写法（2001:db8::1/64）"},
             "h3c": {"cmd": "ipv6 address 2001:db8::1/64", "ver": "Comware V5/V7"},
             "cisco": {"cmd": "ipv6 address 2001:db8::1/64", "ver": "IOS/IOS-XE"}},
            {"feature": "IPv6静态路由",
             "huawei": {"cmd": "ipv6 route-static 2001:db8:2:: 64 2001:db8:1::2", "ver": "VRP V5/V8"},
             "h3c": {"cmd": "ipv6 route-static 2001:db8:2:: 64 2001:db8:1::2", "ver": "Comware V5/V7"},
             "cisco": {"cmd": "ipv6 route 2001:db8:2::/64 2001:db8:1::2", "ver": "IOS/IOS-XE"}},
            {"feature": "查看IPv6路由表",
             "huawei": {"cmd": "display ipv6 routing-table", "ver": "VRP V5/V8"},
             "h3c": {"cmd": "display ipv6 routing-table", "ver": "Comware V5/V7"},
             "cisco": {"cmd": "show ipv6 route", "ver": "IOS/IOS-XE"}},
            {"feature": "BGP IPv6地址族",
             "huawei": {"cmd": "ipv6-family unicast", "ver": "VRP V5/V8"},
             "h3c": {"cmd": "ipv6-family unicast", "ver": "Comware V5/V7"},
             "cisco": {"cmd": "address-family ipv6 unicast", "ver": "IOS/IOS-XE"}},
            {"feature": "BGP IPv6邻居",
             "huawei": {"cmd": "peer 2001:db8::2 as-number 65002", "ver": "VRP V5/V8"},
             "h3c": {"cmd": "peer 2001:db8::2 as-number 65002", "ver": "Comware V5/V7"},
             "cisco": {"cmd": "neighbor 2001:db8::2 remote-as 65002", "ver": "IOS/IOS-XE"}},
            {"feature": "BGP IPv6邻居使能",
             "huawei": {"cmd": "peer 2001:db8::2 enable", "ver": "VRP V5/V8"},
             "h3c": {"cmd": "peer 2001:db8::2 enable", "ver": "Comware V5/V7"},
             "cisco": {"cmd": "neighbor 2001:db8::2 activate", "ver": "IOS/IOS-XE"}},
            {"feature": "ACL6创建",
             "huawei": {"cmd": "acl ipv6 number 3000", "ver": "VRP V5/V8"},
             "h3c": {"cmd": "acl ipv6 number 3000", "ver": "Comware V5/V7"},
             "cisco": {"cmd": "ipv6 access-list ACL6", "ver": "IOS/IOS-XE"}},
            {"feature": "ACL6规则",
             "huawei": {"cmd": "rule permit ipv6 source 2001:db8::/64 any", "ver": "VRP V5/V8"},
             "h3c": {"cmd": "rule permit ipv6 source 2001:db8::/64 any", "ver": "Comware V5/V7"},
             "cisco": {"cmd": "permit ipv6 2001:db8::/64 any", "ver": "IOS/IOS-XE"}},
            {"feature": "邻居发现表(ND)",
             "huawei": {"cmd": "display ipv6 neighbors", "ver": "VRP V5/V8"},
             "h3c": {"cmd": "display ipv6 neighbors", "ver": "Comware V5/V7"},
             "cisco": {"cmd": "show ipv6 neighbors", "ver": "IOS/IOS-XE"}},
            {"feature": "IPv6接口信息",
             "huawei": {"cmd": "display ipv6 interface", "ver": "VRP V5/V8"},
             "h3c": {"cmd": "display ipv6 interface", "ver": "Comware V5/V7"},
             "cisco": {"cmd": "show ipv6 interface", "ver": "IOS/IOS-XE"}},
        ],
    },

    "srv6": {
        "name": "SRv6基础",
        "desc": "SRv6 基础命令（基线：华为 VRP V8、H3C Comware V7、思科 IOS-XR）。"
               "华为服务 SID 行为关键字用点号（end.dt4），H3C/思科用连字符（end-dt4）。"
               "逐条差异以厂商当期文档为准。",
        "entries": [
            {"feature": "全局使能SRv6",
             "huawei": {"cmd": "segment-routing ipv6", "ver": "VRP V8"},
             "h3c": {"cmd": "segment-routing ipv6", "ver": "Comware V7"},
             "cisco": {"cmd": "segment-routing → srv6", "ver": "IOS-XR",
                       "note": "思科为层级配置：segment-routing 下进入 srv6 子视图"}},
            {"feature": "定义Locator",
             "huawei": {"cmd": "locator PE1 ipv6-prefix 2001:DB8:1::1 64 static 32", "ver": "VRP V8"},
             "h3c": {"cmd": "locator loc1 ipv6-prefix 2001:DB8:1::1 64 static 32", "ver": "Comware V7"},
             "cisco": {"cmd": "locator LOC1 → micro-segment behavior unode psp-usd → prefix 2001:DB8:1::/64", "ver": "IOS-XR",
                       "note": "思科 Locator 需显式指定 behavior 与 prefix"}},
            {"feature": "End行为指定",
             "huawei": {"cmd": "opcode 1 end psp", "ver": "VRP V8"},
             "h3c": {"cmd": "opcode 1 end psp", "ver": "Comware V7"},
             "cisco": {"cmd": "micro-segment behavior unode psp-usd", "ver": "IOS-XR"}},
            {"feature": "服务SID行为关键字",
             "huawei": {"cmd": "opcode 2 end.dt4 vpn-instance vpna", "ver": "VRP V8",
                        "note": "华为行为用点号 end.dt4"},
             "h3c": {"cmd": "opcode 2 end-dt4 vpn-instance vpna", "ver": "Comware V7",
                     "note": "H3C 行为用连字符 end-dt4"},
             "cisco": {"cmd": "end-dt4（在 locator 下以行为名指定）", "ver": "IOS-XR",
                       "note": "思科行为名用连字符，配置入口以当期文档为准"}},
            {"feature": "IS-IS使能SRv6",
             "huawei": {"cmd": "isis 1 视图下 segment-routing ipv6 locator PE1", "ver": "VRP V8",
                        "note": "华为直接在 isis 视图下使能"},
             "h3c": {"cmd": "address-family ipv6 unicast 视图下 segment-routing ipv6 locator loc1", "ver": "Comware V7",
                     "note": "H3C 在 IPv6 地址族视图下使能"},
             "cisco": {"cmd": "router isis → address-family ipv6 unicast → segment-routing srv6 → locator LOC1", "ver": "IOS-XR"}},
            {"feature": "TE Policy配置入口",
             "huawei": {"cmd": "segment-routing ipv6 → srv6-te-policy", "ver": "VRP V8"},
             "h3c": {"cmd": "segment-routing ipv6 → traffic-engineering → policy", "ver": "Comware V7"},
             "cisco": {"cmd": "segment-routing → traffic-eng → policies", "ver": "IOS-XR"}},
            {"feature": "查看Locator与SID",
             "huawei": {"cmd": "display segment-routing ipv6 locator", "ver": "VRP V8"},
             "h3c": {"cmd": "display segment-routing ipv6 locator", "ver": "Comware V7"},
             "cisco": {"cmd": "show segment-routing srv6 locator", "ver": "IOS-XR"}},
        ],
    },

    "diag": {
        "name": "诊断",
        "desc": "连通性与状态诊断命令。思科 IOS 无通用 show alarms："
               "硬件告警用 show environment，日志告警用 show logging。",
        "entries": [
            {"feature": "Ping",
             "huawei": {"cmd": "ping 192.168.1.1", "ver": "VRP V5/V8"},
             "h3c": {"cmd": "ping 192.168.1.1", "ver": "Comware V5/V7"},
             "cisco": {"cmd": "ping 192.168.1.1", "ver": "IOS/IOS-XE"}},
            {"feature": "Traceroute",
             "huawei": {"cmd": "tracert 192.168.1.1", "ver": "VRP V5/V8"},
             "h3c": {"cmd": "tracert 192.168.1.1", "ver": "Comware V5/V7"},
             "cisco": {"cmd": "traceroute 192.168.1.1", "ver": "IOS/IOS-XE"}},
            {"feature": "查看ARP表",
             "huawei": {"cmd": "display arp", "ver": "VRP V5/V8"},
             "h3c": {"cmd": "display arp", "ver": "Comware V5/V7"},
             "cisco": {"cmd": "show arp", "ver": "IOS/IOS-XE"}},
            {"feature": "查看MAC表",
             "huawei": {"cmd": "display mac-address", "ver": "VRP V5/V8"},
             "h3c": {"cmd": "display mac-address", "ver": "Comware V5/V7"},
             "cisco": {"cmd": "show mac address-table", "ver": "IOS/IOS-XE"}},
            {"feature": "查看CPU",
             "huawei": {"cmd": "display cpu-usage", "ver": "VRP V5/V8"},
             "h3c": {"cmd": "display cpu-usage", "ver": "Comware V5/V7"},
             "cisco": {"cmd": "show processes cpu", "ver": "IOS/IOS-XE"}},
            {"feature": "查看内存",
             "huawei": {"cmd": "display memory-usage", "ver": "VRP V5/V8"},
             "h3c": {"cmd": "display memory-usage", "ver": "Comware V5/V7"},
             "cisco": {"cmd": "show processes memory", "ver": "IOS/IOS-XE"}},
            {"feature": "查看日志",
             "huawei": {"cmd": "display logbuffer", "ver": "VRP V5/V8"},
             "h3c": {"cmd": "display logbuffer", "ver": "Comware V5/V7"},
             "cisco": {"cmd": "show logging", "ver": "IOS/IOS-XE"}},
            {"feature": "查看告警",
             "huawei": {"cmd": "display alarm active", "ver": "VRP V5/V8"},
             "h3c": {"cmd": "display alarm active", "ver": "Comware V5/V7"},
             "cisco": {"cmd": "（无通用 show alarms）", "ver": "IOS/IOS-XE",
                       "note": "硬件告警用 show environment，日志告警用 show logging"}},
            {"feature": "抓包",
             "huawei": {"cmd": "capture-packet interface GigabitEthernet 0/0/1", "ver": "VRP V5/V8"},
             "h3c": {"cmd": "capture-packet interface GigabitEthernet 1/0/1", "ver": "Comware V5/V7"},
             "cisco": {"cmd": "（需配置 SPAN）", "ver": "IOS/IOS-XE",
                       "note": "思科通过 monitor session 配置端口镜像后再抓包"}},
            {"feature": "Telnet测试",
             "huawei": {"cmd": "（无此命令）", "ver": "VRP V5/V8", "note": "以厂商当期文档为准"},
             "h3c": {"cmd": "（无此命令）", "ver": "Comware V5/V7", "note": "以厂商当期文档为准"},
             "cisco": {"cmd": "telnet 192.168.1.1 80", "ver": "IOS/IOS-XE"}},
        ],
    },
}


# ---------------------------------------------------------------------------
# 工具函数
# ---------------------------------------------------------------------------
def normalize_vendor(text):
    """把厂商名归一化为规范 key，未知返回 None。"""
    if not text:
        return None
    return VENDOR_ALIAS.get(text.strip().lower())


def normalize_category(text):
    """把类别名（key 或中文名）归一化为类别 key，未知返回 None。"""
    if not text:
        return None
    t = text.strip().lower()
    for key, cat in CATEGORIES.items():
        if t == key or t == cat["name"].lower():
            return key
    return None


def print_single(vendor_key, cat_key):
    """单厂商模式：列出某厂商在某类别下的命令。"""
    cat = CATEGORIES[cat_key]
    print(f"类别「{cat['name']}」—— {VENDORS[vendor_key]} 命令（共 {len(cat['entries'])} 条）")
    if cat.get("desc"):
        print(f"说明：{cat['desc']}")
    print("-" * 70)
    for i, e in enumerate(cat["entries"], 1):
        c = e[vendor_key]
        print(f"{i:>2}. {e['feature']}")
        print(f"    命令：{c['cmd']}")
        print(f"    版本：{c['ver']}")
        if c.get("note"):
            print(f"    说明：{c['note']}")


def print_compare(cat_key):
    """对照模式：输出三厂商命令对照表。"""
    cat = CATEGORIES[cat_key]
    print(f"三厂商「{cat['name']}」命令对照表（共 {len(cat['entries'])} 条）")
    if cat.get("desc"):
        print(f"说明：{cat['desc']}")
    print("=" * 70)
    for i, e in enumerate(cat["entries"], 1):
        print(f"[{i}] {e['feature']}")
        for v in ("huawei", "h3c", "cisco"):
            c = e[v]
            print(f"    {VENDORS[v]:<12} {c['ver']:<12} {c['cmd']}")
            if c.get("note"):
                print(f"        └ 说明：{c['note']}")


def print_categories():
    """列出全部命令类别。"""
    print("全部命令类别（共 %d 类）：" % len(CATEGORIES))
    for key, cat in CATEGORIES.items():
        print(f"  {key:<10} {cat['name']:<8} 条目 {len(cat['entries']):>2} 条")
    print("\n用法示例：")
    print("  python vendor_cmd_map.py 华为 ospf     # 华为体系 OSPF 命令")
    print("  python vendor_cmd_map.py 对照 vlan     # 三厂商 VLAN 对照表")


# ---------------------------------------------------------------------------
# 自测
# ---------------------------------------------------------------------------
def self_test():
    """内置自测：抽查版本字段、P0 修正与三厂商对照完整性。"""
    errors = []
    total_entries = 0

    # 1) 结构完整性：每个条目的三厂商命令均含 cmd 与 ver 字段
    for cat_key, cat in CATEGORIES.items():
        if not cat["entries"]:
            errors.append(f"类别「{cat['name']}」无命令条目")
        for e in cat["entries"]:
            total_entries += 1
            for v in ("huawei", "h3c", "cisco"):
                c = e[v]
                if not c.get("cmd"):
                    errors.append(f"{cat['name']}/{e['feature']} 缺少 {VENDORS[v]} 命令")
                if not c.get("ver"):
                    errors.append(f"{cat['name']}/{e['feature']} 的 {VENDORS[v]} 命令缺少版本字段")

    def find(cat_key, feature):
        for e in CATEGORIES[cat_key]["entries"]:
            if e["feature"] == feature:
                return e
        return None

    # 2) P0 修正抽查：思科 ip nat pool 带 netmask
    e = find("nat", "NAT地址组")
    if e is None or "netmask" not in e["cisco"]["cmd"]:
        errors.append("P0 修正缺失：思科 ip nat pool 应带 netmask")

    # 3) P0 修正抽查：思科无通用 show alarms
    e = find("diag", "查看告警")
    if e is None or "show environment" not in e["cisco"].get("note", ""):
        errors.append("P0 修正缺失：思科查看告警应标注 show environment / show logging")

    # 4) P0 修正抽查：静态路由 preference 60 vs AD 1 口径
    cat = CATEGORIES["static"]
    if "preference" not in cat["desc"] or "Administrative Distance" not in cat["desc"]:
        errors.append("P0 修正缺失：静态路由优先级口径未标注 preference vs AD")

    # 5) P0 修正抽查：BGP ipv4-family VRP V5/V8 差异
    e = find("bgp", "进入IPv4单播地址族")
    if e is None or "VRP V5" not in e["huawei"].get("note", ""):
        errors.append("P0 修正缺失：BGP ipv4-family 未标注 VRP V5/V8 差异")

    # 6) P0 修正抽查：H3C authorization-attribute V5/V7 差异
    e = find("aaa", "配置用户权限")
    if e is None or "user-role network-admin" not in e["h3c"].get("note", ""):
        errors.append("P0 修正缺失：H3C 用户权限未标注 Comware V5/V7 差异")

    # 7) 版本基线抽查：SRv6 思科为 IOS-XR
    cat = CATEGORIES["srv6"]
    for e in cat["entries"]:
        if e["cisco"]["ver"] != "IOS-XR":
            errors.append(f"SRv6 思科版本基线应为 IOS-XR，实际 {e['cisco']['ver']}")
            break

    # 8) 类别覆盖抽查：任务要求的核心类别必须存在
    required = {"interface", "vlan", "linkagg", "stp", "ospf", "ospfv3", "bgp", "isis",
                "static", "acl", "vrrp", "aaa", "nat", "ipv6", "srv6"}
    missing = required - set(CATEGORIES.keys())
    if missing:
        errors.append(f"缺少必需类别：{sorted(missing)}")

    if errors:
        print("自测失败，共 %d 处问题：" % len(errors))
        for msg in errors:
            print("  - " + msg)
        return 1

    print("自测全部通过")
    print(f"  - 命令条目总数：{total_entries} 条（每条含三厂商命令与版本字段）")
    print(f"  - 类别总数：{len(CATEGORIES)} 类")
    return 0


# ---------------------------------------------------------------------------
# 主流程
# ---------------------------------------------------------------------------
def main(argv):
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

    parser = argparse.ArgumentParser(
        prog="vendor_cmd_map.py",
        description="三厂商网络命令互转查询工具（华为 VRP / H3C Comware / 思科 IOS），"
                    "命令输出强制带版本字段。",
    )
    parser.add_argument("mode", nargs="?", help="查询模式：'类别' 列出全部类别；"
                        "'对照' 三厂商对照；或厂商名（华为 / H3C / 思科）")
    parser.add_argument("category", nargs="?", help="命令类别（可用 key 或中文名）")
    parser.add_argument("--self-test", action="store_true", help="运行内置自测")
    args = parser.parse_args(argv)

    if args.self_test:
        return self_test()

    if not args.mode:
        parser.print_help()
        return 1

    # 列出全部类别
    if args.mode.strip() in ("类别", "列表", "list", "categories"):
        print_categories()
        return 0

    vendor_key = normalize_vendor(args.mode)
    if vendor_key is None and args.mode.strip() not in ("对照", "compare", "对比"):
        print(f"[错误] 无法识别的模式「{args.mode}」，请使用 类别 / 对照 / 华为 / H3C / 思科")
        return 1

    if args.mode.strip() in ("对照", "compare", "对比"):
        cat_key = normalize_category(args.category)
        if cat_key is None:
            print(f"[错误] 无法识别的类别「{args.category}」，请先执行 类别 查看可用类别")
            return 1
        print_compare(cat_key)
        return 0

    # 单厂商模式
    cat_key = normalize_category(args.category)
    if cat_key is None:
        print(f"[错误] 无法识别的类别「{args.category}」，请先执行 类别 查看可用类别")
        return 1
    print_single(vendor_key, cat_key)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
