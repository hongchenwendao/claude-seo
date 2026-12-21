"""Unit tests for preview branch custom extensions:
1. custom/scripts/agent_skill_sync.py
2. custom/scripts/article_visual.py
3. custom/scripts/site_mindmap.py
"""

from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
CUSTOM_SCRIPTS = REPO_ROOT / "custom" / "scripts"
if str(CUSTOM_SCRIPTS) not in sys.path:
    sys.path.insert(0, str(CUSTOM_SCRIPTS))

import agent_skill_sync as sync_mod  # noqa: E402
import article_visual as visual_mod  # noqa: E402
import site_mindmap as mindmap_mod  # noqa: E402


class TestMultiAgentSync(unittest.TestCase):
    def test_repo_agy_manifest_covers_all_upstream_and_custom_skills(self) -> None:
        report = sync_mod.compute_diff(REPO_ROOT, target="agy", scope="workspace")
        self.assertEqual(report["missing_count"], 0, f"Unexpected missing skills in agy: {report['missing']}")
        self.assertGreaterEqual(report["installed_count"], 32)
        for name in ("seo", "seo-audit", "seo-shopify", "multi-agent-sync", "seo-article-visual", "seo-site-mindmap"):
            self.assertIn(name, report["present_names"])

    def test_pi_workspace_loads_skill_directories_without_copying(self) -> None:
        report = sync_mod.compute_diff(REPO_ROOT, target="pi", scope="workspace")
        self.assertEqual(report["missing"], [])
        self.assertGreaterEqual(report["installed_count"], 33)

    def test_codex_workspace_covers_all_upstream_and_custom_skills(self) -> None:
        report = sync_mod.compute_diff(REPO_ROOT, target="codex", scope="workspace")
        self.assertEqual(report["missing"], [])
        self.assertGreaterEqual(report["installed_count"], 33)
        for name in ("seo", "seo-audit", "seo-publish", "multi-agent-sync", "seo-article-visual", "seo-site-mindmap"):
            self.assertIn(name, report["present_names"])

    def test_detect_and_convert_claude_only_command_to_agy_skill(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            # Create a repo with an upstream skill and a Claude-only slash command
            (root / "skills" / "seo-demo").mkdir(parents=True)
            (root / "skills" / "seo-demo" / "SKILL.md").write_text(
                "---\nname: seo-demo\ndescription: Demo SEO skill.\n---\n# Demo\n",
                encoding="utf-8",
            )
            (root / ".claude" / "commands" / "mini-trellis").mkdir(parents=True)
            (root / ".claude" / "commands" / "mini-trellis" / "remember.md").write_text(
                "# Remember\n\nSave confirmed decisions into project knowledge.\n",
                encoding="utf-8",
            )

            diff_before = sync_mod.compute_diff(root, target="agy", scope="workspace")
            self.assertTrue(diff_before["first_run"])
            self.assertEqual(diff_before["missing_count"], 2)
            self.assertEqual(diff_before["claude_only_missing_count"], 1)

            # Dry run must not create files
            dry = sync_mod.run_sync(root, "agy", "workspace", set(), set(), (), False, apply=False)
            self.assertEqual(dry["mode"], "dry-run")
            self.assertFalse((root / ".agents" / "skills.json").exists())

            # Apply sync
            applied = sync_mod.run_sync(root, "agy", "workspace", set(), set(), (), False, apply=True)
            self.assertEqual(applied["mode"], "apply")
            self.assertTrue((root / ".agents" / "skills.json").is_file())
            converted = root / ".agents" / "skills" / "mini-trellis-remember" / "SKILL.md"
            self.assertTrue(converted.is_file())
            text = converted.read_text(encoding="utf-8")
            self.assertIn("name: mini-trellis-remember", text)
            self.assertIn("/mini-trellis:remember", text)

            diff_after = sync_mod.compute_diff(root, target="agy", scope="workspace")
            self.assertFalse(diff_after["first_run"])
            self.assertEqual(diff_after["missing_count"], 0)

    def test_sync_to_cursor_and_pi(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "custom" / "skills" / "my-tool").mkdir(parents=True)
            (root / "custom" / "skills" / "my-tool" / "SKILL.md").write_text(
                "---\nname: my-tool\ndescription: Custom tool.\n---\n# Tool\n",
                encoding="utf-8",
            )
            (root / ".claude" / "commands").mkdir(parents=True)
            (root / ".claude" / "commands" / "quick.md").write_text("# Quick\nRun quick check.\n", encoding="utf-8")

            sync_mod.run_sync(root, "cursor", "workspace", set(), set(), (), False, apply=True)
            self.assertTrue((root / ".cursor" / "skills" / "my-tool" / "SKILL.md").is_file())
            self.assertTrue((root / ".cursor" / "skills" / "quick" / "SKILL.md").is_file())

            sync_mod.run_sync(root, "pi", "workspace", set(), set(), (), False, apply=True)
            self.assertTrue((root / ".pi" / "prompts" / "quick.md").is_file())


class TestArticleVisual(unittest.TestCase):
    def test_detect_shopify_and_nextjs_stacks(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            shop_dir = Path(tmp) / "shop"
            (shop_dir / "layout").mkdir(parents=True)
            (shop_dir / "layout" / "theme.liquid").write_text("<html></html>", encoding="utf-8")
            res = visual_mod.detect_site_stack(shop_dir)
            self.assertEqual(res["recommended_platform"], "shopify-html")
            self.assertEqual(res["recommended_output_format"], "semantic-html")

            next_dir = Path(tmp) / "next"
            next_dir.mkdir(parents=True)
            (next_dir / "next.config.mjs").write_text("export default {};", encoding="utf-8")
            (next_dir / "post.mdx").write_text("# Hello\n", encoding="utf-8")
            res2 = visual_mod.detect_site_stack(next_dir)
            self.assertEqual(res2["recommended_platform"], "nextjs-mdx")

    def test_profile_persistence_and_shopify_html_lint(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            cfg_path = root / ".seo-agent" / "article-visual-profile.json"
            self.assertIsNone(visual_mod.load_profile(cfg_path))

            saved = visual_mod.save_profile(
                cfg_path,
                platform="shopify-html",
                site_name="Demo Store",
                domain="demo.example.com",
                accent_color="#D04700",
                callout_mode="two-tier-semantic",
                output_format="semantic-html",
                content_max_width="720px",
                rejected_patterns=["custom card div"],
                notes="Confirmed in test",
            )
            self.assertTrue(saved["confirmed_by_user"])
            loaded = visual_mod.load_profile(cfg_path)
            assert loaded is not None
            self.assertEqual(loaded["design_tokens"]["accent_color"], "#D04700")

            bad_html = root / "bad.html"
            bad_html.write_text(
                '<div class="custom-card" style="color:red">&nbsp;</div>\n'
                '<p><a href="/x"><code>TP-1</code></a></p>\n'
                '<table><thead><tr><th>A</th><th>B</th><th>C</th></tr></thead>'
                '<tbody><tr><th scope="row">Row1</th><td>2</td><td>3</td></tr></tbody></table>\n'
                '<script type="application/ld+json">{}</script>\n',
                encoding="utf-8",
            )
            bad_res = visual_mod.lint_article(bad_html, loaded)
            self.assertFalse(bad_res["passed"])
            rules = {f["rule"] for f in bad_res["findings"]}
            for expected in ("no-nbsp", "no-custom-class", "no-inline-style", "no-code-in-link", "multi-col-row-th", "no-inline-jsonld"):
                self.assertIn(expected, rules)

            good_html = root / "good.html"
            good_html.write_text(
                '<blockquote><p>[!TIP] Check dimensions</p><p>Verify cutout before cutting.</p></blockquote>\n'
                '<blockquote><p>[!WARNING]</p><p>Front panel size is not cutout size.</p></blockquote>\n'
                '<table><thead><tr><th>Option</th><th>Interface</th><th>Best For</th></tr></thead>'
                '<tbody><tr><td><strong>Model A</strong></td><td>USB</td><td>IPC</td></tr></tbody></table>\n',
                encoding="utf-8",
            )
            good_res = visual_mod.lint_article(good_html, loaded)
            self.assertTrue(good_res["passed"], f"Unexpected errors: {good_res['findings']}")
            self.assertEqual(good_res["stats"]["reading_callouts"], 1)
            self.assertEqual(good_res["stats"]["warning_callouts"], 1)

            preview_html = visual_mod.render_preview_html(good_html, loaded, title="Good Guide")
            self.assertIn("enhanceRte", preview_html)
            self.assertIn("#D04700", preview_html)
            self.assertIn("Good Guide", preview_html)

    def test_markdown_lint_and_preview(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            md_file = Path(tmp) / "post.md"
            md_file.write_text(
                "# Title\n\n> [!NOTE]\n> Helpful note.\n\n| A | B |\n| --- | --- |\n| 1 | 2 |\n",
                encoding="utf-8",
            )
            profile = visual_mod.PLATFORM_DEFAULTS["markdown"]
            res = visual_mod.lint_article(md_file, profile)
            self.assertTrue(res["passed"])
            self.assertEqual(res["stats"]["reading_callouts"], 1)
            html_out = visual_mod.render_preview_html(md_file, profile)
            self.assertIn("<table>", html_out)


class TestSiteMindmap(unittest.TestCase):
    def test_build_add_orphan_move_and_render(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            data_path = root / "site-mindmap.json"
            sitemap_json = root / "sitemap.json"
            sitemap_json.write_text(
                json.dumps(
                    {
                        "url": "https://example.com",
                        "expanded": {
                            "files": [
                                {
                                    "urls": [
                                        "https://example.com/",
                                        "https://example.com/collections/keyboards",
                                        "https://example.com/products/kb-001",
                                        "https://example.com/blogs/news/guide-1",
                                        "https://example.com/unclassified-landing",
                                    ]
                                }
                            ]
                        },
                    }
                ),
                encoding="utf-8",
            )

            base_url, urls = mindmap_mod.extract_urls_from_sitemap_json(sitemap_json)
            self.assertEqual(base_url, "https://example.com")
            data = mindmap_mod.create_skeleton("Example", base_url)
            for u in urls:
                mindmap_mod.upsert_page(data, path=u)

            stats = mindmap_mod.compute_stats(data)
            self.assertEqual(stats["total_pages"], 5)
            # `/unclassified-landing` should be auto-classified as orphan
            self.assertEqual(stats["orphan_count"], 1)

            # Incrementally add a new blog post under resources
            mindmap_mod.upsert_page(
                data,
                path="/blogs/news/new-post",
                title="New Buying Guide",
                category="resources",
                page_type="article",
                tag="Guide",
            )
            self.assertEqual(mindmap_mod.compute_stats(data)["total_pages"], 6)

            # Idempotent update of same path should not duplicate
            mindmap_mod.upsert_page(
                data,
                path="/blogs/news/new-post/",
                title="Updated Buying Guide",
                category="resources",
            )
            self.assertEqual(mindmap_mod.compute_stats(data)["total_pages"], 6)

            # Move previously orphan page into brand category -> orphan count drops to 0
            mindmap_mod.upsert_page(
                data,
                path="/unclassified-landing",
                title="Campaign Landing",
                category="brand",
                orphan=False,
            )
            self.assertEqual(mindmap_mod.compute_stats(data)["orphan_count"], 0)

            out = mindmap_mod.save_and_render(data, data_path)
            html_text = Path(out["html"]).read_text(encoding="utf-8")
            md_text = Path(out["markdown"]).read_text(encoding="utf-8")
            self.assertIn("Updated Buying Guide", html_text)
            self.assertIn("架构视图（折叠明细）", html_text)
            self.assertRegex(html_text, r'<button[^>]+id="btnCollapseAll"[^>]*>折叠全部</button>')
            self.assertIn("拖拽平移 · 滚轮缩放", html_text)
            self.assertIn("孤岛页面 / Orphan Pages", md_text)
            self.assertIn("/blogs/news/new-post", md_text)

    def test_first_use_ensure_and_add_page_auto_create_and_incremental_sync(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            data_path = root / ".seo-agent" / "mindmap" / "site-mindmap.json"

            # 1) Calling add-page via CLI when mindmap does not exist must auto-create it
            rc = mindmap_mod.main(
                [
                    "--data",
                    str(data_path),
                    "add-page",
                    "--path",
                    "https://acme.io/docs/getting-started",
                    "--title",
                    "Getting Started Docs",
                    "--category",
                    "resources",
                    "--sub",
                    "Custom editorial note",
                ]
            )
            self.assertEqual(rc, 0)
            self.assertTrue(data_path.is_file())
            self.assertTrue(data_path.with_suffix(".html").is_file())
            self.assertTrue(data_path.with_suffix(".md").is_file())

            # 2) Calling ensure afterwards must NOT overwrite existing mindmap
            ens = mindmap_mod.ensure_mindmap(data_path, base_url="https://acme.io")
            self.assertFalse(ens["created"])

            # 3) sync-sitemap adds new URLs while preserving existing custom title & note
            urls_file = root / "urls.txt"
            urls_file.write_text(
                "https://acme.io/\n"
                "https://acme.io/pricing\n"
                "https://acme.io/docs/getting-started\n"
                "https://acme.io/mystery-promo\n",
                encoding="utf-8",
            )
            rc2 = mindmap_mod.main(
                [
                    "--data",
                    str(data_path),
                    "sync-sitemap",
                    "--from-urls",
                    str(urls_file),
                ]
            )
            self.assertEqual(rc2, 0)
            saved = mindmap_mod.load_data(data_path)
            stats = mindmap_mod.compute_stats(saved)
            self.assertEqual(stats["total_pages"], 4)
            self.assertEqual(stats["orphan_count"], 1)

            # Verify existing custom title/sub was preserved
            found = mindmap_mod._find_node_by_path(
                [n for c in saved["categories"] for n in c["children"]],
                "/docs/getting-started",
            )
            self.assertIsNotNone(found)
            self.assertEqual(found[2]["label"], "Getting Started Docs")
            self.assertEqual(found[2]["sub"], "Custom editorial note")

    def test_scan_local_nextjs_routes(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            site = Path(tmp)
            (site / "app").mkdir()
            (site / "app" / "page.tsx").write_text("", encoding="utf-8")
            (site / "app" / "(marketing)" / "pricing").mkdir(parents=True)
            (site / "app" / "(marketing)" / "pricing" / "page.tsx").write_text("", encoding="utf-8")
            (site / "content" / "blog").mkdir(parents=True)
            (site / "content" / "blog" / "hello.mdx").write_text("", encoding="utf-8")

            routes = [r for r, _ in mindmap_mod.scan_local_site_routes(site)]
            self.assertIn("/", routes)
            self.assertIn("/pricing", routes)
            self.assertIn("/content/blog/hello", routes)


if __name__ == "__main__":
    unittest.main()
