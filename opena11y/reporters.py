"""Output formatters for OpenA11y audit reports."""

from __future__ import annotations

import csv
import hashlib
import html
import io
import json
import re
import xml.etree.ElementTree as ET
from pathlib import PurePosixPath

from opena11y import __version__
from opena11y.fixer import AUTO_FIXABLE_RULES
from opena11y.models import AuditSummary, FileFixPreview, RuleInfo, Severity
from opena11y.rules import RULES_REGISTRY


_SARIF_SCHEMA = (
    "https://raw.githubusercontent.com/oasis-tcs/sarif-spec/main/"
    "sarif-2.1/schema/sarif-schema-2.1.0.json"
)
_WCAG_ANCHOR_MAP: dict[str, str] = {
    "1.1.1": "non-text-content",
    "1.2.2": "captions-prerecorded",
    "1.3.1": "info-and-relationships",
    "1.3.2": "meaningful-sequence",
    "1.3.4": "orientation",
    "1.3.5": "identify-input-purpose",
    "1.4.1": "use-of-color",
    "1.4.2": "audio-control",
    "1.4.3": "contrast-minimum",
    "1.4.4": "resize-text",
    "1.4.12": "text-spacing",
    "2.1.1": "keyboard",
    "2.2.1": "timing-adjustable",
    "2.2.2": "pause-stop-hide",
    "2.4.1": "bypass-blocks",
    "2.4.2": "page-titled",
    "2.4.3": "focus-order",
    "2.4.4": "link-purpose-in-context",
    "2.4.6": "headings-and-labels",
    "2.4.7": "focus-visible",
    "2.4.13": "focus-appearance",
    "2.5.3": "label-in-name",
    "2.5.8": "target-size-minimum",
    "3.1.1": "language-of-page",
    "3.1.2": "language-of-parts",
    "3.2.1": "on-focus",
    "3.3.1": "error-identification",
    "3.3.2": "labels-or-instructions",
    "3.3.8": "accessible-authentication-minimum",
    "4.1.1": "parsing",
    "4.1.2": "name-role-value",
}


def _wcag_help_uri(wcag: str) -> str:
    criterion = wcag.split()[0] if wcag else ""
    anchor = _WCAG_ANCHOR_MAP.get(criterion)
    if anchor:
        return f"https://www.w3.org/WAI/WCAG22/quickref/#{anchor}"
    return "https://www.w3.org/WAI/WCAG22/quickref/"


def _sarif_level(severity: Severity) -> str:
    if severity in (Severity.CRITICAL, Severity.SERIOUS):
        return "error"
    if severity == Severity.MODERATE:
        return "warning"
    return "note"


def _normalize_uri(file_path: str) -> str:
    return PurePosixPath(file_path.replace("\\", "/")).as_posix()


def format_text(summary: AuditSummary) -> str:
    """Format an AuditSummary as human-readable terminal text."""
    lines: list[str] = []
    for report in summary.files:
        lines.append(f"File: {report.file_path} (Score: {report.score}/100, Issues: {len(report.issues)})")
        if not report.issues:
            lines.append("  [OK] No accessibility issues found.")
            continue
        for issue in report.issues:
            lines.append(
                f"  [{issue.severity.value.upper()}] {issue.rule_id} (WCAG {issue.wcag}) "
                f"at line {issue.line}:{issue.column} - {issue.message}"
            )
            lines.append(f"    Fix: {issue.suggestion}")
    lines.append("")
    lines.append(
        f"Summary: {len(summary.files)} file(s) scanned | "
        f"Average Score: {summary.average_score}/100 | "
        f"Total Issues: {summary.total_issues}"
    )
    return "\n".join(lines)


def format_json(summary: AuditSummary) -> str:
    """Format an AuditSummary as pretty-printed JSON."""
    payload = {
        "average_score": summary.average_score,
        "total_issues": summary.total_issues,
        "counts_by_severity": summary.counts_by_severity,
        "files": [
            {
                "file_path": report.file_path,
                "score": report.score,
                "issues": [
                    {
                        "rule_id": issue.rule_id,
                        "severity": issue.severity.value,
                        "wcag": issue.wcag,
                        "message": issue.message,
                        "suggestion": issue.suggestion,
                        "line": issue.line,
                        "column": issue.column,
                        "snippet": issue.snippet,
                    }
                    for issue in report.issues
                ],
            }
            for report in summary.files
        ],
    }
    return json.dumps(payload, indent=2)


