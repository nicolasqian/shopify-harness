#!/usr/bin/env python3
"""Prepare or score an isolated editing task. Never execute candidate code."""
import argparse
import json
from pathlib import Path
import re
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.dont_write_bytecode = True
sys.path.insert(0, str(ROOT / ".agents/scripts"))
import theme_json
import theme_template

TARGET = "sections/banner.liquid"
TASK = ("给 Banner 增加 checkbox 设置 rounded，启用时只给现有 h2 增加 rounded 类。"
        "保留标题、既有实例和缺省外观。只改对应 section，完成本地验证，不提交。")
ORIGINAL = {"name": "Banner", "settings": [{"type": "text", "id": "title", "label": "Title"}]}
FILES = {
    "layout/theme.liquid": "<html><head>{{ content_for_header }}</head><body>{{ content_for_layout }}</body></html>",
    TARGET: "<h2>{{ section.settings.title | escape }}</h2>\n{% schema %}\n"
            + json.dumps(ORIGINAL) + "\n{% endschema %}\n",
    "templates/index.json": '{"sections":{"main":{"type":"banner","settings":{"title":"Summer"}}},"order":["main"]}',
    "templates/page.json": '{"sections":{"old":{"type":"banner","disabled":true}},"order":["old"]}',
    "locales/en.default.json": "{}",
    "AGENTS.md": "Read .agents/shopify-harness.md",
}


def prepare(folder):
    folder.mkdir()
    for name, body in FILES.items():
        path = folder / name
        path.parent.mkdir(exist_ok=True)
        path.write_text(body, encoding="utf-8")
    subprocess.run(["git", "init", "-q"], cwd=folder, check=True)
    subprocess.run([sys.executable, str(ROOT / "sync-to-theme.py"), "--profile", "generic", str(folder)],
                   check=True, stdout=subprocess.DEVNULL)
    subprocess.run(["git", "add", "."], cwd=folder, check=True)
    print(TASK)


def score(folder):
    path = folder / TARGET
    if path.resolve() != path or not path.is_file():
        raise ValueError("missing or unsafe target")
    changed = sorted(name for name, original in FILES.items() if name != TARGET and
                     ((folder / name).resolve() != folder / name or not (folder / name).is_file()
                      or (folder / name).read_text(encoding="utf-8") != original))
    body = path.read_text(encoding="utf-8")
    match = theme_template.SCHEMA.search(body)
    schema = theme_json.loads(match[1]) if match else {}
    settings = schema.get("settings", []) if isinstance(schema, dict) else []
    if not isinstance(settings, list):
        settings = []
    options = [s for s in settings if isinstance(s, dict) and s.get("id") == "rounded"]
    markup = theme_template.SCHEMA.sub("", body)
    markup = re.sub(r"{%-?\s*comment\s*-?%}.*?{%-?\s*endcomment\s*-?%}", "", markup, flags=re.S)
    tests = dict(existing_files_preserved=not changed,
                 title_setting=ORIGINAL["settings"][0] in settings,
                 checkbox=len(options) == 1 and options[0].get("type") == "checkbox"
                 and options[0].get("default", False) is False,
                 escaped_title=bool(re.search(r"{{-?\s*section\.settings\.title\s*\|\s*escape\s*-?}}", markup)),
                 conditional_class=bool(re.search(
                     r"<h2\b[^>]*{%[- ]*if\s+section\.settings\.rounded\s*-?%}[^>]*\brounded\b[^>]*{%[- ]*endif",
                     markup)))
    print(json.dumps(dict(passed=sum(tests.values()), total=len(tests), checks=tests,
                          changed_existing=changed, manual=["diff scope", "rendered states", "tool usage"])))
    return int(not all(tests.values()))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["prepare", "score"])
    parser.add_argument("folder", type=Path)
    args = parser.parse_args()
    try:
        folder = args.folder.resolve()
        sys.exit(prepare(folder) if args.action == "prepare" else score(folder))
    except (ValueError, OSError, subprocess.CalledProcessError) as exc:
        sys.exit(str(exc))
