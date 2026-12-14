"""Static Shopify references. Paths are always relative to a theme root."""
import argparse
from collections import Counter, defaultdict, deque
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys

import theme_json
from theme_template import WRAPPERS, resolve_parent

DIRS = ("layout", "templates", "sections", "blocks", "snippets", "assets")
VERSION = 3
IGNORE = re.compile(r"{%-?\s*(comment|raw|schema)\s*-?%}.*?{%-?\s*end\1\s*-?%}", re.S)
TAG = re.compile(r"{%-?\s*(.*?)\s*-?%}", re.S)
CALL = re.compile(r"""(render|include|sections?|layout)\s+(['"])([\w.-]+)\2""")
BLOCK = re.compile(r"""content_for\s+['"]block['"].*?\btype:\s*['"]([\w.-]+)['"]""", re.S)
ASSET = re.compile(r"""['"]([\w .@+-]+)['"]\s*\|\s*(?:asset_url|asset_img_url)\b""")
IMPORT = re.compile(r"""(?:@import\s+|url\(\s*|\b(?:from|import)\s*(?:\(\s*)?)['"]?(?:\./)?([\w.@+-]+\.[\w-]+)(?=['")?#])""")
TARGET = {"render": "snippets/{}.liquid", "include": "snippets/{}.liquid",
          "section": "sections/{}.liquid", "sections": "sections/{}.json", "layout": "layout/{}.liquid"}


def git(root, *args):
    return subprocess.check_output(["git", *args], cwd=root)


def paths(root, *args):
    return {os.fsdecode(x) for x in git(root, *args).split(b"\0") if x}


def working_files(root):
    names = paths(root, "ls-files", "--cached", "--others", "--exclude-standard", "-z", "--", *DIRS)
    return sorted(n for n in names if (root / n).is_file() and (root / n).resolve() == root / n)


def readable(name):
    return name.endswith((".liquid", ".css", ".js", ".mjs")) or (
        name.startswith(("templates/", "sections/")) and name.endswith(".json"))


def fingerprint(root, names):
    digest = hashlib.sha256()
    for name in names:
        digest.update(os.fsencode(name) + b"\0")
        if readable(name):
            digest.update(hashlib.sha256((root / name).read_bytes()).digest())
    return digest.hexdigest()


PARAM = re.compile(r"{{-?\s*(\w+)\s*\|\s*(?:asset_url|asset_img_url)\b")
ARG = re.compile(r"""(['"])(?:\\.|(?!\1).)*\1|,\s*(\w+)\s*:\s*(?:(['"])([\w .@+-]+)\3(?=\s*(?:,|$)))?""")


def asset_params(root, names):
    params = {}
    for name in names:
        if not name.startswith("snippets/") or not name.endswith(".liquid"):
            continue
        try:
            text = IGNORE.sub("", (root / name).read_text(encoding="utf-8"))
        except (OSError, UnicodeError):
            continue  # The main pass reports unreadable sources.
        keys = set(PARAM.findall(text))
        if keys:
            shadowed = set(re.findall(r"\b(?:assign|capture|for)\s+(\w+)\b", text))
            params[name] = (keys, shadowed)
    return params


def code_refs(name, text, files, warnings, params):
    refs = set()
    text = IGNORE.sub("", text)
    layout = "theme" if name.startswith("templates/") else None
    for match in TAG.finditer(text):
        body = match[1].strip()
        statements = body[6:].splitlines() if re.match(r"liquid\s", body) else [body]
        for statement in statements:
            statement = statement.strip()
            call = CALL.match(statement)
            block = BLOCK.match(statement)
            if call:
                target = TARGET[call[1]].format(call[3])
                refs.add(target)
                # Bind literal arguments on the caller, never on a shared snippet.
                if target in params:
                    keys, shadowed = params[target]
                    for arg in ARG.finditer(statement[call.end():]):
                        key = arg[2]
                        if key not in keys:
                            continue
                        if key in shadowed or not arg[4]:
                            warnings.add(f"{name}: unresolved asset argument {target} {key}")
                            continue
                        asset = "assets/" + arg[4]
                        refs.add(asset + ".liquid" if asset not in files and asset + ".liquid" in files else asset)
                if call[1] == "layout":
                    layout = None
            elif statement == "layout none":
                layout = None
            elif block:
                refs.add("blocks/" + block[1] + ".liquid")
            elif statement != "render block" and re.match(r"(render|include|sections?|layout)\s", statement):
                warnings.add(name + ": dynamic Liquid reference")
    if layout:
        refs.add("layout/theme.liquid")
    for asset in ASSET.findall(text):
        key = "assets/" + asset
        refs.add(key + ".liquid" if key not in files and key + ".liquid" in files else key)
    if name.startswith("assets/"):
        refs.update("assets/" + key for key in IMPORT.findall(text) if "assets/" + key in files)
    return refs


def block_refs(obj, files, enabled):
    blocks = obj.get("blocks", {})
    if not isinstance(blocks, dict):
        raise ValueError("invalid blocks")
    for block in blocks.values():
        if not isinstance(block, dict):
            raise ValueError("invalid block")
        active = enabled and not block.get("disabled")
        key = "blocks/{}.liquid".format(block.get("type"))
        if key in files:
            yield key, active
        yield from block_refs(block, files, active)


