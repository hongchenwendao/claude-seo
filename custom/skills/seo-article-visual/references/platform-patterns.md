# Platform-Specific Visual Formatting Patterns

Use the pattern matching `platform` and `output_format` in `.seo-agent/article-visual-profile.json`.

## 1. Shopify HTML (`shopify-html` / `semantic-html`)

- Output pure semantic HTML only: `<p>`, `<h2>`/`<h3>`, `<ul>`/`<ol>`, `<blockquote>`, `<table>`, `<figure>/<figcaption>`, `<code>`, `<details>/<summary>`.
- Zero custom `class` attributes, zero inline `style`, zero `&nbsp;`, zero embedded JSON-LD.
- Two-tier callout inside standard `<blockquote>`:
  ```html
  <blockquote>
    <p>[!TIP] Quick measurement check</p>
    <p>Verify cutout dimensions against the model drawing before cutting the panel.</p>
  </blockquote>
  ```
  Theme progressive JS (`enhanceRteCallouts()`) promotes the prefix to an eyebrow badge and applies neutral vs accent styling; plain `<blockquote>` stays standard.
- 2-column spec table:
  ```html
  <table>
    <caption>Key specifications (metric values are authoritative)</caption>
    <thead>
      <tr><th>Parameter</th><th>Value</th></tr>
    </thead>
    <tbody>
      <tr><th scope="row">Mounting style</th><td>Front panel mount</td></tr>
    </tbody>
  </table>
  ```
- 3+ column comparison table (note `<td><strong>` in column 1, never `<th scope="row">`):
  ```html
  <table>
    <thead>
      <tr><th>Option</th><th>Best For</th><th>Trade-off</th></tr>
    </thead>
    <tbody>
      <tr><td><strong>USB</strong></td><td>Modern IPCs</td><td>Needs USB host port</td></tr>
    </tbody>
  </table>
  ```

## 2. Next.js MDX (`nextjs-mdx` / `mdx`)

- Prefer standard GFM tables and callouts (`> [!NOTE]` / `> [!WARNING]`) or the repository's pre-existing MDX components (`<Callout type="warning">`, `<Figure>`) only if confirmed in `.seo-agent/article-visual-profile.json`.
- Keep frontmatter aligned with the project's Contentlayer / Velite / MDX schema.
- Avoid raw HTML `style="..."` or inline `<script>` tags in MDX.

## 3. Standard Markdown (`markdown` / `gfm-markdown`)

- Use clean GFM tables with aligned columns and concise headers (≤ 3–4 words per column header so narrow viewports stay readable).
- Use GFM alert syntax (`> [!NOTE]`, `> [!TIP]`, `> [!WARNING]`, `> [!CAUTION]`).
- Keep paragraphs concise (3–4 lines max) and insert visual anchors (table, checklist, or callout) every 250–350 words.

## 4. WordPress / Rich-Text CMS (`rich-text` / `semantic-html`)

- Stick to semantic HTML tags that survive CMS sanitizers (`p`, `h2`–`h4`, `table`, `blockquote`, `ul`/`ol`, `figure`/`figcaption`).
- Avoid hand-coded inline CSS grids/cards that break on mobile or get stripped on save.
