#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""网工老司机 子网计算器（IPv4 / IPv6 双栈）

纯 Python 3 标准库实现，无第三方依赖，仅使用 ipaddress、argparse、sys。

功能：
  - IPv4：子网划分、前缀汇总（超网聚合）、地址合法性校验
  - IPv6：/48->/64 等细分、前缀汇总、地址合法性校验
  - 特殊提示：/31、/32、/127、/128 等点对点 / 主机路由场景

用法示例：
  python subnet_calc.py subnet 192.168.1.0/24 --new-prefix 26
  python subnet_calc.py summarize 192.168.0.0/24 192.168.1.0/24
  python subnet_calc.py check 10.0.999.0/24
  python subnet_calc.py ipv6-divide 2001:db8:1::/48 --new-prefix 64
  python subnet_calc.py --self-test
"""

import argparse
import ipaddress
import sys

# 子网列表默认最多打印的行数（避免 /48->/64 等大网段刷屏），可用 --limit 0 输出全部
DEFAULT_LIMIT = 16


def setup_stdout():
    """Windows 下将标准输出切换为 UTF-8，避免中文乱码；兼容无 reconfigure 的旧版本。"""
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except (AttributeError, ValueError):
        pass


# ---------------------------------------------------------------------------
# 核心计算（纯函数，便于自测）
# ---------------------------------------------------------------------------

def parse_network(text, strict=False):
    """解析网段，返回 IPv4Network / IPv6Network。

    strict=False 时自动规整主机位（如 192.168.1.5/24 -> 192.168.1.0/24）。
    解析失败抛 ValueError。
    """
    return ipaddress.ip_network(text, strict=strict)


def ipv4_subnet_info(net):
    """返回单个 IPv4 子网的结构化信息字典。"""
    num = net.num_addresses
    if net.prefixlen == 32:
        # /32 主机路由：无可用主机，无广播
        info = {
            "网络号": str(net.network_address),
            "首个可用": str(net.network_address),
            "末个可用": str(net.network_address),
            "广播地址": "无（/32 主机路由）",
            "地址数量": num,
            "可用主机数": 1,
            "提示": "主机路由 /32（单地址，指向具体主机）",
        }
    elif net.prefixlen == 31:
        # /31 点对点链路（RFC 3021）：两个地址均为可用地址，无广播
        info = {
            "网络号": str(net.network_address),
            "首个可用": str(net.network_address),
            "末个可用": str(net.network_address + 1),
            "广播地址": "无（/31 点对点链路）",
            "地址数量": num,
            "可用主机数": num,
            "提示": "点对点链路 /31（RFC 3021，无网络/广播保留）",
        }
    else:
        usable = num - 2
        info = {
            "网络号": str(net.network_address),
            "首个可用": str(net.network_address + 1),
            "末个可用": str(net.broadcast_address - 1),
            "广播地址": str(net.broadcast_address),
            "地址数量": num,
            "可用主机数": usable,
            "提示": "",
        }
    return info


def ipv6_subnet_info(net):
    """返回单个 IPv6 子网的结构化信息字典（IPv6 无广播地址）。"""
    num = net.num_addresses
    first = net.network_address
    last = net.network_address + (num - 1) if num > 1 else net.network_address

    if net.prefixlen == 128:
        tip = "/128 单地址（loopback 或主机地址）"
    elif net.prefixlen == 127:
        tip = "/127 点对点链路"
    else:
        tip = ""

    # IPv6 中网络号本身可用，无广播保留
    return {
        "网络号": str(first),
        "首个可用": str(first),
        "末个可用": str(last),
        "广播地址": "无（IPv6 不使用广播）",
        "地址数量": num,
        "可用主机数": num,
        "提示": tip,
    }


def subnet_info(net):
    """按地址族返回子网信息字典。"""
    if net.version == 4:
        return ipv4_subnet_info(net)
    return ipv6_subnet_info(net)


def do_subnet(network_text, new_prefix):
    """子网划分核心逻辑。

    返回 (原网络, 子网列表)。子网列表可能很长（惰性按需消费由调用方控制）。
    校验失败抛 ValueError。
    """
    net = parse_network(network_text)
    if new_prefix < net.prefixlen:
        raise ValueError(
            f"新前缀长度 /{new_prefix} 小于原前缀 /{net.prefixlen}，"
            "子网划分要求新前缀大于等于原前缀"
        )
    if new_prefix > net.max_prefixlen:
        raise ValueError(
            f"前缀长度 /{new_prefix} 超出地址族上限 /{net.max_prefixlen}"
        )
    subnets = list(net.subnets(new_prefix=new_prefix))
    return net, subnets


def do_summarize(network_texts):
    """前缀汇总核心逻辑。

    按地址族分组后各自聚合，返回 {"v4": [...], "v6": [...]}。
    校验失败抛 ValueError。
    """
    nets = [parse_network(t) for t in network_texts]
    v4 = [n for n in nets if n.version == 4]
    v6 = [n for n in nets if n.version == 6]
    result = {}
    if v4:
        result["v4"] = list(ipaddress.collapse_addresses(v4))
    if v6:
        result["v6"] = list(ipaddress.collapse_addresses(v6))
    return result


def check_address(text):
    """地址合法性校验核心逻辑。

    返回 (是否合法, 判定详情, 版本号或 None)。
    非法时 details 为中文原因说明。
    """
    # 含 '/' 按网段校验
    if "/" in text:
        try:
            net = ipaddress.ip_network(text, strict=True)
            return True, f"合法的规范网络地址（IPv{net.version}）：{net}", net.version
        except ValueError as err1:
            # 再试非严格解析，区分「仅含主机位」与「完全非法」
            try:
                net2 = ipaddress.ip_network(text, strict=False)
                return (
                    True,
                    f"可解析但非规范网络地址（含非零主机位，已规整为 {net2}）",
                    net2.version,
                )
            except ValueError as err2:
                return False, explain_ip_error(text, err2), None
    # 纯地址校验
    try:
        addr = ipaddress.ip_address(text)
        return True, f"合法的单播地址（IPv{addr.version}）：{addr}", addr.version
    except ValueError as err:
        return False, explain_ip_error(text, err), None


def explain_ip_error(text, err):
    """把 ipaddress 的英文报错翻译成中文说明。"""
    msg = str(err)
    lowered = msg.lower()

    # 精确检测 IPv4 点分八位组超范围（部分 Python 版本只笼统报"不是网络"）
    host = text.split("/")[0]
    parts = host.split(".")
    if len(parts) == 4:
        for p in parts:
            if p.isdigit() and int(p) > 255:
                return f"非法：IPv4 八位组（字节）数值 {p} 超出 0~255 范围"
            if p == "" or (not p.isdigit()):
                return f"非法：IPv4 八位组缺失或含非数字字符（第 {parts.index(p) + 1} 段「{p}」）"

    if "octet" in lowered and "not permitted" in lowered:
        return f"非法：八位组（字节）数值超出 0~255 范围（{msg}）"
    if "host bits set" in lowered:
        return f"非法：网络地址含非零主机位，不是规范网络地址（{msg}）"
    if "prefix" in lowered or "netmask" in lowered:
        return f"非法：前缀/掩码长度超出范围（{msg}）"
    if "does not appear to be" in lowered:
        return f"非法：不是有效的 IPv4/IPv6 网络格式（{msg}）"
    if "at most" in lowered or "at least" in lowered or "group" in lowered:
        return f"非法：IPv6 地址分组数量或格式错误（{msg}）"
    return f"非法：{msg}"


# ---------------------------------------------------------------------------
# 输出格式化（CLI 展示层）
# ---------------------------------------------------------------------------

def _print_table(rows):
    """按列打印中文表格（简单空格对齐，不追求 CJK 完美等宽）。"""
    widths = [max(len(str(c)) for c in col) for col in zip(*rows)]
    for row in rows:
        line = "  ".join(str(c).ljust(widths[i]) for i, c in enumerate(row))
        print(line)


def cmd_subnet(network_text, new_prefix, limit, show_all):
    """子网划分命令。"""
    try:
        net, subnets = do_subnet(network_text, new_prefix)
    except ValueError as err:
        print(f"[错误] 子网划分失败：{err}")
        return 1

    total = len(subnets)
    print(f"原网络：{net}  （IPv{net.version}）")
    print(f"目标前缀长度：/{new_prefix}")
    print(f"子网数量：{total}")
    sample = subnets[0]
    print(f"单个子网地址数量：{sample.num_addresses}")

    # 打印前若干个子网
    if limit == 0 or show_all:
        shown = subnets
    else:
        shown = subnets[:limit]

    if net.version == 4:
        header = ["序号", "子网网络号", "首个可用地址", "末个可用地址", "广播地址", "地址数量"]
        rows = [header]
        for i, s in enumerate(shown, 1):
            info = ipv4_subnet_info(s)
            rows.append([
                i,
                f"{s.network_address}/{s.prefixlen}",
                info["首个可用"],
                info["末个可用"],
                info["广播地址"],
                info["地址数量"],
            ])
    else:
        header = ["序号", "子网网络号", "首个可用地址", "末个可用地址", "地址数量"]
        rows = [header]
        for i, s in enumerate(shown, 1):
            info = ipv6_subnet_info(s)
            rows.append([
                i,
                f"{s.network_address}/{s.prefixlen}",
                info["首个可用"],
                info["末个可用"],
                info["地址数量"],
            ])

    _print_table(rows)

    if limit != 0 and not show_all and len(shown) < total:
        print(f"...（仅显示前 {len(shown)} 个，共 {total} 个；--limit 0 或 --all 输出全部）")

    # 特殊场景提示
    tip = subnet_info(sample).get("提示")
    if tip:
        print(f"[提示] {tip}")
    return 0


def cmd_ipv6_divide(network_text, new_prefix, limit, show_all):
    """IPv6 细分命令（强制输入 IPv6 网段）。"""
    try:
        net = parse_network(network_text)
    except ValueError as err:
        print(f"[错误] 无法解析网段：{err}")
        return 1
    if net.version != 6:
        print(f"[错误] 输入 {net} 是 IPv{net.version} 网段，本命令仅支持 IPv6。")
        return 1
    return cmd_subnet(network_text, new_prefix, limit, show_all)


def cmd_summarize(network_texts):
    """前缀汇总命令。"""
    try:
        result = do_summarize(network_texts)
    except ValueError as err:
        print(f"[错误] 前缀汇总失败：{err}")
        return 1

    print(f"输入网段数量：{len(network_texts)}")
    for version_key, label in (("v4", "IPv4"), ("v6", "IPv6")):
        if version_key not in result:
            continue
        agg = result[version_key]
        print(f"\n[{label}] 聚合结果数量：{len(agg)}")
        for n in agg:
            print(f"  {n}")
    return 0


def cmd_check(addresses):
    """地址合法性校验命令。"""
    all_ok = True
    for a in addresses:
        ok, detail, _ = check_address(a)
        mark = "合法" if ok else "非法"
        print(f"[{mark}] {a}")
        print(f"      {detail}")
        if not ok:
            all_ok = False
    return 0 if all_ok else 1


# ---------------------------------------------------------------------------
# 自测
# ---------------------------------------------------------------------------

def self_test():
    """内置自测用例，全部通过返回 0，任一失败返回 1。"""
    cases = []

    def case(name, fn):
        cases.append((name, fn))

    # 1. IPv4 子网划分正确性
    def t_ipv4_subnet():
        net, subnets = do_subnet("192.168.1.0/24", 26)
        assert net == ipaddress.ip_network("192.168.1.0/24"), "原网络解析错误"
        assert len(subnets) == 4, f"期望 4 个子网，实际 {len(subnets)}"
        first = ipv4_subnet_info(subnets[0])
        assert first["网络号"] == "192.168.1.0", first
        assert first["首个可用"] == "192.168.1.1", first
        assert first["末个可用"] == "192.168.1.62", first
        assert first["广播地址"] == "192.168.1.63", first
        assert first["地址数量"] == 64, first
        assert first["可用主机数"] == 62, first

    case("IPv4 子网划分 /24->/26", t_ipv4_subnet)

    # 2. 非法地址回归：10.0.999.0/24 必须判非法
    def t_illegal_ipv4():
        ok, detail, _ = check_address("10.0.999.0/24")
        assert ok is False, "10.0.999.0/24 应判为非法"
        assert "八位组" in detail or "非法" in detail, detail

    case("非法地址回归 10.0.999.0/24", t_illegal_ipv4)

    # 3. IPv6 /48 -> /64 细分
    def t_ipv6_divide():
        net, subnets = do_subnet("2001:db8:1::/48", 64)
        assert net.version == 6
        assert len(subnets) == 65536, f"期望 65536 个子网，实际 {len(subnets)}"
        assert str(subnets[0]) == "2001:db8:1::/64", str(subnets[0])
        assert str(subnets[1]) == "2001:db8:1:1::/64", str(subnets[1])

    case("IPv6 细分 /48->/64（65536 个子网）", t_ipv6_divide)

    # 4. IPv4 前缀汇总正确性
    def t_ipv4_summarize():
        result = do_summarize(["192.168.0.0/24", "192.168.1.0/24"])
        assert result["v4"] == [ipaddress.ip_network("192.168.0.0/23")], result
        # 无法聚合的相邻网段应保持原样
        result2 = do_summarize(["192.168.1.0/24", "192.168.2.0/24"])
        assert len(result2["v4"]) == 2, result2

    case("IPv4 前缀汇总", t_ipv4_summarize)

    # 5. IPv6 前缀汇总正确性
    def t_ipv6_summarize():
        result = do_summarize(["2001:db8:0::/48", "2001:db8:1::/48"])
        assert result["v6"] == [ipaddress.ip_network("2001:db8::/47")], result

    case("IPv6 前缀汇总", t_ipv6_summarize)

    # 6. /127 点对点、/128 loopback 提示
    def t_special_prefixes():
        info127 = ipv6_subnet_info(ipaddress.ip_network("2001:db8::/127"))
        assert "点对点" in info127["提示"], info127
        assert info127["地址数量"] == 2, info127
        info128 = ipv6_subnet_info(ipaddress.ip_network("2001:db8::1/128"))
        assert "loopback" in info128["提示"] or "主机" in info128["提示"], info128
        info31 = ipv4_subnet_info(ipaddress.ip_network("192.168.1.0/31"))
        assert "点对点" in info31["提示"], info31

    case("/127 点对点、/128 loopback、/31 点对点提示", t_special_prefixes)

    # 7. 合法地址校验
    def t_legal_check():
        ok, detail, ver = check_address("192.168.1.1")
        assert ok and ver == 4, (ok, ver)
        ok, detail, ver = check_address("2001:db8::1")
        assert ok and ver == 6, (ok, ver)

    case("合法地址校验", t_legal_check)

    # 执行全部用例
    passed = 0
    for name, fn in cases:
        try:
            fn()
            passed += 1
            print(f"[通过] {name}")
        except AssertionError as err:
            print(f"[失败] {name}：{err}")
        except Exception as err:  # noqa: BLE001 - 自测兜底捕获
            print(f"[失败] {name}：异常 {type(err).__name__}: {err}")

    total = len(cases)
    print(f"\n自测结果：{passed}/{total} 通过")
    if passed == total:
        print("自测全部通过")
        return 0
    return 1


# ---------------------------------------------------------------------------
# CLI 入口
# ---------------------------------------------------------------------------

def build_parser():
    parser = argparse.ArgumentParser(
        prog="subnet_calc.py",
        description="网工老司机子网计算器（IPv4/IPv6 双栈）：子网划分、前缀汇总、地址合法性校验",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=(
            "示例：\n"
            "  python subnet_calc.py subnet 192.168.1.0/24 --new-prefix 26\n"
            "  python subnet_calc.py summarize 192.168.0.0/24 192.168.1.0/24\n"
            "  python subnet_calc.py check 10.0.999.0/24\n"
            "  python subnet_calc.py ipv6-divide 2001:db8:1::/48 --new-prefix 64\n"
            "  python subnet_calc.py --self-test\n"
        ),
    )
    parser.add_argument(
        "--self-test",
        action="store_true",
        help="运行内置自测用例并输出结果（全过返回 0，否则返回 1）",
    )

    sub = parser.add_subparsers(dest="command", help="子命令")

    def add_limit_args(p):
        p.add_argument(
            "--limit",
            type=int,
            default=DEFAULT_LIMIT,
            help=f"最多打印的子网行数（默认 {DEFAULT_LIMIT}，0 表示全部）",
        )
        p.add_argument(
            "--all",
            action="store_true",
            help="输出全部子网（等价于 --limit 0）",
        )

    # subnet：通用子网划分（自动识别 IPv4/IPv6）
    p_sub = sub.add_parser("subnet", help="子网划分（IPv4/IPv6 通用）")
    p_sub.add_argument("network", help="待划分网段，如 192.168.1.0/24")
    p_sub.add_argument("--new-prefix", type=int, required=True, help="目标前缀长度，如 26")
    add_limit_args(p_sub)

    # ipv6-divide：IPv6 细分
    p_v6 = sub.add_parser("ipv6-divide", help="IPv6 网段细分（如 /48 -> /64）")
    p_v6.add_argument("network", help="待细分 IPv6 网段，如 2001:db8:1::/48")
    p_v6.add_argument("--new-prefix", type=int, required=True, help="目标前缀长度，如 64")
    add_limit_args(p_v6)

    # summarize：前缀汇总
    p_sum = sub.add_parser("summarize", help="前缀汇总 / 超网聚合（IPv4/IPv6）")
    p_sum.add_argument("networks", nargs="+", help="待聚合网段列表，如 192.168.0.0/24 192.168.1.0/24")

    # check：地址合法性校验
    p_chk = sub.add_parser("check", help="地址/网段合法性校验")
    p_chk.add_argument("addresses", nargs="+", help="待校验的地址或网段，如 10.0.999.0/24")

    return parser


def main(argv=None):
    setup_stdout()
    parser = build_parser()
    args = parser.parse_args(argv)

    if args.self_test:
        return self_test()

    if args.command is None:
        parser.print_help()
        return 0

    if args.command == "subnet":
        return cmd_subnet(args.network, args.new_prefix, args.limit, args.all)
    if args.command == "ipv6-divide":
        return cmd_ipv6_divide(args.network, args.new_prefix, args.limit, args.all)
    if args.command == "summarize":
        return cmd_summarize(args.networks)
    if args.command == "check":
        return cmd_check(args.addresses)

    parser.print_help()
    return 1


if __name__ == "__main__":
    sys.exit(main())
