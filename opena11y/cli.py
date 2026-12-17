"""Command-line interface for OpenA11y."""

from __future__ import annotations

import argparse
from pathlib import Path
from typing import Sequence

from opena11y import __version__
from opena11y.config import load_config
from opena11y.fixer import fix_path
from opena11y.models import Severity
from opena11y.reporters import format_html, format_json, format_markdown, format_sarif, format_text
from opena11y.rules import RULES_REGISTRY
from opena11y.scanner import scan_path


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
        choices=["text", "json", "md", "sarif", "html"],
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
        "--config",
        type=Path,
        default=None,
        help="Path to .opena11y.json configuration file.",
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
        "--templates",
        action="store_true",
        help="Also scan .jsx, .tsx, and .vue template files when scanning a directory.",
    )

    fix_cmd = subparsers.add_parser("fix", help="Preview or apply safe accessibility auto-fixes.")
    fix_cmd.add_argument("target", type=Path, help="HTML file or directory to fix.")
    fix_mode = fix_cmd.add_mutually_exclusive_group()
    fix_mode.add_argument("--dry-run", action="store_true", help="Preview fixes without modifying files (default).")
    fix_mode.add_argument("--apply", action="store_true", help="Write safe fixes to disk.")
    fix_cmd.add_argument("--lang", default=None, help="Default language tag for missing <html lang>.")
    fix_cmd.add_argument("--config", type=Path, default=None, help="Path to .opena11y.json configuration file.")

    subparsers.add_parser("rules", help="List all supported WCAG accessibility rules.")
    return parser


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

    if args.command == "rules":
        for rule in RULES_REGISTRY.values():
            print(f"{rule.rule_id:<20} [{rule.severity.value:<8}] WCAG {rule.wcag:<18} {rule.title}")
        return 0

    if args.command == "scan":
        try:
            cfg = load_config(args.target, config_path=args.config)
            summary = scan_path(
                args.target,
                config=cfg,
                disabled_rules=set(args.disable_rule),
                ignore_patterns=tuple(args.ignore),
                include_templates=True if args.templates else None,
            )
        except (FileNotFoundError, ValueError) as exc:
            print(f"Error: {exc}")
            return 2
        if args.format == "json":
            rendered = format_json(summary)
        elif args.format == "md":
            rendered = format_markdown(summary)
        elif args.format == "sarif":
            rendered = format_sarif(summary)
        elif args.format == "html":
            rendered = format_html(summary)
        else:
            rendered = format_text(summary)
        if args.output is not None:
            args.output.parent.mkdir(parents=True, exist_ok=True)
            args.output.write_text(rendered, encoding="utf-8")
        else:
            print(rendered)
        threshold = args.fail_on or cfg.fail_on or "serious"
        return 1 if _should_fail(summary.counts_by_severity, threshold) else 0

    if args.command == "fix":
        try:
            cfg = load_config(args.target, config_path=args.config)
            default_lang = args.lang or cfg.default_lang or "en"
            changes = fix_path(args.target, apply=args.apply, default_lang=default_lang)
        except (FileNotFoundError, ValueError) as exc:
            print(f"Error: {exc}")
            return 2
        if not changes:
            print("No safe auto-fixes needed.")
            return 0
        mode = "Applied" if args.apply else "Dry-run"
        for ch in changes:
            print(f"[{mode}] {ch.file_path}:{ch.line} ({ch.rule_id}) - {ch.description}")
        return 0

    return 1
