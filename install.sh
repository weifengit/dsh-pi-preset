#!/usr/bin/env bash
# 把便携底座安装到当前用户：dsh 全局规则 / skills / hooks，以及 Pi Agent 和它的配置。
# 不会卸载 Claude Code；卸载请单独运行 uninstall-claude-code.sh --yes。
set -euo pipefail

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PAYLOAD="$HERE/payload"
DRY_RUN=0
SKIP_PI=0
SKIP_DSH=0
for arg in "$@"; do
  case "$arg" in
    --dry-run) DRY_RUN=1 ;;
    --skip-pi) SKIP_PI=1 ;;
    --skip-dsh) SKIP_DSH=1 ;;
    -h|--help)
      echo "用法: bash install.sh [--dry-run] [--skip-pi] [--skip-dsh]"
      echo "环境变量: COMMANDCODE_API_KEY / DEEPSEEK_API_KEY（可选，用于配置 Pi 的 API key）"
      exit 0
      ;;
    *) echo "未知参数: $arg" >&2; exit 2 ;;
  esac
done

run() {
  if [ "$DRY_RUN" = 1 ]; then printf '[dry-run] %s\n' "$*"; else "$@"; fi
}

say() { printf '\n== %s ==\n' "$*"; }

[ -d "$PAYLOAD" ] || { echo "缺少 payload 目录: $PAYLOAD" >&2; exit 1; }

# 从 dsh 凭据里尝试补 API key（仅当环境变量没提供）
if [ -z "${COMMANDCODE_API_KEY:-}" ] || [ -z "${DEEPSEEK_API_KEY:-}" ]; then
  if [ -f "$HOME/.dsh/.credentials.yaml" ]; then
    eval "$(python3 - "$HOME/.dsh/.credentials.yaml" <<'PY'
import re, shlex, sys
from pathlib import Path
text = Path(sys.argv[1]).read_text(encoding="utf-8")
for name in ("COMMANDCODE_API_KEY", "DEEPSEEK_API_KEY"):
    m = re.search(r"^\s+" + name + r":\s*[\"']?([^\s\"']+)", text, re.M)
    if m:
        print(f"export {name}={shlex.quote(m.group(1))}")
PY
)"
  fi
fi

if [ "$SKIP_DSH" = 0 ]; then
  say "安装 dsh 全局底座（AGENTS.md / skills / hooks）"
  mkdir -p "$HOME/.dsh/skills" "$HOME/.dsh/hooks"
  BACKUP="$HOME/.dsh/backups/agent-base-$(date '+%Y%m%d-%H%M%S')"
  if [ -f "$HOME/.dsh/AGENTS.md" ] || [ -d "$HOME/.dsh/skills" ] || [ -d "$HOME/.dsh/hooks" ]; then
    if [ "$DRY_RUN" = 0 ]; then
      mkdir -p "$BACKUP"
      [ -f "$HOME/.dsh/AGENTS.md" ] && cp "$HOME/.dsh/AGENTS.md" "$BACKUP/" || true
      [ -f "$HOME/.dsh/hooks/dsh-hooks.json" ] && cp "$HOME/.dsh/hooks/dsh-hooks.json" "$BACKUP/" || true
      cp -R "$HOME/.dsh/skills/work-with-user" "$BACKUP/" 2>/dev/null || true
      cp -R "$HOME/.dsh/skills/repo-git" "$BACKUP/" 2>/dev/null || true
      echo "  已备份旧文件到 $BACKUP"
    else
      echo "  [dry-run] 会备份旧文件到 $BACKUP"
    fi
  fi

  run cp "$PAYLOAD/dsh/AGENTS.md" "$HOME/.dsh/AGENTS.md"
  for skill in work-with-user repo-git; do
    run rm -rf -- "$HOME/.dsh/skills/$skill"
    run cp -R "$PAYLOAD/dsh/skills/$skill" "$HOME/.dsh/skills/$skill"
  done
  run cp "$PAYLOAD/dsh/hooks/dsh-auto-commit.sh" "$HOME/.dsh/hooks/dsh-auto-commit.sh"
  run cp "$PAYLOAD/dsh/hooks/git-push-guard.py" "$HOME/.dsh/hooks/git-push-guard.py"
  run chmod 755 "$HOME/.dsh/hooks/dsh-auto-commit.sh" "$HOME/.dsh/hooks/git-push-guard.py"
  run chmod 755 "$HOME/.dsh/skills/repo-git/scripts/git_ops.py" "$HOME/.dsh/skills/work-with-user/scripts/scan_ai_docs.py"
  if [ "$DRY_RUN" = 0 ]; then
    python3 - "$PAYLOAD/dsh/hooks/dsh-hooks.json.tmpl" "$HOME/.dsh/hooks/dsh-hooks.json" "$HOME" <<'PY'
