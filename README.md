# dsh-pi-preset + Agent Base Pack

这个仓库同时装两样东西：

1. **根目录就是 `@local/dsh-pi-preset` 插件包**：只保留 `pi-short-web` 极简预设（短 persona + 少量工具 + 重试提示），见 [docs/preset-pi-short-web.md](docs/preset-pi-short-web.md)。
2. **其余目录是可移植的 Agent 底座**：六层规则、精简全局 `AGENTS.md`、skills、hooks、Pi Agent 配置、Claude Code 卸载脚本。

## 新电脑：拉仓库 -> 让 AI 安装

```bash
git clone https://github.com/weifengit/dsh-pi-preset.git ~/dsh-pi-preset
cd ~/dsh-pi-preset

# 可选：彻底卸载旧电脑/旧环境里的 Claude Code（含历史对话）
bash scripts/uninstall-claude-code.sh --dry-run
bash scripts/uninstall-claude-code.sh --yes

# 准备 API key（压缩包/仓库都不含密钥；推荐 CommandCode）
export COMMANDCODE_API_KEY='...'   # 或 DEEPSEEK_API_KEY（需有余额）

# 安装 dsh 全局底座 + pi-short-web 预设 + Pi Agent
bash install.sh

# 验收
bash scripts/verify.sh
```

如果机器上 `dsh` profile 还没初始化，先启动一次 `dsh web`，再重新运行 `bash install.sh` 接通 hooks 和 `pi-short-web` 预设。完整步骤和前置条件见 **[SETUP.md](SETUP.md)**。

## 更新已有电脑

```bash
cd ~/dsh-pi-preset
git pull --ff-only
bash install.sh
bash scripts/verify.sh
```

`install.sh` 会先备份旧文件到 `~/.dsh/backups/agent-base-<时间>/`；skills、hooks、AGENTS.md 和 Pi 配置都保持同步。

## 仓库里有什么

| 路径 | 作用 |
| --- | --- |
| `package.json` / `cordis.patch.yml` / `retry-hint.js` | `pi-short-web` 预设插件包（保持极简，不新增工具） |
| `payload/dsh/AGENTS.md` | 精简全局常驻规则（约 3.5 KB，六层索引 + 高频原则） |
| `payload/dsh/skills/work-with-user/` | 协作八条约定 + AI 文档盘点脚本 |
| `payload/dsh/skills/repo-git/` | 拉取/提交/推送/发版 skill + `git_ops.py` + pull/fetch/commit/push 术语说明 |
| `payload/dsh/hooks/` | `dsh-hooks.json` 模板、Stop 自动提交、PreToolUse 推送守卫 |
| `payload/pi/` | Pi 的 CommandCode 模型配置和默认设置模板 |
| `docs/six-layer-architecture.md` | 六层架构及规则归属 |
| `docs/session-changes.md` | 本机做过什么、实测数据和当前状态 |
| `install.sh` / `scripts/` | 安装、卸载 Claude Code、补 dsh profile、验收脚本 |

## 只安装预设（兼容旧方式）

```bash
dsh plugin --profile web add ~/dsh-pi-preset
```

如果希望新会话默认使用它，在 web profile 里保留 `selectedDefault: pi-short-web`（`install.sh` 会自动处理）。

## 安全说明

仓库里**不包含任何 API key**。`install.sh` 只从环境变量 `COMMANDCODE_API_KEY` / `DEEPSEEK_API_KEY` 读取密钥，写入 `~/.pi/agent/auth.json`（权限 600）。不要把带密钥的文件提交到仓库。
