# 分平台文章可视化格式参考

按 `.seo-agent/article-visual-profile.json` 中已确认的 `platform` 与 `output_format` 选用对应写法。

## 1. Shopify HTML（`shopify-html` / `semantic-html`）

- 正文仅使用纯语义 HTML：`<p>`、`<h2>`/`<h3>`、`<ul>`/`<ol>`、`<blockquote>`、`<table>`、`<figure>/<figcaption>`、`<code>`、`<details>/<summary>`。
- 零自定义 `class`、零内联 `style`、零 `&nbsp;`、零正文内联 JSON-LD。
- 标准 `<blockquote>` 两档语义 Callout：
  ```html
  <blockquote>
    <p>[!TIP] 选型前核对要点</p>
    <p>动工开孔前务必对照具体型号图纸确认开孔尺寸。</p>
  </blockquote>
  ```
  由主题渐进脚本（如 `enhanceRteCallouts()`）自动把前缀渲染为眉标与对应配色；未带前缀的 `<blockquote>` 保持普通引用样式。
- 2 列规格表：
  ```html
  <table>
    <caption>核心参数（以公制单位为准）</caption>
    <thead>
      <tr><th>参数项</th><th>规格值</th></tr>
    </thead>
    <tbody>
      <tr><th scope="row">安装方式</th><td>前面板安装</td></tr>
    </tbody>
  </table>
  ```
- 3 列及以上对比表（注意首列用 `<td><strong>`，禁用 `<th scope="row">`）：
  ```html
  <table>
    <thead>
      <tr><th>方案</th><th>适用场景</th><th>注意事项</th></tr>
    </thead>
    <tbody>
      <tr><td><strong>USB</strong></td><td>现代工控机</td><td>需确认主机接口供电</td></tr>
    </tbody>
  </table>
  ```

## 2. Next.js MDX（`nextjs-mdx` / `mdx`）

- 优先使用标准 GFM 表格与提示语法（`> [!NOTE]` / `> [!WARNING]`），或仅使用 `.seo-agent/article-visual-profile.json` 中已确认的站点既有 MDX 组件（如 `<Callout>`、`<Figure>`）。
- Frontmatter 与项目现有的 Contentlayer / Velite / MDX schema 保持一致。
- 避免在 MDX 正文里手写内联 `style="..."` 或 `<script>`。

## 3. 标准 Markdown（`markdown` / `gfm-markdown`）

- 使用列数对齐的标准 GFM 表格，表头保持精简（≤ 4 个词），兼顾窄屏展示。
- 使用 GFM Alert 语法（`> [!NOTE]`、`> [!TIP]`、`> [!WARNING]`、`> [!CAUTION]`）。
- 单段控制在 3–4 行以内，每隔约 250–350 词插入一次表格、清单或 Callout 视觉锚点。

## 4. WordPress / 通用富文本 CMS（`rich-text` / `semantic-html`）

- 仅使用能安全通过 CMS 过滤器的标准语义标签（`p`、`h2`–`h4`、`table`、`blockquote`、`ul`/`ol`、`figure`/`figcaption`）。
- 避免手写容易在保存时被清洗或在移动端崩坏的内联布局卡片。
