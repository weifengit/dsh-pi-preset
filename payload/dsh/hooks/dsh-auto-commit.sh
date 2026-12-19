#!/usr/bin/env bash
# DSH Stop 钩子：每轮会话结束时，对声明了 .auto-commit 的仓库自动提交。
# 仓库要 opt-in：在仓库根 touch .auto-commit；临时关闭：touch .no-auto-commit。
# 对齐 ~/.dsh/AGENTS.md：
#   有改动 → 检查通过后提交；没改动 → 安静退出。
#   优先使用仓库自带的 scripts/auto-commit.sh；
#   否则若存在可执行的 scripts/check.sh，先跑检查，失败则跳过提交。
set -uo pipefail

PROJ="${CLAUDE_PROJECT_DIR:-$PWD}"
cd "$PROJ" 2>/dev/null || exit 0
git rev-parse --is-inside-work-tree >/dev/null 2>&1 || exit 0
ROOT="$(git rev-parse --show-toplevel 2>/dev/null)" || exit 0
cd "$ROOT" || exit 0

# 未声明 opt-in 的仓库一律不动
[ -f "$ROOT/.auto-commit" ] || exit 0
# 临时关闭
[ -f "$ROOT/.no-auto-commit" ] && exit 0
# 没改动
[ -z "$(git -C "$ROOT" status --porcelain 2>/dev/null)" ] && exit 0

LOG="$ROOT/.git/auto-commit.log"

# 优先使用仓库自己的脚本（可定制提交消息和检查）
if [ -x "$ROOT/scripts/auto-commit.sh" ]; then
  exec "$ROOT/scripts/auto-commit.sh"
fi

# 仓库没有自定义脚本时，如提供 scripts/check.sh 则先跑检查；失败不提交
if [ -x "$ROOT/scripts/check.sh" ]; then
  if ! "$ROOT/scripts/check.sh" >>"$LOG" 2>&1; then
    printf '%s skipped: scripts/check.sh failed\n' "$(date '+%Y-%m-%d %H:%M:%S')" >>"$LOG"
    exit 0
  fi
fi

FILES="$(git -C "$ROOT" status --porcelain | sed -E 's/^.{3}//' | grep -vx '.auto-commit' || true)"
[ -n "$FILES" ] || FILES=".auto-commit"
N="$(printf '%s\n' "$FILES" | grep -c . || true)"
FIRST="$(printf '%s\n' "$FILES" | head -n 1)"
if [ "$N" -eq 1 ]; then
  SUBJECT="chore(auto): session changes in ${FIRST}"
else
  SUBJECT="chore(auto): session changes in ${FIRST} (+$((N - 1)) more)"
fi

git -C "$ROOT" add -A || exit 0
git -C "$ROOT" commit -m "$SUBJECT" >>"$LOG" 2>&1 || true
exit 0
