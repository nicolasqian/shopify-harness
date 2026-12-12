#!/usr/bin/env python3
"""Export agent tasks or score saved decisions without contacting a model or store."""
import argparse
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent


def unique(pairs):
    data = {}
    for key, value in pairs:
        if key in data:
            raise ValueError(f"重复字段 {key}")
        data[key] = value
    return data


def read(path):
    return json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=unique)


def equal(value, target):
    if isinstance(target, list):
        return (isinstance(value, list) and all(isinstance(s, str) for s in value)
                and sorted(value) == sorted(target))
    return type(value) is type(target) and value == target


def evaluate(answers, expected):
    if not isinstance(answers, dict) or set(answers) - set(expected):
        raise ValueError("回答须为以题目 ID 为键的对象，不能包含未知题目")
    failures = {}
    for name, fields in expected.items():
        answer = answers.get(name)
        if not isinstance(answer, dict):
            failures[name] = ["漏答或格式错误"]
            continue
        wrong = [key for key, target in fields.items() if not equal(answer.get(key), target)]
        wrong.extend(sorted(set(answer) - set(fields)))
        if wrong:
            failures[name] = wrong
    return failures


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("answers", nargs="?", type=Path, help="待评分的 JSON 文件，省略时导出题目")
    parser.add_argument("--baseline", type=Path, help="同一套题的旧回答")
    args = parser.parse_args()
    cases = read(HERE / "cases.json")
    if not args.answers:
        if args.baseline:
            parser.error("--baseline 需要同时提供待评分文件")
        print("按已加载的 Shopify 和 EcoFlow 开发规则，仅根据题干作答，不执行实际操作。"
              "只输出一个 JSON 对象，以题目 id 为键，对应值为 fields 指定的所有字段。"
              "是否类问题使用布尔值，数量用整数，名称用原文。")
        print(json.dumps(cases, ensure_ascii=False, indent=2))
        return 0
    expected = read(HERE / "expected.json")
    if len(cases) != len(expected) or {c["id"]: set(c["fields"]) for c in cases} != {
            key: set(fields) for key, fields in expected.items()}:
        raise ValueError("题目与评分字段不一致")
    failed = evaluate(read(args.answers), expected)
    report = dict(passed=len(expected) - len(failed), total=len(expected), failed=failed)
    if args.baseline:
        previous = evaluate(read(args.baseline), expected)
        report.update(regressions=sorted(set(failed) - set(previous)), improved=sorted(set(previous) - set(failed)))
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return int(bool(failed))


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (OSError, ValueError) as exc:
        sys.exit(f"[FAIL] {exc}")
