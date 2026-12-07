---
name: seo-site-mindmap
description: "平台中立的全站页面结构思维导图工具：首次使用时自动创建初版导图（交互式单文件 HTML + 可导入 XMind/Obsidian 的 Markdown 大纲），新建或更新网站页面后自动增量加入导图，并将孤岛页面专门归入「孤岛页面 / Orphan Pages」独立分类。"
---

# 全站页面结构思维导图与增量维护（Site Mindmap）

适用于任何技术栈和类型的网站（SaaS、电商、内容站、文档站、企业官网或自建站）。**第一次使用时自动创建初版导图**，后续每新建、更新或下线页面都能增量同步，保持全站架构一目了然。

## 输出文件（单一事实源）

默认位于 `.seo-agent/mindmap/`：
- `site-mindmap.json` — 结构化树状数据主文件
- `site-mindmap.html` — 离线交互式网页导图（支持拖拽平移、滚轮缩放、实时搜索高亮与自动平移定位、架构视图折叠明细、展开全部、点击 `↗` 打开线上页面、动态图例与页面统计）
- `site-mindmap.md` — 标准 Markdown 大纲（可直接导入 XMind、MindNode、幕布、GitMind、Obsidian、Markmap）

## 1. 首次使用自动创建（`ensure`）

首次为某网站开展 SEO 审计、Sitemap 检查、抓取或新建页面时执行 `ensure`：若 `site-mindmap.json` 尚不存在则自动建出初版导图；若已存在则保持不动（幂等不覆盖）：

```bash
# 通过线上 Sitemap 自动建图（通用任意线上站点）
python3 custom/scripts/site_mindmap.py ensure \
  --base-url "https://example.com" \
  --live-sitemap \
  --json
```

如本地已有 `sitemap_discovery.py` 的 JSON 输出或 URL 列表：

```bash
python3 custom/scripts/site_mindmap.py ensure \
  --site-name "站点名称" \
  --base-url "https://example.com" \
  --from-sitemap-json /tmp/sitemap.json \
  --json
```

## 2. 新建或更新页面后自动增量添加（`add-page`）

每当网站新增或更新页面（文章、指南、产品/服务、分类、着陆页、政策页），立即加入导图。即使之前从未建过导图，`add-page` 也会**自动初始化导图**而不会报错：

```bash
python3 custom/scripts/site_mindmap.py add-page \
  --path /blogs/guides/how-to-choose \
  --title "选型指南标题" \
  --category resources \
  --type article \
  --tag "指南" \
  --sub "关联分类页的新增指南"
```

- 用 `--parent-path` 可挂载到指定父页面下方；
- 对已存在的 `--path` 重复执行会原地更新信息（不产生重复节点）并自动重新渲染 HTML 与 Markdown。

## 3. 保留式增量同步 Sitemap（`sync-sitemap`）

网站批量新增页面后，用最新 Sitemap 增量补齐新 URL，同时**保留你已手动编辑的标题、备注、分类与父子层级**：

```bash
python3 custom/scripts/site_mindmap.py sync-sitemap \
  --from-sitemap-json /tmp/sitemap.json \
  --json
```

## 4. 孤岛页面独立分类规则（必守）

凡属于**未挂入正常导航或业务分类的孤岛页面**，不得混入正常分类，必须归入独立的 **「孤岛页面 / Orphan Pages」** 分支集中展示：

```bash
python3 custom/scripts/site_mindmap.py add-page \
  --path /landing/unlinked-promo \
  --title "未挂内链的活动页" \
  --orphan \
  --sub "暂未接入导航或站内链接"
```

把已有页面改标为孤岛页面：

```bash
python3 custom/scripts/site_mindmap.py mark-orphan --path /some-unlinked-page
```

后续补齐分类和内链后，重新执行 `add-page` 并指定正常 `--category`（不加 `--orphan`），即可自动从「孤岛页面」迁回正常分支。

## 5. 删除下线页面与查看统计

```bash
python3 custom/scripts/site_mindmap.py remove-page --path /old-page
python3 custom/scripts/site_mindmap.py stats --json
```
