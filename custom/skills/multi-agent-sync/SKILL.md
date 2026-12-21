---
name: multi-agent-sync
description: "自动检测当前 AI 宿主（Antigravity/agy、Codex、Cursor、Pi、Claude Code、Gemini CLI）中缺失的 Claude 独有技能与快捷指令，首次使用时主动询问用户是否一键转换并同步。适用于新项目首次启用、agy 中找不到 `/` 快捷指令，或需要跨多 Agent 同步 Skill 时。"
---

# 多 Agent 技能与快捷指令适配（Multi-Agent Sync）

自动扫描上游 `skills/`、自研 `custom/skills/` 以及 Claude 独有指令目录（`.claude/commands/**/*.md`、`.claude/skills/`，支持扩展扫描 `~/.claude/` 或其他项目目录），对比目标 Agent 当前已加载的技能，**先向用户展示差异并征得同意**，再干净地转换同步，全程不修改上游原文件。

## 触发时机

- 首次在 `agy`（或 Codex / Cursor / Pi / Gemini CLI）中打开本项目，且 `.seo-agent/multi-agent-sync.json` 尚未记录该宿主；
- 用户反馈某个 Claude 快捷指令或 SEO Skill 在 `agy` 里输入 `/` 无法触发；
- 用户主动调用 `/multi-agent-sync` 要求同步或迁移技能。

## 第 1 步：只读扫描缺失项

先执行只读差异检测：

```bash
python3 custom/scripts/agent_skill_sync.py diff --target agy --scope workspace --json
```

如需同时检测本机全局 Claude Code（`~/.claude/`）里独有的快捷指令：

```bash
python3 custom/scripts/agent_skill_sync.py diff --target agy --scope workspace --include-global-claude --json
```

如需从其他本地项目目录导入 Claude 独有指令：

```bash
python3 custom/scripts/agent_skill_sync.py diff --target agy --extra-source /path/to/other-project --json
```

支持的目标宿主 `--target`：`agy`、`codex`、`cursor`、`pi`、`claude`、`gemini`。

## 第 2 步：写盘前主动询问用户

向用户清晰汇总扫描结果：

1. 重点列出**源端（尤其是 Claude 侧）存在、但当前 Agent 缺失**的技能与快捷指令（例如 `/mini-trellis:remember` → `/mini-trellis-remember`）；
2. 若返回 `agy_budget_warning: true`，提醒 `agy` 所有技能/MCP/Agent 共享 20,000 token 元数据预算，建议用 `--exclude` 排除不用的扩展；
3. 请用户确认：
   - 要同步到哪个目标 Agent（`agy` / `codex` / `cursor` / `pi` / `claude` / `gemini`）；
   - 同步范围：`workspace`（推荐，仅当前项目）或 `global`（本机全局，必须用户明确批准）；
   - 同步全部缺失项，还是仅选指定项（`--only` / `--exclude`）。

## 第 3 步：预览、执行与刷新生效

范围较大或写入全局目录前，先用 `--dry-run` 预览变更：

```bash
python3 custom/scripts/agent_skill_sync.py sync --target agy --scope workspace --dry-run
```

用户确认后正式写入：

```bash
python3 custom/scripts/agent_skill_sync.py sync --target agy --scope workspace --apply
```

## 各宿主适配方式速查

| 目标宿主 | 工作区落盘位置 | Claude 快捷指令转换方式 | 生效方式 |
| --- | --- | --- | --- |
| `agy` | `.agents/skills.json`（零拷贝挂载 `skills/` 和 `custom/skills/`）+ `.agents/skills/<name>/SKILL.md` | 将 `.claude/commands/ns/cmd.md` 转为带 YAML frontmatter 的 `.agents/skills/ns-cmd/SKILL.md` | 在 `agy` 中运行 `/skills reload` |
| `codex` | `.agents/skills/<name>/SKILL.md` | 转为标准 `SKILL.md` | 重开 Codex 会话 |
| `cursor` | `.cursor/skills/<name>/SKILL.md` | 转为标准 `SKILL.md` | 重载 Cursor 或新建对话 |
| `pi` | 本仓库通过 `.pi/settings.json` 直接加载 `custom/skills-zh/` 和 `custom/skills/`；缺失项才同步到 `.agents/skills/` | Claude 快捷指令另生成 `.pi/prompts/<name>.md` | 在仓库根目录启动 Pi，执行 `/reload` 后用 `/skill:<name>` |
| `claude` | `.claude/skills/<name>/SKILL.md` | 同步 `custom/skills/`，不重复复制上游插件 `skills/` | 重启 Claude Code |
| `gemini` | `.gemini/skills/<name>/SKILL.md` | 转为标准 `SKILL.md` | 重启 Gemini CLI |

## 安全边界

- **绝不修改上游 `skills/*/SKILL.md`**：保持上游目录原样，确保以后合并上游零冲突。
- **未经用户明确同意，绝不写入全局目录**（如 `~/.gemini/`、`~/.claude/`）。
- 同步成功后会在 `.seo-agent/multi-agent-sync.json` 记录状态，避免后续会话重复打扰。
