# 六层架构与规则归属

判断一条规则放哪一层，不看概念新旧，只看 **谁决定什么时候加载、什么时候执行**。

| 层 | 什么时候生效 | 适合放什么 | 落地位置 |
| --- | --- | --- | --- |
| 1 常驻上下文 | 每轮对话自动生效 | 全局事实、高频原则、索引 | `~/.dsh/AGENTS.md`、项目 `AGENTS.md`/`CLAUDE.md` |
| 2 目录作用域规则 | 读写触达某个目录/路径时 | 局部编码约定、项目专属事实 | 子目录 `AGENTS.md`、路径规则 |
| 3 Agent Skills | 模型按 description 判断，或用户显式点名 | 有步骤、有判断、带脚本/模板的工作流 | `~/.dsh/skills/<name>/SKILL.md`；Pi 同理由 `skills` 设置读取 |
| 4 Hooks | 宿主事件触发，不经过模型 | 必须 100% 执行的动作：格式化、校验、安全拦截 | `~/.dsh/hooks/` + profile 的 `hooks-claude-code` |
| 5 Subagents | 显式委派 | 大范围代码/日志探索，只把摘要带回 | subagent；不把噪声留在主对话 |
| 6 能力/连接层 | 需要真实读写/网络/鉴权时调用 | 真实系统操作、鉴权、远程连接 | CLI / API / MCP |

## 关键分工

- 第 6 层给能力，第 3 层给流程；MCP/CLI 和 skill 是互补的，不是二选一。
- 确定性、必须每次都做的检查放第 4 层 hook/CI，不要只写在文字里。
- Skill 只做多步垂直流程；description 最前面写“触发”和“禁用什么”；正文 ≤ 500 行；确定性计算/校验放 `scripts/`。
- 一个项目启用的 skill 保持单个数到十来个；多了用父级路由或子目录隔离。
- 外部 skill 要审查并固定版本；高风险动作不自动触发；权限靠沙箱/服务端。
- 换模型或升级 SDK 时，用 3~10 个固定真实任务分别跑“无 skill / 挂 skill”，分开记录触发和成功，防止静默退化。
- 每条规则只有一个权威位置，不在多个文件重复。

## 本次底座的落点

- **全局 `AGENTS.md`**：只保留六层索引、高频工作原则、必须人工判断的边界（≤ 4 KiB）。
- **skill `work-with-user`**：复述目标、一次问一个问题、说人话、先教术语、讲实证、真跑再汇报、并行原型、AI 文档治理；附带 `scan_ai_docs.py` 盘点脚本和 skill 编写硬规矩。
- **skill `repo-git`**：改前拉取（快进/分叉停下）、改后检查与提交（Conventional Commits）、只对自有仓库 push、发版规则；附带 `git_ops.py`。
- **hooks**：`Stop` 自动提交（可选 `.auto-commit`、检查失败不提交）；`PreToolUse` 拦截向别人仓库的 `git push`。
- **Pi Agent**：`~/.pi/agent/AGENTS.md` 指向同一份 `~/.dsh/AGENTS.md`，`settings.skills` 指向 `~/.dsh/skills`，避免两份规则漂移。
- **pi-short-web 预设**：保留最短 persona + 少量工具；不新增工具，避免改变极简原则。
