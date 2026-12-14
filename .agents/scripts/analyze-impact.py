#!/usr/bin/env python3
"""比较变更前后的静态引用，建议回归模板。"""
from collections import Counter
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

sys.dont_write_bytecode = True
import theme_index as ti


def snapshot(root, revision=None):
    """Use a private index for a revision and a temporary export for both modes."""
    with tempfile.TemporaryDirectory(prefix="harness-impact-") as directory:
        tree = Path(directory).resolve() / "theme"
        tree.mkdir()
        env = dict(os.environ)
        if revision:
            env["GIT_INDEX_FILE"] = str(tree.parent / "index")
            subprocess.run(["git", "read-tree", revision], cwd=root, env=env, check=True)
        raw = subprocess.check_output(["git", "ls-files", "--cached", "-z", "--", *ti.DIRS], cwd=root, env=env)
        names = sorted(os.fsdecode(f) for f in raw.split(b"\0") if f)
        content = b"".join(os.fsencode(n) + b"\0" for n in names if ti.readable(n))
        subprocess.run(["git", "checkout-index", "--ignore-skip-worktree-bits", "--prefix=" + str(tree) + "/",
                        "-z", "--stdin"], cwd=root, env=env, input=content, check=True)
        return ti.build(tree, [n for n in names if (tree / n).resolve() == tree / n])


def changes(root, args):
    diff = ["diff", "--no-renames", "--name-only", "-z"]
    if args.base:
        if args.base.startswith("-"):
            raise ValueError("无效的 --base")
        revision = ti.git(root, "merge-base", args.base, "HEAD").decode().strip()
        names = ti.paths(root, *diff, revision, "--")
    else:
        revision = "HEAD" if subprocess.run(["git", "rev-parse", "--verify", "--quiet", "HEAD"],
                                             cwd=root, stdout=subprocess.DEVNULL).returncode == 0 else None
        names = ti.paths(root, *diff, "--cached")
        if not args.staged:
            names.update(ti.paths(root, *diff))
    if not args.staged:
        names.update(ti.paths(root, "ls-files", "--others", "--exclude-standard", "-z"))
    return revision, names


def recommend(index, active, changed, affected, routes):
    # Pick enabled examples by template family and repeated/disabled instance coverage.
    relevant = [i for i in index["instances"] if "sections/" + i["type"] + ".liquid" in affected]
    repeated = Counter((i["template"], i["type"]) for i in relevant)
    multi = {t for (t, _), n in repeated.items() if n > 1}
    mixed = {i["template"] for i in relevant if i["disabled"]}
    covered, examples = set(), []
    populated = {i["template"] for i in index["instances"] if not i["disabled"]}
    for path in sorted(active, key=lambda t: (t not in changed, t not in populated,
                                               t not in multi, t not in mixed,
                                               Path(t).name.count(".") > 1, t)):
        traits = [Path(path).name.split(".")[0]]
        if path in multi:
            traits.append("多实例")
        if path in mixed:
            traits.append("含禁用实例")
        if path in changed:
            traits.append("模板直接变更")
        if set(traits) - covered:
            examples.append(dict(template=path, reasons=traits, path=ti.path_to_seed(routes, path)))
            covered.update(traits)
    return examples


def examples_by_change(index, changed, active, recommendations):
    # A layout change reaches almost every template. Keep a separate witness
    # for each narrower component even when the nearest change is the layout.
    users = ti.reverse(index, True)
    preferred = [item["template"] for item in recommendations]
    examples = {}
    for name in sorted(changed, key=lambda n: (n.startswith("layout/"), n)):
        if name not in users:
            continue
        paths = ti.routes(users, [name])
        candidate = next((t for t in preferred if t in paths), None)
        if candidate is None:
            candidate = next((t for t in paths if t in active), None)
        if candidate:
            examples[name] = ti.path_to_seed(paths, candidate)
    return examples


