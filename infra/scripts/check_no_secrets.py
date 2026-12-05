#!/usr/bin/env python3
"""扫描仓库内是否出现云凭证明文（AccessKey / SecretKey）。

用法：
    python scripts/check_no_secrets.py [路径]      # 默认扫描仓库根

退出码：0 未发现；1 发现命中；2 路径不存在。
只读，不修改任何文件；跳过 .git / .terraform / 二进制文件。
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

PATTERNS = [
    ("AccessKey ID 明文（LTAI 前缀）", re.compile(r"\bLTAI[0-9A-Za-z]{12,}\b")),
    ("access_key 赋值", re.compile(r"(?i)\baccess_?key\s*[=:]\s*[\"'][0-9A-Za-z/+_=]{8,}[\"']")),
    ("secret_key 赋值", re.compile(r"(?i)\bsecret_?key\s*[=:]\s*[\"'][0-9A-Za-z/+_=]{8,}[\"']")),
    ("ALICLOUD_ACCESS_KEY 带真值", re.compile(r"ALICLOUD_ACCESS_KEY\s*=\s*LTAI[0-9A-Za-z]+")),
]

SKIP_DIRS = {".git", ".terraform", ".tf-plugin-cache", "__pycache__", ".pytest_cache", "node_modules"}
SKIP_SUFFIXES = {".zip", ".png", ".jpg", ".jpeg", ".gif", ".ico", ".pdf", ".tfstate", ".out", ".exe"}
SKIP_NAMES = {"check_no_secrets.py"}


def scan(root: Path):
    hits = []
    scanned = 0
    for path in sorted(root.rglob("*")):
        if not path.is_file():
            continue
        rel = path.relative_to(root)
        if any(part in SKIP_DIRS for part in rel.parts):
            continue
        if path.suffix.lower() in SKIP_SUFFIXES or path.name in SKIP_NAMES:
            continue
        try:
            text = path.read_text(encoding="utf-8", errors="ignore")
        except OSError:
            continue
        scanned += 1
        for lineno, line in enumerate(text.splitlines(), 1):
            for label, pattern in PATTERNS:
                if pattern.search(line):
                    hits.append((rel.as_posix(), lineno, label, line.strip()[:120]))
    return hits, scanned


def main() -> int:
    root = Path(sys.argv[1] if len(sys.argv) > 1 else ".").resolve()
    if not root.exists():
        print(f"路径不存在: {root}")
        return 2
    hits, scanned = scan(root)
    if hits:
        print(f"❌ 发现 {len(hits)} 处疑似凭证明文（扫描 {scanned} 个文件）")
        for rel, lineno, label, snippet in hits:
            print(f"  {rel}:{lineno}  [{label}]  {snippet}")
        return 1
    print(f"✅ 未发现 AccessKey/SecretKey 明文（扫描 {scanned} 个文件）")
    print("校验项：LTAI 前缀 AccessKey、access_key/secret_key 赋值、ALICLOUD_ACCESS_KEY 真值")
    return 0


if __name__ == "__main__":
    sys.exit(main())
