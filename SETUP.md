# SETUP（给另一台电脑上的 AI / 用户）

目标：从 Git 仓库 `weifengit/dsh-pi-preset` 在新机器上复现 **dsh（web + headless）最小底座 + Pi Agent**，不安装 Claude Code；如旧机器有 Claude Code，可按步骤彻底卸载（含历史对话）。仓库同时仍可作为 `pi-short-web` 的 dsh 预设包直接安装。

## 0. 前置条件（macOS / Linux）

需要：

- Node.js ≥ 22 + npm（当前机器用 nvm 安装 Node 24）
- pnpm（`dsh plugin` 会转发给 pnpm）
- dsh：`@deepseek-ai/dsh`。新机器没有时先安装：
  ```bash
  npm install -g @deepseek-ai/dsh
  ```
- 一个可用的模型 API key（见第 2 步）。

如果是第一次使用 dsh，需要先启动/初始化一次 profile（`dsh web`），让 `~/.dsh/profiles/web` 和 `~/.dsh/profiles/headless` 出现；生成后重新运行 `install.sh` 接入 hooks / preset。

## 1. 解压并清理 Claude Code（可选）

```bash
git clone https://github.com/weifengit/dsh-pi-preset.git ~/dsh-pi-preset
cd ~/dsh-pi-preset
```

如果旧环境有 Claude Code，先看计划再删除：

```bash
bash scripts/uninstall-claude-code.sh --dry-run
bash scripts/uninstall-claude-code.sh --yes
```

脚本会处理：npm 全局包、VS Code 的 Claude 扩展及残留版本、VS Code 全局存储/缓存、`~/.claude`（含历史对话和会话项目）、`~/.claude.json`、CherryStudio 内嵌的 Claude Code 副本及对应 `.claude` 数据。

> 项目仓库里的 `CLAUDE.md` 不要删，dsh 仍会读取它作为项目说明；项目里的 `.claude/settings*.json` 已无程序读取，可按需自行清理。

## 2. 准备 API key

压缩包**不含密钥**。推荐使用 CommandCode key（当前 dsh 正在使用、已验证可用）：

```bash
export COMMANDCODE_API_KEY='...'
# 或（作为备选，余额需充足）：
export DEEPSEEK_API_KEY='...'
```

注意：当前机器上两个 DeepSeek key 调用接口都返回 `402 Insufficient Balance`；因此当前机器把 CommandCode 配成了 Pi 的默认 provider（`deepseek/deepseek-v4.1-flash`），DeepSeek 作为备选 auth 保留。新机器请优先提供 `COMMANDCODE_API_KEY`，或换成有余额的 key。

## 3. 运行安装

```bash
bash install.sh
```

安装脚本会做：

1. 备份现有 `~/.dsh/AGENTS.md`、hooks 和两个 skill 到 `~/.dsh/backups/agent-base-<时间>/`。
2. 安装全局规则与技能：
   - `~/.dsh/AGENTS.md`
   - `~/.dsh/skills/work-with-user/`
   - `~/.dsh/skills/repo-git/`
3. 安装 hooks：`~/.dsh/hooks/{dsh-hooks.json,dsh-auto-commit.sh,git-push-guard.py}`（`dsh-hooks.json` 内路径按新机器 `$HOME` 生成）。
4. 如果 `dsh web` / `dsh headless` profile 已存在：
   - 安装 `@deepseek-ai/dsh-hooks-claude-code@0.2.2-rc.5`（若缺）
   - 把 `hooks-claude-code` 的 `configPath` 写入两个 profile 的 `cordis.patch.yml`
   - 把本仓库根目录的预设文件（`package.json`、`cordis.patch.yml`、`retry-hint.js`）复制到 `~/.dsh/vendor/dsh-pi-preset` 并安装到 web profile，同时把 `selectedDefault` 设为 `pi-short-web`
5. 安装 Pi Agent（若未安装）：
   ```bash
   npm install -g @mariozechner/pi-coding-agent@0.73.0
   ```
6. 配置 Pi：
   - `~/.pi/agent/auth.json`：写入 `commandcode` / `deepseek` 的 key（权限 600）
   - `~/.pi/agent/models.json`：CommandCode 兼容 provider，模型 `deepseek/deepseek-v4.1-flash`、`deepseek/deepseek-v4-flash`、`deepseek/deepseek-v4-pro`
   - `~/.pi/agent/settings.json`：默认 provider/model；`skills` 指向 `~/.dsh/skills`
   - `~/.pi/agent/AGENTS.md` 软链到 `~/.dsh/AGENTS.md`（同一份权威规则）

## 4. 处理 profile 未初始化 / 重启

- 若 `install.sh` 提示 `web profile 尚不存在`：先启动一次 `dsh web`（或让它初始化 profile），再重新运行 `bash install.sh`。
- 如果改了 `cordis.patch.yml` 或 `dsh-hooks.json`，**重启一次 `dsh web`** 让 hooks 生效（配置只在启动时读取一次）。
- `dsh headless` 下次启动即读取新的 hook 配置。

## 5. 验收

```bash
bash scripts/verify.sh
```

必须全部通过，重点包括：

- `~/.dsh/AGENTS.md` 不超过 4 KiB；
- 两个 skill 存在、正文 ≤ 500 行、description 含触发和禁用边界；
- `dsh-hooks.json` 可解析，命令路径存在，脚本可执行；
- `web` 与 `headless` 的 `cordis.patch.yml` 都指向 `~/.dsh/hooks/dsh-hooks.json`；
- `pi` 可执行，`pi --list-models` 能看到配置的模型；
- `claude` 命令、`~/.claude`、`~/.claude.json` 都已不存在。

手动冒烟（已验证过一次）：

```bash
PI_SKIP_VERSION_CHECK=1 pi --print --no-session \
  --provider commandcode --model 'deepseek/deepseek-v4.1-flash' \
  "Reply with exactly: OK"
# 期望输出：OK

# 查看 profile 里的 hooks 配置：
dsh --profile web --dump-config | grep -A3 hooks-claude-code
dsh --profile headless --dump-config | grep -A3 hooks-claude-code
```

## 6. 日常使用

- 修改代码前：加载 `repo-git` skill，先运行 `git_ops.py prepare`；改完用 `finish --message "..."`（只对自有仓库 push；别人的仓库只本地提交）。
- 非小任务协作/盘点 AI 文档/要证据/做原型：加载 `work-with-user` skill。
- `git push` 到别人仓库由 `PreToolUse` 钩子确定性拦住；自动提交只在仓库有 `.auto-commit` 时由 Stop 钩子执行。
- Pi Agent 可用 `/model` 切换 `deepseek-v4-flash` 和 `deepseek-v4-pro`（都是 CommandCode 下的模型）。

## 7. 环境变量提示

`auth.json` 已经保存 key 后不依赖环境变量；如果只在 shell 里导出 `COMMANDCODE_API_KEY` / `DEEPSEEK_API_KEY` 也可以，但换终端或 GUI 启动可能没有，建议保留 `auth.json`（安装脚本会写）。

## 8. 更新已有电脑

```bash
cd ~/dsh-pi-preset
git pull --ff-only
bash install.sh
bash scripts/verify.sh
```

`install.sh` 会先备份旧文件到 `~/.dsh/backups/agent-base-<时间>/`，再同步最新规则、skills、hooks 和 Pi 配置。
