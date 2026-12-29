"""Command-line interface for OpenA11y."""

from __future__ import annotations

import argparse
import json
import time
from pathlib import Path
from typing import Sequence

from opena11y import __version__
from opena11y.config import CONFIG_FILENAME, IGNORE_FILENAME, load_config
from opena11y.contrast import (
    contrast_ratio,
    meets_wcag_aa,
    meets_wcag_aaa,
    parse_color,
    suggest_accessible_foreground,
)
from opena11y.fixer import AUTO_FIXABLE_RULES, fix_path, interactive_fix, preview_fixes
from opena11y.models import AuditSummary, Severity
from opena11y.reporters import (
    format_csv,
    format_fix_diff_html,
    format_fix_json,
    format_github,
    format_html,
    format_json,
    format_junit,
    format_markdown,
    format_rules_markdown,
    format_sarif,
    format_text,
)
from opena11y.rules import RULES_REGISTRY
from opena11y.scanner import (
    filter_summary_against_baseline,
    filter_summary_by_severity,
    load_baseline,
    scan_path,
    watch_path,
)


def build_parser() -> argparse.ArgumentParser:
    """Create the root CLI parser for OpenA11y."""
    parser = argparse.ArgumentParser(
        prog="opena11y",
        description="OpenA11y: zero-dependency WCAG accessibility auditor and auto-fix advisor.",
    )
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    subparsers = parser.add_subparsers(dest="command", required=True)

    scan_cmd = subparsers.add_parser("scan", help="Scan an HTML file or directory for WCAG issues.")
    scan_cmd.add_argument("target", type=Path, help="HTML file or directory to scan.")
    scan_cmd.add_argument(
        "--format",
        choices=["text", "json", "md", "csv", "sarif", "html", "github", "junit"],
        default="text",
        help="Output report format.",
    )
    scan_cmd.add_argument(
        "-o",
        "--output",
        type=Path,
        default=None,
        help="Optional file path to write the report to instead of stdout.",
    )
    scan_cmd.add_argument(
        "--fail-on",
        choices=["critical", "serious", "moderate", "minor", "none"],
        default=None,
        help="Exit non-zero if issues at or above this severity are found (default: config or serious).",
    )
    scan_cmd.add_argument(
        "--min-score",
        type=int,
        default=None,
        metavar="SCORE",
        help="Exit non-zero if average audit score is below this 0-100 threshold.",
    )
    scan_cmd.add_argument(
        "--config",
        type=Path,
        default=None,
        help="Path to .opena11y.json configuration file.",
    )
    scan_cmd.add_argument(
        "--rule",
        action="append",
        default=[],
        metavar="RULE_ID",
        help="Run only the specified rule ID(s) (can be repeated).",
    )
    scan_cmd.add_argument(
        "--disable-rule",
        action="append",
        default=[],
        metavar="RULE_ID",
        help="Disable a specific rule ID (can be repeated).",
    )
    scan_cmd.add_argument(
        "--ignore",
        action="append",
        default=[],
        metavar="PATTERN",
        help="Ignore files matching glob pattern (can be repeated).",
    )
    scan_cmd.add_argument(
        "--baseline",
        type=Path,
        default=None,
        help="Path to a saved JSON report; only newly introduced issues are reported and gated.",
    )
    scan_cmd.add_argument(
        "--min-severity",
        choices=["critical", "serious", "moderate", "minor"],
        default=None,
        help="Report and gate only on issues at or above this severity level.",
    )
    scan_cmd.add_argument(
        "--templates",
        action="store_true",
        help="Also scan .jsx, .tsx, .vue, .svelte, and .astro template files when scanning a directory.",
    )
    scan_cmd.add_argument(
        "-w",
        "--watch",
        action="store_true",
        help="Watch target HTML/template/CSS files and re-scan on changes.",
    )
    scan_cmd.add_argument(
        "--interval",
        type=float,
        default=1.0,
        help="Polling interval in seconds for --watch mode (default: 1.0).",
    )

    fix_cmd = subparsers.add_parser("fix", help="Preview or apply safe accessibility auto-fixes.")
    fix_cmd.add_argument("target", type=Path, help="HTML file or directory to fix.")
    fix_mode = fix_cmd.add_mutually_exclusive_group()
    fix_mode.add_argument("--dry-run", action="store_true", help="Preview fixes without modifying files (default).")
    fix_mode.add_argument("--apply", action="store_true", help="Write safe fixes to disk.")
    fix_mode.add_argument("-i", "--interactive", action="store_true", help="Review diffs interactively and apply per file.")
    fix_cmd.add_argument("--diff", action="store_true", help="Output unified diff preview for proposed fixes.")
    fix_cmd.add_argument(
        "--format",
        choices=["text", "diff", "html", "json"],
        default="text",
        help="Fix preview output format (default: text).",
    )
    fix_cmd.add_argument(
        "-o",
        "--output",
        type=Path,
        default=None,
        help="Optional file path to write the fix preview report (e.g. HTML diff) instead of stdout.",
    )
    fix_cmd.add_argument("--lang", default=None, help="Default language tag for missing <html lang>.")
    fix_cmd.add_argument("--config", type=Path, default=None, help="Path to .opena11y.json configuration file.")
    fix_cmd.add_argument(
        "--rule",
        action="append",
        default=[],
        metavar="RULE_ID",
        help="Apply fixes only for the specified rule ID(s) (can be repeated).",
    )
    fix_cmd.add_argument(
        "--disable-rule",
        action="append",
        default=[],
        metavar="RULE_ID",
        help="Disable fixing a specific rule ID (can be repeated).",
    )
    fix_cmd.add_argument(
        "--ignore",
        action="append",
        default=[],
        metavar="PATTERN",
        help="Ignore files matching glob pattern (can be repeated).",
    )

    rules_cmd = subparsers.add_parser("rules", help="List all supported WCAG accessibility rules.")
    rules_cmd.add_argument("--rule", default=None, metavar="RULE_ID", help="Show full details for a single rule ID.")
    rules_cmd.add_argument(
        "--severity",
        choices=["critical", "serious", "moderate", "minor"],
        default=None,
        help="Filter rules by severity level.",
    )
    rules_cmd.add_argument(
        "--wcag",
        default=None,
        metavar="QUERY",
        help="Filter rules by WCAG criterion or level (e.g. '2.5' or 'Level AA').",
    )
    rules_cmd.add_argument(
        "--format",
        choices=["text", "json", "md"],
        default="text",
        help="Output format for rules (default: text).",
    )
    rules_cmd.add_argument(
        "--fixable",
        action="store_true",
        help="Show only rules that have safe auto-fixes available.",
    )

    contrast_cmd = subparsers.add_parser("contrast", help="Check WCAG contrast ratio between two CSS colors.")
    contrast_cmd.add_argument("foreground", help="Foreground CSS color (hex, rgb, hsl, oklch, color-mix, named, etc.).")
    contrast_cmd.add_argument("background", help="Background CSS color.")
    contrast_cmd.add_argument(
        "--large",
        action="store_true",
        help="Evaluate primary pass/suggestion against large text thresholds (3.0:1 AA, 4.5:1 AAA).",
    )
    contrast_cmd.add_argument(
        "--aaa",
        action="store_true",
        help="Use WCAG AAA thresholds (7.0:1 normal, 4.5:1 large) for --check and foreground suggestion.",
    )
    contrast_cmd.add_argument(
        "--format",
        choices=["text", "json"],
        default="text",
        help="Output format (default: text).",
    )
    contrast_cmd.add_argument(
        "--check",
        action="store_true",
        help="Exit non-zero (1) if the color pair fails the selected WCAG threshold.",
    )

    init_cmd = subparsers.add_parser("init", help="Create starter .opena11y.json and .opena11yignore files.")
    init_cmd.add_argument("target", nargs="?", type=Path, default=Path("."), help="Target directory (default: current directory).")
    init_cmd.add_argument("--lang", default="en", help="Default BCP 47 language tag (default: en).")
    init_cmd.add_argument(
        "--fail-on",
        choices=["critical", "serious", "moderate", "minor", "none"],
        default="serious",
        help="Default fail-on severity gate (default: serious).",
    )
    init_cmd.add_argument(
        "--templates",
        action="store_true",
        help="Enable scanning of .jsx, .tsx, .vue, .svelte, and .astro templates by default.",
    )
    init_cmd.add_argument(
        "--force",
        action="store_true",
        help="Overwrite existing .opena11y.json and .opena11yignore files.",
    )
    return parser


