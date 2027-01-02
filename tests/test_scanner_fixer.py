"""Unit tests for OpenA11y scanner, reporters, and auto-fixer."""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from opena11y.fixer import fix_path, interactive_fix, preview_fixes
from opena11y.models import AuditSummary
from opena11y.reporters import format_json, format_markdown, format_text
from opena11y.scanner import scan_path, watch_path


class ScannerAndFixerTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp_dir = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp_dir.name)
        self.sample = self.root / "index.html"
        self.sample.write_text(
            "<html><head><title>Hi</title></head><body><main><img src='a.png'></main></body></html>",
            encoding="utf-8",
        )

    def tearDown(self) -> None:
        self.tmp_dir.cleanup()

    def test_scan_and_reporters(self) -> None:
        summary = scan_path(self.root)
        self.assertEqual(len(summary.files), 1)
        self.assertEqual(summary.total_issues, 2)
        self.assertEqual(summary.average_score, 75)

        text_out = format_text(summary)
        self.assertIn("Average Score: 75/100", text_out)

        json_out = json.loads(format_json(summary))
        self.assertEqual(json_out["total_issues"], 2)

        md_out = format_markdown(summary)
        self.assertIn("# OpenA11y Accessibility Report", md_out)

    def test_fixer_dry_run_and_apply(self) -> None:
        dry_changes = fix_path(self.sample, apply=False, default_lang="vi")
        self.assertEqual(len(dry_changes), 2)
        self.assertNotIn('lang="vi"', self.sample.read_text(encoding="utf-8"))

        applied = fix_path(self.sample, apply=True, default_lang="vi")
        self.assertEqual(len(applied), 2)
        updated_summary = scan_path(self.sample)
        self.assertEqual(updated_summary.total_issues, 0)
        self.assertEqual(updated_summary.average_score, 100)

    def test_fixer_removes_viewport_zoom_block(self) -> None:
        vp = self.root / "viewport.html"
        vp.write_text(
            '<html lang="en"><head><title>VP</title>'
            '<meta name="viewport" content="width=device-width, initial-scale=1.0, user-scalable=no">'
            '</head><body><main>Ok</main></body></html>',
            encoding="utf-8",
        )
        changes = fix_path(vp, apply=True)
        self.assertEqual(len(changes), 1)
        self.assertEqual(changes[0].rule_id, "meta-viewport-zoom")
        self.assertEqual(scan_path(vp).total_issues, 0)

        vp_frac = self.root / "viewport_frac.html"
        vp_frac.write_text(
            '<html lang="en"><head><title>VP</title>'
            '<meta name="viewport" content="width=device-width, maximum-scale=1.5">'
            '</head><body><main>Ok</main></body></html>',
            encoding="utf-8",
        )
        self.assertEqual(len(fix_path(vp_frac, apply=True)), 1)
        self.assertEqual(scan_path(vp_frac).total_issues, 0)

        vp_ok = self.root / "viewport_ok.html"
        orig_ok = '<html lang="en"><head><title>VP</title><meta name="viewport" content="width=device-width,initial-scale=1,maximum-scale=5"></head><body><main>Ok</main></body></html>'
        vp_ok.write_text(orig_ok, encoding="utf-8")
        self.assertEqual(fix_path(vp_ok, apply=True), [])
        self.assertEqual(vp_ok.read_text(encoding="utf-8"), orig_ok)

    def test_fixer_repairs_empty_html_lang(self) -> None:
        empty_lang = self.root / "empty-lang.html"
        empty_lang.write_text(
            '<html lang=""><head><title>Empty Lang</title></head><body><main>Hi</main></body></html>',
            encoding="utf-8",
        )
        changes = fix_path(empty_lang, apply=True, default_lang="es")
        self.assertEqual(len(changes), 1)
        self.assertEqual(changes[0].rule_id, "html-lang")
        self.assertIn('<html lang="es">', empty_lang.read_text(encoding="utf-8"))
        self.assertEqual(scan_path(empty_lang).total_issues, 0)

    def test_fixer_normalizes_underscore_lang_and_respects_config(self) -> None:
        underscore_lang = self.root / "underscore.html"
        underscore_lang.write_text(
            '<html lang="en_US"><head><title>Locale</title></head><body><main>Hi</main></body></html>',
            encoding="utf-8",
        )
        changes = fix_path(underscore_lang, apply=True)
        self.assertEqual(len(changes), 1)
        self.assertEqual(changes[0].rule_id, "html-lang-valid")
        self.assertIn('<html lang="en-US">', underscore_lang.read_text(encoding="utf-8"))
        self.assertEqual(scan_path(underscore_lang).total_issues, 0)

        (self.root / ".opena11yignore").write_text("ignored.html\n", encoding="utf-8")
        ignored = self.root / "ignored.html"
        ignored.write_text("<html><head><title>Ignored</title></head><body><main>Hi</main></body></html>", encoding="utf-8")
        disabled_changes = fix_path(self.root, apply=False, disabled_rules={"html-lang", "img-alt"})
        self.assertEqual(disabled_changes, [])
        all_changes = fix_path(self.root, apply=False)
        self.assertTrue(all(Path(c.file_path).name != "ignored.html" for c in all_changes))

    def test_fixer_data_attrs_semicolon_viewport_hidden_img_and_th_scope(self) -> None:
        edge = self.root / "edge.html"
        edge.write_text(
            '<html data-lang="fr"><head><title>Edge</title>'
            '<meta name="viewport" content="width=device-width; user-scalable=no">'
            '</head><body><main>'
            '<img data-alt="placeholder" src="a.png">'
            '<img src="b.png" aria-hidden="true">'
            '<table><tr><th scope="column">Col</th></tr><tr><td>Val</td></tr></table>'
            '</main></body></html>',
            encoding="utf-8",
        )
        changes = fix_path(edge, apply=True, default_lang="en")
        self.assertEqual(
            [c.rule_id for c in changes],
            ["html-lang", "meta-viewport-zoom", "img-alt", "table-headers"],
        )
        fixed = edge.read_text(encoding="utf-8")
        self.assertIn('<html lang="en" data-lang="fr">', fixed)
        self.assertIn('<th scope="col">', fixed)
        self.assertNotIn("user-scalable=no", fixed)
        self.assertEqual(scan_path(edge).total_issues, 0)

    def test_fixer_xml_lang_solo_viewport_rows_scope_and_video_autoplay(self) -> None:
        doc = self.root / "media.html"
        doc.write_text(
            '<html xml:lang="fr_CA"><head><title>Media</title>'
            '<meta name="viewport" content="user-scalable=no">'
            '</head><body><main>'
            '<table><tr><th scope="rows">Row</th><td>Val</td></tr></table>'
            '<video autoplay><track kind="captions" src="c.vtt" srclang="fr"></video>'
            '</main></body></html>',
            encoding="utf-8",
        )
        changes = fix_path(doc, apply=True, default_lang="en")
        self.assertEqual(
            [c.rule_id for c in changes],
            ["html-lang", "meta-viewport-zoom", "table-headers", "media-autoplay"],
        )
        fixed = doc.read_text(encoding="utf-8")
        self.assertIn('<html lang="fr-CA" xml:lang="fr_CA">', fixed)
        self.assertIn('content="width=device-width, initial-scale=1"', fixed)
        self.assertIn('<th scope="row">', fixed)
        self.assertIn("<video autoplay muted>", fixed)
        self.assertEqual(scan_path(doc).total_issues, 0)

    def test_preview_fixes_and_interactive_fix(self) -> None:
        second = self.root / "second.html"
        second.write_text(
            "<html><head><title>Two</title></head><body><main>Hi</main></body></html>",
            encoding="utf-8",
        )
        previews = preview_fixes(self.root, default_lang="en")
        self.assertEqual(len(previews), 2)
        self.assertIn("--- a/", previews[0].unified_diff)
        self.assertIn('+<html lang="en">', previews[0].unified_diff)

        # Interactive: skip first ('n'), apply second ('y')
        answers = iter(["n", "y"])
        logs: list[str] = []
        applied = interactive_fix(
            self.root,
            default_lang="en",
            input_fn=lambda _prompt: next(answers),
            output_fn=logs.append,
        )
        self.assertEqual(len(applied), 1)
        self.assertNotIn('lang="en"', self.sample.read_text(encoding="utf-8"))
        self.assertIn('lang="en"', second.read_text(encoding="utf-8"))
        self.assertTrue(any("[Skipped]" in line for line in logs))
        self.assertTrue(any("[Applied]" in line for line in logs))

    def test_watch_path_detects_html_and_css_changes(self) -> None:
        css_file = self.root / "styles.css"
        css_file.write_text(".text { color: #111111; background-color: #ffffff; }", encoding="utf-8")
        self.sample.write_text(
            "<html lang='en'><head><title>Watch</title><link rel='stylesheet' href='styles.css'></head>"
            "<body><main><p class='text'>Hello</p></main></body></html>",
            encoding="utf-8",
        )
        events: list[tuple[int, list[str]]] = []
        poll_step = {"count": 0}

        def _fake_sleep(_interval: float) -> None:
            poll_step["count"] += 1
            if poll_step["count"] == 1:
                # Poll 1: no changes -> should not trigger a rescan
                return
            if poll_step["count"] == 2:
                # Poll 2: edit CSS to introduce contrast failure
                css_file.write_text(".text { color: #aaaaaa; background-color: #ffffff; }", encoding="utf-8")
                return
            if poll_step["count"] == 3:
                # Poll 3: add a new HTML file
                (self.root / "extra.html").write_text(
                    "<html><head><title>Extra</title></head><body><main>Hi</main></body></html>",
                    encoding="utf-8",
                )
                return

        scans = watch_path(
            self.root,
            interval=0.1,
            max_cycles=3,
            sleep_fn=_fake_sleep,
            on_result=lambda summary, changed: events.append((summary.total_issues, [p.name for p in changed])),
        )
        self.assertEqual(scans, 3)
        self.assertEqual(events[0], (0, []))
        self.assertEqual(events[1], (1, ["styles.css"]))
        self.assertEqual(events[2], (2, ["extra.html"]))

        with self.assertRaises(ValueError):
            watch_path(self.root, interval=0)

    def test_fixer_removes_aria_hidden_on_body(self) -> None:
        doc = self.root / "hidden_body.html"
        doc.write_text(
            '<html lang="en"><head><title>Body Hidden</title></head>'
            '<body class="page" aria-hidden="true" id="app"><main>Content</main></body></html>',
            encoding="utf-8",
        )
        changes = fix_path(doc, apply=True)
        self.assertEqual([c.rule_id for c in changes], ["aria-hidden-body"])
        fixed = doc.read_text(encoding="utf-8")
        self.assertIn('<body class="page" id="app">', fixed)
        self.assertNotIn("aria-hidden", fixed)
        self.assertEqual(scan_path(doc).total_issues, 0)

        html_doc = self.root / "hidden_html.html"
        html_doc.write_text(
            '<html lang="en" aria-hidden="true"><head><title>Root Hidden</title></head>'
            '<body><main>Content</main></body></html>',
            encoding="utf-8",
        )
        html_changes = fix_path(html_doc, apply=True)
        self.assertEqual([c.rule_id for c in html_changes], ["aria-hidden-body"])
        self.assertEqual(scan_path(html_doc).total_issues, 0)

    def test_fixer_unlocks_inline_text_spacing(self) -> None:
        doc = self.root / "spacing.html"
        doc.write_text(
            '<html lang="en"><head><title>Spacing</title></head>'
            '<body><main>'
            '<p style="line-height: 1.2 !important; letter-spacing: 0.02em !important; color: #111111;">Text</p>'
            '</main></body></html>',
            encoding="utf-8",
        )
        changes = fix_path(doc, apply=True)
        self.assertEqual([c.rule_id for c in changes], ["avoid-inline-spacing"])
        fixed = doc.read_text(encoding="utf-8")
        self.assertIn('style="line-height: 1.2; letter-spacing: 0.02em; color: #111111;"', fixed)
        self.assertEqual(scan_path(doc).total_issues, 0)

    def test_fixer_normalizes_positive_tabindex(self) -> None:
        doc = self.root / "tabindex.html"
        doc.write_text(
            '<html lang="en"><head><title>Tabindex</title></head>'
            '<body><main>'
            '<div role="button" tabindex="3" data-tabindex="9">Action</div>'
            '<button type="button" tabindex=2>Save</button>'
            '<button type="button" tabindex="-1">Skip</button>'
            '</main></body></html>',
            encoding="utf-8",
        )
        changes = fix_path(doc, apply=True)
        self.assertEqual([c.rule_id for c in changes], ["tabindex-positive", "tabindex-positive"])
        fixed = doc.read_text(encoding="utf-8")
        self.assertIn('tabindex="0" data-tabindex="9"', fixed)
        self.assertIn('<button type="button" tabindex="0">', fixed)
        self.assertIn('tabindex="-1"', fixed)
        self.assertEqual(scan_path(doc).total_issues, 0)

    def test_fixer_replaces_deprecated_role_and_strips_disabled_tabindex(self) -> None:
        doc = self.root / "aria_disabled.html"
        doc.write_text(
            '<html lang="en"><head><title>ARIA and Disabled</title></head>'
            '<body><main>'
            '<div role="directory" data-role="directory"><div role="listitem">Docs</div></div>'
            '<button type="button" disabled tabindex="2">Save</button>'
            '<input type="text" aria-label="Readonly" disabled tabindex=0>'
            '</main></body></html>',
            encoding="utf-8",
        )
        changes = fix_path(doc, apply=True)
        self.assertEqual(
            [c.rule_id for c in changes],
            ["focusable-disabled", "focusable-disabled", "aria-deprecated-role"],
        )
        fixed = doc.read_text(encoding="utf-8")
        self.assertIn('<div role="list" data-role="directory">', fixed)
        self.assertIn('<button type="button" disabled>Save</button>', fixed)
        self.assertIn('<input type="text" aria-label="Readonly" disabled>', fixed)
        self.assertEqual(scan_path(doc).total_issues, 0)

    def test_fixer_removes_redundant_roles(self) -> None:
        doc = self.root / "redundant_role.html"
        doc.write_text(
            '<html lang="en"><head><title>Redundant Roles</title></head>'
            '<body><a href="#content">Skip</a>'
            '<nav role="navigation" data-role="navigation"><a href="/home">Home</a></nav>'
            '<main id="content" role="main"><button type="button" role="button">Save</button></main></body></html>',
            encoding="utf-8",
        )
        changes = fix_path(doc, apply=True)
        self.assertEqual([c.rule_id for c in changes], ["no-redundant-role", "no-redundant-role", "no-redundant-role"])
        fixed = doc.read_text(encoding="utf-8")
        self.assertIn('<nav data-role="navigation">', fixed)
        self.assertIn('<main id="content"><button type="button">Save</button></main>', fixed)
        self.assertEqual(scan_path(doc).total_issues, 0)

    def test_fixer_strips_aria_from_unsupported_elements(self) -> None:
        doc = self.root / "unsupported_aria.html"
        doc.write_text(
            '<html lang="en"><head><title>Unsupported ARIA</title>'
            '<meta name="description" content="Docs" aria-label="Ignored">'
            '<script role="application" data-role="keep"></script></head>'
            '<body><main>'
            '<input type="hidden" name="csrf" aria-label="Token" />'
            '</main></body></html>',
            encoding="utf-8",
        )
        changes = fix_path(doc, apply=True)
        self.assertEqual(
            [c.rule_id for c in changes],
            ["aria-unsupported-elements", "aria-unsupported-elements", "aria-unsupported-elements"],
        )
        fixed = doc.read_text(encoding="utf-8")
        self.assertIn('<meta name="description" content="Docs">', fixed)
        self.assertIn('<script data-role="keep"></script>', fixed)
        self.assertIn('<input type="hidden" name="csrf" />', fixed)
        self.assertEqual(scan_path(doc).total_issues, 0)

    def test_fixer_normalizes_valid_lang_and_expanded_redundant_roles(self) -> None:
        doc = self.root / "valid_lang_and_roles.html"
        doc.write_text(
            '<html lang="en"><head><title>Lang and Roles</title></head>'
            '<body><main>'
            '<p lang="fr_CA">Bonjour</p>'
            '<a href="/docs" role="link">Docs</a>'
            '<img src="team.png" alt="Team photo" role="img">'
            '<table><tr><th scope="row" role="rowheader">Item</th><td>10</td></tr></table>'
            '</main></body></html>',
            encoding="utf-8",
        )
        changes = fix_path(doc, apply=True)
        self.assertEqual(
            [c.rule_id for c in changes],
            ["valid-lang", "no-redundant-role", "no-redundant-role", "no-redundant-role"],
        )
        fixed = doc.read_text(encoding="utf-8")
        self.assertIn('<p lang="fr-CA">Bonjour</p>', fixed)
        self.assertIn('<a href="/docs">Docs</a>', fixed)
        self.assertIn('<img src="team.png" alt="Team photo">', fixed)
        self.assertIn('<th scope="row">Item</th>', fixed)
        self.assertEqual(scan_path(doc).total_issues, 0)


if __name__ == "__main__":
    unittest.main()
