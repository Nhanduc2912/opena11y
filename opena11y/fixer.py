"""Safe auto-fix engine for common WCAG issues."""

from __future__ import annotations

import re
from pathlib import Path

from opena11y.models import FixChange
from opena11y.scanner import collect_html_files


_HTML_NO_LANG_RE = re.compile(r"<html(?![^>]*\blang\s*=)([^>]*)>", re.IGNORECASE)
_IMG_NO_ALT_RE = re.compile(r"<img(?![^>]*\balt\s*=)([^>]*?)(/?)>", re.IGNORECASE)
_VIEWPORT_META_RE = re.compile(
    r"<meta\b([^>]*\bname\s*=\s*(['\"])viewport\2[^>]*)>",
    re.IGNORECASE,
)
_CONTENT_ATTR_RE = re.compile(
    r"(\bcontent\s*=\s*)(['\"])(.*?)\2",
    re.IGNORECASE | re.DOTALL,
)
_BAD_ZOOM_DIRECTIVE_RE = re.compile(
    r"\b(?:user-scalable\s*=\s*(?:no|0)|maximum-scale\s*=\s*1(?:\.0+)?)\b",
    re.IGNORECASE,
)


def _strip_zoom_block(content: str) -> str:
    parts = [part.strip() for part in content.split(",")]
    kept = [part for part in parts if part and not _BAD_ZOOM_DIRECTIVE_RE.fullmatch(part)]
    return ", ".join(kept)


def fix_html_text(html_text: str, file_path: str, default_lang: str = "en") -> tuple[str, list[FixChange]]:
    """Apply safe, non-destructive accessibility fixes to HTML text."""
    changes: list[FixChange] = []
    updated = html_text

    def _add_lang(match: re.Match[str]) -> str:
        line = updated[: match.start()].count("\n") + 1
        changes.append(FixChange(
            file_path=file_path,
            rule_id="html-lang",
            line=line,
            description=f'Added lang="{default_lang}" to <html>.',
        ))
        return f'<html lang="{default_lang}"{match.group(1)}>'

    updated = _HTML_NO_LANG_RE.sub(_add_lang, updated, count=1)

    def _fix_viewport(match: re.Match[str]) -> str:
        attrs = match.group(1)
        content_match = _CONTENT_ATTR_RE.search(attrs)
        if not content_match:
            return match.group(0)
        orig_content = content_match.group(3)
        cleaned = _strip_zoom_block(orig_content)
        if cleaned == orig_content.strip() or not _BAD_ZOOM_DIRECTIVE_RE.search(orig_content):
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


def fix_path(target: Path, apply: bool = False, default_lang: str = "en") -> list[FixChange]:
    """Preview or apply safe accessibility fixes across a file or directory."""
    all_changes: list[FixChange] = []
    for file_path in collect_html_files(target):
        original = file_path.read_text(encoding="utf-8", errors="replace")
        updated, changes = fix_html_text(original, str(file_path), default_lang=default_lang)
        if changes and apply:
            file_path.write_text(updated, encoding="utf-8")
        all_changes.extend(changes)
    return all_changes