def _emit_output(rendered: str, output_path: Path | None) -> None:
    if output_path is not None:
        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_text(rendered, encoding="utf-8")
    else:
        print(rendered)


def _render_scan_report(summary: AuditSummary, fmt: str) -> str:
    if fmt == "json":
        return format_json(summary)
    if fmt == "md":
        return format_markdown(summary)
    if fmt == "csv":
        return format_csv(summary)
    if fmt == "sarif":
        return format_sarif(summary)
    if fmt == "html":
        return format_html(summary)
    if fmt == "github":
        return format_github(summary)
    if fmt == "junit":
        return format_junit(summary)
    return format_text(summary)


def _resolve_cli_disabled_rules(only_rules: list[str], disable_rules: list[str]) -> set[str]:
    for rid in only_rules + disable_rules:
        if rid not in RULES_REGISTRY:
            raise ValueError(f"Unknown rule ID: {rid}")
    disabled = set(disable_rules)
    if only_rules:
        disabled |= set(RULES_REGISTRY) - set(only_rules)
    return disabled


def _should_fail(counts: dict[str, int], threshold: str) -> bool:
    if threshold == "none":
        return False
    order = [Severity.CRITICAL.value, Severity.SERIOUS.value, Severity.MODERATE.value, Severity.MINOR.value]
    idx = order.index(threshold)
    return any(counts.get(sev, 0) > 0 for sev in order[: idx + 1])


