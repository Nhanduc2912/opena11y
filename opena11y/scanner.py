"""File and directory scanner for OpenA11y."""

from __future__ import annotations

from pathlib import Path

from opena11y.models import AuditSummary, FileReport, Severity
from opena11y.parser import parse_html
from opena11y.rules import run_rules


HTML_EXTENSIONS = frozenset({".html", ".htm"})
SKIP_DIRS = frozenset({".git", "node_modules", ".venv", "venv", "dist", "build", "__pycache__"})


def calculate_score(issues: list) -> int:
    """Compute a 0-100 accessibility score based on issue severities."""
    penalty = sum(issue.severity.penalty for issue in issues)
    return max(0, 100 - penalty)


def collect_html_files(target: Path) -> list[Path]:
    """Collect HTML files from a file path or recursively from a directory."""
    target = Path(target)
    if not target.exists():
        raise FileNotFoundError(f"Path not found: {target}")
    if target.is_file():
        return [target]
    results: list[Path] = []
    for path in sorted(target.rglob("*")):
        if any(part in SKIP_DIRS for part in path.parts):
            continue
        if path.is_file() and path.suffix.lower() in HTML_EXTENSIONS:
            results.append(path)
    return results


def scan_file(file_path: Path) -> FileReport:
    """Audit a single HTML file."""
    text = Path(file_path).read_text(encoding="utf-8", errors="replace")
    root = parse_html(text)
    issues = run_rules(root, str(file_path), text)
    return FileReport(
        file_path=str(file_path),
        issues=issues,
        score=calculate_score(issues),
    )


def scan_path(target: Path) -> AuditSummary:
    """Audit an HTML file or directory of HTML files."""
    files = collect_html_files(target)
    reports = [scan_file(f) for f in files]
    counts = {sev.value: 0 for sev in Severity}
    total_issues = 0
    for report in reports:
        for issue in report.issues:
            counts[issue.severity.value] += 1
            total_issues += 1
    avg_score = round(sum(r.score for r in reports) / len(reports)) if reports else 100
    return AuditSummary(
        files=reports,
        total_issues=total_issues,
        average_score=avg_score,
        counts_by_severity=counts,
    )