def format_csv(summary: AuditSummary) -> str:
    """Format an AuditSummary as RFC 4180 CSV rows for spreadsheets and issue trackers."""
    buf = io.StringIO(newline="")
    writer = csv.writer(buf, lineterminator="\n")
    writer.writerow([
        "file_path",
        "score",
        "line",
        "column",
        "severity",
        "rule_id",
        "wcag",
        "message",
        "suggestion",
        "snippet",
    ])
    for report in summary.files:
        norm_path = _normalize_uri(report.file_path)
        for issue in report.issues:
            writer.writerow([
                norm_path,
                report.score,
                issue.line,
                issue.column,
                issue.severity.value,
                issue.rule_id,
                issue.wcag,
                issue.message,
                issue.suggestion,
                issue.snippet,
            ])
    return buf.getvalue().rstrip("\n")


def format_markdown(summary: AuditSummary) -> str:
    """Format an AuditSummary as a Markdown report."""
    sev_summary = ", ".join(
        f"{sev}={summary.counts_by_severity.get(sev, 0)}"
        for sev in ("critical", "serious", "moderate", "minor")
    )
    lines = [
        "# OpenA11y Accessibility Report",
        "",
        f"- **Files scanned:** {len(summary.files)}",
        f"- **Average Score:** {summary.average_score}/100",
        f"- **Total Issues:** {summary.total_issues}",
        f"- **By severity:** {sev_summary}",
        "",
    ]
    for report in summary.files:
        lines.append(f"## `{report.file_path}` — {report.score}/100")
        if not report.issues:
            lines.append("- No issues found.")
            lines.append("")
            continue
        lines.append("| Line | Severity | Rule | WCAG | Message |")
        lines.append("|---:|---|---|---|---|")
        for issue in report.issues:
            safe_wcag = issue.wcag.replace("|", "\\|")
            safe_msg = issue.message.replace("|", "\\|")
            lines.append(
                f"| {issue.line} | {issue.severity.value} | `{issue.rule_id}` | {safe_wcag} | {safe_msg} |"
            )
        lines.append("")
    return "\n".join(lines)


def _escape_github_data(value: str) -> str:
    return value.replace("%", "%25").replace("\r", "%0D").replace("\n", "%0A")


def _escape_github_prop(value: str) -> str:
    return (
        _escape_github_data(value)
        .replace(":", "%3A")
        .replace(",", "%2C")
    )


def _github_level(severity: Severity) -> str:
    if severity in (Severity.CRITICAL, Severity.SERIOUS):
        return "error"
    if severity == Severity.MODERATE:
        return "warning"
    return "notice"


def format_github(summary: AuditSummary) -> str:
    """Format an AuditSummary as GitHub Actions workflow annotation commands."""
    lines: list[str] = []
    for report in summary.files:
        file_uri = _escape_github_prop(_normalize_uri(report.file_path))
        for issue in report.issues:
            level = _github_level(issue.severity)
            title = _escape_github_prop(f"OpenA11y {issue.rule_id} (WCAG {issue.wcag})")
            msg = _escape_github_data(f"{issue.message} Fix: {issue.suggestion}")
            lines.append(
                f"::{level} file={file_uri},line={max(1, issue.line)},col={max(1, issue.column)},title={title}::{msg}"
            )
    return "\n".join(lines)


_XML_INVALID_CTRL_RE = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")


def _xml_safe(value: str) -> str:
    return _XML_INVALID_CTRL_RE.sub("", value)


def format_junit(summary: AuditSummary) -> str:
    """Format an AuditSummary as JUnit XML for CI platforms (GitLab, Jenkins, CircleCI)."""
    total_tests = 0
    total_failures = 0
    root = ET.Element("testsuites", {"name": "OpenA11y"})

    for report in summary.files:
        norm_path = _xml_safe(_normalize_uri(report.file_path))
        failures = len(report.issues)
        tests = max(1, failures)
        total_tests += tests
        total_failures += failures

        suite = ET.SubElement(
            root,
            "testsuite",
            {
                "name": norm_path,
                "tests": str(tests),
                "failures": str(failures),
                "errors": "0",
            },
        )
        if not report.issues:
            ET.SubElement(
                suite,
                "testcase",
                {
                    "classname": norm_path,
                    "name": "accessibility-audit",
                },
            )
            continue

        for issue in report.issues:
            testcase = ET.SubElement(
                suite,
                "testcase",
                {
                    "classname": norm_path,
                    "name": _xml_safe(f"{issue.rule_id} (line {issue.line}:{issue.column})"),
                },
            )
            detail_lines = [
                f"WCAG {issue.wcag} [{issue.severity.value.upper()}] at {norm_path}:{issue.line}:{issue.column}",
                issue.message,
                f"Fix: {issue.suggestion}",
            ]
            if issue.snippet:
                detail_lines.append(f"Snippet: {issue.snippet}")
            failure = ET.SubElement(
                testcase,
                "failure",
                {
                    "message": _xml_safe(issue.message),
                    "type": _xml_safe(issue.severity.value),
                },
            )
            failure.text = _xml_safe("\n".join(detail_lines))

    root.set("tests", str(total_tests))
    root.set("failures", str(total_failures))
    ET.indent(root, space="  ")
    return ET.tostring(root, encoding="unicode", xml_declaration=True)


