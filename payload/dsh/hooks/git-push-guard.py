#!/usr/bin/env python3
"""PreToolUse 守卫：禁止把别人的仓库 push 到云端。

读取 dsh-hooks-claude-code 传来的 PreToolUse JSON；只在 shell 命令包含
`git push`（含 `git -C <dir> push`）时检查远端 owner：
  - owner 等于当前 git 用户，或远端是本地路径 → 放行（无输出，退出 0）
  - owner 不同、无法判断、没有 git 身份 → 拒绝（输出 deny JSON）
没有 push 命令时立即退出，不产生模型上下文、不消耗 token。
"""

from __future__ import annotations

import json
import os
import re
import shlex
import subprocess
import sys
from pathlib import Path
from urllib.parse import urlparse


def run(args: list[str], cwd: Path) -> subprocess.CompletedProcess[str]:
    return subprocess.run(args, cwd=cwd, text=True, capture_output=True)


def git_identity() -> str:
    for key in ("DSH_GIT_OWNER", "DSH_GIT_OWNERS", "GIT_OWNER"):
        value = (os.environ.get(key) or "").strip()
        if value:
            return value.split(",")[0].strip()
    proc = run(["git", "config", "--global", "user.name"], Path.cwd())
    return proc.stdout.strip() if proc.returncode == 0 else ""


def remote_owner(url: str) -> tuple[str | None, bool]:
    """返回 (owner, is_remote_host)。本地路径 remote 不算云端。"""
    if "://" in url:
        parsed = urlparse(url)
        host = parsed.hostname or ""
        path = parsed.path.lstrip("/")
    elif url.startswith("git@") and ":" in url:
        host, path = url.split(":", 1)
    else:
        return None, False
    if not host:
        return None, False
    owner = path.split("/")[0] if "/" in path else None
    return owner, True


def foreign_reason(directory: Path) -> str | None:
    """如果该目录的 origin 属于别人/无法确认，返回拒绝理由。"""
    if not directory.exists():
        return None
    root_proc = run(["git", "rev-parse", "--show-toplevel"], directory)
    if root_proc.returncode != 0 or not root_proc.stdout.strip():
        return None  # 不是 git 仓库：让 git 自己报错
    root = Path(root_proc.stdout.strip())
    url_proc = run(["git", "remote", "get-url", "origin"], root)
    url = url_proc.stdout.strip() if url_proc.returncode == 0 else ""
    if not url:
        return None  # 没有 origin 就没有云端可推
    owner, is_remote = remote_owner(url)
    if not is_remote:
        return None  # 本地路径 remote
    identity = git_identity()
    if not owner or not identity:
        return f"cannot verify ownership of {url} (git user={identity or 'unknown'})"
    if owner.lower() != identity.lower():
        return f"{owner} is not your repo (git user {identity}); only own repositories may be pushed"
    return None


def git_push_dirs(command: str, cwd: Path) -> list[Path]:
    """提取命令里每个 git push 的目标目录（支持 git -C 和前缀 cd seg &&）。"""
    push_dirs: list[Path] = []
    current = cwd
    for segment in re.split(r"(?:&&|\|\||;|\n)", command):
        segment = segment.strip()
        if not segment:
            continue
        try:
            tokens = shlex.split(segment)
        except ValueError:
            tokens = segment.split()
        if not tokens:
            continue
        if tokens[0] == "cd" and len(tokens) >= 2:
            target = Path(tokens[1])
            current = target if target.is_absolute() else (current / target)
            current = current.resolve()
            continue
        for i, token in enumerate(tokens):
            if token != "git" and not token.endswith("/git"):
                continue
            rest = tokens[i + 1:]
            target_dir = current
            idx = 0
            while idx < len(rest):
                arg = rest[idx]
                if arg == "-C" and idx + 1 < len(rest):
                    target = Path(rest[idx + 1])
                    target_dir = target if target.is_absolute() else (current / target)
                    target_dir = target_dir.resolve()
                    idx += 2
                    continue
                if arg in ("-c", "--namespace", "--super-prefix"):
                    idx += 2
                    continue
                if arg in ("--git-dir", "--work-tree"):
                    idx += 2
                    continue
                if arg.startswith("-"):
                    idx += 1
                    continue
                break
            if idx < len(rest) and rest[idx] == "push":
                push_dirs.append(target_dir)
            break
    return push_dirs


def main() -> int:
    try:
        payload = json.load(sys.stdin)
    except Exception:
        return 0
    if not isinstance(payload, dict):
        return 0
    tool = payload.get("tool_name")
    if tool not in ("bash", "pwsh"):
        return 0
    tool_input = payload.get("tool_input")
    command = tool_input.get("command") if isinstance(tool_input, dict) else None
    if not isinstance(command, str) or "push" not in command:
        return 0
    cwd_raw = payload.get("cwd") or os.getcwd()
    cwd = Path(str(cwd_raw)).resolve()
    for target in git_push_dirs(command, cwd):
        reason = foreign_reason(target)
        if reason:
            output = {
                "hookSpecificOutput": {
                    "hookEventName": "PreToolUse",
                    "permissionDecision": "deny",
                    "permissionDecisionReason": f"blocked: {reason}",
                }
            }
            print(json.dumps(output, ensure_ascii=False))
            return 0
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
