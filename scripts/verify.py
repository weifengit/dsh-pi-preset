#!/usr/bin/env python3
"""验证便携底座是否安装成功。退出码 0 表示全部通过。"""
from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

HOME = Path(os.environ.get("HOME", str(Path.home())))
DSH = HOME / ".dsh"
PI = HOME / ".pi" / "agent"
failures: list[str] = []
passed = 0


def check(label: str, ok: bool, detail: str = "") -> None:
    global passed
    if ok:
        passed += 1
        print(f"  ✓ {label}")
    else:
        failures.append(f"{label}{(': ' + detail) if detail else ''}")
        print(f"  ✗ {label}{(': ' + detail) if detail else ''}")


def run(args: list[str], env: dict | None = None) -> subprocess.CompletedProcess[str]:
    return subprocess.run(args, text=True, capture_output=True, env={**os.environ, **(env or {})})


print("[1/4] dsh 全局底座")
agents = DSH / "AGENTS.md"
check("~/.dsh/AGENTS.md 存在", agents.is_file())
if agents.is_file():
    size = agents.stat().st_size
    check("AGENTS.md 常驻大小 ≤ 4 KiB", size <= 4096, f"当前 {size} 字节")

for skill in ("work-with-user", "repo-git"):
    sk = DSH / "skills" / skill / "SKILL.md"
    check(f"skill {skill} 存在", sk.is_file())
    if sk.is_file():
        text = sk.read_text(encoding="utf-8")
        check(f"{skill} 正文 ≤ 500 行", len(text.splitlines()) <= 500)
        check(f"{skill} description 有触发/禁用边界", "触发：" in text and "禁用于：" in text)

print("[2/4] hooks 和 profile 配置")
hook_json = DSH / "hooks" / "dsh-hooks.json"
check("dsh-hooks.json 存在", hook_json.is_file())
if hook_json.is_file():
    try:
        cfg = json.loads(hook_json.read_text(encoding="utf-8"))
        for event in ("PreToolUse", "Stop"):
            groups = cfg.get("hooks", {}).get(event, [])
            check(f"hooks.{event} 已配置", bool(groups))
            for group in groups:
                for hook in group.get("hooks", []):
                    cmd = hook.get("command", "")
                    paths = [tok for tok in cmd.split() if tok.startswith("/")]
                    check(f"{event} 命令路径存在", all(Path(p).exists() for p in paths), cmd)
        for name in ("dsh-auto-commit.sh", "git-push-guard.py"):
            p = DSH / "hooks" / name
            check(f"hook 脚本 {name} 可执行", p.is_file() and os.access(p, os.X_OK))
    except Exception as exc:  # noqa: BLE001
        check("dsh-hooks.json 可解析", False, str(exc))

for profile in ("web", "headless"):
    patch = DSH / "profiles" / profile / "cordis.patch.yml"
    if patch.is_file():
        text = patch.read_text(encoding="utf-8")
        check(
            f"{profile} profile 指向新 hooks 配置",
            str(hook_json) in text,
            str(patch),
        )

print("[3/4] Pi Agent")
pi_bin = shutil.which("pi")
check("pi 命令存在", pi_bin is not None, str(pi_bin))
if pi_bin:
    ver = run(["pi", "--version"], env={"PI_SKIP_VERSION_CHECK": "1"})
    check("pi --version 可运行", ver.returncode == 0, (ver.stdout or ver.stderr).strip())
settings_file = PI / "settings.json"
auth_file = PI / "auth.json"
models_file = PI / "models.json"
check("~/.pi/agent/settings.json 存在", settings_file.is_file())
check("~/.pi/agent/auth.json 存在", auth_file.is_file())
check("~/.pi/agent/models.json 存在", models_file.is_file())
if auth_file.is_file():
    try:
        auth = json.loads(auth_file.read_text(encoding="utf-8"))
        check("Pi auth 至少配置了 commandcode/deepseek", bool(auth.get("commandcode") or auth.get("deepseek")))
    except Exception as exc:  # noqa: BLE001
        check("Pi auth.json 可解析", False, str(exc))
if settings_file.is_file():
    try:
        settings = json.loads(settings_file.read_text(encoding="utf-8"))
        check("Pi 已设置 defaultProvider/defaultModel", bool(settings.get("defaultProvider") and settings.get("defaultModel")))
        check("Pi skills 指向 ~/.dsh/skills", str(HOME / ".dsh" / "skills") in settings.get("skills", []))
    except Exception as exc:  # noqa: BLE001
        check("Pi settings.json 可解析", False, str(exc))
pi_agents = PI / "AGENTS.md"
check("~/.pi/agent/AGENTS.md 存在", pi_agents.exists())
if pi_agents.exists():
    check("Pi AGENTS.md 指向 ~/.dsh/AGENTS.md", pi_agents.resolve() == agents.resolve())
if pi_bin:
    models = run(["pi", "--list-models"], env={"PI_SKIP_VERSION_CHECK": "1"})
    text = models.stdout + models.stderr
    check("pi --list-models 能看到已配置模型", ("deepseek" in text) or ("commandcode" in text), text.strip()[:120])

print("[4/4] Claude Code 清理状态")
check("claude 命令不存在", shutil.which("claude") is None, str(shutil.which("claude")))
check("~/.claude 不存在", not (HOME / ".claude").exists())
check("~/.claude.json 不存在", not (HOME / ".claude.json").exists())

if failures:
    print(f"\n{passed} 项通过，{len(failures)} 项失败：")
    for failure in failures:
        print("  -", failure)
    sys.exit(1)
print(f"\n{passed} 项通过，全部通过")
