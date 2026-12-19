# 本机做过什么与实测记录

> 不包含任何 API key。密钥只在 `~/.pi/agent/auth.json`（600 权限）中。

## 1. 全局底座

- `~/.dsh/AGENTS.md`：从 6,076 字节压到约 **3,558 字节**（90 行 → 53 行，约 -41%）；只留六层路由索引、高频工作原则和 4 条硬禁止。
- 两个全局 skill：
  - `~/.dsh/skills/work-with-user/SKILL.md`：118 行，描述 258 字符，含“触发/禁用于”，附 `scripts/scan_ai_docs.py`。
  - `~/.dsh/skills/repo-git/SKILL.md`：89 行，描述 219 字符，附 `scripts/git_ops.py`（255 行）；含 pull/fetch/commit/push 四个词的区别。
- hooks 全部迁到 `~/.dsh/hooks/`，不再依赖 `~/.claude`：
  - `dsh-hooks.json`：`PreToolUse`（`bash|pwsh` 匹配 `git-push-guard.py`）+ `Stop`（`dsh-auto-commit.sh`）。
  - `git-push-guard.py`：拦截 `git push`、`git -C <dir> push`、`cd <dir> && git push` 中指向别人仓库或归属不明的推送；自己的仓库静默放行（0 输出/0 token）。实测 `info_report` 放行、临时 `someoneelse` 仓库返回 `decision=deny`。
  - `dsh-auto-commit.sh`：只在仓库根存在 `.auto-commit` 时提交；有可执行 `scripts/check.sh` 时先跑，失败不提交；提交消息 `chore(auto): session changes in ...`。临时仓库实测通过、检查失败提交数为 0。
- `dsh web` 与 `dsh headless` 的 `cordis.patch.yml` 都设 `configPath: /Users/sonoma/.dsh/hooks/dsh-hooks.json`；两边的 `--dump-config` 都验证过。

## 2. Claude Code 卸载记录

已彻底清理：

- npm 全局：`@anthropic-ai/claude-code`、`@yeasy1003/claude-log`（移除 6 个包，`claude` 命令消失）
- VS Code：`anthropic.claude-code`（2.1.353）、`tjcg.auto-accept-claude-code`（0.5.0），并删除残留旧版本目录（4 个各约 325–348MB）、全局存储与缓存 VSIX
- 历史与配置：`~/.claude`（70MB，含 `history.jsonl`、`projects/`、会话、设置、备份）、`~/.claude.json`（24KB）
- CherryStudio 内嵌：`~/.cherrystudio/bin/claude` 软链、47MB 的 claude-code 包、对应缓存、`~/Library/Application Support/CherryStudio/.claude`（76KB）
- 清理后搜索：`claude` 命令、`~/.claude*`、VS Code Claude 目录、`~/Library` 相关残留均为 0；dsh 活动配置无 `/Users/sonoma/.claude` 引用。

保留：项目里的 `CLAUDE.md`（dsh 仍作为项目说明读取）和项目级 `.claude/settings*.json`（已无程序读取，可后续手动清理）。

## 3. Pi Agent

- 安装：`npm install -g @mariozechner/pi-coding-agent`，版本 **0.73.0**，`pi --version` 验证通过。
- 当前机器配置（`~/.pi/agent/`）：
  - `auth.json`：包含 `commandcode` 和 `deepseek` 两个 provider 的 key（600 权限）
  - `models.json`：CommandCode OpenAI 兼容接口 `https://api.commandcode.ai/provider/v1`，模型 `deepseek/deepseek-v4.1-flash`、`deepseek/deepseek-v4-flash`、`deepseek/deepseek-v4-pro`
  - `settings.json`：默认 `commandcode` / `deepseek/deepseek-v4.1-flash`；`skills` 指向 `~/.dsh/skills`
  - `AGENTS.md`：软链到 `~/.dsh/AGENTS.md`
- 实测：
  - `pi --list-models` 列出 3 个 commandcode 模型和 2 个 deepseek 模型；
  - `pi --print --no-session --provider deepseek --model deepseek-v4-flash ...` → **402 Insufficient Balance**（DeepSeek 两个 key 的 `/models` 虽返回 200，但对话接口余额不足）；
  - `pi --print --no-session --provider commandcode --model deepseek/deepseek-v4.1-flash "Reply with exactly: OK"` → **OK**；
  - 同一方式询问系统提示里可见的 skill，返回 `repo-git`、`requirement-scout`、`work-with-user`，说明 Pi 能读到技能目录。

## 4. 极简预设

- `@local/dsh-pi-preset`（`pi-short-web`）文件未改动，`selectedDefault: pi-short-web` 保持；没有新增工具或修改 persona。
- 预设 bundle 的根目录文件（`package.json`/`cordis.patch.yml`/`retry-hint.js`）保留在仓库根目录，`install.sh` 会复制到 `~/.dsh/vendor/dsh-pi-preset` 并安装到 web profile。

## 5. 便携仓库内容验证

- Git 仓库不含 API key（不复制 `auth.json`/`.credentials.yaml`/`settings.json` 中的密钥内容；模板只有占位符）。
- 仓库根目录提供 `install.sh`、`SETUP.md`、`README.md`，以及 `scripts/uninstall-claude-code.sh`、`scripts/patch_dsh_profile.py`、`scripts/verify.sh`。
