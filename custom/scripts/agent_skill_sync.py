#!/usr/bin/env python3
"""Multi-agent skill and slash-command discovery, diff, and sync helper.

Scans upstream skills (`skills/`), custom preview skills (`custom/skills/`),
and Claude-only commands/skills (`.claude/commands/`, `.claude/skills/`, or
optional user-supplied sources like `~/.claude/`), compares them against a
target agent harness (`agy`, `codex`, `cursor`, `pi`, `claude`, `gemini`),
and syncs selected items cleanly without mutating upstream `skills/` files.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import sys
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Iterable

REPO_ROOT = Path(__file__).resolve().parents[2]
STATE_FILE_REL = Path(".seo-agent") / "multi-agent-sync.json"

SUPPORTED_TARGETS = ("agy", "codex", "cursor", "pi", "claude", "gemini")

_FRONTMATTER_RE = re.compile(r"^---\s*\n(.*?)\n---\s*\n?", re.DOTALL)
_NAME_CLEAN_RE = re.compile(r"[^a-z0-9-]+")


@dataclass
class SourceItem:
    name: str
    kind: str  # "skill" | "claude-command"
    source_group: str  # "upstream-skills" | "custom-skills" | "claude-skills" | "claude-commands" | "extra"
    path: str
    description: str
    claude_command: str | None = None
    estimated_meta_tokens: int = 0


def normalize_skill_name(raw: str) -> str:
    """Convert slash/colon/underscore command names into kebab-case skill names."""
    slug = raw.strip().lower().replace(":", "-").replace("/", "-").replace("_", "-")
    slug = _NAME_CLEAN_RE.sub("-", slug)
    slug = re.sub(r"-{2,}", "-", slug).strip("-")
    if not slug:
        return "custom-skill"
    if not slug[0].isalpha():
        slug = f"skill-{slug}"
    return slug[:64].rstrip("-")


def parse_frontmatter(text: str) -> tuple[dict[str, str], str]:
    """Minimal YAML frontmatter extractor using stdlib only."""
    match = _FRONTMATTER_RE.match(text)
    if not match:
        return {}, text

    raw_meta = match.group(1)
    body = text[match.end():]
    fields: dict[str, str] = {}
    lines = raw_meta.splitlines()
    i = 0
    while i < len(lines):
        line = lines[i]
        if not line.strip() or line.lstrip().startswith("#"):
            i += 1
            continue
        if line[0] in (" ", "\t") or ":" not in line:
            i += 1
            continue
        key, _, val = line.partition(":")
        key = key.strip()
        val = val.strip()
        if val in (">", ">-", "|", "|-"):
            buf: list[str] = []
            i += 1
            while i < len(lines) and (lines[i].startswith(" ") or lines[i].startswith("\t") or not lines[i].strip()):
                buf.append(lines[i].strip())
                i += 1
            fields[key] = " ".join(part for part in buf if part).strip()
            continue
        fields[key] = val.strip("'\"")
        i += 1
    return fields, body


def infer_description(body: str, fallback: str) -> str:
    """Extract a clean one-line description from Markdown body if frontmatter lacks one."""
    for line in body.splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("#") or stripped.startswith("```"):
            continue
        if stripped.startswith(("-", "*", ">")):
            stripped = stripped.lstrip("-*> ").strip()
        if stripped:
            return stripped[:240]
    return fallback


def estimate_meta_tokens(name: str, path: str, description: str) -> int:
    """Rough token estimate for skill metadata loaded into system context."""
    chars = len(name) + len(path) + len(description) + 24
    return max(12, chars // 4)


def scan_skill_dir(base_dir: Path, source_group: str) -> list[SourceItem]:
    items: list[SourceItem] = []
    if not base_dir.is_dir():
        return items
    for entry in sorted(base_dir.iterdir()):
        if not entry.is_dir():
            continue
        skill_md = entry / "SKILL.md"
        if not skill_md.is_file():
            continue
        text = skill_md.read_text(encoding="utf-8", errors="replace")
        meta, body = parse_frontmatter(text)
        name = normalize_skill_name(meta.get("name") or entry.name)
        desc = meta.get("description") or infer_description(body, f"Skill imported from {entry.name}.")
        items.append(
            SourceItem(
                name=name,
                kind="skill",
                source_group=source_group,
                path=str(skill_md),
                description=desc,
                estimated_meta_tokens=estimate_meta_tokens(name, str(skill_md), desc),
            )
        )
    return items


def scan_claude_commands(commands_dir: Path, source_group: str = "claude-commands") -> list[SourceItem]:
    """Scan `.claude/commands/**/*.md` and map e.g. `ns/cmd.md` -> `/ns:cmd` / `ns-cmd`."""
    items: list[SourceItem] = []
    if not commands_dir.is_dir():
        return items
    for md_file in sorted(commands_dir.rglob("*.md")):
        if md_file.name.lower() == "readme.md":
            continue
        rel_no_ext = md_file.relative_to(commands_dir).with_suffix("")
        parts = list(rel_no_ext.parts)
        claude_cmd = "/" + ":".join(parts)
        skill_name = normalize_skill_name("-".join(parts))
        text = md_file.read_text(encoding="utf-8", errors="replace")
        meta, body = parse_frontmatter(text)
        desc = meta.get("description") or infer_description(
            body, f"Converted from Claude slash command {claude_cmd}."
        )
        items.append(
            SourceItem(
                name=skill_name,
                kind="claude-command",
                source_group=source_group,
                path=str(md_file),
                description=desc,
                claude_command=claude_cmd,
                estimated_meta_tokens=estimate_meta_tokens(skill_name, str(md_file), desc),
            )
        )
    return items


def discover_sources(
    repo_root: Path,
    extra_claude_roots: Iterable[Path] = (),
    include_global_claude: bool = False,
) -> list[SourceItem]:
    """Collect all available skills and Claude commands with deterministic precedence."""
    seen: dict[str, SourceItem] = {}

    def add_all(items: Iterable[SourceItem]) -> None:
        for item in items:
            if item.name not in seen:
                seen[item.name] = item

    # Higher precedence first: custom preview skills -> upstream skills -> workspace .claude -> extra/global
    add_all(scan_skill_dir(repo_root / "custom" / "skills", "custom-skills"))
    add_all(scan_skill_dir(repo_root / "skills", "upstream-skills"))
    add_all(scan_skill_dir(repo_root / ".claude" / "skills", "claude-skills"))
    add_all(scan_claude_commands(repo_root / ".claude" / "commands", "claude-commands"))

    roots = [Path(p).expanduser().resolve() for p in extra_claude_roots]
    if include_global_claude:
        global_claude = Path.home() / ".claude"
        if global_claude.is_dir():
            roots.append(global_claude)

    for root in roots:
        # Accept either a repo root containing `.claude/` or a `.claude/` dir directly
        claude_dir = root if root.name == ".claude" else (root / ".claude")
        if claude_dir.is_dir():
            add_all(scan_skill_dir(claude_dir / "skills", "extra-claude-skills"))
            add_all(scan_claude_commands(claude_dir / "commands", "extra-claude-commands"))
        elif (root / "skills").is_dir():
            add_all(scan_skill_dir(root / "skills", "extra-skills"))

    return sorted(seen.values(), key=lambda x: (x.source_group, x.name))


def _read_agy_manifest_skills(repo_root: Path, manifest_path: Path) -> set[str]:
    names: set[str] = set()
    if not manifest_path.is_file():
        return names
    try:
        data = json.loads(manifest_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return names

    top_exclude = set(data.get("exclude") or [])
    base_dir = manifest_path.parent.parent  # folder containing `.agents` or `~/.gemini/config`
    for entry in data.get("entries") or []:
        raw_path = entry.get("path")
        if not raw_path:
            continue
        p = Path(raw_path).expanduser()
        if not p.is_absolute():
            candidate = base_dir / p
            p = candidate if candidate.exists() else (repo_root / p)
        include_only = set(entry.get("include_only") or [])
        exclude = set(entry.get("exclude") or []) | top_exclude
        if (p / "SKILL.md").is_file():
            item_name = normalize_skill_name(p.name)
            if item_name not in exclude:
                names.add(item_name)
        elif p.is_dir():
            for item in scan_skill_dir(p, "manifest"):
                folder = Path(item.path).parent.name
                if include_only and folder not in include_only and item.name not in include_only:
                    continue
                if folder in exclude or item.name in exclude:
                    continue
                names.add(item.name)
    return names


def discover_target_installed(repo_root: Path, target: str, scope: str) -> set[str]:
    """Return normalized skill names currently discoverable by the target harness."""
    installed: set[str] = set()
    home = Path.home()

    if target == "agy":
        if scope == "workspace":
            installed |= {i.name for i in scan_skill_dir(repo_root / ".agents" / "skills", "target")}
            installed |= _read_agy_manifest_skills(repo_root, repo_root / ".agents" / "skills.json")
        else:
            installed |= {i.name for i in scan_skill_dir(home / ".gemini" / "config" / "skills", "target")}
            installed |= {i.name for i in scan_skill_dir(home / ".gemini" / "antigravity-cli" / "skills", "target")}
            installed |= {i.name for i in scan_skill_dir(home / ".gemini" / "skills", "target")}
            installed |= _read_agy_manifest_skills(repo_root, home / ".gemini" / "config" / "skills.json")
    elif target == "codex":
        base = repo_root if scope == "workspace" else home
        installed |= {i.name for i in scan_skill_dir(base / ".agents" / "skills", "target")}
        installed |= {i.name for i in scan_skill_dir(base / ".codex" / "skills", "target")}
    elif target == "cursor":
        base = repo_root if scope == "workspace" else home
        installed |= {i.name for i in scan_skill_dir(base / ".cursor" / "skills", "target")}
        installed |= {i.name for i in scan_claude_commands(base / ".cursor" / "commands", "target")}
    elif target == "pi":
        base = repo_root if scope == "workspace" else home
        installed |= {i.name for i in scan_skill_dir(base / ".agents" / "skills", "target")}
        settings_path = base / ".pi" / "settings.json"
        if scope == "workspace" and settings_path.is_file():
            settings = json.loads(settings_path.read_text(encoding="utf-8"))
            for path in settings.get("skills") or []:
                skill_dir = settings_path.parent / Path(path).expanduser()
                installed.update(i.name for i in scan_skill_dir(skill_dir, "target"))
        prompts_dir = base / ".pi" / "prompts"
        if prompts_dir.is_dir():
            for md in prompts_dir.glob("*.md"):
                installed.add(normalize_skill_name(md.stem))
    elif target == "claude":
        base = repo_root if scope == "workspace" else home
        installed |= {i.name for i in scan_skill_dir(base / ".claude" / "skills", "target")}
        installed |= {i.name for i in scan_claude_commands(base / ".claude" / "commands", "target")}
        if scope == "workspace" and (repo_root / ".claude-plugin" / "plugin.json").is_file():
            installed |= {i.name for i in scan_skill_dir(repo_root / "skills", "target")}
    elif target == "gemini":
        base = repo_root if scope == "workspace" else home
        installed |= {i.name for i in scan_skill_dir(base / ".gemini" / "skills", "target")}
        installed |= {i.name for i in scan_skill_dir(base / ".agents" / "skills", "target")}
    else:
        raise ValueError(f"Unsupported target: {target}")

    return installed


def load_sync_state(repo_root: Path) -> dict:
    state_path = repo_root / STATE_FILE_REL
    if not state_path.is_file():
        return {"targets": {}}
    try:
        return json.loads(state_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {"targets": {}}


def save_sync_state(repo_root: Path, target: str, scope: str, synced_names: list[str]) -> Path:
    state_path = repo_root / STATE_FILE_REL
    state = load_sync_state(repo_root)
    targets = state.setdefault("targets", {})
    targets[f"{target}:{scope}"] = {
        "last_synced_at": datetime.now(timezone.utc).isoformat(),
        "synced_count": len(synced_names),
        "synced_items": synced_names,
    }
    state_path.parent.mkdir(parents=True, exist_ok=True)
    state_path.write_text(json.dumps(state, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return state_path


def _yaml_quote(value: str) -> str:
    escaped = value.replace("\\", "\\\\").replace('"', '\\"').replace("\n", " ")
    return f'"{escaped}"'


def render_converted_skill_md(item: SourceItem, source_text: str) -> str:
    """Wrap a Claude slash command `.md` into a portable `SKILL.md` with YAML frontmatter."""
    meta, body = parse_frontmatter(source_text)
    desc = meta.get("description") or item.description
    if item.claude_command and item.claude_command not in desc:
        desc = f"{desc} (Adapted from Claude command {item.claude_command}.)"
    header = (
        "---\n"
        f"name: {item.name}\n"
        f"description: {_yaml_quote(desc[:950])}\n"
        "---\n\n"
    )
    bridge_note = (
        f"> Adapted from `{item.claude_command or item.path}` by `multi-agent-sync`. "
        "When executing repository scripts outside Claude Code, replace "
        '`"${CLAUDE_PLUGIN_ROOT}/scripts/claude-seo"` with `./scripts/claude-seo`.\n\n'
    )
    return header + bridge_note + body.lstrip()


def _copy_skill_bundle(src_skill_md: Path, dest_skill_dir: Path, dry_run: bool) -> dict:
    src_dir = src_skill_md.parent
    action = "update" if dest_skill_dir.exists() else "create"
    if not dry_run:
        if dest_skill_dir.exists():
            shutil.rmtree(dest_skill_dir)
        dest_skill_dir.parent.mkdir(parents=True, exist_ok=True)
        shutil.copytree(src_dir, dest_skill_dir)
    return {"action": action, "path": str(dest_skill_dir), "from": str(src_dir)}


def _write_text_file(dest: Path, content: str, dry_run: bool) -> dict:
    action = "update" if dest.exists() else "create"
    if not dry_run:
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_text(content, encoding="utf-8")
    return {"action": action, "path": str(dest)}


def _update_agy_manifest(
    repo_root: Path,
    manifest_path: Path,
    source_dirs: list[str],
    exclude: list[str],
    dry_run: bool,
) -> dict:
    existing = {"entries": []}
    if manifest_path.is_file():
        try:
            existing = json.loads(manifest_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            existing = {"entries": []}

    entries = list(existing.get("entries") or [])
    by_path = {e.get("path"): e for e in entries if isinstance(e, dict) and e.get("path")}
    for src in source_dirs:
        if src not in by_path:
            entry = {"path": src}
            if exclude:
                entry["exclude"] = sorted(exclude)
            entries.append(entry)
            by_path[src] = entry
        elif exclude:
            merged_excl = sorted(set(by_path[src].get("exclude") or []) | set(exclude))
            by_path[src]["exclude"] = merged_excl

    existing["entries"] = entries
    rendered = json.dumps(existing, indent=2, ensure_ascii=False) + "\n"
    return _write_text_file(manifest_path, rendered, dry_run)


def compute_diff(
    repo_root: Path,
    target: str,
    scope: str,
    extra_claude_roots: Iterable[Path] = (),
    include_global_claude: bool = False,
) -> dict:
    sources = discover_sources(
        repo_root,
        extra_claude_roots=extra_claude_roots,
        include_global_claude=include_global_claude,
    )
    installed = discover_target_installed(repo_root, target, scope)
    missing = [s for s in sources if s.name not in installed]
    present = [s for s in sources if s.name in installed]
    claude_only_missing = [s for s in missing if "claude" in s.source_group or s.kind == "claude-command"]

    state = load_sync_state(repo_root)
    first_run = f"{target}:{scope}" not in (state.get("targets") or {})
    total_meta_tokens = sum(s.estimated_meta_tokens for s in sources)

    return {
        "repo_root": str(repo_root),
        "target": target,
        "scope": scope,
        "first_run": first_run,
        "total_sources": len(sources),
        "installed_count": len(present),
        "missing_count": len(missing),
        "claude_only_missing_count": len(claude_only_missing),
        "estimated_total_meta_tokens": total_meta_tokens,
        "agy_budget_warning": (target == "agy" and total_meta_tokens > 12000),
        "missing": [asdict(s) for s in missing],
        "claude_only_missing": [asdict(s) for s in claude_only_missing],
        "present_names": [s.name for s in present],
    }


def run_sync(
    repo_root: Path,
    target: str,
    scope: str,
    only: set[str],
    exclude: set[str],
    extra_claude_roots: Iterable[Path],
    include_global_claude: bool,
    apply: bool,
) -> dict:
    dry_run = not apply
    sources = discover_sources(
        repo_root,
        extra_claude_roots=extra_claude_roots,
        include_global_claude=include_global_claude,
    )
    installed = discover_target_installed(repo_root, target, scope)

    selected: list[SourceItem] = []
    for item in sources:
        if only and item.name not in only:
            continue
        if item.name in exclude:
            continue
        if not only and item.name in installed:
            continue
        selected.append(item)

    operations: list[dict] = []
    home = Path.home()

    if target == "agy":
        # Prefer zero-copy manifest registration for repo skills/ and custom/skills/
        if scope == "workspace":
            manifest = repo_root / ".agents" / "skills.json"
            manifest_dirs: list[str] = []
            if any(i.source_group == "upstream-skills" for i in selected):
                manifest_dirs.append("skills")
            if any(i.source_group == "custom-skills" for i in selected):
                manifest_dirs.append("custom/skills")
            if manifest_dirs:
                operations.append(
                    _update_agy_manifest(repo_root, manifest, manifest_dirs, sorted(exclude), dry_run)
                )
            skills_dest_root = repo_root / ".agents" / "skills"
            for item in selected:
                if item.source_group in ("upstream-skills", "custom-skills"):
                    continue
                dest_dir = skills_dest_root / item.name
                if item.kind == "claude-command":
                    raw = Path(item.path).read_text(encoding="utf-8", errors="replace")
                    operations.append(_write_text_file(dest_dir / "SKILL.md", render_converted_skill_md(item, raw), dry_run))
                else:
                    operations.append(_copy_skill_bundle(Path(item.path), dest_dir, dry_run))
        else:
            skills_dest_root = home / ".gemini" / "config" / "skills"
            for item in selected:
                dest_dir = skills_dest_root / item.name
                if item.kind == "claude-command":
                    raw = Path(item.path).read_text(encoding="utf-8", errors="replace")
                    operations.append(_write_text_file(dest_dir / "SKILL.md", render_converted_skill_md(item, raw), dry_run))
                else:
                    operations.append(_copy_skill_bundle(Path(item.path), dest_dir, dry_run))
    else:
        base = repo_root if scope == "workspace" else home
        dest_map = {
            "codex": base / ".agents" / "skills",
            "cursor": base / ".cursor" / "skills",
            "pi": base / ".agents" / "skills",
            "claude": base / ".claude" / "skills",
            "gemini": base / ".gemini" / "skills",
        }
        skills_dest_root = dest_map[target]
        for item in selected:
            # Skip copying repo-native upstream skills into workspace .claude when plugin.json already mounts them
            if target == "claude" and scope == "workspace" and item.source_group == "upstream-skills":
                continue
            dest_dir = skills_dest_root / item.name
            if item.kind == "claude-command":
                raw = Path(item.path).read_text(encoding="utf-8", errors="replace")
                operations.append(_write_text_file(dest_dir / "SKILL.md", render_converted_skill_md(item, raw), dry_run))
            else:
                operations.append(_copy_skill_bundle(Path(item.path), dest_dir, dry_run))

            if target == "pi" and item.kind == "claude-command":
                raw = Path(item.path).read_text(encoding="utf-8", errors="replace")
                prompt_dest = base / ".pi" / "prompts" / f"{item.name}.md"
                operations.append(_write_text_file(prompt_dest, raw, dry_run))

    state_written: str | None = None
    if apply:
        state_written = str(save_sync_state(repo_root, target, scope, [i.name for i in selected]))

    reload_hints = {
        "agy": "Run `/skills reload` inside agy (or start a new session), then trigger skills with `/<skill-name>`.",
        "codex": "Start a new Codex session so `.agents/skills/` is reloaded.",
        "cursor": "Reload Cursor window or open a new Agent chat to pick up `.cursor/skills/`.",
        "pi": "Restart Pi session to load updated `.agents/skills/` and `.pi/prompts/`.",
        "claude": "Restart Claude Code or reload skills to pick up `.claude/skills/`.",
        "gemini": "Restart Gemini CLI to load updated `.gemini/skills/`.",
    }

    return {
        "mode": "apply" if apply else "dry-run",
        "target": target,
        "scope": scope,
        "selected_count": len(selected),
        "selected_names": [i.name for i in selected],
        "operations": operations,
        "state_file": state_written,
        "next_step": reload_hints[target],
    }


def _parse_csv(raw: str | None) -> set[str]:
    if not raw:
        return set()
    return {normalize_skill_name(part) for part in raw.split(",") if part.strip()}


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Discover, diff, and sync Claude/SEO skills across multiple AI agent harnesses."
    )
    parser.add_argument("--repo-root", type=Path, default=REPO_ROOT, help="Target repository root.")
    sub = parser.add_subparsers(dest="command", required=True)

    for cmd_name in ("scan", "diff", "sync"):
        p = sub.add_parser(cmd_name)
        p.add_argument("--extra-source", action="append", default=[], help="Extra repo or .claude directory to scan.")
        p.add_argument("--include-global-claude", action="store_true", help="Also scan ~/.claude/skills and ~/.claude/commands.")
        p.add_argument("--json", action="store_true", help="Output JSON.")
        if cmd_name in ("diff", "sync"):
            p.add_argument("--target", choices=SUPPORTED_TARGETS, required=True, help="Target agent harness.")
            p.add_argument("--scope", choices=("workspace", "global"), default="workspace")
        if cmd_name == "sync":
            p.add_argument("--only", help="Comma-separated skill names to sync.")
            p.add_argument("--exclude", help="Comma-separated skill names to skip.")
            mode = p.add_mutually_exclusive_group()
            mode.add_argument("--dry-run", action="store_true", help="Preview operations without writing (default).")
            mode.add_argument("--apply", action="store_true", help="Write synced files to disk.")

    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    repo_root = args.repo_root.expanduser().resolve()
    extra_roots = [Path(p) for p in args.extra_source]

    if args.command == "scan":
        items = discover_sources(repo_root, extra_roots, args.include_global_claude)
        payload = {"repo_root": str(repo_root), "count": len(items), "items": [asdict(i) for i in items]}
        if args.json:
            print(json.dumps(payload, indent=2, ensure_ascii=False))
        else:
            print(f"Found {len(items)} skills/commands:")
            for item in items:
                cmd = f" ({item.claude_command})" if item.claude_command else ""
                print(f"  - [{item.source_group}] {item.name}{cmd}: {item.description[:90]}")
        return 0

    if args.command == "diff":
        report = compute_diff(repo_root, args.target, args.scope, extra_roots, args.include_global_claude)
        if args.json:
            print(json.dumps(report, indent=2, ensure_ascii=False))
        else:
            print(f"Target: {report['target']} ({report['scope']}) | First run: {report['first_run']}")
            print(f"Sources: {report['total_sources']} | Installed: {report['installed_count']} | Missing: {report['missing_count']}")
            if report["claude_only_missing"]:
                print("Claude-only skills/commands missing in target:")
                for item in report["claude_only_missing"]:
                    print(f"  * {item['name']} ({item.get('claude_command') or item['source_group']})")
            if report["missing"]:
                print("All missing items:")
                for item in report["missing"]:
                    print(f"  - {item['name']} [{item['source_group']}]")
        return 0

    if args.command == "sync":
        result = run_sync(
            repo_root=repo_root,
            target=args.target,
            scope=args.scope,
            only=_parse_csv(args.only),
            exclude=_parse_csv(args.exclude),
            extra_claude_roots=extra_roots,
            include_global_claude=args.include_global_claude,
            apply=bool(args.apply),
        )
        if args.json:
            print(json.dumps(result, indent=2, ensure_ascii=False))
        else:
            print(f"[{result['mode']}] target={result['target']} scope={result['scope']} selected={result['selected_count']}")
            for op in result["operations"]:
                print(f"  - {op['action']}: {op['path']}")
            print(f"Next: {result['next_step']}")
        return 0

    return 1


if __name__ == "__main__":
    sys.exit(main())
