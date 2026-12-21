#!/usr/bin/env python3
"""Platform-agnostic site structure mindmap builder and incremental maintainer.

Maintains a single JSON source of truth (default `.seo-agent/mindmap/site-mindmap.json`)
and renders both:
  1. An offline, interactive single-file HTML mindmap (`site-mindmap.html`) matching
     the reference pan/zoom/search/auto-pan/structure-view UI
  2. A standard Markdown outline (`site-mindmap.md`, XMind/MindNode/Obsidian/Markmap ready)

Key workflows:
  - `ensure`       Auto-create the initial mindmap on first use (via sitemap JSON,
                   live sitemap discovery, URL list, local routes, or clean skeleton)
                   without overwriting an existing mindmap.
  - `add-page`     Incrementally add or update a page (auto-initializes if missing).
  - `sync-sitemap` Incrementally merge newly discovered sitemap URLs while preserving
                   existing custom labels, notes, categories, and parent nesting.
  - `mark-orphan`  Place any unlinked/uncategorized page into the dedicated
                   "孤岛页面 / Orphan Pages" branch.
"""

from __future__ import annotations

import argparse
import html
import json
import re
import subprocess
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlparse

REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_DATA_REL = Path(".seo-agent") / "mindmap" / "site-mindmap.json"
ORPHAN_CATEGORY_ID = "orphan-pages"
ORPHAN_CATEGORY_LABEL = "孤岛页面 / Orphan Pages"
ORPHAN_CATEGORY_COLOR = "#d97706"

# Platform-agnostic 6 + 1 information architecture
DEFAULT_CATEGORIES: list[dict] = [
    {"id": "core", "label": "首页与总目录", "color": "#2563eb", "sub": "主导航起点与全局总目录"},
    {"id": "catalog", "label": "业务分类与核心页面", "color": "#0d9488", "sub": "产品、服务、分类与方案页"},
    {"id": "resources", "label": "资源中心与博客指南", "color": "#7c3aed", "sub": "博客文章、选型指南、文档与案例"},
    {"id": "brand", "label": "品牌介绍与客户支持", "color": "#ea580c", "sub": "关于、联系、询盘与支持页"},
    {"id": "policies", "label": "交易政策与合规说明", "color": "#dc2626", "sub": "配送、退换、隐私、条款与法律声明"},
    {"id": "system", "label": "流程与系统 / AI 发现", "color": "#475569", "sub": "sitemap、robots、llms、搜索与账户流程"},
    {"id": ORPHAN_CATEGORY_ID, "label": ORPHAN_CATEGORY_LABEL, "color": ORPHAN_CATEGORY_COLOR, "sub": "未挂入正常导航或业务分类的孤岛页面"},
]

CATEGORY_COLORS = ["#2563eb", "#0d9488", "#7c3aed", "#ea580c", "#dc2626", "#0284c7", "#4f46e5", "#475569"]
DETAIL_NODE_TYPES = {"product", "article", "item"}


def now_date() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%d")


def normalize_path(raw: str) -> str:
    raw = raw.strip()
    if not raw:
        return "/"
    if raw.startswith(("http://", "https://")):
        parsed = urlparse(raw)
        path = parsed.path or "/"
    else:
        path = raw.split("?", 1)[0].split("#", 1)[0]
    if not path.startswith("/"):
        path = "/" + path
    if len(path) > 1 and path.endswith("/"):
        path = path.rstrip("/")
    return path


def full_url(base_url: str, path: str) -> str:
    if not base_url:
        return ""
    base = base_url.rstrip("/")
    return f"{base}{path}" if path != "/" else f"{base}/"


def infer_site_name(base_url: str, fallback: str = "Website") -> str:
    if base_url:
        host = urlparse(base_url).netloc or base_url
        host = re.sub(r"^www\.", "", host, flags=re.I)
        if host:
            return host
    return fallback


def classify_path(path: str) -> tuple[str, str]:
    """Platform-agnostic path classifier returning (category_id, page_type)."""
    p = path.lower()
    if p in ("/", "/index", "/home", "/collections", "/collections/all", "/all", "/catalog"):
        return "core", "core"
    if p.startswith(("/policies/", "/policy/", "/privacy", "/terms", "/refund", "/return", "/shipping", "/legal", "/cookie", "/security", "/gdpr")):
        return "policies", "policy"
    if p.startswith(("/blogs/", "/blog", "/guides", "/guide/", "/docs", "/doc/", "/resources", "/articles", "/article/", "/news", "/learn", "/case-studies", "/tutorials", "/wiki")):
        return "resources", "article"
    if p.startswith(("/collections/", "/categories/", "/category/", "/shop", "/catalog/", "/solutions", "/services", "/features", "/pricing", "/use-cases", "/industries")):
        return "catalog", "collection"
    if p.startswith(("/products/", "/product/", "/p/", "/item/", "/items/")):
        return "catalog", "product"
    if p.startswith(("/about", "/pages/about", "/contact", "/pages/contact", "/support", "/help", "/faq", "/demo", "/quote", "/inquiry", "/fit-check", "/pages/fit-check", "/team", "/careers", "/company")):
        return "brand", "page"
    if p in ("/sitemap.xml", "/robots.txt", "/llms.txt", "/llms-full.txt", "/agents.md", "/search") or p.startswith(("/cart", "/checkout", "/account", "/login", "/signup", "/register")):
        return "system", "system"
    if p.startswith("/pages/"):
        return "brand", "page"
    return ORPHAN_CATEGORY_ID, "page"


def slug_to_title(path: str) -> str:
    if path == "/":
        return "Home"
    seg = path.rstrip("/").rsplit("/", 1)[-1]
    seg = re.sub(r"\.(html|htm|md|mdx)$", "", seg, flags=re.I)
    return " ".join(w.capitalize() for w in re.split(r"[-_]+", seg) if w) or path


def create_skeleton(site_name: str, base_url: str) -> dict:
    today = now_date()
    return {
        "schema_version": 1,
        "site_name": site_name,
        "base_url": base_url.rstrip("/"),
        "created_at": today,
        "updated_at": today,
        "categories": [
            {
                "id": c["id"],
                "label": c["label"],
                "color": c["color"],
                "sub": c["sub"],
                "children": [],
            }
            for c in DEFAULT_CATEGORIES
        ],
    }