def format_sarif(summary: AuditSummary) -> str:
    """Format an AuditSummary as SARIF v2.1.0 JSON for GitHub Code Scanning."""
    rule_list = list(RULES_REGISTRY.values())
    rule_index_map = {rule.rule_id: idx for idx, rule in enumerate(rule_list)}

    sarif_rules = [
        {
            "id": rule.rule_id,
            "name": rule.rule_id,
            "shortDescription": {"text": rule.title},
            "fullDescription": {"text": rule.description},
            "helpUri": _wcag_help_uri(rule.wcag),
            "help": {"text": f"WCAG {rule.wcag}: {rule.suggestion}"},
            "defaultConfiguration": {"level": _sarif_level(rule.severity)},
            "properties": {
                "tags": ["accessibility", "wcag", f"wcag-{rule.wcag.split()[0]}"],
                "severity": rule.severity.value,
                "fixable": rule.rule_id in AUTO_FIXABLE_RULES,
            },
        }
        for rule in rule_list
    ]

    results: list[dict[str, object]] = []
    for report in summary.files:
        uri = _normalize_uri(report.file_path)
        for issue in report.issues:
            fingerprint_src = f"{uri}:{issue.rule_id}:{issue.line}:{issue.column}".encode("utf-8")
            fingerprint = hashlib.sha256(fingerprint_src).hexdigest()[:16]
            region: dict[str, object] = {
                "startLine": max(1, issue.line),
                "startColumn": max(1, issue.column),
            }
            if issue.snippet:
                region["snippet"] = {"text": issue.snippet}
            result_entry: dict[str, object] = {
                "ruleId": issue.rule_id,
                "level": _sarif_level(issue.severity),
                "message": {"text": f"{issue.message} Fix: {issue.suggestion}"},
                "locations": [
                    {
                        "physicalLocation": {
                            "artifactLocation": {"uri": uri, "uriBaseId": "%SRCROOT%"},
                            "region": region,
                        }
                    }
                ],
                "partialFingerprints": {"primaryLocationLineHash": fingerprint},
            }
            if issue.rule_id in rule_index_map:
                result_entry["ruleIndex"] = rule_index_map[issue.rule_id]
            results.append(result_entry)

    payload = {
        "$schema": _SARIF_SCHEMA,
        "version": "2.1.0",
        "runs": [
            {
                "tool": {
                    "driver": {
                        "name": "OpenA11y",
                        "version": __version__,
                        "rules": sarif_rules,
                    }
                },
                "results": results,
            }
        ],
    }
    return json.dumps(payload, indent=2)


def _score_badge_class(score: int) -> str:
    if score >= 90:
        return "badge-pass"
    if score >= 60:
        return "badge-warn"
    return "badge-fail"


