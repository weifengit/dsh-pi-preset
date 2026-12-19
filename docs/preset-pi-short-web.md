# dsh-pi-preset

DeepSeek Harness 的 Pi 极简 Agent 预设（只保留 `pi-short-web`）。模型可见的是「短 persona（内联紧凑工具 JSON 契约）+ AGENTS.md + 少量工具」：

| preset id | 名称 | 工具 |
|---|---|---|
| `pi-short-web` | Pi（联网 · 识图） | 持久 shell（bash/pwsh）+ 内置 `read` / `write` / `edit` / `apply_patch` + `web_search` / `web_fetch` + `read_image` |

跨平台：shell 行按 `process.platform` 分派——macOS/Linux 走 bash，Windows 走 pwsh。

## 安装到新机器

前置：已安装 Node ≥ 22.19 与 `@deepseek-ai/dsh`，且能启动 `dsh web`（首次会创建 profile）。

### 方式 1：CLI

macOS / Linux：

```bash
dsh plugin --profile web add /path/to/dsh-pi-preset
```

Windows PowerShell：

```powershell
dsh plugin --profile web add C:\path\to\dsh-pi-preset
```

（`dsh plugin` 就是把参数透传给 profile 目录下的 pnpm，所以本地目录会以 link 方式装进去。）

### 方式 2：Web UI

`dsh web` → 侧栏 **插件（Plugins）** → **Add plugin** → 选这个目录。

### 装完

1. 刷新或重启 `dsh web`
2. **设置 → Agent 预设** → 选 `Pi（联网 · 识图）`（迁移到新设备时可在这里设为默认）
3. 开新会话（预设只对新建会话生效）

## 导出到其他设备

整个目录就是可移植 bundle：`package.json`、`cordis.patch.yml`、`retry-hint.js`、`README.md`。复制目录到目标设备（Windows 或 macOS），按上面步骤安装即可；`pi-retry-hint` Host 插件就在同一 bundle 里，不需要单独安装。若希望新会话默认使用它，在目标 profile 的 `cordis.patch.yml` 的 `agent-preset-registry` 里设置 `selectedDefault: pi-short-web`，或直接在 设置 → Agent 预设 里选它。

本 bundle 不依赖 hashline：目标设备不要安装 `dsh-hashline-edittool`。它会覆盖内置 `read`/`write`/`edit` 并额外注册 11 个工具（约 5.4k token schema）；移除后 `pi-short-web` 使用 DSH 内置 `tool-fs` 的 `read`/`write`/`edit`/`apply_patch`（仍有 read 代码卡片和 edit/write/apply_patch 的 diff 卡片），工具数和 schema 都明显更小。

## 注意

- 模型/provider 的凭据不在这个 bundle 里，新机器要单独配。
- `web_search` 依赖宿主已挂载的 DeepSeek 搜索 provider（`dsh-web-search-deepseek`），用 DeepSeek 凭据。换别的模型 provider 时搜索可能不可用。
- `read_image` 需要图片模型 + 附件存储（DSH 默认有）。
- 改完 `cordis.patch.yml` 后需要让 profile 重新加载（Web UI 里禁用再启用这个 bundle，或 remove 再 add）。
- persona 保持 `complete: true`：system prompt 只有短 persona（省 token）；prefix 里内联了「工具调用 JSON 纪律 + 内置 edit/apply_patch 契约」，不展开 standard 的整套工具指引。
- `MALFORMED_RESPONSE` 由 bundle 挂载的 Host 插件 `pi-retry-hint`（随 bundle 导出；所有预设生效）处理：失败时自动重试（最多 5 次），并在下一次请求注入一条极短的纠正上下文（只声明 JSON 合法、不要 `</think>` / `<｜DSML｜>` 标记）。它是 `required: true` 的 context，所以 `complete: true` 与 `includeRuntimeContext: false` 都不会把它压掉；健康请求 0 token，失败重试时才出现。无需在 provider 的 `retryPolicy` 里加 `MALFORMED_RESPONSE`（其他瞬时错误仍由 provider 默认策略处理）。
- 若 5 次重试后仍是非法 JSON，会终态失败；换更稳的 provider/模型或把 `edit` / `apply_patch` 拆小。
- 若 `MALFORMED_RESPONSE` 的参数里出现 `</think>`、`<｜DSML｜ ...>` 等原生标记，这是模型/provider 把推理或 DSML 工具调用标记混进了 tool arguments，与 edit 契约/工具白名单无关；只能靠 `pi-retry-hint` 的自动重试兜底，或换 provider/模型。