def _find_or_create_category(data: dict, category: str) -> dict:
    key = category.strip().lower()
    alias_map = {
        "collections": "catalog",
        "products": "catalog",
        "services": "catalog",
        "blog": "resources",
        "guides": "resources",
        "orphan": ORPHAN_CATEGORY_ID,
        "orphans": ORPHAN_CATEGORY_ID,
        "孤岛": ORPHAN_CATEGORY_ID,
        "孤岛页面": ORPHAN_CATEGORY_ID,
    }
    key = alias_map.get(key, key)
    for cat in data["categories"]:
        if cat["id"].lower() == key or cat["label"].lower() == key or key in cat["label"].lower():
            return cat
    cat_id = re.sub(r"[^a-z0-9-]+", "-", key).strip("-") or f"cat-{len(data['categories']) + 1}"
    color = CATEGORY_COLORS[len(data["categories"]) % len(CATEGORY_COLORS)]
    new_cat = {"id": cat_id, "label": category.strip(), "color": color, "sub": "", "children": []}
    orphan_idx = next((i for i, c in enumerate(data["categories"]) if c["id"] == ORPHAN_CATEGORY_ID), len(data["categories"]))
    data["categories"].insert(orphan_idx, new_cat)
    return new_cat


def _find_node_by_path(nodes: list[dict], target_path: str) -> tuple[list[dict], int, dict] | None:
    for idx, node in enumerate(nodes):
        if normalize_path(node.get("path", "")) == target_path:
            return nodes, idx, node
        children = node.get("children") or []
        found = _find_node_by_path(children, target_path)
        if found is not None:
            return found
    return None


def has_path(data: dict, target_path: str) -> bool:
    norm = normalize_path(target_path)
    return any(_find_node_by_path(cat["children"], norm) is not None for cat in data["categories"])


def _remove_path_everywhere(data: dict, target_path: str) -> dict | None:
    for cat in data["categories"]:
        found = _find_node_by_path(cat["children"], target_path)
        if found is not None:
            parent_list, idx, node = found
            return parent_list.pop(idx)
    return None


def upsert_page(
    data: dict,
    path: str,
    title: str | None = None,
    category: str | None = None,
    parent_path: str | None = None,
    page_type: str | None = None,
    tag: str | None = None,
    sub: str | None = None,
    url: str | None = None,
    orphan: bool = False,
) -> dict:
    norm_path = normalize_path(path)
    today = now_date()
    inferred_cat_id, inferred_type = classify_path(norm_path)

    existing = _remove_path_everywhere(data, norm_path)
    preserved_children = (existing.get("children") if existing else None) or []

    resolved_type = page_type or (existing.get("type") if existing else None) or inferred_type
    resolved_title = title or (existing.get("label") if existing else None) or slug_to_title(norm_path)
    resolved_url = url or (existing.get("url") if existing else None) or full_url(data.get("base_url", ""), norm_path)
    resolved_tag = tag if tag is not None else (existing.get("tag") if existing else None)
    if not resolved_tag:
        resolved_tag = "孤岛" if orphan else resolved_type
    resolved_sub = sub if sub is not None else (existing.get("sub") if existing else "")
    if not resolved_sub:
        resolved_sub = norm_path

    node = {
        "label": resolved_title,
        "path": norm_path,
        "url": resolved_url,
        "type": resolved_type,
        "tag": resolved_tag,
        "sub": resolved_sub,
        "orphan": bool(orphan),
        "added_at": (existing.get("added_at") if existing else None) or today,
        "updated_at": today,
    }
    if preserved_children:
        node["children"] = preserved_children

    placed = False
    if parent_path and not orphan:
        norm_parent = normalize_path(parent_path)
        for cat in data["categories"]:
            found = _find_node_by_path(cat["children"], norm_parent)
            if found is not None:
                parent_node = found[2]
                parent_node.setdefault("children", []).append(node)
                placed = True
                break

    if not placed:
        if orphan:
            target_cat = _find_or_create_category(data, ORPHAN_CATEGORY_ID)
        elif category:
            target_cat = _find_or_create_category(data, category)
        else:
            target_cat = _find_or_create_category(data, inferred_cat_id)
            if target_cat["id"] == ORPHAN_CATEGORY_ID:
                node["orphan"] = True
                if node["tag"] == resolved_type:
                    node["tag"] = "孤岛"
        target_cat["children"].append(node)

    data["updated_at"] = today
    return node


def extract_urls_from_sitemap_json(path: Path) -> tuple[str, list[str]]:
    raw = json.loads(path.read_text(encoding="utf-8"))
    urls: list[str] = []
    base_url = ""

    if isinstance(raw, list):
        urls = [str(u) for u in raw if isinstance(u, str)]
    elif isinstance(raw, dict):
        if isinstance(raw.get("url"), str):
            parsed = urlparse(raw["url"])
            if parsed.scheme and parsed.netloc:
                base_url = f"{parsed.scheme}://{parsed.netloc}"
        if isinstance(raw.get("urls"), list):
            urls.extend(str(u) for u in raw["urls"] if isinstance(u, str))
        expanded = raw.get("expanded") or {}
        for f in expanded.get("files") or []:
            for entry in f.get("urls") or []:
                if isinstance(entry, str):
                    urls.append(entry)
                elif isinstance(entry, dict) and entry.get("loc"):
                    urls.append(str(entry["loc"]))
            for sample in f.get("sample_urls") or []:
                if isinstance(sample, str):
                    urls.append(sample)

    if not base_url:
        for u in urls:
            if u.startswith(("http://", "https://")):
                p = urlparse(u)
                base_url = f"{p.scheme}://{p.netloc}"
                break
    return base_url, urls


def discover_live_sitemap_urls(base_url: str) -> tuple[list[str], str | None]:
    """Run upstream `scripts/claude-seo run sitemap_discovery.py` when available."""
    launcher = REPO_ROOT / "scripts" / "claude-seo"
    if not launcher.is_file():
        return [], "Upstream launcher scripts/claude-seo not found"
    try:
        proc = subprocess.run(
            [str(launcher), "run", "sitemap_discovery.py", base_url, "--expand", "--json"],
            capture_output=True,
            text=True,
            timeout=45,
            check=False,
        )
    except (OSError, subprocess.SubprocessError) as exc:
        return [], str(exc)

    if proc.returncode != 0 or not proc.stdout.strip():
        return [], (proc.stderr.strip() or f"sitemap_discovery exited {proc.returncode}")

    try:
        with tempfile.NamedTemporaryFile("w", suffix=".json", encoding="utf-8", delete=True) as tf:
            tf.write(proc.stdout)
            tf.flush()
            _, urls = extract_urls_from_sitemap_json(Path(tf.name))
            return urls, None
    except (OSError, json.JSONDecodeError) as exc:
        return [], f"Failed to parse sitemap_discovery output: {exc}"