import sys
from pathlib import Path
template, target, home = sys.argv[1:4]
Path(target).write_text(Path(template).read_text(encoding="utf-8").replace("__HOME__", home), encoding="utf-8")
PY
  else
    echo "  [dry-run] 生成 $HOME/.dsh/hooks/dsh-hooks.json"
  fi

  # 如果 dsh profile 已经存在，尝试把 hooks 桥和 pi-short-web 预设接进去
  if command -v dsh >/dev/null 2>&1 && command -v pnpm >/dev/null 2>&1; then
    say "检查 dsh profiles（web / headless）"
    VENDOR="$HOME/.dsh/vendor/dsh-pi-preset"
    if [ -d "$HOME/.dsh/profiles/web" ]; then
      run mkdir -p "$HOME/.dsh/vendor"
      run rm -rf -- "$VENDOR"
      run mkdir -p "$VENDOR"
      run cp "$HERE/package.json" "$VENDOR/package.json"
      run cp "$HERE/cordis.patch.yml" "$VENDOR/cordis.patch.yml"
      run cp "$HERE/retry-hint.js" "$VENDOR/retry-hint.js"
      if [ "$DRY_RUN" = 0 ]; then
        if [ ! -d "$HOME/.dsh/profiles/web/node_modules/@deepseek-ai/dsh-hooks-claude-code" ]; then
          dsh plugin --profile web add @deepseek-ai/dsh-hooks-claude-code@0.2.2-rc.5 || echo "[warn] 安装 web hooks 桥失败，可稍后重试"
        fi
        dsh plugin --profile web add "$VENDOR" || echo "[warn] 安装 dsh-pi-preset 失败，可稍后重试"
      else
        echo "  [dry-run] 安装 hooks 桥和 $VENDOR 到 web profile"
      fi
      run python3 "$HERE/scripts/patch_dsh_profile.py" \
        --profile-dir "$HOME/.dsh/profiles/web" \
        --hooks-config "$HOME/.dsh/hooks/dsh-hooks.json" \
        --preset pi-short-web
    else
      echo "  web profile 尚不存在；启动一次 dsh web 后再运行本脚本以接通 hook/preset"
    fi
    if [ -d "$HOME/.dsh/profiles/headless" ]; then
      if [ "$DRY_RUN" = 0 ]; then
        if [ ! -d "$HOME/.dsh/profiles/headless/node_modules/@deepseek-ai/dsh-hooks-claude-code" ]; then
          dsh plugin --profile headless add @deepseek-ai/dsh-hooks-claude-code@0.2.2-rc.5 || echo "[warn] 安装 headless hooks 桥失败，可稍后重试"
        fi
      else
        echo "  [dry-run] 给 headless profile 安装 hooks 桥"
      fi
      run python3 "$HERE/scripts/patch_dsh_profile.py" \
        --profile-dir "$HOME/.dsh/profiles/headless" \
        --hooks-config "$HOME/.dsh/hooks/dsh-hooks.json"
    fi
  else
    echo "未找到 dsh/pnpm；先安装 dsh，再重新运行本脚本以接通 profile hooks/preset"
  fi
fi

if [ "$SKIP_PI" = 0 ]; then
  say "安装并配置 Pi Agent"
  if ! command -v pi >/dev/null 2>&1; then
    if command -v npm >/dev/null 2>&1; then
      run npm install -g @mariozechner/pi-coding-agent@0.73.0
    else
      echo "[warn] 未找到 npm，跳过 Pi 安装"
    fi
  else
    echo "  已安装：$(pi --version 2>/dev/null || echo pi)"
  fi

  if [ "$DRY_RUN" = 0 ]; then
    python3 - "$PAYLOAD/pi" "$HOME" "${COMMANDCODE_API_KEY:-}" "${DEEPSEEK_API_KEY:-}" <<'PY'
import json, os, sys
from pathlib import Path
payload, home, cc_key, ds_key = sys.argv[1:5]
home = Path(home)
agent = home / ".pi" / "agent"
agent.mkdir(parents=True, exist_ok=True)

auth_path = agent / "auth.json"
auth = json.loads(auth_path.read_text()) if auth_path.exists() and auth_path.read_text().strip() else {}
if cc_key:
    auth["commandcode"] = {"type": "api_key", "key": cc_key}
if ds_key:
    auth["deepseek"] = {"type": "api_key", "key": ds_key}
if auth:
    auth_path.write_text(json.dumps(auth, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    os.chmod(auth_path, 0o600)
    print("  auth providers:", ", ".join(sorted(auth)))

models = json.loads(Path(payload, "models.json").read_text(encoding="utf-8"))
models_path = agent / "models.json"
models_path.write_text(json.dumps(models, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
os.chmod(models_path, 0o600)

settings = json.loads(Path(payload, "settings.json.tmpl").read_text(encoding="utf-8").replace("__HOME__", str(home)))
if cc_key:
    settings["defaultProvider"] = "commandcode"
    settings["defaultModel"] = "deepseek/deepseek-v4.1-flash"
elif ds_key:
    settings["defaultProvider"] = "deepseek"
    settings["defaultModel"] = "deepseek-v4-flash"
settings_path = agent / "settings.json"
existing = json.loads(settings_path.read_text()) if settings_path.exists() and settings_path.read_text().strip() else {}
existing.update(settings)
settings_path.write_text(json.dumps(existing, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

agents = agent / "AGENTS.md"
if agents.exists() or agents.is_symlink():
    agents.unlink()
agents.symlink_to(home / ".dsh" / "AGENTS.md")
print("  Pi 配置完成：", agent)
PY
  else
    echo "  [dry-run] 生成 Pi 的 auth/models/settings，并链接全局 AGENTS.md"
  fi
  if [ -z "${COMMANDCODE_API_KEY:-}" ] && [ -z "${DEEPSEEK_API_KEY:-}" ]; then
    echo "  [注意] 没有拿到 API key；请设置 COMMANDCODE_API_KEY 或 DEEPSEEK_API_KEY 后重跑，或运行 pi /login"
  fi
fi

say "安装完成"
echo "下一步：bash \"$HERE/scripts/verify.sh\""
echo "如目标机器还有 Claude Code：bash \"$HERE/scripts/uninstall-claude-code.sh\" --yes"
