#!/usr/bin/env python3
"""只读检查多个本地主题相对当前 Harness 清单的接入状态。"""
import argparse
from collections import Counter
import json
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parent
LABELS = {"current": "已同步", "install": "可首次安装", "update": "待更新",
          "blocked": "受阻", "error": "检查失败"}


def inspect(theme, profile):
    result = subprocess.run(
        [sys.executable, str(ROOT / "sync-to-theme.py"), "--profile", profile,
         "--dry-run", "--json", str(theme.resolve())], capture_output=True, text=True)
    if result.returncode:
        return dict(status="error", conflicts=[result.stderr.strip()], pending=[])
    return json.loads(result.stdout)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("themes", type=Path, nargs="*", help="指定主题根目录，默认扫描同级 ecoflow-*")
    parser.add_argument("--profile", choices=("ecoflow", "generic"), default="ecoflow")
    parser.add_argument("--json", action="store_true", help="输出每个主题的具体文件和冲突")
    parser.add_argument("--verbose", action="store_true", help="列出待复制及冲突路径")
    args = parser.parse_args()
    themes = args.themes or sorted(p for p in ROOT.parent.glob("ecoflow-*")
                                  if (p / ".git").exists() and (p / "layout/theme.liquid").is_file())
    if not themes:
        parser.error("未找到 Shopify 主题，请指定主题根目录")
    rows = [dict(theme=str(p), **inspect(p, args.profile)) for p in themes]
    counts = Counter(r["status"] for r in rows)
    if args.json:
        print(json.dumps(dict(profile=args.profile, themes=rows, counts=counts), ensure_ascii=False, indent=2))
    else:
        for row in rows:
            status = row["status"]
            details = row["conflicts"] or row["pending"]
            print(f"[{LABELS[status]}] {Path(row['theme']).name}", end="")
            if status in ("error", "blocked"):
                print(f"  {len(details)} 项问题  {details[0]}")
            elif status == "update" and not details:
                print("  仅基线待更新")
            else:
                print(f"  待复制 {len(details)} 项")
            if args.verbose:
                for item in details[1:] if row["conflicts"] else details:
                    print("  " + item)
        print(f"共 {len(rows)} 个主题（{args.profile}）", "  ".join(
            f"{label} {counts[key]}" for key, label in LABELS.items()))
    return int(counts["current"] != len(rows))


if __name__ == "__main__":
    sys.exit(main())