def scan_local_site_routes(site_dir: Path) -> list[tuple[str, str]]:
    """Optional route scan for local web repos (framework-agnostic fallback)."""
    site_dir = site_dir.expanduser().resolve()
    routes: list[tuple[str, str]] = []
    seen: set[str] = set()

    def add_route(p: str, hint: str = "") -> None:
        np = normalize_path(p)
        if np not in seen:
            seen.add(np)
            routes.append((np, hint))

    for app_dir in (site_dir / "app", site_dir / "src" / "app"):
        if app_dir.is_dir():
            for page_file in sorted(app_dir.rglob("page.*")):
                if page_file.suffix not in (".tsx", ".ts", ".jsx", ".js", ".mdx"):
                    continue
                rel = page_file.parent.relative_to(app_dir)
                parts = [p for p in rel.parts if not (p.startswith("(") and p.endswith(")"))]
                add_route("/" + "/".join(parts), "App route")

    for pages_dir in (site_dir / "pages", site_dir / "src" / "pages"):
        if pages_dir.is_dir():
            for page_file in sorted(pages_dir.rglob("*")):
                if not page_file.is_file() or page_file.suffix not in (".tsx", ".ts", ".jsx", ".js", ".mdx", ".md"):
                    continue
                if page_file.stem.startswith("_") or "api" in page_file.relative_to(pages_dir).parts:
                    continue
                rel = page_file.relative_to(pages_dir).with_suffix("")
                parts = list(rel.parts)
                if parts and parts[-1] == "index":
                    parts = parts[:-1]
                add_route("/" + "/".join(parts), "Page route")

    for content_dir_name in ("content", "posts", "blog", "docs"):
        cdir = site_dir / content_dir_name
        if cdir.is_dir():
            for md in sorted(cdir.rglob("*")):
                if md.is_file() and md.suffix.lower() in (".md", ".mdx"):
                    rel = md.relative_to(cdir).with_suffix("")
                    parts = [content_dir_name] + [p for p in rel.parts if p != "index"]
                    add_route("/" + "/".join(parts), "Content file")

    if not routes:
        for html_file in sorted(site_dir.rglob("*.html")):
            if any(part.startswith(".") or part == "node_modules" for part in html_file.relative_to(site_dir).parts):
                continue
            rel = html_file.relative_to(site_dir).with_suffix("")
            parts = list(rel.parts)
            if parts and parts[-1] == "index":
                parts = parts[:-1]
            add_route("/" + "/".join(parts), "HTML page")

    return routes


def _count_nodes(nodes: list[dict]) -> int:
    total = 0
    for n in nodes:
        total += 1 + _count_nodes(n.get("children") or [])
    return total


def compute_stats(data: dict) -> dict:
    by_cat = []
    total_pages = 0
    orphan_count = 0
    system_count = 0
    for cat in data["categories"]:
        cnt = _count_nodes(cat["children"])
        total_pages += cnt
        if cat["id"] == ORPHAN_CATEGORY_ID:
            orphan_count = cnt
        elif cat["id"] == "system":
            system_count = cnt
        by_cat.append({"id": cat["id"], "label": cat["label"], "color": cat["color"], "count": cnt})
    visitor_pages = max(0, total_pages - system_count)
    return {
        "site_name": data["site_name"],
        "base_url": data.get("base_url", ""),
        "updated_at": data.get("updated_at", ""),
        "total_pages": total_pages,
        "visitor_pages": visitor_pages,
        "system_count": system_count,
        "orphan_count": orphan_count,
        "categories": by_cat,
    }


def render_markdown(data: dict) -> str:
    stats = compute_stats(data)
    lines = [
        f"# {data['site_name']} 全站页面结构思维导图",
        "",
        f"> 更新日期：{data.get('updated_at', now_date())} ｜ 站点：{data.get('base_url') or 'local'} ｜ 访客页面：{stats['visitor_pages']}（孤岛页面：{stats['orphan_count']}）+ 系统/AI 入口：{stats['system_count']}",
        "> 兼容格式：本文件采用标准 Markdown 标题与无序列表层级，可直接导入 **XMind、MindNode、幕布、GitMind、Obsidian、Markmap** 生成思维导图。",
        "",
    ]

    def walk(nodes: list[dict], depth: int) -> None:
        indent = "  " * depth
        for n in nodes:
            tag = f" [{n['tag']}]" if n.get("tag") else ""
            sub_note = f"（{n['sub']}）" if n.get("sub") and n["sub"] != n.get("path") else ""
            lines.append(f"{indent}- **{n['label']}**{tag} — `{n['path']}`{sub_note}")
            if n.get("children"):
                walk(n["children"], depth + 1)

    seq = 1
    for cat in data["categories"]:
        cnt = _count_nodes(cat["children"])
        if cnt == 0 and cat["id"] != ORPHAN_CATEGORY_ID:
            continue
        lines.append(f"## {seq}. {cat['label']}（{cnt} 页）")
        seq += 1
        if cnt == 0:
            lines.append("- *（当前无孤岛页面）*")
        else:
            walk(cat["children"], 0)
        lines.append("")

    return "\n".join(lines).rstrip() + "\n"


def render_html(data: dict) -> str:
    stats = compute_stats(data)
    active_branches = []
    legend_items = []
    seq = 1
    for cat in data["categories"]:
        cnt = _count_nodes(cat["children"])
        if cnt == 0 and cat["id"] != ORPHAN_CATEGORY_ID:
            continue
        branch = {
            "label": f"{seq}. {cat['label']} ({cnt} 页)",
            "sub": cat.get("sub") or f"{cnt} 个页面",
            "color": cat["color"],
            "tag": f"{cnt} 页",
            "collapsed": cnt > 20,
            "children": cat["children"],
        }
        seq += 1
        active_branches.append(branch)
        legend_items.append(
            f'<span><i class="legend-dot" style="background:{html.escape(cat["color"])}"></i>{html.escape(cat["label"])} ({cnt})</span>'
        )

    summary_text = f"{stats['visitor_pages']} 访客页面（含 {stats['orphan_count']} 孤岛页）+ {stats['system_count']} 系统/AI 入口"
    raw_tree = {
        "label": f"{data['site_name']}" + (f" ({urlparse(data['base_url']).netloc})" if data.get("base_url") and urlparse(data["base_url"]).netloc not in data["site_name"] else ""),
        "sub": f"截至 {data.get('updated_at', now_date())} 全站页面结构 · {summary_text}",
        "url": data.get("base_url") or "",
        "path": "/",
        "tag": "ROOT",
        "color": "#0f172a",
        "children": active_branches,
    }
    tree_json = json.dumps(raw_tree, ensure_ascii=False).replace("</", "<\\/")

    return f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>{html.escape(data['site_name'])} 全站页面结构思维导图（{html.escape(data.get('updated_at', now_date()))}）</title>
