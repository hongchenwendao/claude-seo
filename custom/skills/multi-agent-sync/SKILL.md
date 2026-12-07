---
name: multi-agent-sync
description: >-
  Discover Claude-only skills and slash commands that are missing in the user's
  chosen AI agent harness (Antigravity/agy, Codex, Cursor, Pi, Claude Code,
  Gemini CLI) and proactively offer to convert and sync them. Use on first run
  in a project, when slash commands do not appear in agy, or when asked to sync
  skills across agents.
---

# Multi-Agent Skill & Slash Command Sync

Automatically detect skills and Claude-specific slash commands (`.claude/commands/**/*.md`, `.claude/skills/`, upstream `skills/`, `custom/skills/`, or optional `~/.claude/`) that are missing in the user's active agent harness, ask the user before applying changes, and sync them cleanly without mutating upstream files.

## When to Trigger

- First time working in a project with Antigravity (`agy`) or another non-Claude harness when `.seo-agent/multi-agent-sync.json` does not yet record that target.
- User reports that a Claude slash command or SEO skill cannot be triggered via `/` in `agy` (or Codex/Cursor/Pi/Gemini).
- User explicitly asks to sync or port skills between agents (`/multi-agent-sync`).

## Step 1: Detect Missing Skills (Read-Only)

Run the read-only diff check first:

```bash
python3 custom/scripts/agent_skill_sync.py diff --target agy --scope workspace --json
```

Include global Claude commands/skills if the user uses Claude Code globally on this machine:

```bash
python3 custom/scripts/agent_skill_sync.py diff --target agy --scope workspace --include-global-claude --json
```

To pull Claude-only commands from another local project directory:

```bash
python3 custom/scripts/agent_skill_sync.py diff --target agy --extra-source /path/to/other-project --json
```

Supported `--target` values: `agy`, `codex`, `cursor`, `pi`, `claude`, `gemini`.

## Step 2: Proactively Ask the User Before Writing

Present a concise summary of what is missing:

1. Highlight **Claude-only commands/skills** missing in the target harness (e.g., `/mini-trellis:remember` → `/mini-trellis-remember`, or upstream `/seo-*` skills).
2. If `agy_budget_warning` is `true`, note that Antigravity shares a 20,000-token metadata budget across skills/MCP/agents and suggest excluding unused extensions with `--exclude`.
3. Ask the user to confirm:
   - Which target agent(s) to sync to (`agy`, `codex`, `cursor`, `pi`, `claude`, `gemini`);
   - Scope: `workspace` (recommended, project-local) or `global` (machine-wide, requires explicit confirmation);
   - Whether to sync all missing items or only a chosen subset (`--only` / `--exclude`).

## Step 3: Preview, Apply, and Reload

Always preview with `--dry-run` first if the change set is large or targets `global`:

```bash
python3 custom/scripts/agent_skill_sync.py sync --target agy --scope workspace --dry-run
```

After confirmation, apply:

```bash
python3 custom/scripts/agent_skill_sync.py sync --target agy --scope workspace --apply
```

## Target Adapter Behavior

| Target | Workspace Location | Claude Command Conversion | Reload Step |
| --- | --- | --- | --- |
| `agy` | `.agents/skills.json` (zero-copy for `skills/` & `custom/skills/`) + `.agents/skills/<name>/SKILL.md` | Converts `.claude/commands/ns/cmd.md` → `.agents/skills/ns-cmd/SKILL.md` with YAML frontmatter | Run `/skills reload` inside `agy` |
| `codex` | `.agents/skills/<name>/SKILL.md` | Converts to standard `SKILL.md` | Start a new Codex session |
| `cursor` | `.cursor/skills/<name>/SKILL.md` | Converts to standard `SKILL.md` | Reload Cursor window / new chat |
| `pi` | `.agents/skills/<name>/SKILL.md` + `.pi/prompts/<name>.md` | Copies prompt + creates `SKILL.md` | Restart Pi session |
| `claude` | `.claude/skills/<name>/SKILL.md` | Syncs `custom/skills/` without duplicating upstream plugin `skills/` | Restart Claude Code |
| `gemini` | `.gemini/skills/<name>/SKILL.md` | Converts to standard `SKILL.md` | Restart Gemini CLI |

## Safety Rules

- Never modify upstream `skills/*/SKILL.md` files; prefer `.agents/skills.json` or target-local copies so upstream merges stay conflict-free.
- Never write to `~/.gemini/`, `~/.claude/`, or other global directories without explicit user approval.
- Record successful syncs in `.seo-agent/multi-agent-sync.json` so subsequent sessions know first-run setup is complete.
