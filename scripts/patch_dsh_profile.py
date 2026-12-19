#!/usr/bin/env python3
"""把 hooks-claude-code 和 pi-short-web 预设写入一个 dsh profile 的 cordis.patch.yml。

用法：
  python3 patch_dsh_profile.py --profile-dir ~/.dsh/profiles/web \
      --hooks-config ~/.dsh/hooks/dsh-hooks.json [--preset pi-short-web]

只在文件缺少对应项时追加；已有的 hooks 配置只更新 configPath。
"""
from __future__ import annotations

import argparse
import re
from pathlib import Path


def hooks_block(config_path: Path) -> str:
    return (
        "- insert:\n"
        "    - id: hooks-claude-code\n"
        "      name: '@deepseek-ai/dsh-hooks-claude-code'\n"
        "      config:\n"
        f"        configPath: {config_path}\n"
        "        defaultTimeoutMs: 30000\n"
    )


def preset_block(preset: str) -> str:
    return (
        "- id: agent-preset-registry\n"
        "  name: '@deepseek-ai/dsh-agent-preset-registry'\n"
        "  config:\n"
        "    default: standard\n"
        f"    selectedDefault: {preset}\n"
    )


def ensure_hooks(text: str, config_path: Path) -> str:
    idx = text.find("id: hooks-claude-code")
    if idx >= 0:
        window = text[idx: idx + 600]
        new_window, count = re.subn(
            r"(\bconfigPath:\s*)(\S+)", lambda m: m.group(1) + str(config_path), window, count=1
        )
        if count:
            return text[:idx] + new_window + text[idx + len(window):]
        return text

    non_comment = [line for line in text.splitlines() if line.strip() and not line.strip().startswith("#")]
    if not non_comment or non_comment == ["[]"]:
        comments = [line for line in text.splitlines() if line.strip().startswith("#")]
        header = "\n".join(comments)
        return (header + "\n" if header else "") + hooks_block(config_path)
    return text.rstrip() + "\n" + hooks_block(config_path)


def ensure_preset(text: str, preset: str) -> str:
    if re.search(r"^\s*selectedDefault:\s*\S+", text, re.M):
        return re.sub(r"^(\s*selectedDefault:\s*)\S+", lambda m: m.group(1) + preset, text, count=1, flags=re.M)
    if "id: agent-preset-registry" in text:
        idx = text.find("id: agent-preset-registry")
        window = text[idx: idx + 500]
        if "selectedDefault:" not in window:
            new_window = re.sub(
                r"(^\s*config:\s*\n)", lambda m: m.group(1) + f"    selectedDefault: {preset}\n", window, count=1, flags=re.M
            )
            return text[:idx] + new_window + text[idx + len(window):]
        return text
    non_comment = [line for line in text.splitlines() if line.strip() and not line.strip().startswith("#")]
    if not non_comment or non_comment == ["[]"]:
        comments = [line for line in text.splitlines() if line.strip().startswith("#")]
        header = "\n".join(comments)
        return (header + "\n" if header else "") + preset_block(preset)
    return text.rstrip() + "\n" + preset_block(preset)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--profile-dir", required=True)
    parser.add_argument("--hooks-config", default="")
    parser.add_argument("--preset", default="")
    args = parser.parse_args()
    profile = Path(args.profile_dir).expanduser()
    if not profile.is_dir():
        print(f"[skip] profile dir not found: {profile}")
        return 0
    patch_file = profile / "cordis.patch.yml"
    text = patch_file.read_text(encoding="utf-8") if patch_file.exists() else "# dsh profile patch\n[]\n"
    if args.hooks_config:
        text = ensure_hooks(text, Path(args.hooks_config).expanduser())
    if args.preset:
        text = ensure_preset(text, args.preset)
    patch_file.write_text(text, encoding="utf-8")
    print(f"[patched] {patch_file}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