<style>
  :root {{
    --bg: #f8fafc; --panel: #ffffff; --border: #e2e8f0;
    --text: #0f172a; --muted: #64748b; --accent: #2563eb;
    --highlight: #fef08a; --highlight-border: #eab308;
  }}
  * {{ box-sizing: border-box; }}
  html, body {{
    margin: 0; padding: 0; width: 100%; height: 100%; overflow: hidden;
    font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", "PingFang SC", "Hiragino Sans GB", "Microsoft YaHei", sans-serif;
    background: var(--bg); color: var(--text);
  }}
  .topbar {{
    position: fixed; top: 0; left: 0; right: 0; height: 58px; z-index: 20;
    background: rgba(255,255,255,0.95); backdrop-filter: blur(8px);
    border-bottom: 1px solid var(--border);
    display: flex; align-items: center; gap: 10px; padding: 0 16px;
    overflow-x: auto;
    box-shadow: 0 1px 3px rgba(15,23,42,0.04);
  }}
  .brand {{ font-weight: 700; font-size: 15px; white-space: nowrap; display: flex; align-items: center; gap: 8px; }}
  .brand-badge {{ font-size: 11px; font-weight: 600; color: #1d4ed8; background: #dbeafe; padding: 2px 8px; border-radius: 999px; }}
  .search-wrap {{ position: relative; flex: 1; max-width: 340px; min-width: 180px; }}
  .search-wrap input {{
    width: 100%; height: 34px; padding: 0 32px 0 12px;
    border: 1px solid #cbd5e1; border-radius: 8px; font-size: 13px; outline: none; background: #fff;
  }}
  .search-wrap input:focus {{ border-color: var(--accent); box-shadow: 0 0 0 3px rgba(37,99,235,0.12); }}
  .search-clear {{
    position: absolute; right: 8px; top: 50%; transform: translateY(-50%);
    border: none; background: none; color: #94a3b8; cursor: pointer; font-size: 15px; display: none;
  }}
  .btn {{
    height: 32px; padding: 0 11px; border: 1px solid #cbd5e1; border-radius: 7px;
    background: #fff; color: #1e293b; font-size: 12px; font-weight: 500;
    cursor: pointer; white-space: nowrap; transition: all .15s;
  }}
  .btn:hover {{ background: #f1f5f9; border-color: #94a3b8; }}
  .btn-primary {{ background: #0f172a; color: #fff; border-color: #0f172a; }}
  .btn-primary:hover {{ background: #1e293b; }}
  .stats {{ margin-left: auto; font-size: 12px; color: var(--muted); white-space: nowrap; }}
  #viewport {{
    position: fixed; top: 58px; left: 0; right: 0; bottom: 0;
    overflow: hidden; cursor: grab;
    background-image: radial-gradient(#cbd5e1 0.8px, transparent 0.8px);
    background-size: 22px 22px;
  }}
  #viewport.dragging {{ cursor: grabbing; }}
  #canvas {{ position: absolute; top: 0; left: 0; transform-origin: 0 0; }}
  #edges {{ position: absolute; top: 0; left: 0; pointer-events: none; overflow: visible; }}
  .node {{
    position: absolute; display: flex; align-items: center; gap: 6px;
    background: #fff; border: 1.5px solid #cbd5e1; border-radius: 10px;
    padding: 7px 11px; box-shadow: 0 2px 6px rgba(15,23,42,0.05);
    transition: box-shadow .15s, border-color .15s, background .15s;
    user-select: none; max-width: 460px;
  }}
  .node:hover {{ box-shadow: 0 6px 16px rgba(15,23,42,0.10); }}
  .node.root {{
    background: #0f172a; color: #fff; border-color: #0f172a;
    padding: 12px 16px; border-radius: 12px; box-shadow: 0 8px 24px rgba(15,23,42,0.22);
  }}
  .node.root .node-sub {{ color: #cbd5e1; }}
  .node.root .node-tag {{ background: rgba(255,255,255,0.16); color: #fff; }}
  .node.branch {{ border-left-width: 5px; font-weight: 600; }}
  .node.detail {{ padding: 5px 10px; border-radius: 8px; border-width: 1px; background: #ffffff; }}
  .node.orphan {{ border-style: dashed; border-color: #d97706; background: #fffbeb; }}
  .node.matched {{
    background: var(--highlight) !important;
    border-color: var(--highlight-border) !important;
    box-shadow: 0 0 0 3px rgba(234,179,8,0.28) !important;
  }}
  .node.dimmed {{ opacity: 0.25; }}
  .node-main {{ display: flex; flex-direction: column; min-width: 0; flex: 1; }}
  .node-title-row {{ display: flex; align-items: center; gap: 6px; }}
  .node-title {{
    font-size: 13px; font-weight: 600; line-height: 1.3;
    white-space: nowrap; overflow: hidden; text-overflow: ellipsis; max-width: 340px;
  }}
  .node.detail .node-title {{ font-size: 12.5px; font-weight: 500; max-width: 370px; }}
  .node-sub {{
    font-size: 11px; color: var(--muted); line-height: 1.3; margin-top: 2px;
    white-space: nowrap; overflow: hidden; text-overflow: ellipsis; max-width: 400px;
  }}
  .node-tag {{
    font-size: 10.5px; font-weight: 600; padding: 1px 6px; border-radius: 5px;
    background: #f1f5f9; color: #334155; white-space: nowrap; flex-shrink: 0;
  }}
  .node-link {{
    text-decoration: none; color: #2563eb; font-size: 12px; padding: 2px 5px;
    border-radius: 5px; flex-shrink: 0; border: 1px solid transparent;
  }}
  .node-link:hover {{ background: #eff6ff; border-color: #bfdbfe; }}
  .node.root .node-link {{ color: #93c5fd; }}
  .node.root .node-link:hover {{ background: rgba(255,255,255,0.12); border-color: transparent; }}
  .toggle-btn {{
    width: 22px; height: 22px; border-radius: 999px; border: 1.5px solid currentColor;
    background: #fff; font-size: 12px; font-weight: 700; line-height: 1;
    display: inline-flex; align-items: center; justify-content: center;
    cursor: pointer; flex-shrink: 0; margin-left: 4px; padding: 0;
    transition: transform .15s, background .15s;
  }}
  .toggle-btn:hover {{ transform: scale(1.1); background: #f8fafc; }}
  .legend {{
    position: fixed; left: 16px; bottom: 14px; z-index: 15;
    background: rgba(255,255,255,0.92); backdrop-filter: blur(6px);
    border: 1px solid var(--border); border-radius: 10px;
    padding: 8px 12px; font-size: 11.5px; color: #475569;
    display: flex; flex-wrap: wrap; gap: 10px; align-items: center;
    box-shadow: 0 2px 10px rgba(15,23,42,0.06);
  }}
  .legend-dot {{ width: 9px; height: 9px; border-radius: 50%; display: inline-block; margin-right: 4px; }}
  .hint {{
    position: fixed; right: 16px; bottom: 14px; z-index: 15;
    background: rgba(15,23,42,0.84); color: #f8fafc;
    border-radius: 8px; padding: 7px 11px; font-size: 11.5px;
  }}
  @media (max-width: 900px) {{
    .stats, .hint {{ display: none; }}
  }}
</style>
</head>
<body>
  <div class="topbar">
    <div class="brand">
      <span>{html.escape(data['site_name'])} 全站页面思维导图</span>
      <span class="brand-badge">{html.escape(data.get('updated_at', now_date()))}</span>
    </div>
    <div class="search-wrap">
      <input id="searchInput" type="text" placeholder="搜索页面标题、路径、标签..." />
      <button id="clearSearch" class="search-clear" title="清除">×</button>
    </div>
    <button class="btn" id="btnStructure">架构视图（折叠明细）</button>
    <button class="btn" id="btnCollapseAll" title="只显示一级分类并清除搜索">折叠全部</button>
    <button class="btn btn-primary" id="btnExpandAll">展开全部 {stats['total_pages']} 项</button>
    <button class="btn" id="btnZoomOut">－</button>
    <button class="btn" id="btnReset">居中 100%</button>
    <button class="btn" id="btnZoomIn">＋</button>
    <div class="stats" id="statsText">{html.escape(summary_text)}</div>
  </div>
  <div id="viewport">
    <div id="canvas">
      <svg id="edges"></svg>
      <div id="nodes"></div>
    </div>
  </div>
  <div class="legend">{''.join(legend_items)}</div>
  <div class="hint">拖拽平移 · 滚轮缩放 · 点击分支右侧 +/− 展开明细 · 点击 ↗ 访问线上页面</div>
<script>
const RAW_TREE = {tree_json};
const DEFAULT_STATS = {json.dumps(summary_text, ensure_ascii=False)};
const DETAIL_TYPES = new Set(["product", "article", "item"]);

let nextId = 1;
function initNode(node, parent = null, color = null, depth = 0) {{
  node._id = nextId++; node._parent = parent; node._depth = depth;
  node._color = node.color || color || "#334155";
  node._collapsed = Boolean(node.collapsed);
  if (node.children) node.children.forEach(c => initNode(c, node, node._color, depth + 1));
}}
initNode(RAW_TREE);

const viewport = document.getElementById("viewport");
const canvas = document.getElementById("canvas");
const edgesSvg = document.getElementById("edges");
const nodesEl = document.getElementById("nodes");
const searchInput = document.getElementById("searchInput");
const clearSearchBtn = document.getElementById("clearSearch");
const statsText = document.getElementById("statsText");
let scale = 0.88, tx = 40, ty = 40, query = "", matchedIds = new Set();

function applyTransform() {{ canvas.style.transform = `translate(${{tx}}px, ${{ty}}px) scale(${{scale}})`; }}
function isDetail(n) {{ return DETAIL_TYPES.has(n.type); }}
function estimateWidth(n) {{ return n._depth === 0 ? 320 : (isDetail(n) ? 410 : 350); }}
function estimateHeight(n) {{ return n._depth === 0 ? 68 : (isDetail(n) ? 46 : 54); }}
const COL_GAP = 64, ROW_GAP = 12, BRANCH_GAP = 24;

function computeSubtreeHeight(n) {{
  const h = estimateHeight(n);
  if (!n.children || !n.children.length || n._collapsed) {{ n._subH = h; return h; }}
  let total = 0;
  n.children.forEach((ch, idx) => {{
    total += computeSubtreeHeight(ch);
    if (idx < n.children.length - 1) total += (n._depth === 0 ? BRANCH_GAP : ROW_GAP);
  }});
  n._subH = Math.max(h, total);
  return n._subH;
}}
function layoutNode(n, x, yTop) {{
  n._w = estimateWidth(n); n._h = estimateHeight(n);
  n._x = x; n._y = yTop + (n._subH - n._h) / 2;
  if (!n.children || !n.children.length || n._collapsed) return;
  const childX = x + n._w + COL_GAP;
  let totalH = 0;
  n.children.forEach((ch, idx) => {{ totalH += ch._subH + (idx < n.children.length - 1 ? (n._depth === 0 ? BRANCH_GAP : ROW_GAP) : 0); }});
  let curY = yTop + (n._subH - totalH) / 2;
  n.children.forEach(ch => {{ layoutNode(ch, childX, curY); curY += ch._subH + (n._depth === 0 ? BRANCH_GAP : ROW_GAP); }});
}}
function collectVisible(n, list = []) {{
  list.push(n);
  if (n.children && !n._collapsed) n.children.forEach(c => collectVisible(c, list));
  return list;
}}
function render() {{
  computeSubtreeHeight(RAW_TREE); layoutNode(RAW_TREE, 30, 30);
  const visible = collectVisible(RAW_TREE);
  let maxX = 0, maxY = 0;
  visible.forEach(n => {{ maxX = Math.max(maxX, n._x + n._w + 80); maxY = Math.max(maxY, n._y + n._h + 80); }});
  edgesSvg.setAttribute("width", maxX); edgesSvg.setAttribute("height", maxY);
  edgesSvg.innerHTML = ""; nodesEl.innerHTML = "";
  const svgNS = "http://www.w3.org/2000/svg";
  visible.forEach(n => {{
    if (!n.children || n._collapsed) return;
    const x1 = n._x + n._w, y1 = n._y + n._h / 2;
    n.children.forEach(ch => {{
      const x2 = ch._x, y2 = ch._y + ch._h / 2, mx = (x1 + x2) / 2;
      const p = document.createElementNS(svgNS, "path");
      p.setAttribute("d", `M ${{x1}} ${{y1}} C ${{mx}} ${{y1}}, ${{mx}} ${{y2}}, ${{x2}} ${{y2}}`);
      p.setAttribute("fill", "none"); p.setAttribute("stroke", ch._color);
      p.setAttribute("stroke-opacity", isDetail(ch) ? "0.42" : "0.68");
      p.setAttribute("stroke-width", ch._depth === 1 ? "2.4" : (isDetail(ch) ? "1.3" : "1.8"));
      edgesSvg.appendChild(p);
    }});
  }});
  const hasQ = query.length > 0;
  visible.forEach(n => {{
    const el = document.createElement("div");
    el.className = "node" + (n._depth === 0 ? " root" : "") + (n._depth === 1 ? " branch" : "") + (isDetail(n) ? " detail" : "") + (n.orphan ? " orphan" : "");
    if (hasQ) el.classList.add(matchedIds.has(n._id) ? "matched" : (n._depth > 0 ? "dimmed" : ""));
    el.style.left = n._x + "px"; el.style.top = n._y + "px"; el.style.width = n._w + "px"; el.style.minHeight = n._h + "px";
    if (n._depth === 1) el.style.borderLeftColor = n._color;
    else if (n._depth > 1 && !isDetail(n) && !n.orphan) el.style.borderColor = n._color + "55";
    const main = document.createElement("div"); main.className = "node-main";
    const row = document.createElement("div"); row.className = "node-title-row";
    if (n.tag && n._depth > 0) {{
      const t = document.createElement("span"); t.className = "node-tag"; t.textContent = n.tag;
      if (isDetail(n)) {{ t.style.background = n._color + "18"; t.style.color = n._color; }}
      row.appendChild(t);
    }}
    const title = document.createElement("span"); title.className = "node-title"; title.textContent = n.label;
    title.title = n.label + (n.sub ? "\\n" + n.sub : "");
    row.appendChild(title); main.appendChild(row);
    if (n.sub) {{ const sub = document.createElement("div"); sub.className = "node-sub"; sub.textContent = n.sub; sub.title = n.sub; main.appendChild(sub); }}
    el.appendChild(main);
    if (n.url) {{
      const a = document.createElement("a"); a.className = "node-link"; a.href = n.url; a.target = "_blank"; a.rel = "noopener noreferrer";
      a.textContent = "↗"; a.title = "在新标签页打开 " + n.url;
      a.addEventListener("mousedown", e => e.stopPropagation()); el.appendChild(a);
    }}
    if (n.children && n.children.length > 0 && n._depth > 0) {{
      const btn = document.createElement("button"); btn.className = "toggle-btn"; btn.style.color = n._color;
      btn.textContent = n._collapsed ? "+" : "−";
      btn.title = n._collapsed ? `展开 ${{n.children.length}} 个子节点` : "折叠子节点";
      btn.addEventListener("mousedown", e => e.stopPropagation());
      btn.addEventListener("click", e => {{ e.stopPropagation(); n._collapsed = !n._collapsed; render(); }});
      el.appendChild(btn);
    }}
    nodesEl.appendChild(el);
  }});
  applyTransform();
}}
function resetView(fit = true) {{
  computeSubtreeHeight(RAW_TREE);
  const vh = viewport.clientHeight;
  scale = fit ? Math.min(0.95, Math.max(0.35, (vh - 60) / (RAW_TREE._subH + 80))) : 0.85;
  tx = 32; ty = Math.max(24, (vh - RAW_TREE._subH * scale) / 2);
  applyTransform();
}}
function setAllCollapsed(n, collapsed, onlyDetails = false) {{
  if (n._depth > 0 && n.children && n.children.length) {{
    if (onlyDetails) {{
      n._collapsed = n.children.some(c => isDetail(c)) && n.children.length > 5;
    }} else {{
      n._collapsed = collapsed;
    }}
  }}
  if (n.children) n.children.forEach(c => setAllCollapsed(c, collapsed, onlyDetails));
}}
function runSearch(q) {{
  query = q.trim().toLowerCase();
  clearSearchBtn.style.display = query ? "block" : "none";
  matchedIds = new Set();
  if (!query) {{ statsText.textContent = DEFAULT_STATS; render(); return; }}
  function visit(n) {{
    const hay = `${{n.label || ""}} ${{n.sub || ""}} ${{n.path || ""}} ${{n.tag || ""}}`.toLowerCase();
    const selfHit = hay.includes(query);
    if (selfHit) matchedIds.add(n._id);
    let childHit = false;
    if (n.children) {{ for (const ch of n.children) if (visit(ch)) childHit = true; if (childHit) n._collapsed = false; }}
    return selfHit || childHit;
  }}
  visit(RAW_TREE); statsText.textContent = `搜索 "${{q.trim()}}" 命中 ${{matchedIds.size}} 个节点`; render();
  const visible = collectVisible(RAW_TREE);
  const first = visible.find(n => matchedIds.has(n._id));
  if (first) {{
    const vw = viewport.clientWidth, vh = viewport.clientHeight;
    tx = Math.min(40, vw / 2 - (first._x + first._w / 2) * scale);
    ty = vh / 2 - (first._y + first._h / 2) * scale;
    applyTransform();
  }}
}}
let dragging = false, sx = 0, sy = 0, stx = 0, sty = 0;
viewport.addEventListener("mousedown", e => {{ dragging = true; viewport.classList.add("dragging"); sx = e.clientX; sy = e.clientY; stx = tx; sty = ty; }});
window.addEventListener("mousemove", e => {{ if (!dragging) return; tx = stx + (e.clientX - sx); ty = sty + (e.clientY - sy); applyTransform(); }});
window.addEventListener("mouseup", () => {{ dragging = false; viewport.classList.remove("dragging"); }});
viewport.addEventListener("wheel", e => {{
  e.preventDefault(); const r = viewport.getBoundingClientRect(); const mx = e.clientX - r.left, my = e.clientY - r.top;
  const ns = Math.min(2.2, Math.max(0.18, scale * (e.deltaY < 0 ? 1.1 : 0.91)));
  tx = mx - (mx - tx) * (ns / scale); ty = my - (my - ty) * (ns / scale); scale = ns; applyTransform();
}}, {{ passive: false }});
document.getElementById("btnStructure").addEventListener("click", () => {{ setAllCollapsed(RAW_TREE, false, true); render(); resetView(true); }});
document.getElementById("btnCollapseAll").addEventListener("click", () => {{
  setAllCollapsed(RAW_TREE, true);
  searchInput.value = "";
  runSearch("");
  resetView(true);
}});
document.getElementById("btnExpandAll").addEventListener("click", () => {{ setAllCollapsed(RAW_TREE, false, false); render(); scale = 0.72; tx = 32; ty = 24; applyTransform(); }});
document.getElementById("btnZoomIn").addEventListener("click", () => {{ scale = Math.min(2.2, scale * 1.18); applyTransform(); }});
document.getElementById("btnZoomOut").addEventListener("click", () => {{ scale = Math.max(0.18, scale * 0.85); applyTransform(); }});
document.getElementById("btnReset").addEventListener("click", () => resetView(true));
searchInput.addEventListener("input", e => runSearch(e.target.value));
clearSearchBtn.addEventListener("click", () => {{ searchInput.value = ""; runSearch(""); }});
render(); resetView(true);
</script>
</body>
</html>
"""


def save_and_render(data: dict, data_path: Path, html_path: Path | None = None, md_path: Path | None = None) -> dict:
    data_path.parent.mkdir(parents=True, exist_ok=True)
    out_html = html_path or data_path.with_suffix(".html")
    out_md = md_path or data_path.with_suffix(".md")
    data_path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    out_html.write_text(render_html(data), encoding="utf-8")
    out_md.write_text(render_markdown(data), encoding="utf-8")
    return {
        "json": str(data_path),
        "html": str(out_html),
        "markdown": str(out_md),
        "stats": compute_stats(data),
    }


def load_data(data_path: Path) -> dict:
    if not data_path.is_file():
        raise FileNotFoundError(f"Mindmap data file not found: {data_path}.")
    return json.loads(data_path.read_text(encoding="utf-8"))


def ensure_mindmap(
    data_path: Path,
    site_name: str | None = None,
    base_url: str = "",
    from_sitemap_json: Path | None = None,
    from_urls: Path | None = None,
    from_dir: Path | None = None,
    live_sitemap: bool = False,
    html_out: Path | None = None,
    md_out: Path | None = None,
) -> dict:
    """Create initial mindmap on first use if missing; preserve existing mindmap untouched."""
    if data_path.is_file():
        data = load_data(data_path)
        return {
            "created": False,
            "json": str(data_path),
            "html": str(html_out or data_path.with_suffix(".html")),
            "markdown": str(md_out or data_path.with_suffix(".md")),
            "stats": compute_stats(data),
        }

    resolved_base = base_url
    entries: list[tuple[str, str]] = []
    warnings: list[str] = []

    if from_sitemap_json and from_sitemap_json.is_file():
        detected_base, raw_urls = extract_urls_from_sitemap_json(from_sitemap_json)
        resolved_base = resolved_base or detected_base
        entries.extend((u, "From sitemap") for u in raw_urls)
    if from_urls and from_urls.is_file():
        for line in from_urls.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if line and not line.startswith("#"):
                entries.append((line, ""))
    if from_dir and from_dir.is_dir():
        entries.extend(scan_local_site_routes(from_dir))
    if live_sitemap and resolved_base and not entries:
        live_urls, err = discover_live_sitemap_urls(resolved_base)
        if live_urls:
            entries.extend((u, "From live sitemap") for u in live_urls)
        elif err:
            warnings.append(f"Live sitemap skipped: {err}")

    resolved_name = site_name or infer_site_name(resolved_base, fallback="Website")
    data = create_skeleton(resolved_name, resolved_base)
    if not entries and resolved_base:
        # At minimum seed the homepage node so the initial mindmap is immediately useful
        entries.append(("/", "Homepage"))
    for raw_u, hint in entries:
        upsert_page(data, path=raw_u, sub=f"{normalize_path(raw_u)} · {hint}" if hint else normalize_path(raw_u))

    out = save_and_render(data, data_path, html_out, md_out)
    out["created"] = True
    if warnings:
        out["warnings"] = warnings
    return out


def sync_urls_incremental(
    data: dict,
    urls: list[str],
    source_hint: str = "Synced from sitemap",
) -> dict:
    """Add newly discovered URLs without overwriting existing custom labels/categories/notes."""
    added: list[str] = []
    skipped = 0
    for raw_u in urls:
        norm = normalize_path(raw_u)
        if has_path(data, norm):
            skipped += 1
            continue
        upsert_page(data, path=raw_u, sub=f"{norm} · {source_hint}")
        added.append(norm)
    return {"added_count": len(added), "skipped_existing": skipped, "added_paths": added}


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description="Platform-agnostic website structure mindmap builder & incremental maintainer.")
    p.add_argument("--data", type=Path, default=DEFAULT_DATA_REL, help="Path to mindmap JSON source of truth.")
    p.add_argument("--html-out", type=Path, help="Optional HTML output path (defaults next to --data).")
    p.add_argument("--md-out", type=Path, help="Optional Markdown output path (defaults next to --data).")
    sub = p.add_subparsers(dest="command", required=True)

    pe = sub.add_parser("ensure", help="Auto-create initial mindmap on first use if missing (idempotent).")
    pe.add_argument("--site-name")
    pe.add_argument("--base-url", default="")
    pe.add_argument("--from-sitemap-json", type=Path)
    pe.add_argument("--from-urls", type=Path)
    pe.add_argument("--from-dir", type=Path)
    pe.add_argument("--live-sitemap", action="store_true", help="Attempt live sitemap discovery when --base-url is given.")
    pe.add_argument("--json", action="store_true")

    pb = sub.add_parser("build", help="Create or rebuild a site mindmap from scratch.")
    pb.add_argument("--site-name", required=True)
    pb.add_argument("--base-url", default="")
    pb.add_argument("--from-sitemap-json", type=Path)
    pb.add_argument("--from-urls", type=Path)
    pb.add_argument("--from-dir", type=Path)
    pb.add_argument("--live-sitemap", action="store_true")
    pb.add_argument("--json", action="store_true")

    psync = sub.add_parser("sync-sitemap", help="Incrementally add new URLs from sitemap JSON or URL list while preserving existing edits.")
    psync.add_argument("--from-sitemap-json", type=Path)
    psync.add_argument("--from-urls", type=Path)
    psync.add_argument("--site-name")
    psync.add_argument("--base-url", default="")
    psync.add_argument("--json", action="store_true")

    pa = sub.add_parser("add-page", help="Add or update a single page (auto-creates mindmap on first use if missing).")
    pa.add_argument("--path", required=True, help="URL or path of the new/updated page.")
    pa.add_argument("--title", help="Display title of the page.")
    pa.add_argument("--category", help="Target category id or label (e.g. resources, catalog, brand).")
    pa.add_argument("--parent-path", help="Optional parent page path to nest under.")
    pa.add_argument("--type", dest="page_type", help="Node type (article, product, collection, page, policy, system).")
    pa.add_argument("--tag", help="Short badge text.")
    pa.add_argument("--sub", help="Subtitle / description.")
    pa.add_argument("--url", help="Explicit full URL override.")
    pa.add_argument("--site-name", help="Used only when auto-creating the mindmap on first use.")
    pa.add_argument("--base-url", default="", help="Used only when auto-creating the mindmap on first use.")
    pa.add_argument("--orphan", action="store_true", help="Place this page in the dedicated Orphan Pages category.")
    pa.add_argument("--json", action="store_true")

    po = sub.add_parser("mark-orphan", help="Move an existing page into the Orphan Pages category.")
    po.add_argument("--path", required=True)
    po.add_argument("--reason", default="未挂入导航或站内链入的孤岛页面")
    po.add_argument("--json", action="store_true")

    pr = sub.add_parser("remove-page", help="Remove a deleted page from the mindmap and regenerate HTML/MD.")
    pr.add_argument("--path", required=True)
    pr.add_argument("--json", action="store_true")

    p_ren = sub.add_parser("render", help="Re-render HTML and Markdown from the JSON data file.")
    p_ren.add_argument("--json", action="store_true")

    ps = sub.add_parser("stats", help="Show page counts and orphan page summary.")
    ps.add_argument("--json", action="store_true")

    return p


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)

    if args.command == "ensure":
        out = ensure_mindmap(
            data_path=args.data,
            site_name=args.site_name,
            base_url=args.base_url,
            from_sitemap_json=args.from_sitemap_json,
            from_urls=args.from_urls,
            from_dir=args.from_dir,
            live_sitemap=bool(args.live_sitemap),
            html_out=args.html_out,
            md_out=args.md_out,
        )
        msg = f"{'Created' if out['created'] else 'Existing'} mindmap: {out['html']} ({out['stats']['total_pages']} pages)"
        print(json.dumps(out, indent=2, ensure_ascii=False) if args.json else msg)
        return 0

    if args.command == "build":
        if args.data.is_file():
            args.data.unlink()
        out = ensure_mindmap(
            data_path=args.data,
            site_name=args.site_name,
            base_url=args.base_url,
            from_sitemap_json=args.from_sitemap_json,
            from_urls=args.from_urls,
            from_dir=args.from_dir,
            live_sitemap=bool(args.live_sitemap),
            html_out=args.html_out,
            md_out=args.md_out,
        )
        print(json.dumps(out, indent=2, ensure_ascii=False) if args.json else f"Built mindmap: {out['html']} ({out['stats']['total_pages']} pages)")
        return 0

    if args.command == "sync-sitemap":
        urls: list[str] = []
        detected_base = args.base_url
        if args.from_sitemap_json:
            b, u = extract_urls_from_sitemap_json(args.from_sitemap_json)
            detected_base = detected_base or b
            urls.extend(u)
        if args.from_urls:
            urls.extend(
                line.strip()
                for line in args.from_urls.read_text(encoding="utf-8").splitlines()
                if line.strip() and not line.strip().startswith("#")
            )
        if not args.data.is_file():
            data = create_skeleton(args.site_name or infer_site_name(detected_base), detected_base)
        else:
            data = load_data(args.data)
            if detected_base and not data.get("base_url"):
                data["base_url"] = detected_base.rstrip("/")
        sync_info = sync_urls_incremental(data, urls)
        out = save_and_render(data, args.data, args.html_out, args.md_out)
        payload = {**sync_info, **out}
        print(json.dumps(payload, indent=2, ensure_ascii=False) if args.json else f"Synced +{sync_info['added_count']} pages -> {out['html']}")
        return 0

    if args.command == "add-page":
        auto_created = False
        if not args.data.is_file():
            inferred_base = args.base_url
            if not inferred_base and args.path.startswith(("http://", "https://")):
                p = urlparse(args.path)
                inferred_base = f"{p.scheme}://{p.netloc}"
            elif not inferred_base and args.url and args.url.startswith(("http://", "https://")):
                p = urlparse(args.url)
                inferred_base = f"{p.scheme}://{p.netloc}"
            data = create_skeleton(args.site_name or infer_site_name(inferred_base), inferred_base)
            auto_created = True
        else:
            data = load_data(args.data)

        node = upsert_page(
            data,
            path=args.path,
            title=args.title,
            category=args.category,
            parent_path=args.parent_path,
            page_type=args.page_type,
            tag=args.tag,
            sub=args.sub,
            url=args.url,
            orphan=bool(args.orphan),
        )
        out = save_and_render(data, args.data, args.html_out, args.md_out)
        payload = {"auto_created": auto_created, "node": node, **out}
        print(json.dumps(payload, indent=2, ensure_ascii=False) if args.json else f"Upserted {node['path']} -> {out['html']}")
        return 0

    if args.command == "mark-orphan":
        data = load_data(args.data)
        norm = normalize_path(args.path)
        existing = _remove_path_everywhere(data, norm)
        if not existing:
            print(f"Page not found in mindmap: {norm}", file=sys.stderr)
            return 1
        node = upsert_page(
            data,
            path=norm,
            title=existing.get("label"),
            page_type=existing.get("type"),
            tag="孤岛",
            sub=f"{norm} · {args.reason}",
            url=existing.get("url"),
            orphan=True,
        )
        out = save_and_render(data, args.data, args.html_out, args.md_out)
        print(json.dumps({"node": node, **out}, indent=2, ensure_ascii=False) if args.json else f"Moved {norm} to Orphan Pages")
        return 0

    if args.command == "remove-page":
        data = load_data(args.data)
        norm = normalize_path(args.path)
        removed = _remove_path_everywhere(data, norm)
        if not removed:
            print(f"Page not found in mindmap: {norm}", file=sys.stderr)
            return 1
        data["updated_at"] = now_date()
        out = save_and_render(data, args.data, args.html_out, args.md_out)
        print(json.dumps({"removed": norm, **out}, indent=2, ensure_ascii=False) if args.json else f"Removed {norm}")
        return 0

    if args.command == "render":
        data = load_data(args.data)
        out = save_and_render(data, args.data, args.html_out, args.md_out)
        print(json.dumps(out, indent=2, ensure_ascii=False) if args.json else f"Rendered {out['html']} and {out['markdown']}")
        return 0

    if args.command == "stats":
        data = load_data(args.data)
        stats = compute_stats(data)
        print(json.dumps(stats, indent=2, ensure_ascii=False) if args.json else f"{stats['site_name']}: {stats['total_pages']} pages ({stats['orphan_count']} orphans)")
        return 0

    return 1


if __name__ == "__main__":
    sys.exit(main())
