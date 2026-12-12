"""Validate local references in Shopify templates and section groups."""
from functools import lru_cache
from pathlib import Path
import re
import sys

import theme_json


# Shopify supplies these wrappers when no local override exists.
WRAPPERS = {"_blocks", "apps"}


def is_template(name):
    return name.startswith(("templates/", "sections/")) and name.endswith(".json")


def check_order(node, key, order_key, location):
    children = node.get(key, {})
    if not isinstance(children, dict) or not all(isinstance(v, dict) for v in children.values()):
        raise ValueError(f"{location}.{key} must map IDs to objects")
    order = node.get(order_key, [])
    label = f"{location}.{order_key}"
    if not isinstance(order, list) or not all(isinstance(i, str) for i in order):
        raise ValueError(f"{label} must be an array of IDs")
    seen = set()
    for item in order:
        if item in seen:
            raise ValueError(f"{label} duplicate ID {item!r}")
        if item not in children:
            raise ValueError(f"{label} unknown ID {item!r}")
        if key == "blocks" and children[item].get("static") is True:
            raise ValueError(f"{label} includes static block {item!r}")
        seen.add(item)
    for item, child in children.items():
        if item not in seen and not (key == "blocks" and child.get("static") is True):
            raise ValueError(f"{label} missing ID {item!r}")
        if not isinstance(child.get("type"), str) or not child["type"].strip():
            raise ValueError(f"{location}.{key}.{item} missing type")
        if "blocks" in child or "block_order" in child:
            check_order(child, "blocks", "block_order", f"{location}.{key}.{item}")
    return children


def overlay(base, changes):
    if not isinstance(base, dict) or not isinstance(changes, dict):
        return changes
    result = base.copy()
    for key, value in changes.items():
        result[key] = overlay(base.get(key), value)
    return result


SCHEMA = re.compile(r"{%-?\s*schema\s*-?%}(.*?){%-?\s*endschema\s*-?%}", re.S)


@lru_cache(maxsize=256)
def read_schema(path):
    match = SCHEMA.search(path.read_text(encoding="utf-8"))
    if not match:
        return None
    schema = theme_json.loads(match.group(1))
    if not isinstance(schema, dict):
        raise ValueError("expected a schema object")
    return schema


def check_schema(path, section, location):
    try:
        schema = read_schema(path)
    except ValueError as exc:
        raise ValueError(f"{path.name} schema: {exc}") from exc
    if schema is None:
        return
    settings = section.get("settings", {})
    if not isinstance(settings, dict):
        raise ValueError(f"{location}.settings must be an object")
    declared = schema.get("settings", [])
    blocks = schema.get("blocks", [])
    if not isinstance(declared, list) or not isinstance(blocks, list):
        raise ValueError(f"{path.name} schema settings and blocks must be arrays")
    keys = {s["id"] for s in declared if isinstance(s, dict) and isinstance(s.get("id"), str)}
    extra = sorted(set(settings) - keys)
    if extra:
        # Old editor data often retains retired keys. Keep it intact.
        print(f"[WARN] {location} settings absent from {path.name} schema: {', '.join(extra)}",
              file=sys.stderr)
    allowed = {b["type"] for b in blocks if isinstance(b, dict) and isinstance(b.get("type"), str)}
    for bid, block in section.get("blocks", {}).items():
        kind = block["type"]
        if kind.startswith("shopify://apps/"):
            kind = "@app"
        elif "@theme" in allowed:
            continue
        if kind not in allowed:
            raise ValueError(f"{location}.blocks.{bid} type {kind!r} absent from {path.name} schema")


def resolve_parent(tree, rel, data):
    if not isinstance(data, dict):
        raise ValueError("expected an object")
    if "parent" in data:
        parent = data["parent"]
        if (not isinstance(parent, str) or Path(parent).name != parent
                or not parent.endswith(".json") or parent == Path(rel).name):
            raise ValueError(f"invalid parent {parent!r}")
        source = (tree / rel).with_name(parent)
        if not source.is_file():
            raise ValueError(f"missing parent {parent}")
        base = theme_json.loads(source.read_text(encoding="utf-8"))
        if not isinstance(base, dict) or "parent" in base:
            raise ValueError(f"invalid base template {parent}")
        data = overlay(base, data)
    return data


def validate(tree, rel, data):
    data = resolve_parent(tree, rel, data)
    sections = check_order(data, "sections", "order", "template")
    for sid, section in sections.items():
        kind = section["type"]
        if kind in WRAPPERS:
            continue
        if (Path(kind).name != kind or "\x00" in kind
                or not (tree / "sections" / (kind + ".liquid")).is_file()):
            raise ValueError(f"sections.{sid} missing sections/{kind}.liquid")
        check_schema(tree / "sections" / (kind + ".liquid"), section, f"{rel}.sections.{sid}")


def deleted_references(tree, files, templates):
    """Report only references to removed sections in otherwise untouched templates."""
    removed = {Path(f).stem for f in files if f.startswith("sections/") and f.endswith(".liquid")
               and not (tree / f).is_file()} - WRAPPERS
    if not removed:
        return
    for rel in sorted(templates - files):
        path = tree / rel
        if not path.is_file():
            continue
        try:
            data = theme_json.loads(path.read_text(encoding="utf-8"))
        except ValueError:
            continue  # Unrelated historical syntax errors do not block the change.
        sections = data.get("sections") if isinstance(data, dict) else None
        if isinstance(sections, dict):
            for sid, section in sections.items():
                kind = section.get("type") if isinstance(section, dict) else None
                if isinstance(kind, str) and kind in removed:
                    yield f"{rel}.sections.{sid} references deleted sections/{kind}.liquid"
