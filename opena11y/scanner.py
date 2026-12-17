"""File and directory scanner for OpenA11y."""

from __future__ import annotations

from pathlib import Path

from opena11y.config import OpenA11yConfig, load_config, should_ignore
from opena11y.models import AuditSummary, FileReport, Severity
from opena11y.parser import parse_html
from opena11y.rules import run_rules
from opena11y.templates import COMPONENT_ONLY_SKIP_RULES, TEMPLATE_EXTENSIONS, extract_template_html


HTML_EXTENSIONS = frozenset({".html", ".htm"})
SKIP_DIRS = frozenset({".git", "node_modules", ".venv", "venv", "dist", "build", "__pycache__"})


def calculate_score(issues: list) -> int:
    """Compute a 0-100 accessibility score based on issue severities."""
    penalty = sum(issue.severity.penalty for issue in issues)
    return max(0, 100 - penalty)


def collect_html_files(
    target: Path,
    ignore_patterns: tuple[str, ...] = (),
    base_dir: Path | None = None,
    extensions: frozenset[str] | None = None,
    include_templates: bool = False,
) -> list[Path]:
    """Collect target files from a file path or recursively from a directory."""
    target = Path(target)
    if not target.exists():
        raise FileNotFoundError(f"Path not found: {target}")
    root_dir = base_dir if base_dir is not None else (target if target.is_dir() else target.parent)
    if target.is_file():
        if should_ignore(target, root_dir, ignore_patterns):
            return []
        return [target]
    allowed_exts = extensions if extensions is not None else (
        HTML_EXTENSIONS | TEMPLATE_EXTENSIONS if include_templates else HTML_EXTENSIONS
    )
    results: list[Path] = []
    for path in sorted(target.rglob("*")):
        if any(part in SKIP_DIRS for part in path.parts):
            continue
        if path.is_file() and path.suffix.lower() in allowed_exts:
            if should_ignore(path, root_dir, ignore_patterns):
                continue
            results.append(path)
    return results


def scan_file(
    file_path: Path,
    disabled_rules: set[str] | frozenset[str] | None = None,
) -> FileReport:
    """Audit a single HTML or JSX/TSX/Vue template file."""
    path_obj = Path(file_path)
    raw_text = path_obj.read_text(encoding="utf-8", errors="replace")
    ext = path_obj.suffix.lower()
    effective_disabled = set(disabled_rules or ())

    if ext in TEMPLATE_EXTENSIONS:
        html_text, component_only = extract_template_html(raw_text, ext)
        if component_only:
            effective_disabled.update(COMPONENT_ONLY_SKIP_RULES)
    else:
        html_text = raw_text

    root = parse_html(html_text)
    issues = run_rules(root, str(file_path), raw_text, disabled_rules=effective_disabled)
    return FileReport(
        file_path=str(file_path),
        issues=issues,
        score=calculate_score(issues),
    )


def scan_path(
    target: Path,
    config: OpenA11yConfig | None = None,
    disabled_rules: set[str] | None = None,
    ignore_patterns: tuple[str, ...] = (),
    include_templates: bool | None = None,
) -> AuditSummary:
    """Audit an HTML/template file or directory of files."""
    target = Path(target)
    if not target.exists():
        raise FileNotFoundError(f"Path not found: {target}")
    resolved_cfg = config if config is not None else load_config(target)
    merged_disabled = set(resolved_cfg.disabled_rules)
    if disabled_rules:
        merged_disabled.update(disabled_rules)
    merged_ignores = resolved_cfg.ignore_patterns + tuple(ignore_patterns)
    base_dir = resolved_cfg.base_dir or (target if target.is_dir() else target.parent)
    scan_templates = resolved_cfg.include_templates if include_templates is None else include_templates

    files = collect_html_files(
        target,
        ignore_patterns=merged_ignores,
        base_dir=base_dir,
        include_templates=scan_templates,
    )
    reports = [scan_file(f, disabled_rules=merged_disabled) for f in files]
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