def format_html(summary: AuditSummary) -> str:
    """Format an AuditSummary as a self-contained, accessible HTML report."""
    sections: list[str] = []
    rule_counts: dict[str, int] = {}
    for report in summary.files:
        esc_path = html.escape(report.file_path)
        badge_cls = _score_badge_class(report.score)
        if not report.issues:
            body_html = '<p class="ok-msg">No accessibility issues found.</p>'
        else:
            rows: list[str] = []
            for issue in report.issues:
                rule_counts[issue.rule_id] = rule_counts.get(issue.rule_id, 0) + 1
                sev = html.escape(issue.severity.value)
                is_fixable = issue.rule_id in AUTO_FIXABLE_RULES
                fix_badge_html = ' <span class="fix-badge">AUTO-FIX</span>' if is_fixable else ""
                snippet_html = (
                    f'<pre tabindex="0"><code>{html.escape(issue.snippet)}</code></pre>'
                    if issue.snippet
                    else ""
                )
                wcag_uri = html.escape(_wcag_help_uri(issue.wcag))
                rows.append(
                    f'<tr data-severity="{sev}" data-rule="{html.escape(issue.rule_id)}" data-fixable="{"true" if is_fixable else "false"}">'
                    f"<td>{issue.line}:{issue.column}</td>"
                    f'<td><span class="sev sev-{sev}">{sev.upper()}</span></td>'
                    f"<td><code>{html.escape(issue.rule_id)}</code>{fix_badge_html}</td>"
                    f'<td><a class="wcag-link" href="{wcag_uri}" target="_blank" rel="noopener noreferrer">{html.escape(issue.wcag)}</a></td>'
                    f"<td>{html.escape(issue.message)}{snippet_html}"
                    f'<div class="fix"><strong>Fix:</strong> {html.escape(issue.suggestion)}</div></td>'
                    "</tr>"
                )
            body_html = (
                f'<div class="table-wrap" tabindex="0" role="region" aria-label="Issues table for {esc_path}">'
                "<table>"
                "<caption>Accessibility issues detected in "
                f"{esc_path}</caption>"
                "<thead><tr>"
                '<th scope="col">Location</th>'
                '<th scope="col">Severity</th>'
                '<th scope="col">Rule</th>'
                '<th scope="col">WCAG</th>'
                '<th scope="col">Details &amp; Fix</th>'
                "</tr></thead>"
                f"<tbody>{''.join(rows)}</tbody>"
                "</table>"
                "</div>"
            )
        sections.append(
            '<section class="file-card" data-file-card>'
            f'<h2><span>{esc_path}</span> <span class="badge {badge_cls}">{report.score}/100</span></h2>'
            f"{body_html}"
            "</section>"
        )

    sev_cards = "".join(
        f'<div class="stat"><span class="stat-label">{html.escape(sev.title())}</span>'
        f'<span class="stat-value">{summary.counts_by_severity.get(sev, 0)}</span></div>'
        for sev in ("critical", "serious", "moderate", "minor")
    )

    filter_buttons = "".join(
        f'<button type="button" class="filter-btn" aria-pressed="false" data-filter="{sev}">'
        f"{html.escape(sev.title())} ({summary.counts_by_severity.get(sev, 0)})</button>"
        for sev in ("critical", "serious", "moderate", "minor")
    )

    top_rules_html = ""
    if rule_counts:
        top_items = "".join(
            f'<li><button type="button" class="filter-btn rule-btn" aria-pressed="false" data-rule-filter="{html.escape(rid)}">'
            f'<code>{html.escape(rid)}</code> ({cnt})</button></li>'
            for rid, cnt in sorted(rule_counts.items(), key=lambda kv: (-kv[1], kv[0]))
        )
        top_rules_html = (
            '<section aria-label="Issues by rule" class="file-card">'
            "<h2><span>Issues by Rule</span></h2>"
            f'<ul class="rule-breakdown">{top_items}</ul>'
            "</section>"
        )

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>OpenA11y Accessibility Report</title>
  <style>
    :root {{ color-scheme: light; }}
    body {{ font-family: system-ui, -apple-system, Segoe UI, Roboto, sans-serif; margin: 0; background: #f8fafc; color: #0f172a; line-height: 1.5; }}
    .skip-link {{ position: absolute; left: -9999px; top: 0; background: #ffffff; color: #0f172a; padding: 0.6rem 1rem; border-radius: 0 0 6px 0; font-weight: 600; text-decoration: none; }}
    .skip-link:focus {{ left: 0; outline: 3px solid #1d4ed8; outline-offset: 2px; }}
    .container {{ max-width: 1080px; margin: 0 auto; padding: 2rem 1.25rem; }}
    header {{ margin-bottom: 1.5rem; }}
    h1 {{ margin: 0 0 0.25rem; font-size: 1.85rem; }}
    .subtitle {{ color: #334155; margin: 0; }}
    .stats {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(140px, 1fr)); gap: 0.75rem; margin: 1.5rem 0; }}
    .stat {{ background: #ffffff; border: 1px solid #cbd5e1; border-radius: 8px; padding: 0.85rem 1rem; }}
    .stat-label {{ display: block; font-size: 0.8rem; color: #475569; text-transform: uppercase; letter-spacing: 0.04em; }}
    .stat-value {{ font-size: 1.5rem; font-weight: 700; color: #0f172a; }}
    .filters {{ display: flex; flex-wrap: wrap; gap: 0.5rem; margin: 0 0 1.25rem; align-items: center; }}
    .filter-btn {{ min-height: 44px; min-width: 72px; padding: 0.4rem 0.85rem; border: 1px solid #64748b; border-radius: 6px; background: #ffffff; color: #0f172a; font-weight: 600; cursor: pointer; }}
    .filter-btn[aria-pressed="true"] {{ background: #1e293b; color: #ffffff; border-color: #1e293b; }}
    .filter-btn:focus-visible {{ outline: 2px solid #1d4ed8; outline-offset: 2px; }}
    .search-box {{ display: flex; flex-wrap: wrap; gap: 0.5rem; align-items: center; margin-left: auto; }}
    .search-box label {{ font-weight: 600; font-size: 0.9rem; color: #1e293b; }}
    .search-box input {{ min-height: 44px; padding: 0.35rem 0.65rem; border: 1px solid #64748b; border-radius: 6px; font-size: 0.92rem; color: #0f172a; background: #ffffff; }}
    .search-box input:focus-visible {{ outline: 2px solid #1d4ed8; outline-offset: 2px; }}
    .filter-status {{ margin: 0 0 1rem; color: #334155; font-size: 0.9rem; }}
    .rule-breakdown {{ display: flex; flex-wrap: wrap; gap: 0.5rem; list-style: none; padding: 0; margin: 0; }}
    .rule-btn code {{ font-weight: 700; }}
    .file-card {{ background: #ffffff; border: 1px solid #cbd5e1; border-radius: 10px; padding: 1.25rem; margin-bottom: 1.25rem; }}
    .file-card h2 {{ margin: 0 0 1rem; font-size: 1.15rem; display: flex; justify-content: space-between; align-items: center; gap: 0.75rem; flex-wrap: wrap; }}
    .badge {{ padding: 0.2rem 0.65rem; border-radius: 999px; font-size: 0.875rem; font-weight: 700; }}
    .badge-pass {{ background: #dcfce7; color: #14532d; }}
    .badge-warn {{ background: #fef3c7; color: #78350f; }}
    .badge-fail {{ background: #fee2e2; color: #7f1d1d; }}
    .ok-msg {{ color: #14532d; font-weight: 600; margin: 0; }}
    .table-wrap {{ overflow-x: auto; border-radius: 6px; }}
    .table-wrap:focus-visible {{ outline: 2px solid #1d4ed8; outline-offset: 2px; }}
    table {{ width: 100%; border-collapse: collapse; font-size: 0.92rem; }}
    caption {{ text-align: left; font-weight: 600; color: #334155; margin-bottom: 0.5rem; }}
    th, td {{ text-align: left; padding: 0.65rem 0.6rem; border-bottom: 1px solid #e2e8f0; vertical-align: top; }}
    th {{ background: #f1f5f9; color: #0f172a; font-weight: 700; }}
    .sev {{ display: inline-block; padding: 0.15rem 0.45rem; border-radius: 4px; font-size: 0.75rem; font-weight: 700; }}
    .sev-critical {{ background: #fee2e2; color: #7f1d1d; }}
    .sev-serious {{ background: #ffedd5; color: #7c2d12; }}
    .sev-moderate {{ background: #fef3c7; color: #78350f; }}
    .sev-minor {{ background: #e0f2fe; color: #0c4a6e; }}
    .fix-badge {{ display: inline-block; margin-left: 0.35rem; padding: 0.1rem 0.38rem; border-radius: 4px; font-size: 0.7rem; font-weight: 700; background: #dcfce7; color: #14532d; vertical-align: middle; }}
    .wcag-link {{ color: #1d4ed8; font-weight: 600; }}
    .wcag-link:focus-visible {{ outline: 2px solid #1d4ed8; outline-offset: 2px; border-radius: 3px; }}
    pre {{ background: #f1f5f9; color: #0f172a; padding: 0.45rem 0.6rem; border-radius: 4px; overflow-x: auto; margin: 0.45rem 0; font-size: 0.82rem; }}
    pre:focus-visible {{ outline: 2px solid #1d4ed8; outline-offset: 2px; }}
    .fix {{ color: #1e293b; margin-top: 0.3rem; font-size: 0.88rem; }}
    [hidden] {{ display: none; }}
  </style>
</head>
<body>
  <a href="#report-main" class="skip-link">Skip to report</a>
  <div class="container">
    <header>
      <h1>OpenA11y Accessibility Report</h1>
      <p class="subtitle">Generated by OpenA11y v{html.escape(__version__)}</p>
    </header>
    <main id="report-main">
      <section aria-label="Audit summary" class="stats">
        <div class="stat"><span class="stat-label">Files Scanned</span><span class="stat-value">{len(summary.files)}</span></div>
        <div class="stat"><span class="stat-label">Average Score</span><span class="stat-value">{summary.average_score}/100</span></div>
        <div class="stat"><span class="stat-label">Total Issues</span><span class="stat-value">{summary.total_issues}</span></div>
        {sev_cards}
      </section>
      <div class="filters" role="group" aria-label="Filter issues by severity">
        <button type="button" class="filter-btn sev-btn" aria-pressed="true" data-filter="all">All ({summary.total_issues})</button>
        {filter_buttons}
        <button type="button" class="filter-btn" id="toggle-fixable" aria-pressed="false">Fixable only</button>
        <button type="button" class="filter-btn" id="toggle-passing" aria-pressed="false">Hide passing</button>
        <button type="button" class="filter-btn" id="reset-filters">Reset</button>
        <div class="search-box">
          <label for="issue-search">Search</label>
          <input id="issue-search" type="search" placeholder="Filter rule, message, or file...">
        </div>
      </div>
      <p id="filter-status" class="filter-status" role="status" aria-live="polite">Showing {summary.total_issues} of {summary.total_issues} issue(s).</p>
      {top_rules_html}
      {''.join(sections)}
      <p id="empty-filter-msg" class="ok-msg" hidden>No issues match the current filters.</p>
    </main>
  </div>
  <script>
    (function () {{
      var activeSeverity = 'all';
      var activeRule = '';
      var fixableOnly = false;
      var hidePassing = false;
      var searchInput = document.getElementById('issue-search');
      var statusEl = document.getElementById('filter-status');
      var emptyMsgEl = document.getElementById('empty-filter-msg');
      var totalCount = {summary.total_issues};

      function applyFilters() {{
        var query = searchInput ? searchInput.value.trim().toLowerCase() : '';
        var visibleCount = 0;
        var visibleCards = 0;
        document.querySelectorAll('[data-file-card]').forEach(function (card) {{
          var rows = card.querySelectorAll('tr[data-severity]');
          if (!rows.length) {{
            var hideEmptyCard = hidePassing || fixableOnly || activeSeverity !== 'all' || Boolean(activeRule) || Boolean(query);
            card.hidden = hideEmptyCard;
            if (!hideEmptyCard) {{ visibleCards += 1; }}
            return;
          }}
          var cardText = card.querySelector('h2') ? card.querySelector('h2').textContent.toLowerCase() : '';
          var cardVisible = 0;
          rows.forEach(function (row) {{
            var sevOk = activeSeverity === 'all' || row.getAttribute('data-severity') === activeSeverity;
            var ruleOk = !activeRule || row.getAttribute('data-rule') === activeRule;
            var fixOk = !fixableOnly || row.getAttribute('data-fixable') === 'true';
            var textOk = !query || cardText.indexOf(query) !== -1 || row.textContent.toLowerCase().indexOf(query) !== -1;
            var show = sevOk && ruleOk && fixOk && textOk;
            row.hidden = !show;
            if (show) {{
              cardVisible += 1;
              visibleCount += 1;
            }}
          }});
          card.hidden = cardVisible === 0;
          if (!card.hidden) {{ visibleCards += 1; }}
        }});
        if (statusEl) {{
          statusEl.textContent = 'Showing ' + visibleCount + ' of ' + totalCount + ' issue(s).';
        }}
        if (emptyMsgEl) {{
          emptyMsgEl.hidden = totalCount === 0 || visibleCards > 0;
        }}
      }}

      document.querySelectorAll('[data-filter]').forEach(function (btn) {{
        btn.addEventListener('click', function () {{
          activeSeverity = btn.getAttribute('data-filter');
          document.querySelectorAll('[data-filter]').forEach(function (other) {{
            other.setAttribute('aria-pressed', String(other === btn));
          }});
          applyFilters();
        }});
      }});

      document.querySelectorAll('[data-rule-filter]').forEach(function (btn) {{
        btn.addEventListener('click', function () {{
          var ruleId = btn.getAttribute('data-rule-filter');
          activeRule = activeRule === ruleId ? '' : ruleId;
          document.querySelectorAll('[data-rule-filter]').forEach(function (other) {{
            other.setAttribute('aria-pressed', String(other.getAttribute('data-rule-filter') === activeRule));
          }});
          applyFilters();
        }});
      }});

      if (searchInput) {{
        searchInput.addEventListener('input', applyFilters);
        document.addEventListener('keydown', function (ev) {{
          if (ev.key === '/' && !ev.ctrlKey && !ev.metaKey && !ev.altKey) {{
            var tag = document.activeElement ? document.activeElement.tagName : '';
            if (tag !== 'INPUT' && tag !== 'TEXTAREA' && tag !== 'SELECT') {{
              ev.preventDefault();
              searchInput.focus();
            }}
          }}
        }});
      }}

      var fixableBtn = document.getElementById('toggle-fixable');
      if (fixableBtn) {{
        fixableBtn.addEventListener('click', function () {{
          fixableOnly = !fixableOnly;
          fixableBtn.setAttribute('aria-pressed', String(fixableOnly));
          applyFilters();
        }});
      }}

      var passingBtn = document.getElementById('toggle-passing');
      if (passingBtn) {{
        passingBtn.addEventListener('click', function () {{
          hidePassing = !hidePassing;
          passingBtn.setAttribute('aria-pressed', String(hidePassing));
          applyFilters();
        }});
      }}

      var resetBtn = document.getElementById('reset-filters');
      if (resetBtn) {{
        resetBtn.addEventListener('click', function () {{
          activeSeverity = 'all';
          activeRule = '';
          fixableOnly = false;
          hidePassing = false;
          if (searchInput) {{ searchInput.value = ''; }}
          if (fixableBtn) {{ fixableBtn.setAttribute('aria-pressed', 'false'); }}
          if (passingBtn) {{ passingBtn.setAttribute('aria-pressed', 'false'); }}
          document.querySelectorAll('[data-filter]').forEach(function (other) {{
            other.setAttribute('aria-pressed', String(other.getAttribute('data-filter') === 'all'));
          }});
          document.querySelectorAll('[data-rule-filter]').forEach(function (other) {{
            other.setAttribute('aria-pressed', 'false');
          }});
          applyFilters();
        }});
      }}
    }})();
  </script>
</body>
</html>
"""


def format_fix_json(previews: list[FileFixPreview], *, applied: bool = False) -> str:
    """Format proposed or applied auto-fixes as pretty-printed JSON."""
    payload = {
        "mode": "apply" if applied else "dry-run",
        "total_files": len(previews),
        "total_changes": sum(len(p.changes) for p in previews),
        "files": [
            {
                "file_path": preview.file_path,
                "changes": [
                    {
                        "rule_id": ch.rule_id,
                        "line": ch.line,
                        "description": ch.description,
                    }
                    for ch in preview.changes
                ],
                "unified_diff": preview.unified_diff,
            }
            for preview in previews
        ],
    }
    return json.dumps(payload, indent=2)


def _render_diff_lines_html(unified_diff: str, file_path: str = "") -> str:
    if not unified_diff.strip():
        return '<p class="ok-msg">No textual diff generated.</p>'
    rendered: list[str] = []
    for raw_line in unified_diff.splitlines():
        esc = html.escape(raw_line)
        if raw_line.startswith("+++") or raw_line.startswith("---"):
            rendered.append(f'<div class="diff-line diff-meta">{esc}</div>')
        elif raw_line.startswith("@@"):
            rendered.append(f'<div class="diff-line diff-hunk">{esc}</div>')
        elif raw_line.startswith("+"):
            rendered.append(f'<div class="diff-line diff-add"><ins>{esc}</ins></div>')
        elif raw_line.startswith("-"):
            rendered.append(f'<div class="diff-line diff-del"><del>{esc}</del></div>')
        else:
            rendered.append(f'<div class="diff-line diff-ctx">{esc}</div>')
    label = f"Unified diff for {html.escape(file_path)}" if file_path else "Unified diff"
    return f'<div class="diff-view" tabindex="0" role="region" aria-label="{label}">{"".join(rendered)}</div>'


def format_fix_diff_html(previews: list[FileFixPreview]) -> str:
    """Format proposed auto-fixes as a self-contained, accessible interactive HTML diff preview."""
    total_changes = sum(len(p.changes) for p in previews)
    rule_counts: dict[str, int] = {}
    for preview in previews:
        for ch in preview.changes:
            rule_counts[ch.rule_id] = rule_counts.get(ch.rule_id, 0) + 1

    cards: list[str] = []
    for idx, preview in enumerate(previews):
        esc_path = html.escape(preview.file_path)
        panel_id = f"diff-panel-{idx}"
        change_items = "".join(
            f"<li><code>{html.escape(ch.rule_id)}</code> (line {ch.line}): {html.escape(ch.description)}</li>"
            for ch in preview.changes
        )
        diff_html = _render_diff_lines_html(preview.unified_diff, preview.file_path)
        cards.append(
            '<section class="file-card">'
            '<div class="card-header">'
            f'<h2><span>{esc_path}</span> <span class="badge badge-pass">{len(preview.changes)} fix(es)</span></h2>'
            f'<button type="button" class="toggle-btn" aria-expanded="true" aria-controls="{panel_id}" data-target="{panel_id}">Hide diff</button>'
            "</div>"
            f'<div id="{panel_id}" class="card-body">'
            f'<ul class="change-list">{change_items}</ul>'
            f"{diff_html}"
            "</div>"
            "</section>"
        )

    body_content = (
        "".join(cards)
        if cards
        else '<section class="file-card"><p class="ok-msg">No safe auto-fixes needed.</p></section>'
    )
    rule_cards = "".join(
        f'<div class="stat"><span class="stat-label">{html.escape(rule_id)}</span>'
        f'<span class="stat-value">{count}</span></div>'
        for rule_id, count in sorted(rule_counts.items())
    )

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>OpenA11y Auto-Fix Diff Preview</title>
  <style>
    :root {{ color-scheme: light; }}
    body {{ font-family: system-ui, -apple-system, Segoe UI, Roboto, sans-serif; margin: 0; background: #f8fafc; color: #0f172a; line-height: 1.5; }}
    .container {{ max-width: 1080px; margin: 0 auto; padding: 2rem 1.25rem; }}
    header {{ margin-bottom: 1.5rem; }}
    h1 {{ margin: 0 0 0.25rem; font-size: 1.85rem; }}
    .subtitle {{ color: #334155; margin: 0; }}
    .stats {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(150px, 1fr)); gap: 0.75rem; margin: 1.5rem 0; }}
    .stat {{ background: #ffffff; border: 1px solid #cbd5e1; border-radius: 8px; padding: 0.85rem 1rem; }}
    .stat-label {{ display: block; font-size: 0.8rem; color: #475569; text-transform: uppercase; letter-spacing: 0.04em; }}
    .stat-value {{ font-size: 1.5rem; font-weight: 700; color: #0f172a; }}
    .file-card {{ background: #ffffff; border: 1px solid #cbd5e1; border-radius: 10px; padding: 1.25rem; margin-bottom: 1.25rem; }}
    .card-header {{ display: flex; justify-content: space-between; align-items: center; gap: 0.75rem; flex-wrap: wrap; margin-bottom: 0.75rem; }}
    .card-header h2 {{ margin: 0; font-size: 1.15rem; display: flex; align-items: center; gap: 0.6rem; flex-wrap: wrap; }}
    .badge {{ padding: 0.2rem 0.65rem; border-radius: 999px; font-size: 0.875rem; font-weight: 700; }}
    .badge-pass {{ background: #dcfce7; color: #14532d; }}
    .toggle-btn {{ min-height: 44px; min-width: 92px; padding: 0.4rem 0.85rem; border: 1px solid #64748b; border-radius: 6px; background: #ffffff; color: #0f172a; font-weight: 600; cursor: pointer; }}
    .toggle-btn:hover {{ background: #f1f5f9; }}
    .toggle-btn:focus-visible {{ outline: 2px solid #1d4ed8; outline-offset: 2px; }}
    .change-list {{ margin: 0 0 0.85rem; padding-left: 1.25rem; color: #1e293b; }}
    .diff-view {{ border: 1px solid #cbd5e1; border-radius: 6px; overflow-x: auto; font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace; font-size: 0.84rem; background: #ffffff; }}
    .diff-view:focus-visible {{ outline: 2px solid #1d4ed8; outline-offset: 2px; }}
    .diff-line {{ padding: 0.15rem 0.65rem; white-space: pre; }}
    .diff-meta {{ background: #f1f5f9; color: #334155; font-weight: 600; }}
    .diff-hunk {{ background: #eff6ff; color: #1e3a8a; font-weight: 600; }}
    .diff-add {{ background: #dcfce7; color: #14532d; }}
    .diff-del {{ background: #fee2e2; color: #7f1d1d; }}
    .diff-add ins {{ text-decoration: none; }}
    .diff-del del {{ text-decoration: none; }}
    .ok-msg {{ color: #14532d; font-weight: 600; margin: 0; }}
    .skip-link {{ position: absolute; left: -9999px; top: 0; background: #ffffff; color: #0f172a; padding: 0.6rem 1rem; border-radius: 0 0 6px 0; font-weight: 600; text-decoration: none; }}
    .skip-link:focus {{ left: 0; outline: 3px solid #1d4ed8; outline-offset: 2px; }}
    [hidden] {{ display: none; }}
  </style>
</head>
<body>
  <a href="#diff-main" class="skip-link">Skip to diff review</a>
  <div class="container">
    <header>
      <h1>OpenA11y Auto-Fix Diff Preview</h1>
      <p class="subtitle">Dry-run patch review generated by OpenA11y v{html.escape(__version__)}</p>
    </header>
    <main id="diff-main">
      <section aria-label="Auto-fix summary" class="stats">
        <div class="stat"><span class="stat-label">Files Modified</span><span class="stat-value">{len(previews)}</span></div>
        <div class="stat"><span class="stat-label">Total Safe Fixes</span><span class="stat-value">{total_changes}</span></div>
        {rule_cards}
      </section>
      {body_content}
    </main>
  </div>
  <script>
    document.querySelectorAll('.toggle-btn').forEach(function (btn) {{
      btn.addEventListener('click', function () {{
        var target = document.getElementById(btn.getAttribute('data-target'));
        var expanded = btn.getAttribute('aria-expanded') === 'true';
        btn.setAttribute('aria-expanded', String(!expanded));
        btn.textContent = expanded ? 'Show diff' : 'Hide diff';
        if (target) {{ target.hidden = expanded; }}
      }});
    }});
  </script>
</body>
</html>
"""


def format_rules_markdown(rules: list[RuleInfo], fixable_rules: frozenset[str] | set[str] = frozenset()) -> str:
    """Format supported WCAG rules as a Markdown table."""
    lines = [
        "# OpenA11y WCAG Rules",
        "",
        f"Total rules: {len(rules)}",
        "",
        "| Rule ID | Severity | WCAG | Auto-Fix | Title |",
        "|---|---|---|---|---|",
    ]
    for rule in rules:
        safe_wcag = rule.wcag.replace("|", "\\|")
        safe_title = rule.title.replace("|", "\\|")
        fix_mark = "Yes" if rule.rule_id in fixable_rules else "—"
        lines.append(f"| `{rule.rule_id}` | {rule.severity.value} | {safe_wcag} | {fix_mark} | {safe_title} |")
    return "\n".join(lines)
