#!/usr/bin/env python3
"""安装或更新 Shopify 主题的共享代理规则和工具。"""
import argparse
import fcntl
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parent
STATE = ".tmp/shopify-harness-sync.json"
GENERIC_LOCAL = ".tmp/shopify-harness-generic.json"
TEAM_STATE = ".agents/shopify-harness.lock.json"
STORE = ".agents/shopify-harness-store.json"
STORES = "profiles/ecoflow/stores"
EXPERIMENTS = "docs/experiments.md"
CODEX_FILES = {".codex/config.toml", ".codex/agents/developer.toml", ".codex/agents/reviewer.toml"}


def checked_path(base, name):
    relative = Path(name)
    if relative.is_absolute() or relative.as_posix() != name or any(
        part in ("..", ".git") for part in relative.parts
    ) or not relative.parts:
        raise ValueError(f"无效路径 {name}")
    path = base / relative
    if path.resolve() != path or (path.exists() and not path.is_file()):
        raise ValueError(f"路径不是普通文件或经过符号链接 {path}")
    for parent in path.parents:
        if parent == base:
            break
        if parent.exists() and not parent.is_dir():
            raise ValueError(f"目标目录被普通文件占用 {parent}")
    return path


def digest(data, mode):
    return hashlib.sha256(data).hexdigest() + ("+x" if mode & 0o111 else "")


def fingerprint(path):
    if path.exists():
        return digest(path.read_bytes(), path.stat().st_mode)


def write_atomic(path, data, mode):
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as stream:
        temp = Path(stream.name)
    try:
        temp.write_bytes(data)
        temp.chmod(mode)
        temp.replace(path)
    finally:
        if temp.exists():
            temp.unlink()


def sources_for(profile, codex=False):
    manifests = [ROOT / "manifest.txt"]
    if profile == "ecoflow":
        manifests.append(ROOT / "profiles/ecoflow/manifest.txt")
    if codex:
        manifests.append(checked_path(ROOT, "agents/manifest.txt"))
    sources = {}
    for manifest in manifests:
        for line in manifest.read_text(encoding="utf-8").splitlines():
            dest, separator, source = line.partition(" => ")
            if dest in sources or dest in (STATE, GENERIC_LOCAL, TEAM_STATE, EXPERIMENTS):
                raise ValueError(f"清单包含重复或保留路径 {dest}")
            sources[dest] = checked_path(ROOT, source if separator else dest)
    if not sources:
        raise ValueError("文件清单为空")
    return sources


def render(name, src, entry, store):
    data = src.read_bytes()
    if name == entry:
        workflow = checked_path(ROOT, "agents/workflow.md").read_bytes()
        if entry != "AGENTS.md":
            workflow = workflow.replace(b"(docs/experiments.md)", b"(../docs/experiments.md)")
        data += b"\n" + workflow
    elif name.startswith(".codex/agents/"):
        prefix = b"EcoFlow US " if store == "ecoflow-tech" else b"EcoFlow " if store else b""
        data = data.replace(b"{{prefix}}", prefix)
    return data, src.stat().st_mode & 0o777


def git_names(theme, *args):
    output = subprocess.check_output(["git", "-C", str(theme), *args])
    return {os.fsdecode(name) for name in output.split(b"\0") if name}


def select_store(theme, requested, previous):
    choices = {p.stem for p in (ROOT / STORES).glob("*.json")}
    name = requested or (theme.name if theme.name in choices else None)
    if name is None:
        # Preserve an explicit selection in a custom checkout on subsequent upgrades.
        installed = checked_path(theme, STORE)
        if previous.get(STORE) and fingerprint(installed) == previous[STORE]:
            record = json.loads(installed.read_text(encoding="utf-8"))
            if not isinstance(record, dict) or not isinstance(record.get("store"), str):
                raise ValueError(f"站点配置格式异常 {installed}")
            name = record["store"]
        else:
            name = "default"
    if name not in choices:
        raise ValueError(f"未知 EcoFlow 站点 {name}，可选 {', '.join(sorted(choices))}")
    source = checked_path(ROOT, f"{STORES}/{name}.json")
    config = json.loads(source.read_text(encoding="utf-8"))
    if not isinstance(config, dict) or config.get("store") != name:
        raise ValueError(f"站点标识与文件名不一致 {source}")
    variants = config.get("extra_variants", {})
    aliases = json.loads((ROOT / "profiles/ecoflow/section-aliases.json").read_text(encoding="utf-8"))
    if not isinstance(variants, dict) or not all(
        label in aliases and isinstance(items, list) and items
        and all(isinstance(t, str) and t and Path(t).name == t for t in items)
        for label, items in variants.items()
    ):
        raise ValueError(f"组件变体配置异常 {source}")
    return name, source


