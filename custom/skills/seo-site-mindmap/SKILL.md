---
name: seo-site-mindmap
description: >-
  Automatically create on first use and incrementally maintain a
  platform-agnostic website structure mindmap (interactive single-file HTML
  and XMind/Obsidian-compatible Markdown outline). Adds newly created or
  updated pages automatically and groups orphan pages in a dedicated Orphan
  Pages category.
---

# Site Structure Mindmap & Incremental Page Tracking

Platform-agnostic site architecture mindmap (works for any website: SaaS, e-commerce, content site, docs, B2B, or custom stack). Automatically creates the initial mindmap on first use and keeps it updated as new pages are added.

## Outputs (Single Source of Truth)

Default location: `.seo-agent/mindmap/`
- `site-mindmap.json` — structured tree source of truth
- `site-mindmap.html` — offline interactive mindmap (drag/zoom, real-time search with auto-expand & auto-pan, structure view collapsing detail lists, outbound `↗` links, color legend, live page stats)
- `site-mindmap.md` — standard Markdown hierarchy (importable into XMind, MindNode, 幕布, Obsidian, Markmap)

## 1. First-Use Auto-Creation (`ensure`)

Whenever working on a website for the first time (during initial SEO audit, sitemap analysis, page review, or first page creation), run `ensure`. If `.seo-agent/mindmap/site-mindmap.json` already exists, `ensure` leaves it untouched; if missing, it automatically builds the initial mindmap:

```bash
# Auto-create from live sitemap discovery (works for any live website)
python3 custom/scripts/site_mindmap.py ensure \
  --base-url "https://example.com" \
  --live-sitemap \
  --json
```

Or auto-create from an already-fetched sitemap JSON or URL list:

```bash
python3 custom/scripts/site_mindmap.py ensure \
  --site-name "Example Site" \
  --base-url "https://example.com" \
  --from-sitemap-json /tmp/sitemap.json \
  --json
```

## 2. Incrementally Add / Update New Pages (`add-page`)

Whenever a new page (blog post, guide, product/service page, collection, landing page, or policy page) is created or updated, immediately register it. If the mindmap does not exist yet, `add-page` **auto-creates** it instead of failing:

```bash
python3 custom/scripts/site_mindmap.py add-page \
  --path /blogs/guides/how-to-choose \
  --title "How to Choose Guide" \
  --category resources \
  --type article \
  --tag "Guide" \
  --sub "Buying guide linked from category hub"
```

- Nest under an existing parent node with `--parent-path /blogs/guides`.
- Re-running `add-page` for an existing `--path` updates it in place without duplicates and regenerates `site-mindmap.html` + `site-mindmap.md`.

## 3. Incremental Sitemap Sync (`sync-sitemap`)

After a site adds multiple pages, incrementally merge newly discovered URLs while preserving all existing custom titles, notes, categories, and hierarchy:

```bash
python3 custom/scripts/site_mindmap.py sync-sitemap \
  --from-sitemap-json /tmp/sitemap.json \
  --json
```

## 4. Orphan Page Rule (Mandatory)

Any page that is **not linked into normal site navigation or business categories** must never be mixed into normal branches. Always place it in the dedicated **孤岛页面 / Orphan Pages** branch:

```bash
python3 custom/scripts/site_mindmap.py add-page \
  --path /landing/unlinked-promo \
  --title "Unlinked Promo Page" \
  --orphan \
  --sub "No internal links yet"
```

To reclassify an existing page as orphan:

```bash
python3 custom/scripts/site_mindmap.py mark-orphan --path /some-unlinked-page
```

Once internal links or category membership are added later, run `add-page` with its normal `--category` (without `--orphan`) to move it cleanly out of Orphan Pages.

## 5. Remove Deleted Pages & Inspect Stats

```bash
python3 custom/scripts/site_mindmap.py remove-page --path /old-page
python3 custom/scripts/site_mindmap.py stats --json
```
