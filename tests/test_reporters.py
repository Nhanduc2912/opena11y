"""Unit and integration tests for OpenA11y SARIF and HTML reporters."""

from __future__ import annotations

import csv
import io
import json
import tempfile
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

from opena11y.cli import main
from opena11y.fixer import preview_fixes
from opena11y.models import AuditSummary, FileReport, Issue, Severity
from opena11y.parser import parse_html
from opena11y.reporters import format_csv, format_fix_diff_html, format_fix_json, format_github, format_html, format_junit, format_markdown, format_sarif
from opena11y.rules import RULES_REGISTRY, run_rules


class ReporterTests(unittest.TestCase):
    def _sample_summary(self) -> AuditSummary:
        issues = [
            Issue(
                rule_id="img-alt",
                severity=Severity.CRITICAL,
                wcag="1.1.1 (Level A)",
                message="<img> element is missing an alt attribute.",
                suggestion="Add alt text.",
                file_path="examples\\bad_page.html",
                line=10,
                column=3,
                snippet='<img src="banner.png">',
            ),
            Issue(
                rule_id="heading-order",
                severity=Severity.MODERATE,
                wcag="1.3.1 (Level A)",
                message="Heading <h3> skips level(s) after <h1>.",
                suggestion="Use sequential headings.",
                file_path="examples\\bad_page.html",
                line=9,
                column=3,
                snippet="<h3>Events</h3>",
            ),
        ]
        return AuditSummary(
            files=[
                FileReport(file_path="examples\\bad_page.html", issues=issues, score=80),
                FileReport(file_path="examples/good_page.html", issues=[], score=100),
            ],
            total_issues=2,
            average_score=90,
            counts_by_severity={"critical": 1, "serious": 0, "moderate": 1, "minor": 0},
        )

    def test_sarif_v210_structure_and_uris(self) -> None:
        sarif_raw = format_sarif(self._sample_summary())
        sarif = json.loads(sarif_raw)

        self.assertEqual(sarif["version"], "2.1.0")
        self.assertIn("sarif-schema-2.1.0.json", sarif["$schema"])
        run = sarif["runs"][0]
        driver = run["tool"]["driver"]
        self.assertEqual(driver["name"], "OpenA11y")
        self.assertEqual(len(driver["rules"]), len(RULES_REGISTRY))
        img_alt_rule = next(r for r in driver["rules"] if r["id"] == "img-alt")
        self.assertEqual(img_alt_rule["helpUri"], "https://www.w3.org/WAI/WCAG22/quickref/#non-text-content")
        self.assertTrue(img_alt_rule["properties"]["fixable"])
        contrast_rule = next(r for r in driver["rules"] if r["id"] == "color-contrast")
        self.assertEqual(contrast_rule["helpUri"], "https://www.w3.org/WAI/WCAG22/quickref/#contrast-minimum")

        results = run["results"]
        self.assertEqual(len(results), 2)
        self.assertEqual(results[0]["ruleId"], "img-alt")
        self.assertEqual(results[0]["level"], "error")
        self.assertEqual(results[1]["level"], "warning")

        uri = results[0]["locations"][0]["physicalLocation"]["artifactLocation"]["uri"]
        self.assertEqual(uri, "examples/bad_page.html")
        self.assertIn("primaryLocationLineHash", results[0]["partialFingerprints"])

    def test_html_report_is_self_accessible_and_escaped(self) -> None:
        html_report = format_html(self._sample_summary())
        self.assertIn("<!DOCTYPE html>", html_report)
        self.assertIn("OpenA11y Accessibility Report", html_report)
        self.assertIn("Issues by Rule", html_report)
        self.assertIn('data-filter="critical"', html_report)
        self.assertIn('data-rule-filter="img-alt"', html_report)
        self.assertIn('id="toggle-fixable"', html_report)
        self.assertIn('id="toggle-passing"', html_report)
        self.assertIn('data-fixable="true"', html_report)
        self.assertIn('AUTO-FIX', html_report)
        self.assertIn('id="issue-search"', html_report)
        self.assertIn('id="filter-status"', html_report)
        self.assertIn('id="empty-filter-msg"', html_report)
        self.assertIn('<pre tabindex="0">', html_report)
        self.assertIn('class="table-wrap" tabindex="0" role="region"', html_report)
        self.assertIn("min-height: 44px;", html_report)
        self.assertIn('href="#report-main"', html_report)
        self.assertIn('href="https://www.w3.org/WAI/WCAG22/quickref/#non-text-content"', html_report)
        self.assertIn('>1.1.1 (Level A)</a>', html_report)
        # Ensure HTML snippets are escaped, not raw tags
        self.assertIn("&lt;img src=&quot;banner.png&quot;&gt;", html_report)

        # Self-audit: the generated HTML report itself must score 0 accessibility issues!
        issues = run_rules(parse_html(html_report), "report.html", html_report)
        self.assertEqual(issues, [])

    def test_cli_output_file_for_sarif_and_html(self) -> None:
        examples = Path(__file__).resolve().parent.parent / "examples"
        with tempfile.TemporaryDirectory() as tmp:
            sarif_out = Path(tmp) / "reports" / "audit.sarif"
            html_out = Path(tmp) / "reports" / "audit.html"

            code1 = main(["scan", str(examples), "--format", "sarif", "--fail-on", "none", "-o", str(sarif_out)])
            self.assertEqual(code1, 0)
            self.assertTrue(sarif_out.exists())
            parsed_sarif = json.loads(sarif_out.read_text(encoding="utf-8"))
            self.assertEqual(parsed_sarif["version"], "2.1.0")

            code2 = main(["scan", str(examples), "--format", "html", "--fail-on", "none", "--output", str(html_out)])
            self.assertEqual(code2, 0)
            self.assertTrue(html_out.exists())
            self.assertIn("<title>OpenA11y Accessibility Report</title>", html_out.read_text(encoding="utf-8"))

    def test_html_fix_diff_preview_is_accessible_and_escaped(self) -> None:
        examples = Path(__file__).resolve().parent.parent / "examples"
        previews = preview_fixes(examples / "bad_page.html")
        diff_html = format_fix_diff_html(previews)
        self.assertIn("OpenA11y Auto-Fix Diff Preview", diff_html)
        self.assertIn("&lt;html lang=&quot;en&quot;&gt;", diff_html)
        self.assertIn('tabindex="0" role="region"', diff_html)
        self.assertIn('href="#diff-main"', diff_html)
        self.assertIn("min-height: 44px;", diff_html)
        # Self-audit: the generated HTML diff preview itself must have 0 accessibility issues
        issues = run_rules(parse_html(diff_html), "fix-diff.html", diff_html)
        self.assertEqual(issues, [])

    def test_github_actions_annotations_and_escaping(self) -> None:
        summary = AuditSummary(
            files=[
                FileReport(
                    file_path="src\\pages,1:home.html",
                    score=83,
                    issues=[
                        Issue(
                            rule_id="img-alt",
                            severity=Severity.CRITICAL,
                            wcag="1.1.1 (Level A)",
                            message="<img> missing alt\nline 2",
                            suggestion="Add 100% descriptive alt.",
                            file_path="src\\pages,1:home.html",
                            line=4,
                            column=5,
                        ),
                        Issue(
                            rule_id="heading-empty",
                            severity=Severity.MODERATE,
                            wcag="1.3.1 / 2.4.6 (Level AA)",
                            message="Heading <h2> is empty.",
                            suggestion="Add text.",
                            file_path="src\\pages,1:home.html",
                            line=8,
                            column=3,
                        ),
                        Issue(
                            rule_id="custom-note",
                            severity=Severity.MINOR,
                            wcag="1.0.0",
                            message="Minor note",
                            suggestion="Check.",
                            file_path="src\\pages,1:home.html",
                            line=9,
                            column=1,
                        ),
                    ],
                )
            ],
            total_issues=3,
            average_score=83,
            counts_by_severity={"critical": 1, "serious": 0, "moderate": 1, "minor": 1},
        )
        gh = format_github(summary)
        lines = gh.splitlines()
        self.assertEqual(len(lines), 3)
        self.assertTrue(lines[0].startswith("::error file=src/pages%2C1%3Ahome.html,line=4,col=5,title=OpenA11y img-alt"))
        self.assertIn("missing alt%0Aline 2", lines[0])
        self.assertIn("100%25 descriptive alt.", lines[0])
        self.assertTrue(lines[1].startswith("::warning "))
        self.assertTrue(lines[2].startswith("::notice "))

    def test_junit_xml_output_and_cli_format(self) -> None:
        junit_raw = format_junit(self._sample_summary())
        root = ET.fromstring(junit_raw)
        self.assertEqual(root.tag, "testsuites")
        self.assertEqual(root.attrib["tests"], "3")
        self.assertEqual(root.attrib["failures"], "2")

        suites = root.findall("testsuite")
        self.assertEqual(len(suites), 2)
        self.assertEqual(suites[0].attrib["name"], "examples/bad_page.html")
        self.assertEqual(suites[0].attrib["failures"], "2")
        self.assertEqual(suites[1].attrib["failures"], "0")
        failures = suites[0].findall(".//failure")
        self.assertEqual(len(failures), 2)
        self.assertEqual(failures[0].attrib["type"], "critical")

        examples = Path(__file__).resolve().parent.parent / "examples"
        with tempfile.TemporaryDirectory() as tmp:
            junit_out = Path(tmp) / "junit.xml"
            code = main(["scan", str(examples), "--format", "junit", "--fail-on", "none", "-o", str(junit_out)])
            self.assertEqual(code, 0)
            parsed = ET.fromstring(junit_out.read_text(encoding="utf-8"))
            self.assertEqual(parsed.attrib["failures"], "10")

    def test_fix_json_and_markdown_pipe_escaping(self) -> None:
        examples = Path(__file__).resolve().parent.parent / "examples"
        previews = preview_fixes(examples / "bad_page.html")
        raw_json = format_fix_json(previews, applied=False)
        parsed = json.loads(raw_json)
        self.assertEqual(parsed["mode"], "dry-run")
        self.assertEqual(parsed["total_files"], 1)
        self.assertEqual(parsed["total_changes"], 3)
        self.assertIn("unified_diff", parsed["files"][0])

        summary = AuditSummary(
            files=[
                FileReport(
                    file_path="pipe.html",
                    score=90,
                    issues=[
                        Issue(
                            rule_id="td-headers-attr",
                            severity=Severity.SERIOUS,
                            wcag="1.3.1 (Level A)",
                            message="Bad pipe | inside message",
                            suggestion="Fix.",
                            file_path="pipe.html",
                            line=3,
                            column=2,
                        )
                    ],
                )
            ],
            total_issues=1,
            average_score=90,
            counts_by_severity={"critical": 0, "serious": 1, "moderate": 0, "minor": 0},
        )
        md = format_markdown(summary)
        self.assertIn("**By severity:** critical=0, serious=1, moderate=0, minor=0", md)
        self.assertIn("Bad pipe \\| inside message", md)

    def test_csv_format_and_cli_output(self) -> None:
        csv_text = format_csv(self._sample_summary())
        rows = list(csv.DictReader(io.StringIO(csv_text)))
        self.assertEqual(len(rows), 2)
        self.assertEqual(rows[0]["file_path"], "examples/bad_page.html")
        self.assertEqual(rows[0]["rule_id"], "img-alt")
        self.assertEqual(rows[0]["severity"], "critical")
        self.assertEqual(rows[0]["score"], "80")

        examples = Path(__file__).resolve().parent.parent / "examples"
        with tempfile.TemporaryDirectory() as tmp:
            csv_out = Path(tmp) / "audit.csv"
            code = main(["scan", str(examples), "--format", "csv", "--fail-on", "none", "-o", str(csv_out)])
            self.assertEqual(code, 0)
            parsed_rows = list(csv.DictReader(io.StringIO(csv_out.read_text(encoding="utf-8"))))
            self.assertEqual(len(parsed_rows), 10)

    def test_all_registered_wcag_criteria_have_quickref_anchors(self) -> None:
        from opena11y.reporters import _wcag_help_uri
        from opena11y.rules import RULES_REGISTRY

        for rule in RULES_REGISTRY.values():
            uri = _wcag_help_uri(rule.wcag)
            self.assertIn("#", uri, f"Missing WCAG QuickRef anchor for {rule.rule_id} ({rule.wcag})")
        self.assertEqual(
            _wcag_help_uri("3.1.2 (Level AA)"),
            "https://www.w3.org/WAI/WCAG22/quickref/#language-of-parts",
        )


if __name__ == "__main__":
    unittest.main()
