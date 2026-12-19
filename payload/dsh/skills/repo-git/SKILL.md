---
name: repo-git
description: 在改代码前同步仓库、改完后安全提交/推送、按项目脚本发版时使用：先拉取最新并遇分叉或冲突就停；提交用 Conventional Commits；只有当远端仓库属于当前 git 用户时才 push，别人的仓库只做本地提交、绝不推到云端。触发：拉取最新代码 / 同步仓库 / 提交改动 / commit / push / 收尾提交 / 发版 / 动代码前先 pull。禁用于：没有 .git 的目录、纯查看、纯问答；别人的仓库禁止 push。
---

# repo-git（安全的 Git 操作）

## 一句话

先确认仓库和归属；改代码前先同步，改完检查后提交；**自己的仓库才 push，别人的仓库只本地提交。**

## 先把四个词分清

- `pull`：把远端的新提交下载并合并到本地（改代码前做）。
- `fetch`：只下载远端信息，不合并（`git_ops.py prepare` 内部先用它）。
- `commit`：在本地存一个版本快照，不联网、不上传；别人的仓库也可以本地 commit。
- `push`：把本地 commit 上传到远端；只有自己的仓库才可以 push，别人的或归属不明的仓库绝不 push。

## 脚本

都在 `~/.dsh/skills/repo-git/scripts/git_ops.py`，在任意目录可用：

```bash
python3 ~/.dsh/skills/repo-git/scripts/git_ops.py inspect
python3 ~/.dsh/skills/repo-git/scripts/git_ops.py prepare
python3 ~/.dsh/skills/repo-git/scripts/git_ops.py finish --message "feat: 具体改动"
```

## 流程

### 1. 先看仓库和归属

```bash
python3 ~/.dsh/skills/repo-git/scripts/git_ops.py inspect
```

- 没有 `.git`：跳过整个 Git 流程，直接干活。
- 远端 owner 等于当前 git 用户（或本地 remote）：算自己的仓库。
- 远端 owner 不同、无法判断、或没有 origin：**按别人的仓库处理，只允许本地提交，绝不 push**。

### 2. 改代码前先同步

```bash
python3 ~/.dsh/skills/repo-git/scripts/git_ops.py prepare
```

它会 fetch，并只在能安全快进时 `pull --ff-only`：

- 干净且落后远端 → 快进拉取。
- 本地有分叉、工作区不干净、或拉取冲突 → **停下来说明情况，问用户**，不要强拉、不要覆盖。
- 远端不可达 → 保留本地工作，告诉用户未同步，不要假称已拉取。

### 3. 改完检查再提交

1. 先跑项目自己的检查（`scripts/check.sh`、`pnpm test`、`npm run check`、项目文档里的命令）。
2. 用脚本提交：

```bash
python3 ~/.dsh/skills/repo-git/scripts/git_ops.py finish --message "fix: 修复某问题"
```

- 脚本会校验提交信息：必须是 `feat|fix|refactor|perf|docs|chore|test` 开头，拒绝 `wip/tmp/update` 这类空标题。
- 仓库有可执行 `scripts/check.sh` 时先跑它，失败就不提交。
- 自己的仓库：提交并 push；`--no-push` 可只本地提交。
- 别人的仓库或归属不明：提交成功后明确打印“只本地提交，未 push”，绝不推送。
- push 失败：保留本地提交，把补齐命令交给用户。

### 4. 发版

- 项目有发版脚本就只走脚本（例如 `scripts/release.mjs` / `scripts/release.py`），不手改版本号、不手建 tag 绕过脚本。
- 只有不存在发版脚本时，才手改版本号并同步 CHANGELOG。
- 只改文档或升级依赖：不发版、不升版本号。
- 收尾汇报写清版本号（若没发版，写当前版本或“未升版”）。

## 硬边界

- 没有 `.git` 就不做 Git 操作。
- 别人的仓库不 push、不强推；不确定就按别人的仓库处理。
- 任何仓库都不在测试失败时提交。
- 不批量读无关文件；不绕过项目的检查和发版脚本。
- 外部 skill 不自动触发高风险动作；权限靠沙箱和服务端。

## 自检

- 我先确认了仓库归属吗？
- 改之前拉取了吗？遇到分叉/冲突停下来了吗？
- 测试真的跑过了吗？提交信息符合约定吗？
- 我只在自有仓库 push 吗？
