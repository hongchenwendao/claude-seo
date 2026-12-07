---
name: seo-article-visual
description: >-
  Optimize blog posts and guide articles for visual scannability using the
  site's actual publishing format (Shopify HTML, Next.js MDX, Markdown, or
  rich text) and pre-confirmed site design preset. Transforms dense prose into
  clean tables, two-tier semantic callouts, checklists, and figures, runs
  lint checks, and generates a local HTML preview. On first use for a site,
  inspects the stack and confirms the design plan with the user first.
---

# Blog & Article Visual Optimization

Enhance blog articles and guides so tables, callouts, checklists, figures, and typography match the website's real rendering stack (Shopify HTML, Next.js MDX, Markdown, WordPress/RTE) and confirmed design system—without injecting fragile hand-coded HTML wrappers.

## Step 1: Check Existing Visual Preset (Mandatory Gate)

Always check whether the current website already has a confirmed visual preset:

```bash
python3 custom/scripts/article_visual.py show-profile --json
```

### If `exists: false` (First Time for This Site)

1. Detect the site's actual publishing stack (or inspect its theme/CSS/live page):
   ```bash
   python3 custom/scripts/article_visual.py detect --site-dir . --json
   ```
2. Present **2–3 concrete visual design proposals** grounded in the site's real format and brand tokens (primary/accent color, reading width, callout tiering, table style, figure style) and **ask the user to confirm** before styling or publishing.
3. Save the user's confirmed choice (including any rejected patterns so future sessions never retry them):
   ```bash
   python3 custom/scripts/article_visual.py init-profile \
     --platform shopify-html \
     --site-name "Site Name" \
     --domain "example.com" \
     --accent-color "#D04700" \
     --callout-mode two-tier-semantic
   ```

### If `exists: true` (Preset Already Confirmed)

Follow the saved `.seo-agent/article-visual-profile.json` strictly. Never re-introduce anything listed in `rejected_patterns`.

## Step 2: Apply Platform-Appropriate Visual Upgrades

Consult [references/platform-patterns.md](./references/platform-patterns.md) for platform-specific markup details.

Core visual rules across platforms:

1. **Break walls of text**: Convert dense comparisons, specs, decision criteria, and checklists into scannable tables, concise bullet lists, and callouts.
2. **Two-tier semantic callouts** (default recommended pattern):
   - **Reading tier (neutral/cool)**: `[!NOTE]` (summary/context), `[!TIP]` (practical checklist/advice).
   - **Warning tier (brand accent)**: `[!WARNING]`, `[!CAUTION]` (high-risk mistakes; keep ≤ 2 per article so hierarchy stays sharp).
   - Keep standard `<blockquote>` markup clean (no custom HTML card classes in body).
3. **Table semantics that never break mobile or theme CSS**:
   - **2-column specification tables** (HTML): Use `<th scope="row">` for column 1 and `<td>` for column 2, plus `<caption>` stating units/scope.
   - **3+ column comparison tables** (HTML): Use `<td><strong>...</strong></td>` in column 1 (do **not** use `<th scope="row">`, which triggers fixed-width row-header locks in many themes and squeezes comparison columns).
   - Always include `<thead>` and align column counts cleanly.
4. **Clean inline semantics**:
   - Never nest `<code>` inside `<a>` (prevents underline/pill border collisions).
   - Zero `&nbsp;` spacers, zero inline `style="..."` (unless explicitly enabled by preset), zero inline `<script type="application/ld+json">` inside article body.
   - Every `<figure>` / `<img>` has accurate `alt`, explicit `width`/`height`, and clear `<figcaption>` when illustrative.

## Step 3: Programmatic Visual Lint & Local Preview

Run the deterministic linter against the saved preset before handing off or publishing:

```bash
python3 custom/scripts/article_visual.py lint path/to/article-draft.html --json
```

Generate a standalone browser preview styled with the site's design tokens so the user can visually verify tables, callouts, and reading width before publishing:

```bash
python3 custom/scripts/article_visual.py preview path/to/article-draft.html \
  --output .seo-agent/previews/article-preview.html
```

## After Publishing

If this article creates a new page on the site, immediately register it in the site structure mindmap using `/seo-site-mindmap`.