def sync(theme, dry_run, profile, report=False, store=None, mode=None, agents=None):
    branded = profile == "ecoflow"
    mode = mode or ("local" if branded else "team")
    local = mode == "local"
    state_name = (STATE if branded else GENERIC_LOCAL) if local else TEAM_STATE
    for other_state in (STATE, GENERIC_LOCAL, TEAM_STATE):
        if other_state != state_name and (theme / other_state).is_file():
            raise ValueError(f"此主题已有另一种安装模式的基线 {other_state}，请沿用原模式")
    state = checked_path(theme, state_name)
    baseline = state.read_bytes() if state.exists() else None
    previous = json.loads(baseline) if baseline is not None else {}
    if not isinstance(previous, dict) or not all(isinstance(v, str) for v in previous.values()):
        raise ValueError(f"同步记录格式异常 {state}")
    installed = not CODEX_FILES.isdisjoint(previous)
    codex = agents == "codex" or installed
    sources = sources_for(profile, codex)
    entry = None
    if codex:
        entry = "AGENTS.md" if branded else ".agents/shopify-harness.md"
        if not installed and not checked_path(theme, EXPERIMENTS).exists():
            sources[EXPERIMENTS] = checked_path(ROOT, "agents/templates/experiments.md")
    if not local and previous and (STORE in previous) != branded:
        raise ValueError("团队基线与 profile 不一致，请沿用原 profile")
    if branded:
        store, sources[STORE] = select_store(theme, store, previous)
        if not report:
            print(f"EcoFlow 站点配置 {store}")
    hidden = set()
    if local or codex:
        # check-ignore 同时排除已跟踪文件，沿用 EcoFlow 各分支的忽略范围。
        ignored = subprocess.run(
            ["git", "-C", str(theme), "check-ignore", "-z", "--stdin"],
            input=b"".join(os.fsencode(p) + b"\0" for p in [*sources, state_name]), capture_output=True,
        )
        if ignored.returncode not in (0, 1):
            raise ValueError(ignored.stderr.decode())
        hidden = set(ignored.stdout.decode().split("\0")) - {""}
    deleted = set()
    if not local or codex:
        deleted = git_names(theme, "ls-files", "--deleted", "-z")
        deleted.update(git_names(theme, "diff", "--cached", "--no-renames", "--diff-filter=D", "--name-only", "-z"))
        if state_name in deleted:
            raise ValueError(f"同步基线已被删除，请先核对 {state_name}")
    pending, conflicts, current = [], [], {}
    for name, src in sources.items():
        dst = checked_path(theme, name)
        desired, actual = digest(*render(name, src, entry, store)), fingerprint(dst)
        if name != EXPERIMENTS:
            current[name] = desired
        if local and name not in hidden:
            conflicts.append(f"{name}（已跟踪或未被忽略）")
        elif not local and name in hidden:
            conflicts.append(f"{name}（团队副本被忽略）")
        elif name in deleted:
            conflicts.append(f"{name}（副本有待提交的删除）")
        elif actual != desired:
            if actual != previous.get(name):
                conflicts.append(f"{name}（副本有差异，核对源文件 {src.relative_to(ROOT)}）")
            else:
                pending.append((name, src, desired))
    if local and state_name not in hidden:
        conflicts.append(f"{state_name}（已跟踪或未被忽略）")
    elif not local and state_name in hidden:
        conflicts.append(f"{state_name}（团队基线被忽略）")
    if report:
        status = ("blocked" if conflicts else "install" if not state.exists()
                  else "update" if pending or current != previous else "current")
        print(json.dumps(dict(status=status, mode=mode, store=store, pending=[name for name, _, _ in pending],
                              conflicts=conflicts, baseline_changed=current != previous)))
        return
    if conflicts:
        raise ValueError("同步已停止，请核对以下路径：\n" + "\n".join(conflicts))
    for name, src, desired in pending:
        print(name)
        if not dry_run:
            data, mode = render(name, checked_path(ROOT, src.relative_to(ROOT).as_posix()), entry, store)
            if digest(data, mode) != desired:
                raise ValueError(f"源文件在同步期间发生变化，请重试 {name}")
            dst = checked_path(theme, name)
            if fingerprint(dst) != previous.get(name):
                raise ValueError(f"主题副本在同步期间发生变化，请核对 {name}")
            if name == EXPERIMENTS:
                dst.parent.mkdir(parents=True, exist_ok=True)
                with dst.open("xb") as stream:
                    stream.write(data)
            else:
                write_atomic(dst, data, mode)
    if not dry_run and current != previous:
        state = checked_path(theme, state_name)
        if (state.read_bytes() if state.exists() else None) != baseline:
            raise ValueError(f"同步基线在同步期间发生变化，请核对 {state_name}")
        write_atomic(state, (json.dumps(current, indent=2) + "\n").encode(), 0o600 if local else 0o644)
    print(f"{'预览' if dry_run else '同步完成'}（{profile}）：清单 {len(sources)} 项，需要复制 {len(pending)} 项")
    if not local:
        print("主题入口 AGENTS.md 请引用 .agents/shopify-harness.md；Claude Code 接入见 README。")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("theme", type=Path, help="目标 Shopify 主题仓库根目录")
    parser.add_argument("--dry-run", action="store_true", help="仅检查并列出变化")
    parser.add_argument("--profile", choices=("ecoflow", "generic"), default="ecoflow",
                        help="ecoflow 使用已有的 Git 忽略约定（默认），generic 允许提交共享文件")
    parser.add_argument("--json", action="store_true", help="只读预检并输出 JSON，冲突状态见 status 字段")
    parser.add_argument("--mode", choices=("local", "team"), help="本地忽略或团队共享")
    parser.add_argument("--agents", choices=("codex",), help="启用 Codex 多 Agent 协作，后续按基线保留")
    parser.add_argument("--store", help="本地 EcoFlow 站点配置名，默认按主题目录选择")
    args = parser.parse_args()
    if args.store is not None and (args.profile != "ecoflow" or not args.store):
        parser.error("--store 仅适用于 EcoFlow 且不能为空")
    theme = args.theme.resolve()
    top = subprocess.check_output(["git", "-C", str(theme), "rev-parse", "--show-toplevel"], text=True).strip()
    if Path(top).resolve() != theme or not (theme / "layout/theme.liquid").is_file():
        raise ValueError("目标必须是 Shopify 主题的 Git 工作区根目录")
    fd = os.open(theme, os.O_RDONLY)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        sync(theme, args.dry_run or args.json, args.profile, args.json, args.store, args.mode, args.agents)
    finally:
        os.close(fd)


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, subprocess.CalledProcessError) as error:
        sys.exit(str(error))
