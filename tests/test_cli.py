"""End-to-end CLI tests for OpenA11y."""

from __future__ import annotations

import io
import json
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch

from opena11y.cli import main


EXAMPLES_DIR = Path(__file__).resolve().parent.parent / "examples"


class CliTests(unittest.TestCase):
    def _run(self, *args: str) -> tuple[int, str]:
        buf = io.StringIO()
        with redirect_stdout(buf):
            code = main(list(args))
        return code, buf.getvalue()

    def test_rules_command(self) -> None:
        code, out = self._run("rules")
        self.assertEqual(code, 0)
        self.assertIn("html-lang", out)
        self.assertIn("img-alt", out)

        code_one, out_one = self._run("rules", "--rule", "color-contrast")
        self.assertEqual(code_one, 0)
        self.assertIn("WCAG: 1.4.3 (Level AA)", out_one)
        self.assertIn("Fix:", out_one)

        code_json, out_json = self._run("rules", "--format", "json")
        self.assertEqual(code_json, 0)
        parsed = json.loads(out_json)
        self.assertTrue(any(item["rule_id"] == "label-content-name-mismatch" for item in parsed))

        code_bad, _ = self._run("rules", "--rule", "nonexistent-rule")
        self.assertEqual(code_bad, 2)

        code_filt, out_filt = self._run("rules", "--severity", "critical", "--wcag", "1.1.1", "--format", "json")
        self.assertEqual(code_filt, 0)
        filt_items = json.loads(out_filt)
        self.assertTrue(len(filt_items) >= 2)
        self.assertTrue(all(item["severity"] == "critical" and "1.1.1" in item["wcag"] for item in filt_items))

    def test_scan_good_page_passes(self) -> None:
        code, out = self._run("scan", str(EXAMPLES_DIR / "good_page.html"))
        self.assertEqual(code, 0)
        self.assertIn("Score: 100/100", out)

    def test_scan_bad_page_fails_with_nonzero_exit(self) -> None:
        code, out = self._run("scan", str(EXAMPLES_DIR / "bad_page.html"), "--format", "md")
        self.assertEqual(code, 1)
        self.assertIn("# OpenA11y Accessibility Report", out)

    def test_fix_dry_run(self) -> None:
        code, out = self._run("fix", str(EXAMPLES_DIR / "bad_page.html"), "--dry-run")
        self.assertEqual(code, 0)
        self.assertIn("[Dry-run]", out)

    def test_fix_diff_and_html_preview(self) -> None:
        code, out = self._run("fix", str(EXAMPLES_DIR / "bad_page.html"), "--diff")
        self.assertEqual(code, 0)
        self.assertIn("--- a/", out)
        self.assertIn('+<html lang="en">', out)

        with tempfile.TemporaryDirectory() as tmp:
            html_out = Path(tmp) / "fix-preview.html"
            code_html, _ = self._run(
                "fix",
                str(EXAMPLES_DIR / "bad_page.html"),
                "--format",
                "html",
                "-o",
                str(html_out),
            )
            self.assertEqual(code_html, 0)
            self.assertTrue(html_out.exists())
            self.assertIn("OpenA11y Auto-Fix Diff Preview", html_out.read_text(encoding="utf-8"))

        code_json, out_json = self._run("fix", str(EXAMPLES_DIR / "bad_page.html"), "--format", "json")
        self.assertEqual(code_json, 0)
        fix_payload = json.loads(out_json)
        self.assertEqual(fix_payload["mode"], "dry-run")
        self.assertEqual(fix_payload["total_changes"], 3)

    def test_scan_watch_mode_initial_scan_and_interrupt(self) -> None:
        with patch("opena11y.scanner.time.sleep", side_effect=KeyboardInterrupt):
            code, out = self._run("scan", str(EXAMPLES_DIR / "good_page.html"), "--watch", "--interval", "0.1")
        self.assertEqual(code, 0)
        self.assertIn("Watching", out)
        self.assertIn("Score: 100/100", out)
        self.assertIn("Stopped watch mode.", out)

        code_bad, out_bad = self._run("scan", str(EXAMPLES_DIR / "good_page.html"), "--watch", "--interval", "0")
        self.assertEqual(code_bad, 2)
        self.assertIn("Error:", out_bad)

    def test_scan_rule_filter_and_github_format(self) -> None:
        code, out = self._run(
            "scan",
            str(EXAMPLES_DIR / "bad_page.html"),
            "--rule",
            "img-alt",
            "--format",
            "github",
            "--fail-on",
            "none",
        )
        self.assertEqual(code, 0)
        lines = [line for line in out.strip().splitlines() if line]
        self.assertEqual(len(lines), 1)
        self.assertTrue(lines[0].startswith("::error file="))
        self.assertIn("img-alt", lines[0])

        code_bad, out_bad = self._run("scan", str(EXAMPLES_DIR / "good_page.html"), "--rule", "does-not-exist")
        self.assertEqual(code_bad, 2)
        self.assertIn("Unknown rule ID", out_bad)

    def test_min_score_and_init_command(self) -> None:
        code_fail, _ = self._run(
            "scan",
            str(EXAMPLES_DIR),
            "--fail-on",
            "none",
            "--min-score",
            "80",
        )
        self.assertEqual(code_fail, 1)

        code_pass, _ = self._run(
            "scan",
            str(EXAMPLES_DIR),
            "--fail-on",
            "none",
            "--min-score",
            "50",
        )
        self.assertEqual(code_pass, 0)

        code_invalid, out_invalid = self._run("scan", str(EXAMPLES_DIR), "--min-score", "101")
        self.assertEqual(code_invalid, 2)
        self.assertIn("--min-score", out_invalid)

        with tempfile.TemporaryDirectory() as tmp:
            code_init, out_init = self._run("init", tmp, "--lang", "vi", "--templates", "--fail-on", "moderate")
            self.assertEqual(code_init, 0)
            self.assertIn("[Created]", out_init)
            cfg = json.loads((Path(tmp) / ".opena11y.json").read_text(encoding="utf-8"))
            self.assertEqual(cfg["defaultLang"], "vi")
            self.assertEqual(cfg["failOn"], "moderate")
            self.assertTrue(cfg["includeTemplates"])
            self.assertTrue((Path(tmp) / ".opena11yignore").is_file())

            code_skip, out_skip = self._run("init", tmp)
            self.assertEqual(code_skip, 0)
            self.assertIn("[Skipped]", out_skip)

            code_force, out_force = self._run("init", tmp, "--force", "--lang", "en")
            self.assertEqual(code_force, 0)
            self.assertIn("[Created]", out_force)
            cfg2 = json.loads((Path(tmp) / ".opena11y.json").read_text(encoding="utf-8"))
            self.assertEqual(cfg2["defaultLang"], "en")

    def test_rules_markdown_and_fix_rule_ignore_flags(self) -> None:
        code_md, out_md = self._run("rules", "--severity", "critical", "--format", "md")
        self.assertEqual(code_md, 0)
        self.assertIn("# OpenA11y WCAG Rules", out_md)
        self.assertIn("| `aria-hidden-body` | critical |", out_md)

        code_one_md, out_one_md = self._run("rules", "--rule", "aria-hidden-body", "--format", "md")
        self.assertEqual(code_one_md, 0)
        self.assertIn("Total rules: 1", out_one_md)

        code_fix_rule, out_fix_rule = self._run(
            "fix",
            str(EXAMPLES_DIR / "bad_page.html"),
            "--rule",
            "img-alt",
            "--format",
            "json",
        )
        self.assertEqual(code_fix_rule, 0)
        payload = json.loads(out_fix_rule)
        self.assertEqual(payload["total_changes"], 1)
        self.assertEqual(payload["files"][0]["changes"][0]["rule_id"], "img-alt")

        code_fix_bad, out_fix_bad = self._run("fix", str(EXAMPLES_DIR / "bad_page.html"), "--disable-rule", "bad-id")
        self.assertEqual(code_fix_bad, 2)
        self.assertIn("Unknown rule ID", out_fix_bad)

    def test_contrast_command_and_rules_fixable_filter(self) -> None:
        code_pass, out_pass = self._run("contrast", "#111111", "#ffffff")
        self.assertEqual(code_pass, 0)
        self.assertIn("WCAG AA  Normal (>= 4.5:1): PASS", out_pass)

        code_fail_nocheck, out_fail = self._run("contrast", "#aaaaaa", "#ffffff")
        self.assertEqual(code_fail_nocheck, 0)
        self.assertIn("WCAG AA  Normal (>= 4.5:1): FAIL", out_fail)
        self.assertIn("Suggested foreground", out_fail)

        code_check_fail, out_json = self._run("contrast", "oklch(0.75 0 0)", "#ffffff", "--format", "json", "--check")
        self.assertEqual(code_check_fail, 1)
        payload = json.loads(out_json)
        self.assertFalse(payload["wcag_aa_normal"])
        self.assertIsNotNone(payload["suggested_foreground"])

        code_bad_color, _ = self._run("contrast", "not-a-color", "#ffffff")
        self.assertEqual(code_bad_color, 2)

        code_fixable, out_fixable = self._run("rules", "--fixable", "--format", "json")
        self.assertEqual(code_fixable, 0)
        fixable_items = json.loads(out_fixable)
        self.assertTrue(len(fixable_items) >= 8)
        self.assertTrue(all(item["fixable"] for item in fixable_items))
        self.assertTrue(any(item["rule_id"] == "avoid-inline-spacing" for item in fixable_items))

        # WCAG AAA target check & suggestion
        code_aaa_fail, out_aaa_json = self._run("contrast", "#64748b", "#ffffff", "--aaa", "--format", "json", "--check")
        self.assertEqual(code_aaa_fail, 1)
        aaa_payload = json.loads(out_aaa_json)
        self.assertEqual(aaa_payload["target_ratio"], 7.0)
        self.assertFalse(aaa_payload["passes_target"])
        self.assertIsNotNone(aaa_payload["suggested_foreground"])

    def test_scan_baseline_filters_existing_and_catches_regressions(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            page = root / "index.html"
            page.write_text(
                "<html lang='en'><head><title>Baseline</title></head>"
                "<body><main><img src='a.png'></main></body></html>",
                encoding="utf-8",
            )
            baseline_file = root / "baseline.json"
            code_base, _ = self._run("scan", str(root), "--format", "json", "--fail-on", "none", "-o", str(baseline_file))
            self.assertEqual(code_base, 0)

            # Re-scan unchanged with baseline -> 0 new issues, exit 0 even with --fail-on critical
            code_clean, out_clean = self._run("scan", str(root), "--baseline", str(baseline_file), "--fail-on", "critical", "--format", "json")
            self.assertEqual(code_clean, 0)
            self.assertEqual(json.loads(out_clean)["total_issues"], 0)

            # Introduce a new issue while shifting existing line numbers -> only new issue reported
            page.write_text(
                "<!-- shifted line -->\n"
                "<html lang='en'><head><title>Baseline</title></head>"
                "<body><main>\n"
                "  <img src='a.png'>\n"
                "  <button></button>\n"
                "</main></body></html>",
                encoding="utf-8",
            )
            code_reg, out_reg = self._run("scan", str(root), "--baseline", str(baseline_file), "--fail-on", "critical", "--format", "json")
            self.assertEqual(code_reg, 1)
            reg_payload = json.loads(out_reg)
            self.assertEqual(reg_payload["total_issues"], 1)
            self.assertEqual(reg_payload["files"][0]["issues"][0]["rule_id"], "button-name")

            bad_base = root / "bad.json"
            bad_base.write_text("{not-valid-json", encoding="utf-8")
            code_err, out_err = self._run("scan", str(root), "--baseline", str(bad_base))
            self.assertEqual(code_err, 2)
            self.assertIn("Error:", out_err)

    def test_scan_min_severity_triage_and_tabindex_fixable(self) -> None:
        code_crit, out_crit = self._run(
            "scan",
            str(EXAMPLES_DIR / "bad_page.html"),
            "--min-severity",
            "critical",
            "--fail-on",
            "none",
            "--format",
            "json",
        )
        self.assertEqual(code_crit, 0)
        crit_payload = json.loads(out_crit)
        self.assertGreater(crit_payload["total_issues"], 0)
        severities = {
            issue["severity"]
            for f in crit_payload["files"]
            for issue in f["issues"]
        }
        self.assertEqual(severities, {"critical"})

        code_fixable, out_fixable = self._run("rules", "--fixable", "--format", "json")
        self.assertEqual(code_fixable, 0)
        fixable_ids = {item["rule_id"] for item in json.loads(out_fixable)}
        self.assertIn("tabindex-positive", fixable_ids)


if __name__ == "__main__":
    unittest.main()
