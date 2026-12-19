#!/usr/bin/env python3
"""repo-git：准备（fetch/pull）与收尾（检查/提交/安全推送）脚本。

用法：
  python3 git_ops.py inspect
  python3 git_ops.py prepare
  python3 git_ops.py finish --message "feat: ..." [--paths ...] [--no-push]

原则：
  - 没有 .git 就安静跳过。
  - 先 fetch；只在工作区干净且能快进时 pull --ff-only。
  - 提交前校验 Conventional Commits；有可执行 scripts/check.sh 时先跑它。
  - 只有远端 owner 等于当前 git 用户（或本地 remote）才 push；
    别人的仓库、归属不明、没有 origin：只做本地提交，绝不 push。
"""

from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
from pathlib import Path
from urllib.parse import urlparse

CONVENTIONAL = re.compile(r"^(feat|fix|refactor|perf|docs|chore|test)(\([A-Za-z0-9._/-]+\))?: .+")
BANNED_SUBJECTS = {"wip", "tmp", "update", "changes", "stuff", "fixup", "misc"}


def run(args: list[str], cwd: Path | None = None) -> subprocess.CompletedProcess[str]:
    return subprocess.run(args, cwd=cwd, text=True, capture_output=True)


def git(args: list[str], cwd: Path, check: bool = False) -> subprocess.CompletedProcess[str]:
    proc = run(["git", *args], cwd=cwd)
    if check and proc.returncode != 0:
        raise RuntimeError((proc.stderr or proc.stdout).strip() or f"git {' '.join(args)} failed")
    return proc


def repo_root(path: Path) -> Path | None:
    proc = git(["rev-parse", "--show-toplevel"], path, check=False)
    out = proc.stdout.strip()
    return Path(out) if proc.returncode == 0 and out else None


def git_identity() -> str:
    for key in ("DSH_GIT_OWNER", "DSH_GIT_OWNERS", "GIT_OWNER"):
        value = (os.environ.get(key) or "").strip()
        if value:
            return value.split(",")[0].strip()
    proc = run(["git", "config", "--global", "user.name"])
    return proc.stdout.strip() if proc.returncode == 0 else ""


def remote_info(root: Path) -> tuple[str | None, str, bool]:
    """返回 (owner, url, is_remote_host)。无 origin 或本地路径时 owner=None。"""
    proc = git(["remote", "get-url", "origin"], root)
    url = proc.stdout.strip() if proc.returncode == 0 else ""
    if not url:
        return None, "", False
    if "://" in url:
        parsed = urlparse(url)
        host = parsed.hostname or ""
        path = parsed.path.lstrip("/")
    elif url.startswith("git@") and ":" in url:
        host, path = url.split(":", 1)
    else:
        return None, url, False  # 本地路径 remote
    if not host:
        return None, url, False
    owner = path.split("/")[0] if "/" in path else None
    return owner, url, True


def ownership(root: Path) -> dict:
    identity = git_identity()
    owner, url, is_remote = remote_info(root)
    if not url:
        return {"mine": False, "owner": None, "remote": "", "identity": identity,
                "reason": "no origin remote: local commit only"}
    if not is_remote:
        return {"mine": True, "owner": None, "remote": url, "identity": identity,
                "reason": "local filesystem remote"}
    if not owner:
        return {"mine": False, "owner": None, "remote": url, "identity": identity,
                "reason": "cannot parse remote owner: treat as foreign"}
    if not identity:
        return {"mine": False, "owner": owner, "remote": url, "identity": "",
                "reason": "cannot determine git identity: treat as foreign"}
    mine = owner.lower() == identity.lower()
    return {
        "mine": mine,
        "owner": owner,
        "remote": url,
        "identity": identity,
        "reason": "owner matches git user" if mine else f"remote owner {owner} != git user {identity}",
    }


def cmd_inspect(args: argparse.Namespace) -> int:
    cwd = Path(args.path).resolve() if args.path else Path.cwd()
    root = repo_root(cwd)
    if root is None:
        print("[repo-git] not a git repository; skip Git flow")
        return 0
    info = ownership(root)
    info["root"] = str(root)
    print(json.dumps(info, ensure_ascii=False, indent=2))
    return 0


