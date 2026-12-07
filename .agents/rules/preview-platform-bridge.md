---
trigger: always_on
description: Bridge upstream Claude SEO skills to Antigravity and other agent harnesses, guide first-run multi-agent skill sync, auto-create and maintain site structure mindmaps, and connect article visual optimization.
---

# Preview Custom Extensions & Multi-Agent Bridge

## 1. Cross-Harness Script Resolution (Non-Claude Code)
When running upstream skills under `skills/` in Antigravity (`agy`), Codex, Cursor, Pi, or Gemini CLI:
- Treat `"${CLAUDE_PLUGIN_ROOT}/scripts/claude-seo" run <script.py>` as `./scripts/claude-seo run <script.py>` from the repository root.
- Treat `${CLAUDE_PLUGIN_ROOT}/skills/...` references as `skills/...` relative to the repository root.
- Do not modify upstream `skills/` or `scripts/` files just to rewrite paths; keep upstream files untouched for clean merges.

## 2. First-Run Multi-Agent Skill Sync Prompt
When a user starts working in this repository for the first time with an agent harness (or `.seo-agent/multi-agent-sync.json` has not recorded the active harness yet):
- Run `python3 custom/scripts/agent_skill_sync.py diff --target <harness> --json` (read-only) when relevant, or check if Claude-specific skills/commands (such as `.claude/commands/`, `.claude/skills/`, or `~/.claude/commands/`) exist that are missing in the user's current harness (for example `agy`).
- If missing skills or slash commands are found, **proactively ask the user** whether they want to add them to their chosen agent (`agy`, `codex`, `cursor`, `pi`, `claude`, or `gemini`) using `/multi-agent-sync`.
- Never silently write to global user directories (`~/.gemini/`, `~/.claude/`, etc.) without explicit user confirmation.

## 3. Article Visual Optimization Hook
- **Creating or upgrading blog/guide articles**: Use `/seo-article-visual` (`custom/skills/seo-article-visual/SKILL.md`). Always check `.seo-agent/article-visual-profile.json` first; on first use for a site, inspect the site's actual publishing format and **confirm the visual design preset with the user** before applying formatting.

## 4. First-Use Auto-Creation & Incremental Site Mindmap Hook
- **First use on a website**: When running the first site audit, sitemap check, crawl, or page creation for a website and `.seo-agent/mindmap/site-mindmap.json` does not exist yet, **automatically create the initial mindmap** via:
  `python3 custom/scripts/site_mindmap.py ensure --base-url <site_url> --live-sitemap --json` (or `--from-sitemap-json <file>` if sitemap data was already fetched), and share the generated `site-mindmap.html` and `site-mindmap.md` paths with the user.
- **After creating or updating any website page**: Automatically add or update that page via `python3 custom/scripts/site_mindmap.py add-page ...` (which also auto-initializes the mindmap if missing). Any orphan page not linked into normal navigation/business categories must be placed in the dedicated **孤岛页面 / Orphan Pages** category.
