"""Output formatters for OpenA11y audit reports."""

from __future__ import annotations

import json

from opena11y.models import AuditSummary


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


def format_markdown(summary: AuditSummary) -> str:
    """Format an AuditSummary as a Markdown report."""
    lines = [
        "# OpenA11y Accessibility Report",
        "",
        f"- **Files scanned:** {len(summary.files)}",
        f"- **Average Score:** {summary.average_score}/100",
        f"- **Total Issues:** {summary.total_issues}",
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
            lines.append(
                f"| {issue.line} | {issue.severity.value} | `{issue.rule_id}` | {issue.wcag} | {issue.message} |"
            )
        lines.append("")
    return "\n".join(lines)
