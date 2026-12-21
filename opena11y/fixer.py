"""Safe auto-fix engine for common WCAG issues."""

from __future__ import annotations

import difflib
import re
from pathlib import Path
from typing import Callable

from opena11y.models import FileFixPreview, FixChange
from opena11y.scanner import collect_html_files


_HTML_TAG_RE = re.compile(r"<html([^>]*)>", re.IGNORECASE)
_LANG_ATTR_RE = re.compile(r"\blang\s*=\s*(['\"])(.*?)\1", re.IGNORECASE | re.DOTALL)
_IMG_NO_ALT_RE = re.compile(r"<img(?![^>]*\balt\s*=)([^>]*?)(/?)>", re.IGNORECASE)
_VIEWPORT_META_RE = re.compile(
    r"<meta\b([^>]*\bname\s*=\s*(['\"])viewport\2[^>]*)>",
    re.IGNORECASE,
)
_CONTENT_ATTR_RE = re.compile(
    r"(\bcontent\s*=\s*)(['\"])(.*?)\2",
    re.IGNORECASE | re.DOTALL,
)
def _is_bad_zoom_directive(part: str) -> bool:
    cleaned = part.strip().lower().replace(" ", "")
    if "=" not in cleaned:
        return False
    key, val = cleaned.split("=", 1)
    if key == "user-scalable" and val in {"no", "0", "false"}:
        return True
    if key == "maximum-scale":
        try:
            return float(val) < 2.0
        except ValueError:
            return False
    return False


def _strip_zoom_block(content: str) -> tuple[str, bool]:
    parts = [part.strip() for part in content.split(",")]
    kept = [part for part in parts if part and not _is_bad_zoom_directive(part)]
    removed = any(_is_bad_zoom_directive(part) for part in parts if part)
    return ", ".join(kept), removed


def fix_html_text(html_text: str, file_path: str, default_lang: str = "en") -> tuple[str, list[FixChange]]:
    """Apply safe, non-destructive accessibility fixes to HTML text."""
    changes: list[FixChange] = []
    updated = html_text

    def _fix_html_lang(match: re.Match[str]) -> str:
        attrs = match.group(1)
        line = updated[: match.start()].count("\n") + 1
        lang_match = _LANG_ATTR_RE.search(attrs)
        if lang_match is None:
            changes.append(FixChange(
                file_path=file_path,
                rule_id="html-lang",
                line=line,
                description=f'Added lang="{default_lang}" to <html>.',
            ))
            return f'<html lang="{default_lang}"{attrs}>'
        if not lang_match.group(2).strip():
            quote = lang_match.group(1)
            new_attrs = attrs[: lang_match.start(2)] + default_lang + attrs[lang_match.end(2) :]
            changes.append(FixChange(
                file_path=file_path,
                rule_id="html-lang",
                line=line,
                description=f'Updated empty lang={quote}{quote} to lang="{default_lang}" on <html>.',
            ))
            return f"<html{new_attrs}>"
        return match.group(0)

    updated = _HTML_TAG_RE.sub(_fix_html_lang, updated, count=1)

    def _fix_viewport(match: re.Match[str]) -> str:
        attrs = match.group(1)
        content_match = _CONTENT_ATTR_RE.search(attrs)
        if not content_match:
            return match.group(0)
        orig_content = content_match.group(3)
        cleaned, removed = _strip_zoom_block(orig_content)
        if not removed:
            return match.group(0)
        line = updated[: match.start()].count("\n") + 1
        changes.append(FixChange(
            file_path=file_path,
            rule_id="meta-viewport-zoom",
            line=line,
            description="Removed zoom-disabling viewport directive so users can pinch-zoom.",
        ))
        quote = content_match.group(2)
        new_attrs = (
            attrs[: content_match.start()]
            + f"{content_match.group(1)}{quote}{cleaned}{quote}"
            + attrs[content_match.end() :]
        )
        return f"<meta{new_attrs}>"

    updated = _VIEWPORT_META_RE.sub(_fix_viewport, updated)

    def _add_alt(match: re.Match[str]) -> str:
        line = updated[: match.start()].count("\n") + 1
        changes.append(FixChange(
            file_path=file_path,
            rule_id="img-alt",
            line=line,
            description='Added empty alt="" placeholder to <img> (update with descriptive text if non-decorative).',
        ))
        attrs = match.group(1)
        closing = match.group(2)
        return f'<img{attrs} alt=""{closing}>'

    updated = _IMG_NO_ALT_RE.sub(_add_alt, updated)
    return updated, changes


def build_unified_diff(original: str, updated: str, file_path: str) -> str:
    """Generate a unified diff string comparing original and fixed HTML."""
    norm_path = file_path.replace("\\", "/")
    diff_lines = difflib.unified_diff(
        original.splitlines(),
        updated.splitlines(),
        fromfile=f"a/{norm_path}",
        tofile=f"b/{norm_path}",
        lineterm="",
    )
    return "\n".join(diff_lines)


def preview_fixes(target: Path, default_lang: str = "en") -> list[FileFixPreview]:
    """Collect proposed safe fixes and unified diffs without writing to disk."""
    previews: list[FileFixPreview] = []
    for file_path in collect_html_files(target):
        original = file_path.read_text(encoding="utf-8", errors="replace")
        updated, changes = fix_html_text(original, str(file_path), default_lang=default_lang)
        if not changes:
            continue
        diff_text = build_unified_diff(original, updated, str(file_path))
        previews.append(FileFixPreview(
            file_path=str(file_path),
            original_text=original,
            updated_text=updated,
            changes=changes,
            unified_diff=diff_text,
        ))
    return previews


def fix_path(target: Path, apply: bool = False, default_lang: str = "en") -> list[FixChange]:
    """Preview or apply safe accessibility fixes across a file or directory."""
    all_changes: list[FixChange] = []
    for preview in preview_fixes(target, default_lang=default_lang):
        if apply:
            Path(preview.file_path).write_text(preview.updated_text, encoding="utf-8")
        all_changes.extend(preview.changes)
    return all_changes


def interactive_fix(
    target: Path,
    default_lang: str = "en",
    input_fn: Callable[[str], str] = input,
    output_fn: Callable[[str], None] = print,
) -> list[FixChange]:
    """Interactively review unified diffs per file and apply approved fixes."""
    previews = preview_fixes(target, default_lang=default_lang)
    applied: list[FixChange] = []
    apply_all = False

    for idx, preview in enumerate(previews, start=1):
        if not apply_all:
            output_fn(f"\n=== [{idx}/{len(previews)}] {preview.file_path} ({len(preview.changes)} fix(es)) ===")
            for ch in preview.changes:
                output_fn(f"  - line {ch.line} ({ch.rule_id}): {ch.description}")
            if preview.unified_diff:
                output_fn(preview.unified_diff)
            try:
                choice = input_fn(f"Apply fixes to {preview.file_path}? [y]es / [n]o / [a]ll / [q]uit: ").strip().lower()
            except EOFError:
                break
            if choice in {"q", "quit"}:
                break
            if choice in {"a", "all"}:
                apply_all = True
            elif choice not in {"y", "yes"}:
                output_fn(f"[Skipped] {preview.file_path}")
                continue

        Path(preview.file_path).write_text(preview.updated_text, encoding="utf-8")
        applied.extend(preview.changes)
        output_fn(f"[Applied] {preview.file_path} ({len(preview.changes)} fix(es))")

    return applied
