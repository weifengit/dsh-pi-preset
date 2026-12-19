#!/usr/bin/env bash
# 彻底卸载 Claude Code（含历史对话、VS Code 扩展、CherryStudio 内嵌副本）。
# 用法：bash uninstall-claude-code.sh --yes
#       bash uninstall-claude-code.sh --dry-run
set -uo pipefail

DO=0
DRY=0
for arg in "$@"; do
  case "$arg" in
    --yes|-y) DO=1 ;;
    --dry-run) DRY=1 ;;
    -h|--help) echo "用法: bash uninstall-claude-code.sh --yes | --dry-run"; exit 0 ;;
    *) echo "未知参数: $arg" >&2; exit 2 ;;
  esac
done
if [ "$DO" = 0 ] && [ "$DRY" = 0 ]; then
  echo "这是删除操作。先看计划用 --dry-run，确认执行加 --yes。" >&2
  exit 2
fi

say() { printf '\n== %s ==\n' "$*"; }
act() {
  if [ "$DRY" = 1 ]; then echo "[dry-run] $*"; else "$@"; fi
}
remove_path() {
  local p="$1"
  [ -e "$p" ] || [ -L "$p" ] || return 0
  echo "删除：$p ($(du -sh "$p" 2>/dev/null | cut -f1))"
  [ "$DRY" = 1 ] || rm -rf -- "$p"
}

say "npm 全局包"
if command -v npm >/dev/null 2>&1; then
  if [ "$DRY" = 1 ]; then
    echo "[dry-run] npm uninstall -g @anthropic-ai/claude-code @yeasy1003/claude-log"
  else
    npm uninstall -g @anthropic-ai/claude-code @yeasy1003/claude-log 2>&1 | tail -5 || true
  fi
else
  echo "未找到 npm，跳过"
fi

say "VS Code 扩展和缓存"
CODE_CLI=""
for c in "/Applications/Visual Studio Code.app/Contents/Resources/app/bin/code" "$HOME/Applications/Visual Studio Code.app/Contents/Resources/app/bin/code"; do
  [ -x "$c" ] && CODE_CLI="$c" && break
done
if [ -n "$CODE_CLI" ]; then
  for ext in anthropic.claude-code tjcg.auto-accept-claude-code; do
    if [ "$DRY" = 1 ]; then
      echo "[dry-run] $CODE_CLI --uninstall-extension $ext --force"
    else
      "$CODE_CLI" --uninstall-extension "$ext" --force 2>/dev/null || true
    fi
  done
else
  echo "未找到 VS Code CLI，跳过扩展卸载（直接清理目录）"
fi
for d in "$HOME"/.vscode/extensions/anthropic.claude-code-* "$HOME"/.vscode/extensions/tjcg.auto-accept-claude-code-*; do
  [ -e "$d" ] && remove_path "$d"
done
for p in \
  "$HOME/Library/Application Support/Code/User/globalStorage/anthropic.claude-code" \
  "$HOME"/.config/Code/User/globalStorage/anthropic.claude-code; do
  [ -e "$p" ] && remove_path "$p"
done
for f in \
  "$HOME/Library/Application Support/Code/CachedExtensionVSIXs"/anthropic.claude-code-*; do
  [ -e "$f" ] && remove_path "$f"
done

say "历史对话和用户配置"
remove_path "$HOME/.claude"
remove_path "$HOME/.claude.json"

say "CherryStudio 内嵌 Claude Code"
remove_path "$HOME/.cherrystudio/bin/claude"
remove_path "$HOME/.cherrystudio/install/global/node_modules/@anthropic-ai/claude-code"
remove_path "$HOME/.cherrystudio/install/cache/@anthropic-ai"
remove_path "$HOME/Library/Application Support/CherryStudio/.claude"

say "检查"
if command -v claude >/dev/null 2>&1; then
  echo "⚠ 仍然能找到 claude 命令：$(command -v claude)"
else
  echo "✓ claude 命令已不存在"
fi
if [ -e "$HOME/.claude" ] || [ -e "$HOME/.claude.json" ]; then
  echo "⚠ ~/.claude 或 ~/.claude.json 仍存在"
else
  echo "✓ ~/.claude 与 ~/.claude.json 已不存在"
fi
if [ "$DRY" = 1 ]; then echo "（dry-run：以上删除均未执行）"; fi
