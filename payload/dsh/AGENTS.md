# AGENTS.md (global rules)

> Layer-1 passive context: global facts, high-frequency principles, and routing index.
> Global hard boundaries cannot be weakened; project `AGENTS.md` and path-scoped rules own local facts/conventions.
> Anything that must execute 100% belongs in hooks/CI (layer 4), not prompt text.

## 0. Layer routing (who decides when to load/execute)

- 1 Passive context — always on; global facts, universal principles, index — this file / project `AGENTS.md`
- 2 File-scoped rules — path read/write match; local coding conventions — path-scoped rule files
- 3 Agent skills — model by description or explicit human name; multi-step workflows with scripts/templates — skills (the harness lists available skills in its catalog; load a matching skill before acting)
- 4 Deterministic hooks — host event, no LLM; actions that must run 100% (format, checks, guards) — hooks / CI
- 5 Subagents — explicit delegation; noisy exploration; summary only back — subagent
- 6 Capability/connection — invoked when needed; real read/write, auth, remote access — CLI / API / MCP

- Connection layer supplies capability; skills supply procedure; they are complementary.
- Project boundaries use an `Always do` / `Ask first` / `Never do` table.

## 1. Working principles

- Ask when ambiguous; agree on the plan in chat, then start. For non-trivial work: restate goal/problem in plain words; ask one key question at a time.
- Minimum viable implementation; no abstraction for one-off code.
- Change only what must change; every line traces back to a requirement.
- Before delivery, run the checks that match the change surface; fix red failures first.
- Load only the files the change depends on; broad code/log exploration goes to a subagent; bring back summary/findings.
- Use existing CLI/API/MCP for system access; do not reimplement that capability.
- Talk plainly: short sentences, everyday words; explain a term before using it.
- Report from actual runs, not memory: show command output and real data; if it was not run, say so.

## 2. Code and context

- One-way dependencies; no cross-layer calls; no circular dependencies.
- Modules communicate via interfaces, parameters, events, and slots; never touch another module's private implementation.
- Keep global state minimal; prefer a new module over appending to a large file.
- Extract shared logic only for genuinely repeated logic (2+ real call sites); no over-abstraction.
- Refactor in small steps; structure-only changes keep external behavior, one coupling point per refactor, always revertible.
- Comments say *why* only; names explain themselves by business meaning; no `utils1`, `temp`, `handleData`.
- Stack/UI-specific patterns belong in project `AGENTS.md` or path-scoped rules, not here.

## 3. Testing and documentation

- Changing behavior updates assertions in the same change.
- Slow tests stay out of the default chain and release script; each project owns its check chain.
- Never commit with failing tests.
- Interface/contract docs are the single authority; change them first when the interface changes.
- When external behavior changes (commands, endpoints, config keys, output formats), update the README.

## 4. Never

- Bypass a release script by hand-editing the version or hand-creating tags.
- `git push` to someone else's repository (local `git commit` is fine and stays on this machine; `push` uploads commits to the remote).
- Bulk-load unrelated files into context.
- Auto-trigger high-risk external skills or run unreviewed/unpinned ones.
