---
trigger: always_on
description: 将上游 Claude SEO 技能桥接到 Antigravity 等多宿主，首次使用主动提示同步缺失指令，并联动文章可视化优化与站点思维导图自动创建和更新。
---

# Preview 分支自定义扩展与多宿主桥接规则

## 1. 非 Claude Code 宿主的脚本路径解析
在 Antigravity（`agy`）、Codex、Cursor、Pi、Gemini CLI 中运行上游 `skills/` 下的技能时：
- 将 `"${CLAUDE_PLUGIN_ROOT}/scripts/claude-seo" run <script.py>` 直接解析为仓库根目录下的 `./scripts/claude-seo run <script.py>`；
- 将 `${CLAUDE_PLUGIN_ROOT}/skills/...` 引用直接解析为仓库根目录下的 `skills/...`；
- 不要为了改路径而去修改上游 `skills/` 或 `scripts/` 原文件，保持上游文件干净以便后续无冲突合并。

## 2. 首次使用多 Agent 技能适配主动询问
首次在某个 Agent 宿主中使用本项目（或 `.seo-agent/multi-agent-sync.json` 尚未记录该宿主）时：
- 可只读执行 `python3 custom/scripts/agent_skill_sync.py diff --target <harness> --json`，检查是否存在 Claude 独有指令或技能（如 `.claude/commands/`、`.claude/skills/` 或 `~/.claude/commands/`）在当前宿主（如 `agy`）中缺失；
- 如发现缺失项，**主动列出清单并询问用户**是否通过 `/multi-agent-sync` 同步到用户选择的 Agent；
- 未经用户明确确认，绝不静默写入本机全局目录（`~/.gemini/`、`~/.claude/` 等）。

## 3. 文章可视化优化联动
- 创建或优化博客、指南文章时，默认使用 `/seo-article-visual`（`custom/skills/seo-article-visual/SKILL.md`）；
- 先查 `.seo-agent/article-visual-profile.json`：首次在某网站使用时，先探测发布格式并**向用户确认设计方案**后再保存预设并排版，后续复用该预设。

## 4. 站点思维导图首次自动创建与增量更新联动
- **首次对某网站开展工作**（首次审计、Sitemap 检查、抓取或新建页面）且 `.seo-agent/mindmap/site-mindmap.json` 不存在时，**自动执行** `python3 custom/scripts/site_mindmap.py ensure --base-url <site_url> --live-sitemap --json`（或复用已拉取的 `--from-sitemap-json`）生成初版导图，并将生成的 `site-mindmap.html` 与 `site-mindmap.md` 路径告知用户；
- **每次新建或更新网站页面后**，自动执行 `python3 custom/scripts/site_mindmap.py add-page ...` 增量更新导图（无导图时会自动兜底初始化）；孤岛页面必须归入独立的 **「孤岛页面 / Orphan Pages」** 分类。
