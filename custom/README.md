# Preview Branch Custom Extensions

This branch (`preview`) extends upstream [`AgriciDaniel/claude-seo`](https://github.com/AgriciDaniel/claude-seo) while keeping every upstream file untouched so `git fetch upstream && git merge main` stays conflict-free.

## What's Added

All customizations live under `.agents/` and `custom/`:

1. **Multi-Agent Skill Bridge & Sync (`/multi-agent-sync`)**
   - `.agents/skills.json` + `.agents/agents.json`: Zero-copy mounts all 29 upstream `skills/` + 3 `custom/skills/` (32 total) and 20 upstream `agents/` directly in Antigravity (`agy`).
   - `.agents/rules/preview-platform-bridge.md`: Maps `${CLAUDE_PLUGIN_ROOT}/scripts/claude-seo` to `./scripts/claude-seo` outside Claude Code and prompts users on first run when Claude-only commands/skills are missing in their active harness.
   - `custom/scripts/agent_skill_sync.py`: Scans, diffs, converts `.claude/commands/**/*.md`, and syncs across `agy`, `codex`, `cursor`, `pi`, `claude`, and `gemini`.

2. **Blog & Article Visual Optimization (`/seo-article-visual`)**
   - `custom/scripts/article_visual.py`: Platform-aware visual preset manager (`shopify-html`, `nextjs-mdx`, `markdown`, `rich-text`), programmatic visual linter, and standalone local HTML previewer.
   - First use on any site requires confirming the visual preset with the user before saving to `.seo-agent/article-visual-profile.json`.

3. **Platform-Agnostic Site Structure Mindmap (`/seo-site-mindmap`)**
   - `custom/scripts/site_mindmap.py`: Auto-creates on first use (`ensure` / `add-page`), incrementally adds/updates pages, syncs new sitemap URLs without overwriting manual edits (`sync-sitemap`), and isolates unlinked pages under **孤岛页面 / Orphan Pages**.
   - Outputs single-source `.seo-agent/mindmap/site-mindmap.json` + interactive offline `site-mindmap.html` + XMind/Obsidian-compatible `site-mindmap.md`.

4. **Operating & Research Rules**
   - `.agents/rules/seo-operating-rules.md`: Strict no-fabrication data integrity, Google-first research (other engines allowed as labeled supplements), mandatory pre-call notice and usage tracking for DataForSEO, and resilient blocker handling.

## Quick Verification

```bash
# Run custom unit tests (stdlib only)
python3 -m unittest discover -s custom/tests -v

# Check agy skill coverage
python3 custom/scripts/agent_skill_sync.py diff --target agy --scope workspace

# Verify upstream checks remain clean
python3 scripts/consistency_check.py
python3 scripts/portability_check.py
```

## Syncing Future Upstream Updates

```bash
git checkout main
git fetch upstream
git merge --ff-only upstream/main
git push origin main

git checkout preview
git merge main
```
