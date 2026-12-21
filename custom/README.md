# Preview 分支自定义扩展说明

本分支（`preview`）基于上游 [`AgriciDaniel/claude-seo`](https://github.com/AgriciDaniel/claude-seo) 扩展。所有自研内容全部放在独立的 `.agents/`、`.pi/` 和 `custom/` 目录中，**不改动上游任何原有文件**，后续拉取上游更新几乎零冲突。

---

## 一、本分支新增能力

1. **多 Agent 技能桥接与同步（`/multi-agent-sync`）**
   - `.agents/skills.json` + `.agents/agents.json`：将 30 个上游技能的中文入口（`custom/skills-zh/`，执行时自动加载最新上游 `skills/` 正文）与自研 3 个技能（`custom/skills/`）共 33 个中文 Skill 及 20 个 `agents/` 挂载到 Antigravity（`agy`）。
   - `.agents/rules/preview-platform-bridge.md`：在非 Claude Code 宿主中自动解析 `./scripts/claude-seo` 路径，并在首次使用时主动检测提示缺失的 Claude 独有指令。
   - `custom/scripts/agent_skill_sync.py`：支持扫描、差异对比、格式转换与同步到 `agy`、`codex`、`cursor`、`pi`、`claude`、`gemini`。

2. **博客与文章可视化优化（`/seo-article-visual`）**
   - `custom/scripts/article_visual.py`：支持 Shopify HTML、Next.js MDX、Markdown、富文本 RTE；首次使用先探测技术栈并向用户确认设计预设（保存到 `.seo-agent/article-visual-profile.json`），支持程序化 `lint` 自检与本地离线 HTML 预览。

3. **平台中立全站页面思维导图（`/seo-site-mindmap`）**
   - `custom/scripts/site_mindmap.py`：首次使用自动创建初版导图（`ensure` / `add-page` 兜底），新建页面自动增量更新，`sync-sitemap` 保留人工备注增量合并，孤岛页面统一归入 **「孤岛页面 / Orphan Pages」** 独立分支。
   - 同步输出 `.seo-agent/mindmap/site-mindmap.json` + 交互式离线 `site-mindmap.html` + 可导入 XMind/Obsidian 的 `site-mindmap.md`。

4. **通用执行与研究规则**
   - `.agents/rules/seo-operating-rules.md`：严禁数据造假、Google 优先（支持其他引擎补充）、DataForSEO 调用前先通知并统计使用情况、遇阻默认跳过不卡死。

---

## 二、全量 33 个快捷指令（Skill）中文速查表

在 `agy` 中输入 `/` 即可直接触发以下全部 33 个指令（全部在 `/` 下拉列表中显示中文简介；上游 `skills/` 原文件保持未修改，确保合并上游零冲突）：

**Pi**：在 `seo-agent-v2/` 根目录启动 Pi 并信任该项目，已有会话执行 `/reload`。项目级 [`.pi/settings.json`](../.pi/settings.json) 直接加载 `custom/skills-zh/` 和 `custom/skills/`，无需复制。下表中的命令在 Pi 中加 `skill:` 前缀，例如 `/skill:seo-audit https://example.com`。

**Codex**：`.agents/skills/` 已通过相对软链接零拷贝指向 `custom/skills-zh/*` 与 `custom/skills/*`（连同 `mini-trellis-*`），在 `seo-agent-v2/` 根目录启动 Codex 即可用 `$seo-*` 直接调用全部 33 个 SEO 技能；非 Claude 宿主的 `./scripts/claude-seo` 路径桥接已写入根目录 `AGENTS.md`。

### 自研扩展（3 个）
| 快捷指令 | 中文说明 |
| --- | --- |
| `/multi-agent-sync` | 多 Agent 技能与 Claude 独有快捷指令检测、转换与同步 |
| `/seo-article-visual` | 博客与指南文章可视化优化（分平台、首次确认设计方案、自检与预览） |
| `/seo-site-mindmap` | 全站页面结构思维导图自动创建、新建页面增量追加与孤岛页面分类 |

### 上游核心 SEO 技能（30 个）
| 快捷指令 | 中文说明 |
| --- | --- |
| `/seo` | SEO 综合总入口与自动路由分发 |
| `/seo-audit` | 全站综合 SEO 审计（多子代理并行分析） |
| `/seo-page` | 单页深度 SEO 检查 |
| `/seo-technical` | 技术 SEO 审计（抓取、索引、传输安全、CWV 等九大维度） |
| `/seo-content` | 页面内容质量、E-E-A-T、可读性与去 AI 味检查 |
| `/seo-content-brief` | 竞品驱动的 SEO 内容简报与分节大纲生成 |
| `/seo-schema` | Schema.org 结构化数据检测、校验与生成 |
| `/seo-sitemap` | XML Sitemap 发现、展开质量分析与生成 |
| `/seo-images` | 图片 SEO 审计、格式体积优化与 Image SERP 分析 |
| `/seo-geo` | AI 搜索 / GEO（AI Overviews、ChatGPT、Perplexity）引用优化 |
| `/seo-agentic` | AI Agent 可访问性审计（WebMCP、可访问性树、Markdown、llms.txt） |
| `/seo-cluster` | 基于 SERP 重叠度的语义关键词聚类与内容架构规划 |
| `/seo-sxo` | 搜索体验优化（页面意图、用户任务与转化阻力分析） |
| `/seo-drift` | 线上 SEO 变更基线采集与漂移对比监测 |
| `/seo-plan` | 分行业战略级 SEO 规划 |
| `/seo-programmatic` | 规模化/程序化 SEO（pSEO）规划与薄内容风险评估 |
| `/seo-publish` | 已有 Markdown/MDX 博客文章的发布前校验、Git 分支提交与 PR 准备 |
| `/seo-competitor-pages` | 竞品对比页与替代页研究与生成 |
| `/seo-ecommerce` | 电商 SEO（商品 Schema、Merchant 清单与电商平台数据） |
| `/seo-shopify` | Shopify 店铺签名抓取与专项审计 |
| `/seo-local` | 本地 SEO（GBP、NAP 一致性、评价与本地搜索） |
| `/seo-maps` | 地图排名情报（Geo-grid、GBP 与本地竞品） |
| `/seo-hreflang` | 多语言/国际化 hreflang 审计与配置生成 |
| `/seo-google` | Google SEO API 集成（GSC、PageSpeed、CrUX、GA4、报告生成） |
| `/seo-backlinks` | 外链档案分析与有效外链核验 |
| `/seo-flow` | FLOW 框架工作流提示词与同步工具 |
| `/seo-dataforseo` | DataForSEO 实时 SEO 数据接口扩展 |
| `/seo-bing` | Bing Webmaster 数据与 IndexNow 提交扩展 |
| `/seo-posthog` | PostHog 分析数据 MCP 扩展 |
| `/seo-image-gen` | SEO 配图 AI 生成与编辑扩展 |

---

## 三、常用校验与上游同步命令

```bash
# 运行自定义单元测试（仅依赖 Python 标准库）
PYTHONDONTWRITEBYTECODE=1 python3 -m unittest discover -s custom/tests -v

# 检查 Pi、agy 与 Codex 技能覆盖情况
python3 custom/scripts/agent_skill_sync.py diff --target pi --scope workspace
python3 custom/scripts/agent_skill_sync.py diff --target agy --scope workspace
python3 custom/scripts/agent_skill_sync.py diff --target codex --scope workspace

# 验证上游一致性与可移植性检查保持通过
python3 scripts/consistency_check.py
python3 scripts/portability_check.py
```

同步上游最新版本：

```bash
git checkout main
git fetch upstream
git merge --ff-only upstream/main
git push origin main

git checkout preview
git merge main
```