def cmd_prepare(args: argparse.Namespace) -> int:
    cwd = Path(args.path).resolve() if args.path else Path.cwd()
    root = repo_root(cwd)
    if root is None:
        print("[repo-git] not a git repository; skip Git flow")
        return 0
    print(f"[repo-git] repo root: {root}")
    _, url, _ = remote_info(root)
    if not url:
        print("[repo-git] no origin remote; nothing to fetch/pull")
        return 0

    fetch = git(["fetch", "--prune", "origin"], root)
    if fetch.returncode != 0:
        detail = (fetch.stderr or fetch.stdout).strip()
        print(f"[repo-git] WARN fetch failed; repo not synced: {detail}")
        return 0

    upstream = git(["rev-parse", "--abbrev-ref", "--symbolic-full-name", "@{u}"], root)
    if upstream.returncode != 0:
        print("[repo-git] current branch has no upstream; nothing to pull")
        return 0
    counts = git(["rev-list", "--left-right", "--count", "HEAD...@{u}"], root)
    try:
        ahead, behind = (int(part) for part in counts.stdout.split())
    except ValueError:
        print(f"[repo-git] cannot compare with upstream: {counts.stdout.strip()}")
        return 0

    if behind == 0:
        print(f"[repo-git] up to date with upstream (ahead {ahead})")
        return 0
    if ahead > 0:
        print(
            f"[repo-git] STOP: local branch and upstream diverged "
            f"(ahead {ahead}, behind {behind}); resolve manually before continuing"
        )
        return 2
    dirty = git(["status", "--porcelain"], root).stdout.strip()
    if dirty:
        print("[repo-git] STOP: behind upstream but working tree has changes; commit/stash first")
        return 2
    pull = git(["pull", "--ff-only"], root)
    if pull.returncode != 0:
        detail = (pull.stderr or pull.stdout).strip()
        print(f"[repo-git] STOP: fast-forward pull failed: {detail}")
        return 2
    print(f"[repo-git] pulled {behind} commit(s) fast-forward")
    return 0


def validate_message(message: str) -> str | None:
    text = message.strip()
    match = CONVENTIONAL.match(text)
    if not match:
        return "commit message must start with feat|fix|refactor|perf|docs|chore|test followed by ': '"
    subject = text.split(": ", 1)[1].strip()
    if subject.lower() in BANNED_SUBJECTS or len(subject) < 3:
        return f"commit subject {subject!r} is too vague; describe what changed"
    return None


def cmd_finish(args: argparse.Namespace) -> int:
    cwd = Path(args.path).resolve() if args.path else Path.cwd()
    root = repo_root(cwd)
    if root is None:
        print("[repo-git] not a git repository; skip Git flow")
        return 0
    problem = validate_message(args.message)
    if problem:
        print(f"[repo-git] STOP: {problem}")
        return 1
    status = git(["status", "--porcelain"], root).stdout.strip()
    if not status:
        print("[repo-git] nothing to commit")
        return 0

    check_script = root / "scripts" / "check.sh"
    if check_script.is_file() and os.access(check_script, os.X_OK):
        print(f"[repo-git] running {check_script}")
        check = run([str(check_script)], cwd=root)
        if check.returncode != 0:
            detail = (check.stderr or check.stdout).strip()
            print(f"[repo-git] STOP: check failed; not committed: {detail}")
            return 1
    else:
        print("[repo-git] no executable scripts/check.sh; run project-specific checks yourself")

    if args.paths:
        add = git(["add", "--", *args.paths], root)
    else:
        add = git(["add", "-A"], root)
    if add.returncode != 0:
        print(f"[repo-git] STOP: git add failed: {(add.stderr or add.stdout).strip()}")
        return 1
    commit = git(["commit", "-m", args.message], root)
    if commit.returncode != 0:
        print(f"[repo-git] STOP: commit failed: {(commit.stderr or commit.stdout).strip()}")
        return 1
    print(f"[repo-git] committed: {args.message}")

    info = ownership(root)
    if args.no_push:
        print("[repo-git] push skipped (--no-push)")
        return 0
    if not info["mine"]:
        print(f"[repo-git] push skipped: {info['reason']}; local commit only")
        return 0
    if not info["remote"]:
        print("[repo-git] push skipped: no origin remote")
        return 0
    has_upstream = git(
        ["rev-parse", "--abbrev-ref", "--symbolic-full-name", "@{u}"], root
    ).returncode == 0
    push = git(["push"] if has_upstream else ["push", "-u", "origin", "HEAD"], root)
    if push.returncode != 0:
        detail = (push.stderr or push.stdout).strip()
        print(f"[repo-git] commit kept; push failed: {detail}")
        print(f"[repo-git] follow-up: cd {root} && git push")
        return 1
    print("[repo-git] pushed to origin")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="safe git prepare/finish helper")
    parser.add_argument("--path", default=None, help="working directory (default cwd)")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("inspect")
    sub.add_parser("prepare")
    finish = sub.add_parser("finish")
    finish.add_argument("--message", "-m", required=True)
    finish.add_argument("--paths", nargs="*", default=[])
    finish.add_argument("--no-push", action="store_true")
    args = parser.parse_args(argv)
    if args.command == "inspect":
        return cmd_inspect(args)
    if args.command == "prepare":
        return cmd_prepare(args)
    return cmd_finish(args)


if __name__ == "__main__":
    raise SystemExit(main())
