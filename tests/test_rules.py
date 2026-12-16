"""Unit tests for OpenA11y WCAG rules."""

from __future__ import annotations

import unittest

from opena11y.parser import parse_html
from opena11y.rules import run_rules


class RuleEngineTests(unittest.TestCase):
    def _rule_ids(self, html: str) -> list[str]:
        root = parse_html(html)
        return [issue.rule_id for issue in run_rules(root, "test.html", html)]

    def test_valid_accessible_document_has_no_issues(self) -> None:
        html = """<!DOCTYPE html>
        <html lang="en">
        <head>
          <meta name="viewport" content="width=device-width, initial-scale=1">
          <title>Accessible Page</title>
        </head>
        <body>
          <main>
            <h1 id="top">Welcome</h1>
            <h2 id="sub">Section</h2>
            <img src="a.png" alt="Diagram">
            <label for="name">Name</label>
            <input id="name" type="text">
            <button type="submit">Send</button>
            <a href="/next">Next page</a>
          </main>
        </body>
        </html>"""
        self.assertEqual(self._rule_ids(html), [])

    def test_catches_all_ten_rules(self) -> None:
        html = """<!DOCTYPE html>
        <html>
        <head>
          <meta name="viewport" content="width=device-width, user-scalable=no">
          <title></title>
        </head>
        <body>
          <h1 id="dup">Title</h1>
          <h3 id="dup">Skipped</h3>
          <img src="x.png">
          <input type="text">
          <button></button>
          <a href="/go"></a>
        </body>
        </html>"""
        found = set(self._rule_ids(html))
        expected = {
            "html-lang",
            "page-title",
            "img-alt",
            "form-label",
            "heading-order",
            "link-name",
            "button-name",
            "landmark-main",
            "meta-viewport-zoom",
            "duplicate-id",
        }
        self.assertEqual(found, expected)


if __name__ == "__main__":
    unittest.main()