def template_refs(root, name, files, instances, parents):
    data = theme_json.loads((root / name).read_text(encoding="utf-8"))
    resolved = resolve_parent(root, name, data)

    # Index effective instances, without leaking parent paths overridden in the market.
    if "parent" in data:
        parents[name] = str(Path(name).with_name(data["parent"]))
    if name.startswith("templates/") and resolved.get("layout", "theme"):
        yield "layout/{}.liquid".format(resolved.get("layout", "theme")), True
    sections = resolved.get("sections", {})
    order = resolved.get("order", [])
    if not isinstance(sections, dict) or not isinstance(order, list) or set(order) != set(sections) or len(order) != len(sections):
        raise ValueError("inconsistent sections/order")
    for position, sid in enumerate(order, 1):
        section = sections[sid]
        if not isinstance(section, dict) or not isinstance(section.get("type"), str):
            raise ValueError(f"invalid section {sid}")
        kind = section["type"]
        key = "sections/" + kind + ".liquid"
        active = not section.get("disabled")
        instances.append(dict(template=name, id=sid, position=position, type=kind, disabled=not active))
        if kind not in WRAPPERS or key in files:
            yield key, active
        yield from block_refs(section, files, active)


def build(root, names=None):
    if names is None:
        names = working_files(root)
    files = set(names)
    edges, inactive, instances, warnings = {}, {}, [], set()
    parents = {}
    params = asset_params(root, names)
    for name in names:
        if not readable(name):
            continue
        refs, live = set(), set()
        try:
            if name.endswith(".json"):
                for key, enabled in template_refs(root, name, files, instances, parents):
                    refs.add(key)
                    if enabled:
                        live.add(key)
            else:
                text = (root / name).read_text(encoding="utf-8")
                refs = live = code_refs(name, text, files, warnings, params)
        except (ValueError, TypeError, OSError) as exc:
            warnings.add(f"{name}: {exc}")
        if refs:
            edges[name] = sorted(refs)
        if refs - live:
            inactive[name] = sorted(refs - live)
    missing = sorted({target for refs in edges.values() for target in refs} - files)
    return dict(version=VERSION, files=names, parents=parents, edges=edges, inactive=inactive, instances=instances,
                missing=missing, warnings=sorted(warnings))


def reverse(index, enabled=False):
    users = defaultdict(set)
    for name, refs in index["edges"].items():
        excluded = index["inactive"].get(name, []) if enabled else ()
        for ref in refs:
            if ref not in excluded:
                users[ref].add(name)
    return users


def routes(graph, seeds):
    """Record one shortest path back to a seed, even if the graph contains cycles."""
    seen = dict.fromkeys(seeds)
    queue = deque(sorted(seen))
    while queue:
        source = queue.popleft()
        for name in sorted(graph.get(source, ())):
            if name not in seen:
                seen[name] = source
                queue.append(name)
    return seen


def walk(graph, seeds):
    return set(routes(graph, seeds))


def path_to_seed(parents, node):
    path = [node]
    while parents[node] is not None:
        node = parents[node]
        path.append(node)
    return path


def templates(names):
    return sorted(n for n in names if n.startswith("templates/"))


def consumer_routes(index, seeds, enabled=False):
    # A parent edit may affect each of its overlays. Its individual dependencies
    # already have their own resolved edges in the overlay.
    users = reverse(index, enabled)
    for child, parent in index["parents"].items():
        if parent in seeds:
            users[parent].add(child)
    return routes(users, seeds)


def usages(index, target):
    users = reverse(index)
    for child, parent in index["parents"].items():
        users[parent].add(child)
    evidence = consumer_routes(index, [target])
    callers = set(evidence) - {target}
    instances = [i for i in index["instances"] if "sections/" + i["type"] + ".liquid" == target]
    return dict(target=target, exists=target in index["files"],
                direct_callers=sorted(users.get(target, [])), callers=sorted(callers),
                dependencies=sorted(walk(index["edges"], [target]) - {target}),
                templates=templates(callers), enabled_templates=templates(set(consumer_routes(index, [target], True)) - {target}),
                paths={n: path_to_seed(evidence, n) for n in templates(callers)},
                instances=instances, multiple=sorted(k for k, v in Counter(i["template"] for i in instances).items() if v > 1),
                warnings=index["warnings"])


def parser(description):
    cli = argparse.ArgumentParser(description=description)
    cli.add_argument("--root", type=Path, default=Path.cwd(), help="主题 Git 根目录")
    cli.add_argument("--json", action="store_true", help="输出完整 JSON")
    return cli


def run(main):
    try:
        main()
    except (ValueError, OSError, subprocess.CalledProcessError) as exc:
        sys.exit(f"[FAIL] {exc}")


def theme_root(args):
    root = args.root.resolve()
    if (Path(os.fsdecode(git(root, "rev-parse", "--show-toplevel")).strip()).resolve() != root
            or not (root / "layout/theme.liquid").is_file()):
        raise ValueError("请指定 Shopify 主题 Git 根目录")
    return root


def load(root, path):
    if not path:
        return build(root)
    index = json.loads(path.read_text(encoding="utf-8"))
    if (not isinstance(index, dict) or index.get("version") != VERSION
            or not {"edges", "files", "parents", "instances", "inactive", "warnings"} <= index.keys()
            or index.get("fingerprint") != fingerprint(root, working_files(root))):
        raise ValueError("索引过期或不匹配，请重新生成或省略 --index")
    return index


def show(label, values, limit=10):
    print(f"{label} ({len(values)})")
    for item in values[:limit]:
        print("  " + str(item))
    if len(values) > limit:
        print("  … 使用 --json 查看完整列表")
