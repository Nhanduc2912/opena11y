"""Tests for .opena11y.json configuration and .opena11yignore filtering."""

from __future__ import annotations

import io
import json
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

from opena11y.cli import main
from opena11y.config import load_config
from opena11y.scanner import scan_path


class ConfigAndIgnoreTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp_dir = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp_dir.name)
        (self.root / "legacy").mkdir()
        (self.root / "good.html").write_text(
            "<html lang='en'><head><title>Good</title></head><body><main>Hi</main></body></html>",
            encoding="utf-8",
        )
        (self.root / "missing_lang.html").write_text(
            "<html><head><title>Ok</title></head><body><main>Hi</main></body></html>",
            encoding="utf-8",
        )
        (self.root / "legacy" / "broken.html").write_text(
            "<html><body><img src='a.png'></body></html>",
            encoding="utf-8",
        )

    def tearDown(self) -> None:
        self.tmp_dir.cleanup()

    def test_opena11yignore_and_config_rules(self) -> None:
        (self.root / ".opena11yignore").write_text("# Ignore legacy folder\nlegacy/**\n", encoding="utf-8")
        (self.root / ".opena11y.json").write_text(
            json.dumps({
                "rules": {"html-lang": "off"},
                "failOn": "critical",
                "defaultLang": "fr",
                "minScore": 90,
            }),
            encoding="utf-8",
        )

        cfg = load_config(self.root)
        self.assertIn("html-lang", cfg.disabled_rules)
        self.assertEqual(cfg.fail_on, "critical")
        self.assertEqual(cfg.default_lang, "fr")
        self.assertEqual(cfg.min_score, 90)

        summary = scan_path(self.root, config=cfg)
        scanned_names = sorted(Path(r.file_path).name for r in summary.files)
        self.assertEqual(scanned_names, ["good.html", "missing_lang.html"])
        self.assertEqual(summary.total_issues, 0)
        self.assertEqual(summary.average_score, 100)

    def test_cli_disable_rule_and_ignore_flags(self) -> None:
        buf = io.StringIO()
        with redirect_stdout(buf):
            code = main([
                "scan",
                str(self.root),
                "--ignore",
                "legacy/**",
                "--disable-rule",
                "html-lang",
            ])
        self.assertEqual(code, 0)
        self.assertIn("Total Issues: 0", buf.getvalue())

    def test_cli_config_default_lang_in_fix(self) -> None:
        (self.root / ".opena11y.json").write_text(
            json.dumps({"defaultLang": "es"}),
            encoding="utf-8",
        )
        buf = io.StringIO()
        with redirect_stdout(buf):
            code = main(["fix", str(self.root / "missing_lang.html"), "--dry-run"])
        self.assertEqual(code, 0)
        self.assertIn('lang="es"', buf.getvalue())

    def test_cli_fix_respects_ignore_and_disabled_rules(self) -> None:
        (self.root / ".opena11yignore").write_text("legacy/**\n", encoding="utf-8")
        (self.root / ".opena11y.json").write_text(
            json.dumps({"rules": {"html-lang": "off"}}),
            encoding="utf-8",
        )
        buf = io.StringIO()
        with redirect_stdout(buf):
            code = main(["fix", str(self.root), "--dry-run"])
        self.assertEqual(code, 0)
        self.assertIn("No safe auto-fixes needed.", buf.getvalue())

    def test_config_validation_and_min_severity(self) -> None:
        (self.root / ".opena11y.json").write_text(
            json.dumps({"minSeverity": "critical", "failOn": "none"}),
            encoding="utf-8",
        )
        cfg = load_config(self.root)
        self.assertEqual(cfg.min_severity, "critical")

        buf = io.StringIO()
        with redirect_stdout(buf):
            code = main(["scan", str(self.root), "--format", "json"])
        self.assertEqual(code, 0)
        payload = json.loads(buf.getvalue())
        severities = {
            issue["severity"]
            for file_entry in payload["files"]
            for issue in file_entry["issues"]
        }
        self.assertEqual(severities, {"critical"})

        for bad_payload in (
            '{"failOn": "bogus"}',
            '{"minScore": 150}',
            '{"minSeverity": "warning"}',
            "{invalid-json",
        ):
            (self.root / ".opena11y.json").write_text(bad_payload, encoding="utf-8")
            with self.assertRaises(ValueError):
                load_config(self.root)
            err_buf = io.StringIO()
            with redirect_stdout(err_buf):
                err_code = main(["scan", str(self.root)])
            self.assertEqual(err_code, 2)
            self.assertIn("Error:", err_buf.getvalue())


if __name__ == "__main__":
    unittest.main()
