---
name: seo-article-visual
description: "按当前网站的真实发布格式（Shopify HTML、Next.js MDX、Markdown 或富文本 RTE）与站点预设设计方案，对博客与指南文章的表格、提示框（Callout）、清单和图表进行可视化优化，支持程序化自检与本地 HTML 预览。首次在某网站使用时，先探测技术栈并向用户确认设计方案后再执行。"
---

# 博客与文章可视化优化（Article Visual Optimization）

在创建或优化博客文章、选型指南时，根据网站实际发布格式（Shopify HTML、Next.js MDX、标准 Markdown、WordPress/富文本）和网站预设好的视觉规范，将文字墙升级为易扫读的表格、两档语义 Callout、核对清单和图文模块，同时避免在正文中注入脆弱的自定义 HTML/内联样式。

## 第 1 步：检查站点视觉预设（必过门禁）

动手优化前，先检查当前网站是否已有已确认的视觉预设：

```bash
python3 custom/scripts/article_visual.py show-profile --json
```

### 如果 `exists: false`（该网站首次使用）

1. 自动探测站点技术栈（或结合线上页面/主题 CSS 提取现有设计风格）：
   ```bash
   python3 custom/scripts/article_visual.py detect --site-dir . --json
   ```
2. 向用户展示 **2–3 套贴合该网站现状的可视化设计方案**（明确发布格式、主强调色、正文阅读行宽、Callout 层级、表格和图示风格），**征得用户确认后再动手排版**。
3. 将用户确认的方案（以及明确否决的做法 `--reject`，避免以后重试）保存到 `.seo-agent/article-visual-profile.json`：
   ```bash
   python3 custom/scripts/article_visual.py init-profile \
     --platform shopify-html \
     --site-name "站点名称" \
     --domain "example.com" \
     --accent-color "#D04700" \
     --callout-mode two-tier-semantic
   ```

### 如果 `exists: true`（已有预设）

严格按 `.seo-agent/article-visual-profile.json` 执行，严禁重新引入 `rejected_patterns` 中已否决的写法。

## 第 2 步：按平台规范进行可视化升级

不同平台的具体标签写法参考 [references/platform-patterns.md](./references/platform-patterns.md)。核心通用原则：

1. **打散大段文字墙**：把参数对比、选型决策、操作步骤、避坑清单转化为结构化表格、列表或提示框。
2. **两档语义 Callout（默认推荐）**：
   - **普通阅读档（中性冷灰）**：`[!NOTE]`（背景/摘要）、`[!TIP]`（实用建议/核对清单）；
   - **重点警示档（品牌主色）**：`[!WARNING]`、`[!CAUTION]`（高风险易错提醒，单篇建议 ≤ 2 处以保持视觉层级）；
   - 使用标准 `<blockquote>` 语义标签，不在正文手写自定义 HTML 卡片 `class`。
3. **表格语义防错位规则**：
   - **2 列参数/规格表（HTML）**：第 1 列用 `<th scope="row">`，第 2 列用 `<td>`，配 `<caption>` 注明单位与口径；
   - **3 列及以上对比表（HTML）**：第 1 列用 `<td><strong>...</strong></td>`，**不要用 `<th scope="row">`**（防止命中主题行表头固定宽锁导致其余列被挤压）；
   - 所有表格必须包含 `<thead>` 且列数对齐。
4. **干净行内语义**：
   - 严禁把 `<code>` 嵌套在 `<a>` 内（避免下划线与代码边框冲突）；
   - 零 `&nbsp;` 占位、零内联 `style="..."`（除非预设显式放开）、严禁在文章正文塞入 `<script type="application/ld+json">`；
   - 图片和 `<figure>` 补齐准确 `alt`、`width`/`height` 与说明文字 `<figcaption>`。

## 第 3 步：程序化自检与本地预览

交付或发布前，先跑一次规则自检：

```bash
python3 custom/scripts/article_visual.py lint path/to/article-draft.html --json
```

生成套用当前站点配色与 Callout 渲染脚本的离线 HTML 预览页，方便在浏览器直观核对排版效果：

```bash
python3 custom/scripts/article_visual.py preview path/to/article-draft.html \
  --output .seo-agent/previews/article-preview.html
```

## 发布后联动

如果这篇文章是网站新增页面，完成后请顺手通过 `/seo-site-mindmap` 将其添加到全站页面思维导图中。
