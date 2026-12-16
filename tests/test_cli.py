"""End-to-end CLI tests for OpenA11y."""

from __future__ import annotations

import io
import unittest
from contextlib import redirect_stdout
from pathlib import Path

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


if __name__ == "__main__":
    unittest.main()
