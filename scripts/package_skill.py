#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""network-engineer skill 标准打包脚本

将仓库打包为符合 Agent Skills 规范的 `.skill` 压缩包（zip 格式，SKILL.md 位于包根目录）。
包内仅含 skill 运行所需文件，不含开发过程文档与辅助材料。

用法：
    python scripts/package_skill.py            # 输出到仓库上级目录
    python scripts/package_skill.py out/       # 输出到指定目录
"""

import os
import sys
import zipfile

SKILL_NAME = "network-engineer"

# 包内包含的顶层条目（文件或目录）
INCLUDE = [
    "SKILL.md",
    "LICENSE",
    "CHANGELOG.md",
    "ERRATA.md",
    "README.md",
    "README.en.md",
    "references",
    "scripts",
    "tests",
]

# 打包时排除
EXCLUDE_FILES = {"package_skill.py"}          # 打包脚本自身不进包
EXCLUDE_DIRS = {".git", "__pycache__"}

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def collect(root):
    """收集待打包文件，返回 [(包内相对路径, 绝对路径)]。"""
    items = []
    for entry in INCLUDE:
        path = os.path.join(root, entry)
        if not os.path.exists(path):
            print(f"[警告] 跳过不存在的条目: {entry}")
            continue
        if os.path.isfile(path):
            items.append((entry, path))
        else:
            for dirpath, dirnames, filenames in os.walk(path):
                dirnames[:] = [d for d in dirnames if d not in EXCLUDE_DIRS]
                for fn in filenames:
                    if fn in EXCLUDE_FILES:
                        continue
                    full = os.path.join(dirpath, fn)
                    rel = os.path.relpath(full, root)
                    items.append((rel, full))
    return items


def main():
    out_dir = sys.argv[1] if len(sys.argv) > 1 else os.path.dirname(ROOT)
    os.makedirs(out_dir, exist_ok=True)
    output = os.path.join(out_dir, f"{SKILL_NAME}.skill")

    items = collect(ROOT)
    if not items:
        print("[错误] 未收集到任何文件，请检查 INCLUDE 列表")
        return 1

    with zipfile.ZipFile(output, "w", zipfile.ZIP_DEFLATED) as zf:
        for rel, full in items:
            zf.write(full, rel)

    print(f"[完成] 已打包 {len(items)} 个文件 -> {output}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