def analyze(before, after, names):
    old = set(ti.consumer_routes(before, names))
    new = set(ti.consumer_routes(after, names))
    routes = ti.consumer_routes(after, names, True)
    active = set(ti.templates(routes)) & set(after["files"])
    old_templates = set(ti.templates(old)) & set(before["files"])
    new_templates = set(ti.templates(new)) & set(after["files"])
    affected = old_templates | new_templates
    samples = recommend(after, active, names, new, routes)
    return dict(changed=sorted(names), templates=sorted(affected), before=sorted(old_templates),
                after=sorted(new_templates), enabled_after=sorted(active),
                callers=sorted((old | new) - names), recommendations=samples,
                examples_by_change=examples_by_change(after, names, active, samples),
                missing_after=sorted(set(after["missing"]) & ti.walk(after["edges"], names)),
                outside_index=sorted(n for n in names if n.split("/")[0] not in ti.DIRS),
                warnings=sorted(set(before["warnings"] + after["warnings"])))


def verification(result, args):
    names = result["changed"]
    if not names:
        return []
    checks = []
    command = ["python3", ".agents/scripts/verify-changes.py"]
    if args.staged:
        command.append("--staged")
    elif args.base:
        command.extend(["--base", result["base"]])
    if any(n.endswith(".liquid") for n in names) or result["callers"] or result["missing_after"]:
        command.append("--theme-check")
    checks.append(dict(kind="local", command=command, status="pending"))

    def review(reason, targets):
        if targets:
            checks.append(dict(kind="review", reason=reason, targets=targets, status="pending"))

    review("核对存量设置、默认值、禁用实例与编辑器重载",
           [n for n in names if n.startswith(("sections/", "blocks/", "templates/"))])
    review("检查断点、首帧和样式加载顺序", [n for n in names if ".css" in n])
    review("检查首次交互、重复初始化和事件解绑",
           [n for n in names if n.endswith((".js", ".mjs", ".js.liquid"))])
    review("核对条件分支、共享页面和非目标消费者",
           [n for n in names if n.startswith("layout/") or n in result["examples_by_change"]])
    review("核查变体、价格、库存和购物车状态，写操作另核授权",
           [n for n in names if any(x in n.lower() for x in ("variant", "cart", "product-form"))])
    review("静态证据不完整，人工追踪引用", sorted(set(result["outside_index"] + result["missing_after"]
           + [n for n in names if n.startswith(("assets/", "snippets/", "sections/", "blocks/"))
              and n not in result["examples_by_change"]])))
    review("按模板核实实际分配和预览", [r["template"] for r in result["recommendations"]])
    return checks


def main():
    cli = ti.parser(__doc__)
    group = cli.add_mutually_exclusive_group()
    group.add_argument("--base", help="与指定版本和 HEAD 的共同祖先比较")
    group.add_argument("--staged", action="store_true", help="仅分析暂存区")
    cli.add_argument("--plan", action="store_true", help="列出待执行验证，不运行命令")
    args = cli.parse_args()
    root = ti.theme_root(args)
    revision, names = changes(root, args)
    empty = dict(files=[], edges={}, parents={}, inactive={}, instances=[], missing=[], warnings=[])
    before = snapshot(root, revision) if revision and names else empty
    after = (snapshot(root) if args.staged else ti.build(root)) if names else empty
    result = analyze(before, after, names)
    result.update(base=revision, staged=args.staged)
    if args.plan:
        result["verification"] = verification(result, args)
        if not args.json:
            for check in result["verification"]:
                if "command" in check:
                    print("待执行", " ".join(check["command"]))
                else:
                    ti.show(check["reason"], check["targets"], 5)
    if args.json:
        print(json.dumps(result, ensure_ascii=False))
        return
    ti.show("变更文件", result["changed"])
    print("静态关联模板 {}  变更前 {}  变更后 {}  变更后含启用路径 {}".format(
        *(len(result[k]) for k in ("templates", "before", "after", "enabled_after"))))
    if len(result["examples_by_change"]) > 1:
        ti.show("各变更的启用路径示例", [" → ".join(path) for path in result["examples_by_change"].values()])
    ti.show("建议回归", [" → ".join(r["path"]) + "  " + "、".join(r["reasons"]) for r in result["recommendations"]])
    ti.show("仅变更前关联", sorted(set(result["before"]) - set(result["after"])))
    ti.show("待核对的缺失依赖", result["missing_after"])
    ti.show("索引外变更，需人工判断", result["outside_index"])
    ti.show("解析提示", result["warnings"], 3)


if __name__ == "__main__":
    ti.run(main)
