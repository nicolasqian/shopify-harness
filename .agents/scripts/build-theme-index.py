#!/usr/bin/env python3
"""建立主题依赖索引。默认只输出概览。"""
from collections import Counter
import json
from pathlib import Path
import sys

sys.dont_write_bytecode = True
import theme_index as ti


def main():
    cli = ti.parser(__doc__)
    cli.add_argument("--output", type=Path, help="另存 JSON 到新文件，不覆盖已有文件")
    args = cli.parse_args()
    root = ti.theme_root(args)
    index = ti.build(root)
    if args.output or args.json:
        index["fingerprint"] = ti.fingerprint(root, index["files"])
        data = json.dumps(index, ensure_ascii=False, indent=2)
        if args.output:
            with args.output.open("x", encoding="utf-8") as out:
                out.write(data + "\n")
        if args.json:
            print(data)
            return
    counts = Counter(name.split("/")[0] for name in index["files"])
    print("  ".join(f"{d} {counts[d]}" for d in ti.DIRS))
    print(f"实例 {len(index['instances'])}  引用 {sum(map(len, index['edges'].values()))}")
    ti.show("待核对的缺失依赖", index["missing"])
    ti.show("解析提示", index["warnings"])


if __name__ == "__main__":
    ti.run(main)
