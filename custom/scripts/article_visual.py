#!/usr/bin/env python3
"""Article visual optimization preset manager, linter, and standalone HTML previewer.

Supports platform-aware blog/guide visual formatting across Shopify HTML,
Next.js MDX, Markdown, WordPress/Rich-Text editors, and custom stacks.
Enforces first-use design preset confirmation and deterministic visual lint checks.
"""

from __future__ import annotations

import argparse
import html
import json
import re
import sys
from datetime import datetime, timezone
from html.parser import HTMLParser
from pathlib import Path

DEFAULT_CONFIG_REL = Path(".seo-agent") / "article-visual-profile.json"

PLATFORM_DEFAULTS: dict[str, dict] = {
    "shopify-html": {
        "platform": "shopify-html",
        "output_format": "semantic-html",
        "callout_mode": "two-tier-semantic",
        "disallow_custom_classes": True,
        "disallow_inline_styles": True,
        "disallow_nbsp": True,
        "disallow_inline_jsonld": True,
        "disallow_code_inside_link": True,
        "three_col_table_forbid_row_th": True,
        "max_warning_callouts": 2,
        "long_paragraph_words": 120,
        "design_tokens": {
            "accent_color": "#D04700",
            "neutral_bg": "#F4F5F7",
            "neutral_border": "#CBD5E1",
            "text_color": "#0F172A",
            "muted_color": "#475569",
            "content_max_width": "720px",
            "border_radius": "8px",
            "link_underline": "subtle",
        },
        "visual_elements": {
            "callout_tiers": {
                "reading": ["[!NOTE]", "[!TIP]"],
                "warning": ["[!WARNING]", "[!CAUTION]"],
            },
            "table_wrapper": "theme-scrollable-table",
            "figure_style": "clean-frame",
        },
        "rejected_patterns": [
            "Hand-written custom HTML card classes in article body",
            "Inline CSS styles on body elements",
        ],
    },
    "nextjs-mdx": {
        "platform": "nextjs-mdx",
        "output_format": "mdx",
        "callout_mode": "gfm-alerts",
        "disallow_custom_classes": False,
        "disallow_inline_styles": True,
        "disallow_nbsp": True,
        "disallow_inline_jsonld": True,
        "disallow_code_inside_link": True,
        "three_col_table_forbid_row_th": False,
        "max_warning_callouts": 2,
        "long_paragraph_words": 120,
        "design_tokens": {
            "accent_color": "#2563EB",
            "neutral_bg": "#F8FAFC",
            "neutral_border": "#E2E8F0",
            "text_color": "#0F172A",
            "muted_color": "#64748B",
            "content_max_width": "740px",
            "border_radius": "10px",
            "link_underline": "subtle",
        },
        "visual_elements": {
            "callout_tiers": {
                "reading": ["[!NOTE]", "[!TIP]"],
                "warning": ["[!WARNING]", "[!CAUTION]"],
            },
            "table_wrapper": "prose-overflow-x",
            "figure_style": "clean-frame",
        },
        "rejected_patterns": [],
    },
    "markdown": {
        "platform": "markdown",
        "output_format": "gfm-markdown",
        "callout_mode": "gfm-alerts",
        "disallow_custom_classes": True,
        "disallow_inline_styles": True,
        "disallow_nbsp": True,
        "disallow_inline_jsonld": True,
        "disallow_code_inside_link": True,
        "three_col_table_forbid_row_th": False,
        "max_warning_callouts": 2,
        "long_paragraph_words": 120,
        "design_tokens": {
            "accent_color": "#2563EB",
            "neutral_bg": "#F8FAFC",
            "neutral_border": "#E2E8F0",
            "text_color": "#0F172A",
            "muted_color": "#64748B",
            "content_max_width": "720px",
            "border_radius": "8px",
            "link_underline": "subtle",
        },
        "visual_elements": {
            "callout_tiers": {
                "reading": ["[!NOTE]", "[!TIP]"],
                "warning": ["[!WARNING]", "[!CAUTION]"],
            },
            "table_wrapper": "overflow-x",
            "figure_style": "clean-frame",
        },
        "rejected_patterns": [],
    },
    "rich-text": {
        "platform": "rich-text",
        "output_format": "semantic-html",
        "callout_mode": "two-tier-semantic",
        "disallow_custom_classes": True,
        "disallow_inline_styles": True,
        "disallow_nbsp": True,
        "disallow_inline_jsonld": True,
        "disallow_code_inside_link": True,
        "three_col_table_forbid_row_th": True,
        "max_warning_callouts": 2,
        "long_paragraph_words": 120,
        "design_tokens": {
            "accent_color": "#0F766E",
            "neutral_bg": "#F8FAFC",
            "neutral_border": "#CBD5E1",
            "text_color": "#0F172A",
            "muted_color": "#475569",
            "content_max_width": "720px",
            "border_radius": "8px",
            "link_underline": "subtle",
        },
        "visual_elements": {
            "callout_tiers": {
                "reading": ["[!NOTE]", "[!TIP]"],
                "warning": ["[!WARNING]", "[!CAUTION]"],
            },
            "table_wrapper": "overflow-x",
            "figure_style": "clean-frame",
        },
        "rejected_patterns": [],
    },
}


