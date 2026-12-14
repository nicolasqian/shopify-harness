#!/usr/bin/env python3
"""只读生成项目地图，--doctor 核对本地安装与项目入口。"""
from collections import Counter
import hashlib
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys

sys.dont_write_bytecode = True
import theme_index as ti

SIGNALS = {
    "Alpine": re.compile(r"\bx-data\s*=|\bAlpine\.data\("),
    "Web Components": re.compile(r"\bcustomElements\.define\("),
    "jQuery": re.compile(r"\bjQuery[.(]"),
    "Vue": re.compile(r"\bVue\.(?:createApp|component)\("),
}
LOCKS = [".tmp/shopify-harness-sync.json", ".tmp/shopify-harness-generic.json",
         ".agents/shopify-harness.lock.json"]


def safe(root, name):
    if not isinstance(name, str) or not name or Path(name).is_absolute() or ".." in Path(name).parts:
        raise ValueError(f"无效项目路径 {name}")
    path = root / name
    if path.resolve() != path:
        raise ValueError(f"非普通路径 {name}")
    return path


def read(root, name):
    path = safe(root, name)
    data = json.loads(path.read_text(encoding="utf-8")) if path.is_file() else {}
    if not isinstance(data, dict):
        raise ValueError(f"应为对象 {name}")
    return data


def diagnose(root, index, store, tests):
    errors, warnings = [], []
    locks = [n for n in LOCKS if safe(root, n).is_file()]
    if len(locks) != 1:
        errors.append("缺少或存在多份安装基线")
    else:
        lock = locks[0]
        files = read(root, lock)
        if ".agents/shopify-harness.md" not in files:
            errors.append("基线缺少公共规则")
        for name, expected in files.items():
            path = safe(root, name)
            if not path.is_file():
                errors.append("受管文件缺失 " + name)
                continue
            actual = hashlib.sha256(path.read_bytes()).hexdigest()
            if path.stat().st_mode & 0o111:
                actual += "+x"
            if actual != expected:
                errors.append("受管文件偏离基线 " + name)
        names = list(files) + [lock]
        ignored = subprocess.run(["git", "check-ignore", "-z", "--stdin"], cwd=root,
                                 input=b"".join(n.encode() + b"\0" for n in names), capture_output=True)
        if ignored.returncode not in (0, 1):
            raise ValueError(ignored.stderr.decode())
        hidden = set(ignored.stdout.decode().split("\0")) - {""}
        if lock == LOCKS[-1] and hidden:
            errors.append(f"团队安装有 {len(hidden)} 个文件被 Git 忽略")
        if lock != LOCKS[-1] and hidden != set(names):
            errors.append("本地安装包含已跟踪或未忽略的文件")
    entry = safe(root, "AGENTS.md")
    if not entry.is_file() or ".agents/shopify-harness.md" not in entry.read_text(encoding="utf-8"):
        errors.append("AGENTS.md 未引用 .agents/shopify-harness.md")
    reachable = ti.walk(index["edges"], ti.templates(index["files"]))
    for field in ("entrypoints", "references", "tests"):
        values = store.get(field, [])
        if not isinstance(values, list):
            raise ValueError(f"{field} 应为路径数组")
        for name in values:
            if not safe(root, name).is_file():
                warnings.append("配置路径缺失 " + name)
            elif field == "entrypoints" and name not in reachable:
                warnings.append("未发现静态模板路径 " + name)
    if tests and not shutil.which("node"):
        errors.append("缺少 Node.js")
    if not shutil.which("shopify"):
        warnings.append("缺少 Shopify CLI，无法运行 Theme Check")
    return dict(status="fail" if errors else "warn" if warnings else "pass",
                errors=errors, warnings=warnings)


def discover(root, index):
    signals = {}
    for name in index["files"]:
        if not name.endswith((".liquid", ".js", ".mjs")):
            continue
        source = (root / name).read_text(encoding="utf-8", errors="replace")
        for label, pattern in SIGNALS.items():
            if len(signals.get(label, [])) < 3 and pattern.search(source):
                signals.setdefault(label, []).append(name)
    tests = sorted(str(p.relative_to(root)) for p in (root / "tests").glob("*.test.*")
                   if p.suffix in (".js", ".cjs", ".mjs"))
    scripts = read(root, "package.json").get("scripts", {})
    entries = {}
    for name in index["files"]:
        if name.startswith("layout/") or re.fullmatch(r"templates/[^/.]+\.(json|liquid)", name):
            disabled = index["inactive"].get(name, [])
            entries[name] = [n for n in index["edges"].get(name, []) if n not in disabled]
    users = ti.reverse(index, True)
    shared = sorted(((len(v), k) for k, v in users.items() if k.startswith(("snippets/", "assets/"))),
                    reverse=True)[:10]
    return dict(counts=Counter(n.split("/")[0] for n in index["files"]), signals=signals,
                scripts=sorted(scripts) if isinstance(scripts, dict) else [], tests=tests,
                entries=entries, shared=shared, missing=index["missing"], warnings=index["warnings"])


def main():
    cli = ti.parser(__doc__)
    cli.add_argument("--doctor", action="store_true", help="检查本地基线、入口、工具及站点提示")
    args = cli.parse_args()
    root = ti.theme_root(args)
    index = ti.build(root)
    result = discover(root, index)
    store = read(root, ".agents/shopify-harness-store.json")
    result["store"] = store.get("store")
    result["hints"] = store.get("entrypoints", [])
    if args.doctor:
        result["doctor"] = diagnose(root, index, store, result["tests"])
    if args.json:
        print(json.dumps(result, ensure_ascii=False))
    else:
        for key, value in result.items():
            if isinstance(value, list):
                ti.show(key, value)
            elif key == "entries":
                for name, refs in value.items():
                    ti.show(name, refs, 5)
            else:
                print(key, json.dumps(value, ensure_ascii=False))
    if args.doctor and result["doctor"]["errors"]:
        sys.exit(1)


if __name__ == "__main__":
    ti.run(main)
