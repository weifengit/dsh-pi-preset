#!/usr/bin/env python3
"""盘点仓库里写给 AI 看的文档：体积、加载方式、超预算和失效路径。

用法：
    python3 scripts/scan_ai_docs.py [--root PATH] [--json]

分组：
  常驻(项目级)      AGENTS.md / CLAUDE.md（仓库根）
  目录作用域       子目录里的 AGENTS.md / CLAUDE.md（触达该目录才加载）
  Skill            技能目录里的 SKILL.md（目录常驻 name+description，正文按需）
  路径规则         .claude/rules、.cursor/rules
  按需文档         docs/**/*.md、README.md、contracts/README.md
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
from pathlib import Path

SKIP_DIRS = {
    ".git",
    "node_modules",
    ".venv",
    "venv",
    ".tmp",
    "__pycache__",
    "dist",
    "build",
    ".expo",
    "android",
    "ios",
}
AUTO_BUDGET_BYTES = 4096
ROOT_PATH_RE = re.compile(
    r"^(docs|scripts|packages|contracts|runtimes|workbench|distribution|usecases|skills|\.dsh|\.claude|\.cursor)/"
)


def iter_files(root: Path):
    for base, dirs, files in os.walk(root):
        dirs[:] = [d for d in dirs if d not in SKIP_DIRS]
        for name in files:
            path = Path(base) / name
            rel = path.relative_to(root).as_posix()
            yield path, rel


def classify(path: Path, rel: str, root: Path) -> str | None:
    name = path.name
    parts = rel.split("/")
    if name in {"AGENTS.md", "CLAUDE.md"}:
        return "常驻(项目级)" if path.parent == root else "目录作用域"
    if name == "SKILL.md" and (
        ".dsh/skills/" in f"/{rel}" or ".agents/skills/" in f"/{rel}" or rel.startswith("skills/")
    ):
        return "Skill"
    if f"/{rel}".startswith("/.claude/rules/") or f"/{rel}".startswith("/.cursor/rules/") or name.endswith(".mdc"):
        return "路径规则"
    if (
        rel.startswith("docs/")
        or rel == "README.md"
        or rel == "contracts/README.md"
        or (name.lower() == "readme.md" and len(parts) <= 2)
    ):
        return "按需文档"
    return None


def frontmatter_description(text: str) -> str:
    if not text.startswith("---"):
        return ""
    end = text.find("\n---", 3)
    if end < 0:
        return ""
    block = text[3:end]
    match = re.search(r"^description:\s*(.+)$", block, re.M)
    return match.group(1).strip() if match else ""


def check_paths(text: str, root: Path, file_path: Path) -> list[str]:
    missing: list[str] = []
    for raw in re.findall(r"`([^`\n]+)`", text):
        token = raw.split()[0].removeprefix("./")
        if not ROOT_PATH_RE.match(token):
            continue
        if any(ch in token for ch in "<>{}*…"):
            continue
        token = token.rstrip(".,;:")
        candidates = [root / token, file_path.parent / token]
        if not any(c.exists() for c in candidates):
            missing.append(token)
    return sorted(set(missing))


def main() -> int:
    parser = argparse.ArgumentParser(description="盘点给 AI 看的文档")
    parser.add_argument("--root", default=".", help="仓库根目录（默认当前目录）")
    parser.add_argument("--json", action="store_true", help="输出 JSON")
    args = parser.parse_args()
    root = Path(args.root).resolve()
    if not root.exists():
        print(f"目录不存在：{root}", file=sys.stderr)
        return 2

    records: list[dict] = []
    for path, rel in iter_files(root):
        if not (path.suffix.lower() in {".md", ".mdc"}):
            continue
        group = classify(path, rel, root)
        if not group:
            continue
        text = path.read_text(encoding="utf-8", errors="replace")
        record = {
            "group": group,
            "path": rel,
            "bytes": path.stat().st_size,
            "lines": text.count("\n") + (0 if text.endswith("\n") else 1),
            "missingRefs": [],
        }
        if group == "Skill":
            desc = frontmatter_description(text)
            record["descriptionChars"] = len(desc)
        if group in {"常驻(项目级)", "目录作用域", "Skill", "路径规则"}:
            record["missingRefs"] = check_paths(text, root, path)
        records.append(record)

    records.sort(key=lambda item: (item["group"], -item["bytes"], item["path"]))
    groups: dict[str, dict] = {}
    warnings: list[str] = []
    for item in records:
        bucket = groups.setdefault(item["group"], {"files": 0, "bytes": 0, "lines": 0})
        bucket["files"] += 1
        bucket["bytes"] += item["bytes"]
        bucket["lines"] += item["lines"]
        if item["group"] == "常驻(项目级)" and item["bytes"] > AUTO_BUDGET_BYTES:
            warnings.append(
                f"{item['path']} 常驻 {item['bytes']} 字节，超过 {AUTO_BUDGET_BYTES} 字节预算"
            )
        for ref in item["missingRefs"]:
            warnings.append(f"{item['path']} 引用了不存在的路径 `{ref}`")

    result = {
        "root": str(root),
        "groups": groups,
        "records": records,
        "warnings": warnings,
    }
    if args.json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        print(f"根目录：{root}")
        for group, stat in sorted(groups.items()):
            print(
                f"  {group}: {stat['files']} 个文件，{stat['bytes']} 字节，{stat['lines']} 行"
            )
        print("\n明细（Skill 看描述长度与正文字节）：")
        for item in records:
            extra = ""
            if item["group"] == "Skill":
                extra = f"，description {item['descriptionChars']} 字符"
            print(f"  [{item['group']}] {item['path']} — {item['bytes']} 字节 / {item['lines']} 行{extra}")
        if warnings:
            print("\n需要处理：")
            for warning in warnings:
                print(f"  - {warning}")
        else:
            print("\n没有超预算或失效路径。")
    return 1 if warnings else 0


if __name__ == "__main__":
    raise SystemExit(main())