def detect_site_stack(site_dir: Path) -> dict:
    """Inspect a local project folder to guess the blog platform and output format."""
    site_dir = site_dir.expanduser().resolve()
    signals: list[str] = []
    detected = "markdown"

    if (site_dir / "layout" / "theme.liquid").is_file() or (site_dir / "config" / "settings_schema.json").is_file():
        signals.append("Shopify Liquid theme files detected")
        detected = "shopify-html"
    elif any((site_dir / f).is_file() for f in ("next.config.js", "next.config.mjs", "next.config.ts")):
        signals.append("Next.js config detected")
        has_mdx = any(site_dir.rglob("*.mdx"))
        if has_mdx:
            signals.append("MDX content files found")
        detected = "nextjs-mdx" if has_mdx else "markdown"
    elif (site_dir / "wp-content").is_dir() or (site_dir / "wp-config.php").is_file():
        signals.append("WordPress directory structure detected")
        detected = "rich-text"
    elif (site_dir / "package.json").is_file():
        try:
            pkg = json.loads((site_dir / "package.json").read_text(encoding="utf-8"))
            deps = {**(pkg.get("dependencies") or {}), **(pkg.get("devDependencies") or {})}
            if "next" in deps:
                signals.append("next dependency in package.json")
                detected = "nextjs-mdx"
            elif "astro" in deps or "docusaurus" in deps or "vitepress" in deps:
                signals.append("Static Markdown site framework in package.json")
                detected = "markdown"
        except (OSError, json.JSONDecodeError):
            pass

    if not signals:
        signals.append("No framework-specific files detected; defaulting to Markdown / confirm with user")

    preset = PLATFORM_DEFAULTS[detected]
    return {
        "site_dir": str(site_dir),
        "recommended_platform": detected,
        "recommended_output_format": preset["output_format"],
        "recommended_callout_mode": preset["callout_mode"],
        "signals": signals,
        "proposal_options": [
            {
                "id": "A",
                "label": "Two-Tier Semantic Clean (Recommended)",
                "summary": "Pure semantic HTML/Markdown with [!NOTE]/[!TIP] neutral reading callouts + [!WARNING]/[!CAUTION] accent callouts, clean scrollable tables, zero custom classes or inline styles.",
            },
            {
                "id": "B",
                "label": "Framework Native Components (MDX / Theme Snippets)",
                "summary": "Uses existing site components (<Callout>, <ComparisonTable>, <Figure>) matching the site's design tokens.",
            },
            {
                "id": "C",
                "label": "Minimal Prose + Structured Tables Only",
                "summary": "No callout boxes; visual scannability via structured comparison tables, checklists, and clear heading hierarchy only.",
            },
        ],
    }


def load_profile(config_path: Path) -> dict | None:
    if not config_path.is_file():
        return None
    return json.loads(config_path.read_text(encoding="utf-8"))