def main(argv: Sequence[str] | None = None) -> int:
    """CLI entry point."""
    parser = build_parser()
    args = parser.parse_args(argv)

    if args.command == "contrast":
        fg = parse_color(args.foreground)
        if fg is None:
            print(f"Error: Invalid foreground CSS color: {args.foreground}")
            return 2
        bg = parse_color(args.background)
        if bg is None:
            print(f"Error: Invalid background CSS color: {args.background}")
            return 2
        ratio = contrast_ratio(fg, bg)
        aa_normal = meets_wcag_aa(ratio, large_text=False)
        aa_large = meets_wcag_aa(ratio, large_text=True)
        aaa_normal = meets_wcag_aaa(ratio, large_text=False)
        aaa_large = meets_wcag_aaa(ratio, large_text=True)
        if args.aaa:
            target_ratio = 4.5 if args.large else 7.0
        else:
            target_ratio = 3.0 if args.large else 4.5
        passes_target = ratio >= target_ratio
        suggested = None if passes_target else suggest_accessible_foreground(fg, bg, target_ratio=target_ratio)
        suggested_hex = f"#{suggested.r:02x}{suggested.g:02x}{suggested.b:02x}" if suggested is not None else None
        if args.format == "json":
            payload = {
                "foreground": args.foreground,
                "background": args.background,
                "ratio": round(ratio, 2),
                "target_ratio": target_ratio,
                "passes_target": passes_target,
                "wcag_aa_normal": aa_normal,
                "wcag_aa_large": aa_large,
                "wcag_aaa_normal": aaa_normal,
                "wcag_aaa_large": aaa_large,
                "suggested_foreground": suggested_hex,
            }
            print(json.dumps(payload, indent=2))
        else:
            print(f"Contrast Ratio: {ratio:.2f}:1")
            print(f"  WCAG AA  Normal (>= 4.5:1): {'PASS' if aa_normal else 'FAIL'}")
            print(f"  WCAG AA  Large  (>= 3.0:1): {'PASS' if aa_large else 'FAIL'}")
            print(f"  WCAG AAA Normal (>= 7.0:1): {'PASS' if aaa_normal else 'FAIL'}")
            print(f"  WCAG AAA Large  (>= 4.5:1): {'PASS' if aaa_large else 'FAIL'}")
            if suggested_hex is not None and suggested is not None:
                new_ratio = contrast_ratio(suggested, bg)
                print(f"  Suggested foreground for >= {target_ratio:.1f}:1: {suggested_hex} ({new_ratio:.2f}:1)")
        return 1 if (args.check and not passes_target) else 0

    if args.command == "rules":
        if args.rule:
            rule = RULES_REGISTRY.get(args.rule)
            if rule is None:
                print(f"Error: Unknown rule ID: {args.rule}")
                return 2
            is_fixable = rule.rule_id in AUTO_FIXABLE_RULES
            if args.format == "json":
                print(json.dumps({
                    "rule_id": rule.rule_id,
                    "title": rule.title,
                    "wcag": rule.wcag,
                    "severity": rule.severity.value,
                    "fixable": is_fixable,
                    "description": rule.description,
                    "suggestion": rule.suggestion,
                }, indent=2))
                return 0
            if args.format == "md":
                print(format_rules_markdown([rule], AUTO_FIXABLE_RULES))
                return 0
            print(f"{rule.rule_id} [{rule.severity.value.upper()}] - {rule.title}")
            print(f"  WCAG: {rule.wcag}")
            print(f"  Auto-fix: {'Available' if is_fixable else 'Manual'}")
            print(f"  Why:  {rule.description}")
            print(f"  Fix:  {rule.suggestion}")
            return 0
        filtered_rules = [
            r
            for r in RULES_REGISTRY.values()
            if (args.severity is None or r.severity.value == args.severity)
            and (args.wcag is None or args.wcag.strip().lower() in r.wcag.lower())
            and (not args.fixable or r.rule_id in AUTO_FIXABLE_RULES)
        ]
        if args.format == "json":
            print(json.dumps([
                {
                    "rule_id": r.rule_id,
                    "title": r.title,
                    "wcag": r.wcag,
                    "severity": r.severity.value,
                    "fixable": r.rule_id in AUTO_FIXABLE_RULES,
                    "description": r.description,
                    "suggestion": r.suggestion,
                }
                for r in filtered_rules
            ], indent=2))
            return 0
        if args.format == "md":
            print(format_rules_markdown(filtered_rules, AUTO_FIXABLE_RULES))
            return 0
        for rule in filtered_rules:
            fix_tag = " [auto-fix]" if rule.rule_id in AUTO_FIXABLE_RULES else ""
            print(f"{rule.rule_id:<34} [{rule.severity.value:<8}] WCAG {rule.wcag:<18} {rule.title}{fix_tag}")
        return 0

    if args.command == "init":
        target_dir = args.target
        if target_dir.exists() and not target_dir.is_dir():
            print(f"Error: Target must be a directory: {target_dir}")
            return 2
        target_dir.mkdir(parents=True, exist_ok=True)
        cfg_file = target_dir / CONFIG_FILENAME
        ignore_file = target_dir / IGNORE_FILENAME
        cfg_payload = {
            "rules": {},
            "ignore": ["dist/**", "build/**", "node_modules/**", "vendor/**"],
            "failOn": args.fail_on,
            "defaultLang": args.lang,
            "includeTemplates": bool(args.templates),
        }
        ignore_content = "# OpenA11y ignore patterns\ndist/**\nbuild/**\nnode_modules/**\nvendor/**\n"

        for path_obj, content in (
            (cfg_file, json.dumps(cfg_payload, indent=2) + "\n"),
            (ignore_file, ignore_content),
        ):
            if path_obj.exists() and not args.force:
                print(f"[Skipped] {path_obj} already exists (use --force to overwrite).")
            else:
                path_obj.write_text(content, encoding="utf-8")
                print(f"[Created] {path_obj}")
        return 0

    if args.command == "scan":
        if args.min_score is not None and not (0 <= args.min_score <= 100):
            print("Error: --min-score must be between 0 and 100.")
            return 2
        try:
            baseline_counts = load_baseline(args.baseline) if args.baseline is not None else None
            cli_disabled = _resolve_cli_disabled_rules(args.rule, args.disable_rule)
        except (FileNotFoundError, ValueError) as exc:
            print(f"Error: {exc}")
            return 2

        if args.watch:
            def _on_watch_result(summary: AuditSummary, changed: list[Path]) -> None:
                if baseline_counts is not None:
                    summary = filter_summary_against_baseline(summary, baseline_counts)
                watch_min_sev = args.min_severity
                if watch_min_sev is None:
                    watch_min_sev = load_config(args.target, config_path=args.config).min_severity
                if watch_min_sev is not None:
                    summary = filter_summary_by_severity(summary, watch_min_sev)
                stamp = time.strftime("%H:%M:%S")
                if changed:
                    names = ", ".join(p.name for p in changed[:3])
                    extra = f" (+{len(changed) - 3} more)" if len(changed) > 3 else ""
                    print(f"\n[{stamp}] Change detected ({names}{extra}); re-scanning...")
                else:
                    print(f"[{stamp}] Watching {args.target} (Ctrl+C to stop)...")
                rendered = _render_scan_report(summary, args.format)
                _emit_output(rendered, args.output)
                if args.output is not None:
                    print(f"[{stamp}] Updated {args.output} (Issues: {summary.total_issues}, Avg Score: {summary.average_score}/100)")

            try:
                watch_path(
                    args.target,
                    config_path=args.config,
                    disabled_rules=cli_disabled,
                    ignore_patterns=tuple(args.ignore),
                    include_templates=True if args.templates else None,
                    interval=args.interval,
                    on_result=_on_watch_result,
                )
            except (FileNotFoundError, ValueError) as exc:
                print(f"Error: {exc}")
                return 2
            except KeyboardInterrupt:
                pass
            print("\nStopped watch mode.")
            return 0

        try:
            cfg = load_config(args.target, config_path=args.config)
            summary = scan_path(
                args.target,
                config=cfg,
                disabled_rules=cli_disabled,
                ignore_patterns=tuple(args.ignore),
                include_templates=True if args.templates else None,
            )
            if baseline_counts is not None:
                summary = filter_summary_against_baseline(summary, baseline_counts)
            effective_min_severity = args.min_severity or cfg.min_severity
            if effective_min_severity is not None:
                summary = filter_summary_by_severity(summary, effective_min_severity)
        except (FileNotFoundError, ValueError) as exc:
            print(f"Error: {exc}")
            return 2
        rendered = _render_scan_report(summary, args.format)
        _emit_output(rendered, args.output)
        threshold = args.fail_on or cfg.fail_on or "serious"
        min_score = args.min_score if args.min_score is not None else cfg.min_score
        failed_sev = _should_fail(summary.counts_by_severity, threshold)
        failed_score = min_score is not None and summary.average_score < min_score
        return 1 if (failed_sev or failed_score) else 0

    if args.command == "fix":
        try:
            fix_disabled = _resolve_cli_disabled_rules(args.rule, args.disable_rule)
            cfg = load_config(args.target, config_path=args.config)
            default_lang = args.lang or cfg.default_lang or "en"
            fix_ignores = tuple(args.ignore)
            if args.interactive:
                interactive_fix(
                    args.target,
                    default_lang=default_lang,
                    config=cfg,
                    disabled_rules=fix_disabled,
                    ignore_patterns=fix_ignores,
                )
                return 0
            previews = preview_fixes(
                args.target,
                default_lang=default_lang,
                config=cfg,
                disabled_rules=fix_disabled,
                ignore_patterns=fix_ignores,
            )
            if args.apply:
                changes = fix_path(
                    args.target,
                    apply=True,
                    default_lang=default_lang,
                    config=cfg,
                    disabled_rules=fix_disabled,
                    ignore_patterns=fix_ignores,
                )
            else:
                changes = [ch for preview in previews for ch in preview.changes]
        except (FileNotFoundError, ValueError) as exc:
            print(f"Error: {exc}")
            return 2
        fmt = "diff" if args.diff and args.format == "text" else args.format
        if fmt == "html":
            _emit_output(format_fix_diff_html(previews), args.output)
            return 0
        if fmt == "json":
            _emit_output(format_fix_json(previews, applied=bool(args.apply)), args.output)
            return 0
        if not changes:
            print("No safe auto-fixes needed.")
            return 0
        if fmt == "diff":
            rendered = "\n\n".join(p.unified_diff for p in previews if p.unified_diff)
            _emit_output(rendered, args.output)
            return 0
        mode = "Applied" if args.apply else "Dry-run"
        lines = [f"[{mode}] {ch.file_path}:{ch.line} ({ch.rule_id}) - {ch.description}" for ch in changes]
        _emit_output("\n".join(lines), args.output)
        return 0

    return 1
