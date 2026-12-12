#!/usr/bin/env python3
"""按文件路径或 section 类型查询直接引用、间接引用和模板实例。"""
import json
from pathlib import Path
import sys

sys.dont_write_bytecode = True
import theme_index as ti


def main():
    cli = ti.parser(__doc__)
    cli.add_argument("target", help="如 pdp-rich-text 或 snippets/card.liquid")
    cli.add_argument("--index", type=Path, help="复用已有索引")
    args = cli.parse_args()
    target = args.target if "/" in args.target else "sections/" + args.target + ".liquid"
    index = ti.load(ti.theme_root(args), args.index)
    result = ti.usages(index, target)
    if not result["exists"] and not result["callers"]:
        raise ValueError(f"未找到文件或引用 {target}")
    if args.json:
        print(json.dumps(result, ensure_ascii=False))
        return
    print(target, "存在" if result["exists"] else "文件缺失")
    print("关联模板 {}  含启用路径 {}  多实例模板 {}  禁用实例 {}".format(
        len(result["templates"]), len(result["enabled_templates"]), len(result["multiple"]),
        sum(i["disabled"] for i in result["instances"])))
    ti.show("实例", ["{template} #{position} {id}".format(**i) + (" disabled" if i["disabled"] else "")
                   for i in result["instances"]])
    ti.show("直接引用方", result["direct_callers"])
    ti.show("模板引用路径", [" → ".join(path) for path in result["paths"].values()])
    ti.show("依赖", result["dependencies"])
    ti.show("解析提示", result["warnings"], 3)


if __name__ == "__main__":
    ti.run(main)
