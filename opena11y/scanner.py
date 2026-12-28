"""File and directory scanner for OpenA11y."""

from __future__ import annotations

import json
import time
from collections import Counter
from pathlib import Path
from typing import Callable

from opena11y.config import CONFIG_FILENAME, IGNORE_FILENAME, OpenA11yConfig, load_config, should_ignore
from opena11y.models import AuditSummary, FileReport, Severity
from opena11y.parser import parse_html
from opena11y.rules import run_rules
from opena11y.templates import COMPONENT_ONLY_SKIP_RULES, TEMPLATE_EXTENSIONS, extract_template_html


HTML_EXTENSIONS = frozenset({".html", ".htm"})
WATCH_EXTRA_EXTENSIONS = frozenset({".css"})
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


def _summarize_reports(reports: list[FileReport]) -> AuditSummary:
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


def _issue_baseline_key(file_path: str, rule_id: str, message: str) -> tuple[str, str, str]:
    norm_path = file_path.replace("\\", "/").lstrip("./")
    return (norm_path, rule_id, message)


def load_baseline(baseline_path: Path) -> Counter[tuple[str, str, str]]:
    """Load issue keys from a saved OpenA11y JSON report for regression filtering."""
    path_obj = Path(baseline_path)
    if not path_obj.is_file():
        raise FileNotFoundError(f"Baseline file not found: {path_obj}")
    try:
        raw = json.loads(path_obj.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise ValueError(f"Invalid baseline JSON in {path_obj}: {exc}") from exc
    if not isinstance(raw, dict) or not isinstance(raw.get("files"), list):
        raise ValueError(f"Invalid baseline JSON structure in {path_obj}: expected an object with 'files' list.")

    counts: Counter[tuple[str, str, str]] = Counter()
    for file_entry in raw["files"]:
        if not isinstance(file_entry, dict):
            continue
        file_path = file_entry.get("file_path")
        issues = file_entry.get("issues")
        if not isinstance(file_path, str) or not isinstance(issues, list):
            continue
        for issue in issues:
            if not isinstance(issue, dict):
                continue
            rule_id = issue.get("rule_id")
            message = issue.get("message")
            if isinstance(rule_id, str) and isinstance(message, str):
                counts[_issue_baseline_key(file_path, rule_id, message)] += 1
    return counts


def filter_summary_against_baseline(
    summary: AuditSummary,
    baseline_counts: Counter[tuple[str, str, str]],
) -> AuditSummary:
    """Return a new AuditSummary containing only issues not present in baseline_counts."""
    remaining = Counter(baseline_counts)
    filtered_reports: list[FileReport] = []
    for report in summary.files:
        kept_issues = []
        for issue in report.issues:
            key = _issue_baseline_key(report.file_path, issue.rule_id, issue.message)
            if remaining[key] > 0:
                remaining[key] -= 1
            else:
                kept_issues.append(issue)
        filtered_reports.append(
            FileReport(
                file_path=report.file_path,
                issues=kept_issues,
                score=calculate_score(kept_issues),
            )
        )
    return _summarize_reports(filtered_reports)


def filter_summary_by_severity(summary: AuditSummary, min_severity: str) -> AuditSummary:
    """Return a new AuditSummary keeping only issues at or above min_severity."""
    order = (
        Severity.CRITICAL.value,
        Severity.SERIOUS.value,
        Severity.MODERATE.value,
        Severity.MINOR.value,
    )
    if min_severity not in order:
        raise ValueError(f"Unknown severity level: {min_severity}")
    allowed = set(order[: order.index(min_severity) + 1])
    filtered_reports = [
        FileReport(
            file_path=report.file_path,
            issues=[issue for issue in report.issues if issue.severity.value in allowed],
            score=calculate_score([issue for issue in report.issues if issue.severity.value in allowed]),
        )
        for report in summary.files
    ]
    return _summarize_reports(filtered_reports)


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
    return _summarize_reports(reports)


def collect_watch_snapshot(
    target: Path,
    config: OpenA11yConfig | None = None,
    config_path: Path | None = None,
    ignore_patterns: tuple[str, ...] = (),
    include_templates: bool | None = None,
) -> dict[Path, tuple[int, int]]:
    """Collect (mtime_ns, size) for target files, local CSS files, and config files."""
    target = Path(target)
    if not target.exists():
        raise FileNotFoundError(f"Path not found: {target}")
    resolved_cfg = config if config is not None else load_config(target, config_path=config_path)
    merged_ignores = resolved_cfg.ignore_patterns + tuple(ignore_patterns)
    base_dir = resolved_cfg.base_dir or (target if target.is_dir() else target.parent)
    scan_templates = resolved_cfg.include_templates if include_templates is None else include_templates

    watched_exts = set(HTML_EXTENSIONS | WATCH_EXTRA_EXTENSIONS)
    if scan_templates:
        watched_exts.update(TEMPLATE_EXTENSIONS)

    candidates: list[Path] = []
    if target.is_file():
        candidates.append(target)
        # Include local CSS files under the parent directory so stylesheet edits trigger rescans.
        for css_file in sorted(target.parent.rglob("*.css")):
            if any(part in SKIP_DIRS for part in css_file.parts):
                continue
            if not should_ignore(css_file, base_dir, merged_ignores):
                candidates.append(css_file)
    else:
        candidates.extend(
            collect_html_files(
                target,
                ignore_patterns=merged_ignores,
                base_dir=base_dir,
                extensions=frozenset(watched_exts),
                include_templates=scan_templates,
            )
        )

    for special in (
        config_path,
        base_dir / CONFIG_FILENAME,
        base_dir / IGNORE_FILENAME,
    ):
        if special is not None and special.is_file():
            candidates.append(special)

    snapshot: dict[Path, tuple[int, int]] = {}
    for path in candidates:
        try:
            st = path.stat()
        except OSError:
            continue
        snapshot[path.resolve()] = (st.st_mtime_ns, st.st_size)
    return snapshot


def watch_path(
    target: Path,
    *,
    config_path: Path | None = None,
    disabled_rules: set[str] | None = None,
    ignore_patterns: tuple[str, ...] = (),
    include_templates: bool | None = None,
    interval: float = 1.0,
    on_result: Callable[[AuditSummary, list[Path]], None] | None = None,
    max_cycles: int | None = None,
    sleep_fn: Callable[[float], None] | None = None,
) -> int:
    """Continuously watch target files and re-scan whenever changes are detected."""
    if interval <= 0:
        raise ValueError("Watch interval must be greater than 0 seconds.")
    target = Path(target)
    if not target.exists():
        raise FileNotFoundError(f"Path not found: {target}")
    sleep = sleep_fn or time.sleep

    def _run_once() -> tuple[OpenA11yConfig, AuditSummary]:
        cfg = load_config(target, config_path=config_path)
        summary = scan_path(
            target,
            config=cfg,
            disabled_rules=disabled_rules,
            ignore_patterns=ignore_patterns,
            include_templates=include_templates,
        )
        return cfg, summary

    cfg, summary = _run_once()
    prev_snapshot = collect_watch_snapshot(
        target,
        config=cfg,
        config_path=config_path,
        ignore_patterns=ignore_patterns,
        include_templates=include_templates,
    )
    scan_count = 1
    if on_result is not None:
        on_result(summary, [])

    cycles = 0
    while max_cycles is None or cycles < max_cycles:
        try:
            sleep(interval)
        except KeyboardInterrupt:
            break
        cycles += 1
        curr_snapshot = collect_watch_snapshot(
            target,
            config=cfg,
            config_path=config_path,
            ignore_patterns=ignore_patterns,
            include_templates=include_templates,
        )
        changed = sorted(
            path
            for path in (set(prev_snapshot) | set(curr_snapshot))
            if prev_snapshot.get(path) != curr_snapshot.get(path)
        )
        if not changed:
            continue
        cfg, summary = _run_once()
        prev_snapshot = collect_watch_snapshot(
            target,
            config=cfg,
            config_path=config_path,
            ignore_patterns=ignore_patterns,
            include_templates=include_templates,
        )
        scan_count += 1
        if on_result is not None:
            on_result(summary, changed)

    return scan_count