def save_profile(
    config_path: Path,
    platform: str,
    site_name: str,
    domain: str,
    accent_color: str | None,
    callout_mode: str | None,
    output_format: str | None,
    content_max_width: str | None,
    rejected_patterns: list[str],
    notes: str,
) -> dict:
    base = json.loads(json.dumps(PLATFORM_DEFAULTS.get(platform, PLATFORM_DEFAULTS["rich-text"])))
    base["site_name"] = site_name
    base["domain"] = domain
    base["confirmed_by_user"] = True
    base["updated_at"] = datetime.now(timezone.utc).isoformat()
    if accent_color:
        base["design_tokens"]["accent_color"] = accent_color
    if content_max_width:
        base["design_tokens"]["content_max_width"] = content_max_width
    if callout_mode:
        base["callout_mode"] = callout_mode
    if output_format:
        base["output_format"] = output_format
    if rejected_patterns:
        base["rejected_patterns"] = sorted(set(base.get("rejected_patterns") or []) | set(rejected_patterns))
    if notes:
        base["notes"] = notes

    config_path.parent.mkdir(parents=True, exist_ok=True)
    config_path.write_text(json.dumps(base, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return base


class _ArticleHTMLInspector(HTMLParser):
    """Collect structural facts from an HTML article body for visual linting."""

    def __init__(self) -> None:
        super().__init__()
        self.custom_classes: list[tuple[int, str, str]] = []
        self.inline_styles: list[tuple[int, str]] = []
        self.inline_jsonld_lines: list[int] = []
        self.code_inside_links: list[int] = []
        self.imgs_missing_alt: list[int] = []
        self.imgs_missing_dims: list[int] = []
        self.tables: list[dict] = []
        self.paragraphs: list[tuple[int, str]] = []
        self.warning_callouts: int = 0
        self.reading_callouts: int = 0

        self._in_a = 0
        self._in_p = False
        self._p_line = 0
        self._p_buf: list[str] = []
        self._in_bq = False
        self._bq_buf: list[str] = []
        self._table_stack: list[dict] = []
        self._in_tbody = False
        self._in_tr = False
        self._tr_cells: list[tuple[str, dict[str, str | None], int]] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        line = self.getpos()[0]
        attr_map = {k.lower(): v for k, v in attrs}

        if "class" in attr_map and (attr_map["class"] or "").strip():
            self.custom_classes.append((line, tag, attr_map["class"] or ""))
        if "style" in attr_map and (attr_map["style"] or "").strip():
            self.inline_styles.append((line, tag))

        if tag == "script" and (attr_map.get("type") or "").lower() == "application/ld+json":
            self.inline_jsonld_lines.append(line)

        if tag == "a":
            self._in_a += 1
        elif tag == "code" and self._in_a > 0:
            self.code_inside_links.append(line)

        if tag == "img":
            if not (attr_map.get("alt") or "").strip():
                self.imgs_missing_alt.append(line)
            if not attr_map.get("width") or not attr_map.get("height"):
                self.imgs_missing_dims.append(line)

        if tag == "p":
            self._in_p = True
            self._p_line = line
            self._p_buf = []

        if tag == "blockquote":
            self._in_bq = True
            self._bq_buf = []

        if tag == "table":
            self._table_stack.append(
                {"line": line, "has_thead": False, "has_caption": False, "max_cols": 0, "tbody_row_th_lines": []}
            )
        elif self._table_stack:
            cur = self._table_stack[-1]
            if tag == "thead":
                cur["has_thead"] = True
            elif tag == "caption":
                cur["has_caption"] = True
            elif tag == "tbody":
                self._in_tbody = True
            elif tag == "tr":
                self._in_tr = True
                self._tr_cells = []
            elif tag in ("td", "th") and self._in_tr:
                self._tr_cells.append((tag, attr_map, line))

    def handle_endtag(self, tag: str) -> None:
        if tag == "a" and self._in_a > 0:
            self._in_a -= 1
        elif tag == "p" and self._in_p:
            text = " ".join("".join(self._p_buf).split())
            if text:
                self.paragraphs.append((self._p_line, text))
            self._in_p = False
            self._p_buf = []
        elif tag == "blockquote" and self._in_bq:
            text = " ".join("".join(self._bq_buf).split())
            if re.match(r"^\[!(WARNING|CAUTION)\]", text, re.IGNORECASE):
                self.warning_callouts += 1
            elif re.match(r"^\[!(NOTE|TIP)\]", text, re.IGNORECASE):
                self.reading_callouts += 1
            self._in_bq = False
            self._bq_buf = []
        elif tag == "tr" and self._table_stack and self._in_tr:
            cur = self._table_stack[-1]
            col_count = len(self._tr_cells)
            if col_count > cur["max_cols"]:
                cur["max_cols"] = col_count
            if self._in_tbody and self._tr_cells:
                first_tag, first_attrs, first_line = self._tr_cells[0]
                if first_tag == "th" and (first_attrs.get("scope") or "").lower() == "row":
                    cur["tbody_row_th_lines"].append((first_line, col_count))
            self._in_tr = False
            self._tr_cells = []
        elif tag == "tbody":
            self._in_tbody = False
        elif tag == "table" and self._table_stack:
            self.tables.append(self._table_stack.pop())

    def handle_data(self, data: str) -> None:
        if self._in_p:
            self._p_buf.append(data)
        if self._in_bq:
            self._bq_buf.append(data)


def _count_words_mixed(text: str) -> int:
    """Count English words + CJK characters (approx 2 CJK chars = 1 word)."""
    latin_words = re.findall(r"[A-Za-z0-9]+(?:['’-][A-Za-z0-9]+)*", text)
    cjk_chars = re.findall(r"[\u4e00-\u9fff]", text)
    return len(latin_words) + (len(cjk_chars) // 2)


def lint_article(article_path: Path, profile: dict) -> dict:
    text = article_path.read_text(encoding="utf-8", errors="replace")
    ext = article_path.suffix.lower()
    is_html = ext in (".html", ".htm") or (
        profile.get("output_format") == "semantic-html" and bool(re.search(r"<(p|h2|table|blockquote)\b", text, re.I))
    )
    findings: list[dict] = []

    def add(severity: str, rule: str, message: str, line: int | None = None) -> None:
        entry = {"severity": severity, "rule": rule, "message": message}
        if line is not None:
            entry["line"] = line
        findings.append(entry)

    if profile.get("disallow_nbsp", True) and "&nbsp;" in text:
        add("error", "no-nbsp", "Found &nbsp; entities; remove non-breaking space placeholders.")

    if is_html:
        inspector = _ArticleHTMLInspector()
        inspector.feed(text)

        if profile.get("disallow_custom_classes", True):
            for line, tag, cls in inspector.custom_classes:
                add("error", "no-custom-class", f"<{tag} class=\"{cls}\"> violates pure-semantic body rule.", line)

        if profile.get("disallow_inline_styles", True):
            for line, tag in inspector.inline_styles:
                add("error", "no-inline-style", f"<{tag} style=...> violates zero inline-style rule.", line)

        if profile.get("disallow_inline_jsonld", True):
            for line in inspector.inline_jsonld_lines:
                add("error", "no-inline-jsonld", "Remove <script type=\"application/ld+json\"> from article RTE body.", line)

        if profile.get("disallow_code_inside_link", True):
            for line in inspector.code_inside_links:
                add("error", "no-code-in-link", "Avoid nesting <code> inside <a>; link plain text or <strong> instead.", line)

        if profile.get("three_col_table_forbid_row_th", True):
            for tbl in inspector.tables:
                if tbl["max_cols"] >= 3:
                    for row_line, cols in tbl["tbody_row_th_lines"]:
                        add(
                            "error",
                            "multi-col-row-th",
                            f"{cols}-column table uses <th scope=\"row\"> in tbody; use <td><strong>...</strong></td> so theme row-header width locks do not squeeze other columns.",
                            row_line,
                        )
                if not tbl["has_thead"]:
                    add("warning", "table-missing-thead", "Table is missing <thead> header row.", tbl["line"])

        for line in inspector.imgs_missing_alt:
            add("error", "img-missing-alt", "<img> is missing non-empty alt text.", line)
        for line in inspector.imgs_missing_dims:
            add("warning", "img-missing-dimensions", "<img> should declare integer width and height to prevent CLS.", line)

        max_warn = int(profile.get("max_warning_callouts", 2))
        if inspector.warning_callouts > max_warn:
            add(
                "warning",
                "too-many-warning-callouts",
                f"Found {inspector.warning_callouts} warning/caution callouts (recommended <= {max_warn}) to preserve visual hierarchy.",
            )

        max_words = int(profile.get("long_paragraph_words", 120))
        for line, para in inspector.paragraphs:
            wc = _count_words_mixed(para)
            if wc > max_words:
                add(
                    "info",
                    "long-paragraph",
                    f"Paragraph has ~{wc} words (> {max_words}); consider splitting or converting to a table/checklist/callout.",
                    line,
                )

        stats = {
            "format": "html",
            "tables": len(inspector.tables),
            "reading_callouts": inspector.reading_callouts,
            "warning_callouts": inspector.warning_callouts,
            "paragraphs": len(inspector.paragraphs),
        }
    else:
        # Markdown / MDX linting
        lines = text.splitlines()
        warn_count = 0
        read_count = 0
        in_code = False
        table_block: list[tuple[int, str]] = []

        def flush_table() -> None:
            nonlocal table_block
            if len(table_block) >= 2:
                col_counts = [len([c for c in r.strip().strip("|").split("|")]) for _, r in table_block]
                if len(set(col_counts)) > 1:
                    add(
                        "error",
                        "md-table-col-mismatch",
                        f"Markdown table has inconsistent column counts: {col_counts}.",
                        table_block[0][0],
                    )
                if not re.match(r"^\s*\|?(\s*:?-{3,}:?\s*\|)+\s*:?-{3,}:?\s*\|?\s*$", table_block[1][1]):
                    add("error", "md-table-separator", "Markdown table is missing a valid header separator row.", table_block[1][0])
            table_block = []

        for idx, raw_line in enumerate(lines, start=1):
            stripped = raw_line.strip()
            if stripped.startswith("```"):
                flush_table()
                in_code = not in_code
                continue
            if in_code:
                continue

            if "|" in stripped and stripped.startswith("|"):
                table_block.append((idx, stripped))
            else:
                flush_table()

            if profile.get("disallow_inline_styles", True) and re.search(r'\bstyle\s*=\s*["\']', raw_line):
                add("error", "no-inline-style", "Avoid inline style attributes in Markdown/MDX body.", idx)

            if re.match(r"^>\s*\[!(WARNING|CAUTION)\]", stripped, re.I):
                warn_count += 1
            elif re.match(r"^>\s*\[!(NOTE|TIP)\]", stripped, re.I):
                read_count += 1

            if re.search(r"\[[^\]]*`[^`]+`[^\]]*\]\(", raw_line) and profile.get("disallow_code_inside_link", True):
                add("warning", "no-code-in-link", "Avoid inline code backticks inside Markdown link text.", idx)

        flush_table()

        max_warn = int(profile.get("max_warning_callouts", 2))
        if warn_count > max_warn:
            add(
                "warning",
                "too-many-warning-callouts",
                f"Found {warn_count} warning/caution callouts (recommended <= {max_warn}).",
            )

        stats = {
            "format": "markdown",
            "reading_callouts": read_count,
            "warning_callouts": warn_count,
        }

    errors = [f for f in findings if f["severity"] == "error"]
    warnings = [f for f in findings if f["severity"] == "warning"]
    return {
        "article": str(article_path),
        "platform": profile.get("platform"),
        "passed": len(errors) == 0,
        "error_count": len(errors),
        "warning_count": len(warnings),
        "stats": stats,
        "findings": findings,
    }


def _simple_md_to_html(md_text: str) -> str:
    """Zero-dependency lightweight Markdown-to-HTML converter for local visual preview."""
    lines = md_text.splitlines()
    out: list[str] = []
    i = 0

    def inline_fmt(s: str) -> str:
        s = html.escape(s)
        s = re.sub(r"`([^`]+)`", r"<code>\1</code>", s)
        s = re.sub(r"\*\*([^*]+)\*\*", r"<strong>\1</strong>", s)
        s = re.sub(r"\*([^*]+)\*", r"<em>\1</em>", s)
        s = re.sub(r"\[([^\]]+)\]\(([^)]+)\)", r'<a href="\2">\1</a>', s)
        return s

    while i < len(lines):
        line = lines[i]
        stripped = line.strip()
        if not stripped:
            i += 1
            continue
        if stripped.startswith("#"):
            level = min(6, len(stripped) - len(stripped.lstrip("#")))
            out.append(f"<h{level}>{inline_fmt(stripped[level:].strip())}</h{level}>")
            i += 1
            continue
        if stripped.startswith(">"):
            bq_lines: list[str] = []
            while i < len(lines) and lines[i].strip().startswith(">"):
                bq_lines.append(lines[i].strip().lstrip(">").strip())
                i += 1
            paras = [f"<p>{inline_fmt(p)}</p>" for p in bq_lines if p]
            out.append("<blockquote>" + "".join(paras) + "</blockquote>")
            continue
        if stripped.startswith("|") and i + 1 < len(lines) and re.match(r"^\s*\|?(\s*:?-{3,}:?\s*\|)+", lines[i + 1]):
            headers = [c.strip() for c in stripped.strip("|").split("|")]
            i += 2
            rows: list[list[str]] = []
            while i < len(lines) and lines[i].strip().startswith("|"):
                rows.append([c.strip() for c in lines[i].strip().strip("|").split("|")])
                i += 1
            thead = "<thead><tr>" + "".join(f"<th>{inline_fmt(h)}</th>" for h in headers) + "</tr></thead>"
            tbody_rows = []
            for r in rows:
                cells = "".join(f"<td>{inline_fmt(c)}</td>" for c in r)
                tbody_rows.append(f"<tr>{cells}</tr>")
            out.append(f"<table>{thead}<tbody>{''.join(tbody_rows)}</tbody></table>")
            continue
        if re.match(r"^[-*]\s+", stripped):
            items: list[str] = []
            while i < len(lines) and re.match(r"^\s*[-*]\s+", lines[i]):
                items.append(f"<li>{inline_fmt(re.sub(r'^\s*[-*]\s+', '', lines[i]))}</li>")
                i += 1
            out.append("<ul>" + "".join(items) + "</ul>")
            continue
        # Plain paragraph
        p_lines = [stripped]
        i += 1
        while i < len(lines) and lines[i].strip() and not lines[i].strip().startswith(("#", ">", "|", "-", "*")):
            p_lines.append(lines[i].strip())
            i += 1
        out.append(f"<p>{inline_fmt(' '.join(p_lines))}</p>")

    return "\n".join(out)


def render_preview_html(article_path: Path, profile: dict, title: str | None = None) -> str:
    raw = article_path.read_text(encoding="utf-8", errors="replace")
    is_html = article_path.suffix.lower() in (".html", ".htm") or bool(re.search(r"<(p|h2|table|blockquote)\b", raw, re.I))
    body_html = raw if is_html else _simple_md_to_html(raw)

    tokens = profile.get("design_tokens") or {}
    accent = tokens.get("accent_color", "#D04700")
    neutral_bg = tokens.get("neutral_bg", "#F4F5F7")
    neutral_border = tokens.get("neutral_border", "#CBD5E1")
    text_color = tokens.get("text_color", "#0F172A")
    muted = tokens.get("muted_color", "#475569")
    max_w = tokens.get("content_max_width", "720px")
    radius = tokens.get("border_radius", "8px")
    page_title = title or article_path.stem.replace("-", " ").title()

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>{html.escape(page_title)} — Visual Preview</title>
<style>
  :root {{
    --accent: {accent};
    --neutral-bg: {neutral_bg};
    --border: {neutral_border};
    --text: {text_color};
    --muted: {muted};
    --radius: {radius};
    --content-w: {max_w};
  }}
  * {{ box-sizing: border-box; }}
  body {{
    margin: 0; padding: 32px 20px 80px;
    font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", "PingFang SC", sans-serif;
    color: var(--text); background: #ffffff; line-height: 1.72;
  }}
  .preview-banner {{
    max-width: var(--content-w); margin: 0 auto 28px; padding: 10px 14px;
    background: var(--neutral-bg); border: 1px solid var(--border); border-radius: var(--radius);
    font-size: 12px; color: var(--muted); display: flex; justify-content: space-between; gap: 12px; flex-wrap: wrap;
  }}
  article.rte {{ max-width: var(--content-w); margin: 0 auto; }}
  article.rte h1, article.rte h2, article.rte h3 {{ line-height: 1.28; margin-top: 1.7em; margin-bottom: 0.6em; }}
  article.rte p {{ margin: 0 0 1.1em; }}
  article.rte a {{
    color: inherit; text-decoration: underline; text-underline-offset: 3px;
    text-decoration-thickness: 1px; text-decoration-color: rgba(15, 23, 42, 0.34);
    transition: color .15s, text-decoration-color .15s;
  }}
  article.rte a:hover {{ color: var(--accent); text-decoration-color: var(--accent); }}
  article.rte code {{
    font-family: ui-monospace, SFMono-Regular, Menlo, monospace; font-size: 0.88em;
    background: var(--neutral-bg); padding: 1px 6px; border-radius: 5px; border: 1px solid var(--border);
  }}
  article.rte figure {{
    margin: 24px 0; padding: 16px; background: var(--neutral-bg);
    border: 1px solid var(--border); border-radius: var(--radius); text-align: center;
  }}
  article.rte figure img, article.rte figure svg {{ max-width: min(100%, 540px); height: auto; }}
  article.rte figcaption {{ font-size: 13px; color: var(--muted); margin-top: 10px; }}
  .scrollable-table {{
    width: 100%; overflow-x: auto; margin: 22px 0;
    border: 1px solid var(--border); border-radius: var(--radius);
  }}
  article.rte table {{ width: 100%; border-collapse: collapse; font-size: 14px; }}
  article.rte caption {{ text-align: left; font-size: 12px; color: var(--muted); padding: 10px 12px; border-bottom: 1px solid var(--border); }}
  article.rte th, article.rte td {{ padding: 10px 12px; border-bottom: 1px solid var(--border); text-align: left; vertical-align: top; }}
  article.rte thead th {{ background: var(--neutral-bg); font-weight: 600; white-space: nowrap; }}
  article.rte tbody th[scope="row"] {{ width: 34%; background: #fafafa; font-weight: 600; }}
  article.rte blockquote {{
    margin: 22px 0; padding: 14px 18px; border-left: 3px solid var(--border);
    background: var(--neutral-bg); border-radius: 0 var(--radius) var(--radius) 0;
  }}
  article.rte blockquote.callout-reading {{ border-left-color: #475569; background: var(--neutral-bg); }}
  article.rte blockquote.callout-warning {{ border-left-color: var(--accent); background: color-mix(in srgb, var(--accent) 8%, #ffffff); }}
  .callout-eyebrow {{
    font-size: 11px; font-weight: 700; letter-spacing: 0.06em; text-transform: uppercase;
    margin-bottom: 6px; color: #334155;
  }}
  blockquote.callout-warning .callout-eyebrow {{ color: var(--accent); }}
</style>
</head>
<body>
  <div class="preview-banner">
    <span><strong>Article Visual Preview</strong> · {html.escape(profile.get('site_name') or 'Site Preset')} ({html.escape(profile.get('platform') or 'custom')})</span>
    <span>Callout: {html.escape(profile.get('callout_mode') or 'two-tier-semantic')} · Width: {html.escape(max_w)}</span>
  </div>
  <article class="rte" id="articleRoot">
    <h1>{html.escape(page_title)}</h1>
    {body_html}
  </article>
<script>
(function enhanceRte() {{
  const root = document.getElementById("articleRoot");
  // Wrap tables for mobile horizontal scroll
  root.querySelectorAll("table").forEach(tbl => {{
    if (tbl.parentElement && tbl.parentElement.classList.contains("scrollable-table")) return;
    const wrap = document.createElement("div");
    wrap.className = "scrollable-table";
    tbl.parentNode.insertBefore(wrap, tbl);
    wrap.appendChild(tbl);
  }});
  // Two-tier semantic callout enhancement
  const markerRe = /^\\s*\\[!(NOTE|TIP|WARNING|CAUTION)\\]\\s*(.*)$/i;
  root.querySelectorAll("blockquote").forEach(bq => {{
    const firstP = bq.querySelector("p");
    if (!firstP) return;
    const raw = firstP.innerHTML;
    const text = firstP.textContent.trim();
    const m = text.match(markerRe);
    if (!m) return;
    const kind = m[1].toUpperCase();
    const isWarn = kind === "WARNING" || kind === "CAUTION";
    bq.classList.add(isWarn ? "callout-warning" : "callout-reading");
    const eyebrow = document.createElement("div");
    eyebrow.className = "callout-eyebrow";
    const remainder = m[2].trim();
    if (remainder && remainder.length <= 56 && bq.querySelectorAll("p").length > 1) {{
      eyebrow.textContent = kind + " · " + remainder;
      firstP.remove();
    }} else {{
      eyebrow.textContent = kind;
      firstP.innerHTML = raw.replace(/^\\s*\\[!(NOTE|TIP|WARNING|CAUTION)\\]\\s*/i, "");
    }}
    bq.prepend(eyebrow);
  }});
}})();
</script>
</body>
</html>
"""


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description="Article visual optimization preset, linter, and HTML preview helper.")
    sub = p.add_subparsers(dest="command", required=True)

    p_det = sub.add_parser("detect", help="Detect site platform & propose visual presets.")
    p_det.add_argument("--site-dir", type=Path, default=Path.cwd())
    p_det.add_argument("--json", action="store_true")

    p_show = sub.add_parser("show-profile", help="Inspect current saved site visual preset.")
    p_show.add_argument("--config", type=Path, default=DEFAULT_CONFIG_REL)
    p_show.add_argument("--json", action="store_true")

    p_init = sub.add_parser("init-profile", help="Save user-confirmed site visual preset.")
    p_init.add_argument("--config", type=Path, default=DEFAULT_CONFIG_REL)
    p_init.add_argument("--platform", choices=tuple(PLATFORM_DEFAULTS.keys()), required=True)
    p_init.add_argument("--site-name", default="My Site")
    p_init.add_argument("--domain", default="")
    p_init.add_argument("--accent-color")
    p_init.add_argument("--callout-mode", choices=("two-tier-semantic", "gfm-alerts", "mdx-components", "none"))
    p_init.add_argument("--output-format", choices=("semantic-html", "mdx", "gfm-markdown", "rich-text-html"))
    p_init.add_argument("--content-max-width")
    p_init.add_argument("--reject", action="append", default=[], help="Record rejected visual patterns.")
    p_init.add_argument("--notes", default="")

    p_lint = sub.add_parser("lint", help="Lint an article draft against the site visual preset.")
    p_lint.add_argument("article", type=Path)
    p_lint.add_argument("--config", type=Path, default=DEFAULT_CONFIG_REL)
    p_lint.add_argument("--platform", choices=tuple(PLATFORM_DEFAULTS.keys()), help="Fallback platform if no preset saved yet.")
    p_lint.add_argument("--json", action="store_true")

    p_prev = sub.add_parser("preview", help="Generate standalone local HTML preview for an article.")
    p_prev.add_argument("article", type=Path)
    p_prev.add_argument("--output", type=Path, required=True)
    p_prev.add_argument("--config", type=Path, default=DEFAULT_CONFIG_REL)
    p_prev.add_argument("--platform", choices=tuple(PLATFORM_DEFAULTS.keys()))
    p_prev.add_argument("--title")

    return p


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)

    if args.command == "detect":
        res = detect_site_stack(args.site_dir)
        if args.json:
            print(json.dumps(res, indent=2, ensure_ascii=False))
        else:
            print(f"Recommended platform: {res['recommended_platform']} ({res['recommended_output_format']})")
            for s in res["signals"]:
                print(f"  - {s}")
        return 0

    if args.command == "show-profile":
        profile = load_profile(args.config)
        payload = {"exists": profile is not None, "config_path": str(args.config), "profile": profile}
        if args.json:
            print(json.dumps(payload, indent=2, ensure_ascii=False))
        else:
            if profile:
                print(json.dumps(profile, indent=2, ensure_ascii=False))
            else:
                print(f"No visual profile found at {args.config}. Confirm design plan with user first, then run init-profile.")
        return 0

    if args.command == "init-profile":
        saved = save_profile(
            config_path=args.config,
            platform=args.platform,
            site_name=args.site_name,
            domain=args.domain,
            accent_color=args.accent_color,
            callout_mode=args.callout_mode,
            output_format=args.output_format,
            content_max_width=args.content_max_width,
            rejected_patterns=args.reject,
            notes=args.notes,
        )
        print(json.dumps({"saved": str(args.config), "profile": saved}, indent=2, ensure_ascii=False))
        return 0

    if args.command == "lint":
        profile = load_profile(args.config) or PLATFORM_DEFAULTS.get(args.platform or "shopify-html")
        res = lint_article(args.article, profile)
        if args.json:
            print(json.dumps(res, indent=2, ensure_ascii=False))
        else:
            print(f"Lint {'PASSED' if res['passed'] else 'FAILED'} ({res['error_count']} errors, {res['warning_count']} warnings)")
            for f in res["findings"]:
                loc = f" line {f['line']}" if "line" in f else ""
                print(f"  [{f['severity'].upper()}]{loc} {f['rule']}: {f['message']}")
        return 0 if res["passed"] else 1

    if args.command == "preview":
        profile = load_profile(args.config) or PLATFORM_DEFAULTS.get(args.platform or "shopify-html")
        html_out = render_preview_html(args.article, profile, title=args.title)
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(html_out, encoding="utf-8")
        print(f"Preview written to {args.output}")
        return 0

    return 1


if __name__ == "__main__":
    sys.exit(main())
