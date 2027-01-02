"""Safe auto-fix engine for common WCAG issues."""

from __future__ import annotations

import difflib
import re
from pathlib import Path
from typing import Callable

from opena11y.config import OpenA11yConfig, load_config
from opena11y.models import FileFixPreview, FixChange
from opena11y.scanner import collect_html_files


AUTO_FIXABLE_RULES: frozenset[str] = frozenset({
    "html-lang",
    "html-lang-valid",
    "valid-lang",
    "meta-viewport-zoom",
    "img-alt",
    "table-headers",
    "media-autoplay",
    "aria-hidden-body",
    "avoid-inline-spacing",
    "tabindex-positive",
    "aria-deprecated-role",
    "focusable-disabled",
    "no-redundant-role",
    "aria-unsupported-elements",
})

_BCP47_TAG_RE = re.compile(r"^[a-zA-Z]{2,3}(?:-[a-zA-Z0-9]{1,8})*$")
_HTML_TAG_RE = re.compile(r"<html([^>]*)>", re.IGNORECASE)
_LANG_ATTR_RE = re.compile(r"(?<![a-zA-Z0-9_:-])lang\s*=\s*(['\"])(.*?)\1", re.IGNORECASE | re.DOTALL)
_XML_LANG_ATTR_RE = re.compile(r"(?<![a-zA-Z0-9_-])xml:lang\s*=\s*(['\"])(.*?)\1", re.IGNORECASE | re.DOTALL)
_IMG_NO_ALT_RE = re.compile(r"<img(?![^>]*(?<![a-zA-Z0-9_:-])alt\s*=)([^>]*?)(/?)>", re.IGNORECASE)
_HIDDEN_ATTR_RE = re.compile(r"(?<![a-zA-Z0-9_:-])hidden(?:\s*=|\s|$)", re.IGNORECASE)
_ARIA_HIDDEN_TRUE_RE = re.compile(r"(?<![a-zA-Z0-9_:-])aria-hidden\s*=\s*(['\"])\s*true\s*\1", re.IGNORECASE)
_ROLE_PRESENTATION_RE = re.compile(r"(?<![a-zA-Z0-9_:-])role\s*=\s*(['\"])\s*(?:presentation|none)\s*\1", re.IGNORECASE)
_TH_SCOPE_PLURAL_RE = re.compile(
    r"(<th\b[^>]*?(?<![a-zA-Z0-9_:-])scope\s*=\s*(['\"]))\s*(column|columns|rows)\s*(\2[^>]*>)",
    re.IGNORECASE,
)
_VIDEO_AUTOPLAY_RE = re.compile(
    r"<video(?=(?:[^>]*?(?<![a-zA-Z0-9_:-])autoplay(?:\s*=|\s|>)))(?![^>]*(?<![a-zA-Z0-9_:-])muted(?:\s*=|\s|>))([^>]*)>",
    re.IGNORECASE,
)
_BODY_ARIA_HIDDEN_RE = re.compile(
    r"<(html|body)([^>]*?)(?<![a-zA-Z0-9_:-])aria-hidden\s*=\s*(['\"])\s*true\s*\3([^>]*)>",
    re.IGNORECASE | re.DOTALL,
)
_VIEWPORT_META_RE = re.compile(
    r"<meta\b([^>]*(?<![a-zA-Z0-9_:-])name\s*=\s*(['\"])viewport\2[^>]*)>",
    re.IGNORECASE,
)
_CONTENT_ATTR_RE = re.compile(
    r"((?<![a-zA-Z0-9_:-])content\s*=\s*)(['\"])(.*?)\2",
    re.IGNORECASE | re.DOTALL,
)
_START_TAG_WITH_STYLE_RE = re.compile(
    r"<([a-zA-Z][a-zA-Z0-9:-]*)\b([^>]*?(?<![a-zA-Z0-9_:-])style\s*=\s*(['\"])(.*?)\3[^>]*)>",
    re.IGNORECASE | re.DOTALL,
)
_STYLE_ATTR_RE = re.compile(
    r"((?<![a-zA-Z0-9_:-])style\s*=\s*)(['\"])(.*?)\2",
    re.IGNORECASE | re.DOTALL,
)
_INLINE_SPACING_IMPORTANT_RE = re.compile(
    r"((?<![a-zA-Z0-9_-])(?:line-height|letter-spacing|word-spacing)\s*:[^;]*?)\s*!important\b",
    re.IGNORECASE,
)
_START_TAG_WITH_POS_TABINDEX_RE = re.compile(
    r"<([a-zA-Z][a-zA-Z0-9:-]*)\b([^>]*?(?<![a-zA-Z0-9_:-])tabindex\s*=\s*(?:(['\"])\s*[+]?0*[1-9]\d*\s*\3|[+]?0*[1-9]\d*(?=[\s/>]))[^>]*)>",
    re.IGNORECASE | re.DOTALL,
)
_POS_TABINDEX_ATTR_RE = re.compile(
    r"((?<![a-zA-Z0-9_:-])tabindex\s*=\s*)(?:(['\"])\s*([+]?0*[1-9]\d*)\s*\2|([+]?0*[1-9]\d*)(?=$|[\s/>]))",
    re.IGNORECASE,
)
_DEPRECATED_ROLE_ATTR_RE = re.compile(
    r"(<([a-zA-Z][a-zA-Z0-9:-]*)\b[^>]*?(?<![a-zA-Z0-9_:-])role\s*=\s*(['\"]))\s*directory\s*(\3[^>]*>)",
    re.IGNORECASE | re.DOTALL,
)
_DISABLED_CONTROL_WITH_TABINDEX_RE = re.compile(
    r"<(button|input|select|textarea|fieldset)\b([^>]*?(?<![a-zA-Z0-9_:-])disabled(?:\s*=\s*(?:(['\"]).*?\3|[^\s/>]+))?[^>]*)>",
    re.IGNORECASE | re.DOTALL,
)
_NON_NEG_TABINDEX_REMOVE_RE = re.compile(
    r"\s*(?<![a-zA-Z0-9_:-])tabindex\s*=\s*(?:(['\"])\s*[+]?\d+\s*\1|[+]?\d+(?=$|[\s/>]))",
    re.IGNORECASE,
)
_REDUNDANT_ROLE_TAG_MAP: dict[str, str] = {
    "button": "button",
    "main": "main",
    "nav": "navigation",
    "aside": "complementary",
    "search": "search",
    "ul": "list",
    "ol": "list",
    "li": "listitem",
    "hr": "separator",
    "progress": "progressbar",
    "meter": "meter",
    "dialog": "dialog",
    "textarea": "textbox",
    "option": "option",
    "table": "table",
    "tr": "row",
    "h1": "heading",
    "h2": "heading",
    "h3": "heading",
    "h4": "heading",
    "h5": "heading",
    "h6": "heading",
}
_REDUNDANT_ROLE_TAG_RE = re.compile(
    r"<(" + "|".join([*_REDUNDANT_ROLE_TAG_MAP, "a", "img", "th"]) + r")\b([^>]*?(?<![a-zA-Z0-9_:-])role\s*=\s*(['\"])[^'\"]*\3[^>]*)>",
    re.IGNORECASE | re.DOTALL,
)
_HREF_ATTR_RE = re.compile(r"(?<![a-zA-Z0-9_:-])href\s*=", re.IGNORECASE)
_NON_EMPTY_ALT_ATTR_RE = re.compile(r"(?<![a-zA-Z0-9_:-])alt\s*=\s*(['\"])(.*?)\1", re.IGNORECASE | re.DOTALL)
_TH_SCOPE_ATTR_RE = re.compile(r"(?<![a-zA-Z0-9_:-])scope\s*=\s*(['\"])\s*([a-zA-Z]+)\s*\1", re.IGNORECASE)
_ELEM_LANG_TAG_RE = re.compile(
    r"<([a-zA-Z][a-zA-Z0-9:-]*)\b([^>]*?(?<![a-zA-Z0-9_:-])lang\s*=\s*(['\"])[^'\"]*?_[^'\"]*?\3[^>]*)>",
    re.IGNORECASE | re.DOTALL,
)
_ROLE_ATTR_REMOVE_RE = re.compile(
    r"\s*(?<![a-zA-Z0-9_:-])role\s*=\s*(['\"])\s*([a-zA-Z]+)\s*\1",
    re.IGNORECASE,
)
_ARIA_UNSUPPORTED_TAG_RE = re.compile(
    r"<(head|meta|link|script|style|title|base|template|noscript)\b([^>]*)>"
    r"|<input\b([^>]*?(?<![a-zA-Z0-9_:-])type\s*=\s*(?:(['\"])hidden\4|hidden(?=$|[\s/>]))[^>]*)>",
    re.IGNORECASE | re.DOTALL,
)
_UNSUPPORTED_ARIA_ATTR_REMOVE_RE = re.compile(
    r"\s*(?<![a-zA-Z0-9_:-])(?:role|aria-[a-zA-Z0-9-]+)(?:\s*=\s*(?:(['\"]).*?\1|[^\s/>]+))?",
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
    parts = [part.strip() for part in re.split(r"[,;]", content)]
    kept = [part for part in parts if part and not _is_bad_zoom_directive(part)]
    removed = any(_is_bad_zoom_directive(part) for part in parts if part)
    cleaned = ", ".join(kept)
    if removed and not cleaned:
        cleaned = "width=device-width, initial-scale=1"
    return cleaned, removed


def fix_html_text(
    html_text: str,
    file_path: str,
    default_lang: str = "en",
    disabled_rules: set[str] | frozenset[str] | None = None,
) -> tuple[str, list[FixChange]]:
    """Apply safe, non-destructive accessibility fixes to HTML text."""
    disabled = set(disabled_rules or ())
    changes: list[FixChange] = []
    updated = html_text

    def _fix_html_lang(match: re.Match[str]) -> str:
        attrs = match.group(1)
        line = updated[: match.start()].count("\n") + 1
        lang_match = _LANG_ATTR_RE.search(attrs)
        xml_match = _XML_LANG_ATTR_RE.search(attrs)
        xml_candidate = ""
        if xml_match is not None:
            raw_xml = xml_match.group(2).strip().replace("_", "-")
            if _BCP47_TAG_RE.match(raw_xml):
                xml_candidate = raw_xml
        chosen_lang = xml_candidate or default_lang

        if lang_match is None:
            if "html-lang" in disabled:
                return match.group(0)
            changes.append(FixChange(
                file_path=file_path,
                rule_id="html-lang",
                line=line,
                description=f'Added lang="{chosen_lang}" to <html>.',
            ))
            return f'<html lang="{chosen_lang}"{attrs}>'
        raw_lang = lang_match.group(2)
        if not raw_lang.strip():
            if "html-lang" in disabled:
                return match.group(0)
            quote = lang_match.group(1)
            new_attrs = attrs[: lang_match.start(2)] + chosen_lang + attrs[lang_match.end(2) :]
            changes.append(FixChange(
                file_path=file_path,
                rule_id="html-lang",
                line=line,
                description=f'Updated empty lang={quote}{quote} to lang="{chosen_lang}" on <html>.',
            ))
            return f"<html{new_attrs}>"
        if "_" in raw_lang and "html-lang-valid" not in disabled:
            normalized = raw_lang.strip().replace("_", "-")
            if _BCP47_TAG_RE.match(normalized):
                new_attrs = attrs[: lang_match.start(2)] + normalized + attrs[lang_match.end(2) :]
                changes.append(FixChange(
                    file_path=file_path,
                    rule_id="html-lang-valid",
                    line=line,
                    description=f'Normalized lang="{raw_lang.strip()}" to BCP 47 tag "{normalized}" on <html>.',
                ))
                return f"<html{new_attrs}>"
        return match.group(0)

    updated = _HTML_TAG_RE.sub(_fix_html_lang, updated, count=1)

    def _fix_elem_valid_lang(match: re.Match[str]) -> str:
        tag_name = match.group(1)
        tag_low = tag_name.lower()
        if tag_low in {"html", "script", "style"}:
            return match.group(0)
        attrs = match.group(2)
        lang_m = _LANG_ATTR_RE.search(attrs)
        if not lang_m:
            return match.group(0)
        raw_lang = lang_m.group(2).strip()
        if "_" not in raw_lang:
            return match.group(0)
        normalized = raw_lang.replace("_", "-")
        if not _BCP47_TAG_RE.match(normalized):
            return match.group(0)
        line = updated[: match.start()].count("\n") + 1
        changes.append(FixChange(
            file_path=file_path,
            rule_id="valid-lang",
            line=line,
            description=f'Normalized lang="{raw_lang}" to BCP 47 tag "{normalized}" on <{tag_low}>.',
        ))
        new_attrs = attrs[: lang_m.start(2)] + normalized + attrs[lang_m.end(2) :]
        return f"<{tag_name}{new_attrs}>"

    if "valid-lang" not in disabled:
        updated = _ELEM_LANG_TAG_RE.sub(_fix_elem_valid_lang, updated)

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

    if "meta-viewport-zoom" not in disabled:
        updated = _VIEWPORT_META_RE.sub(_fix_viewport, updated)

    def _add_alt(match: re.Match[str]) -> str:
        attrs = match.group(1)
        if (
            _HIDDEN_ATTR_RE.search(attrs)
            or _ARIA_HIDDEN_TRUE_RE.search(attrs)
            or _ROLE_PRESENTATION_RE.search(attrs)
        ):
            return match.group(0)
        line = updated[: match.start()].count("\n") + 1
        changes.append(FixChange(
            file_path=file_path,
            rule_id="img-alt",
            line=line,
            description='Added empty alt="" placeholder to <img> (update with descriptive text if non-decorative).',
        ))
        closing = match.group(2)
        return f'<img{attrs} alt=""{closing}>'

    if "img-alt" not in disabled:
        updated = _IMG_NO_ALT_RE.sub(_add_alt, updated)

    def _fix_th_scope(match: re.Match[str]) -> str:
        line = updated[: match.start()].count("\n") + 1
        raw_scope = match.group(3).lower()
        target_scope = "row" if raw_scope == "rows" else "col"
        changes.append(FixChange(
            file_path=file_path,
            rule_id="table-headers",
            line=line,
            description=f'Normalized invalid <th scope="{raw_scope}"> to scope="{target_scope}".',
        ))
        return f"{match.group(1)}{target_scope}{match.group(4)}"

    if "table-headers" not in disabled:
        updated = _TH_SCOPE_PLURAL_RE.sub(_fix_th_scope, updated)

    def _fix_video_autoplay(match: re.Match[str]) -> str:
        attrs = match.group(1)
        if _HIDDEN_ATTR_RE.search(attrs) or _ARIA_HIDDEN_TRUE_RE.search(attrs):
            return match.group(0)
        line = updated[: match.start()].count("\n") + 1
        changes.append(FixChange(
            file_path=file_path,
            rule_id="media-autoplay",
            line=line,
            description="Added muted attribute to auto-playing <video>.",
        ))
        return f"<video{attrs} muted>"

    if "media-autoplay" not in disabled:
        updated = _VIDEO_AUTOPLAY_RE.sub(_fix_video_autoplay, updated)

    def _fix_body_aria_hidden(match: re.Match[str]) -> str:
        tag_name = match.group(1)
        before = match.group(2)
        after = match.group(4)
        line = updated[: match.start()].count("\n") + 1
        changes.append(FixChange(
            file_path=file_path,
            rule_id="aria-hidden-body",
            line=line,
            description=f'Removed aria-hidden="true" from <{tag_name.lower()}> so assistive tech can access the page.',
        ))
        joined = f"{before.rstrip()}{after}" if (before.strip() and after.strip()) else f"{before.strip()}{after.strip()}"
        if joined and not joined[0].isspace():
            joined = " " + joined
        return f"<{tag_name}{joined}>"

    if "aria-hidden-body" not in disabled:
        updated = _BODY_ARIA_HIDDEN_RE.sub(_fix_body_aria_hidden, updated)

    def _fix_inline_spacing(match: re.Match[str]) -> str:
        tag_name = match.group(1)
        if tag_name.lower() in {"script", "style"}:
            return match.group(0)
        attrs = match.group(2)
        style_m = _STYLE_ATTR_RE.search(attrs)
        if not style_m:
            return match.group(0)
        orig_style = style_m.group(3)
        cleaned_style, sub_count = _INLINE_SPACING_IMPORTANT_RE.subn(r"\1", orig_style)
        if sub_count == 0 or cleaned_style == orig_style:
            return match.group(0)
        line = updated[: match.start()].count("\n") + 1
        changes.append(FixChange(
            file_path=file_path,
            rule_id="avoid-inline-spacing",
            line=line,
            description="Removed !important from inline text-spacing properties so users can adjust spacing.",
        ))
        quote = style_m.group(2)
        new_attrs = (
            attrs[: style_m.start()]
            + f"{style_m.group(1)}{quote}{cleaned_style}{quote}"
            + attrs[style_m.end() :]
        )
        return f"<{tag_name}{new_attrs}>"

    if "avoid-inline-spacing" not in disabled:
        updated = _START_TAG_WITH_STYLE_RE.sub(_fix_inline_spacing, updated)

    def _fix_positive_tabindex(match: re.Match[str]) -> str:
        tag_name = match.group(1)
        if tag_name.lower() in {"script", "style"}:
            return match.group(0)
        attrs = match.group(2)
        attr_m = _POS_TABINDEX_ATTR_RE.search(attrs)
        if not attr_m:
            return match.group(0)
        line = updated[: match.start()].count("\n") + 1
        old_val = (attr_m.group(3) or attr_m.group(4) or "").strip()
        quote = attr_m.group(2) or '"'
        changes.append(FixChange(
            file_path=file_path,
            rule_id="tabindex-positive",
            line=line,
            description=f'Normalized positive tabindex="{old_val}" to tabindex="0" to preserve natural focus order.',
        ))
        new_attrs = (
            attrs[: attr_m.start()]
            + f"{attr_m.group(1)}{quote}0{quote}"
            + attrs[attr_m.end() :]
        )
        return f"<{tag_name}{new_attrs}>"

    def _fix_focusable_disabled(match: re.Match[str]) -> str:
        tag_name = match.group(1)
        attrs = match.group(2)
        tab_m = _NON_NEG_TABINDEX_REMOVE_RE.search(attrs)
        if not tab_m:
            return match.group(0)
        line = updated[: match.start()].count("\n") + 1
        changes.append(FixChange(
            file_path=file_path,
            rule_id="focusable-disabled",
            line=line,
            description=f"Removed tabindex from disabled <{tag_name.lower()}>.",
        ))
        new_attrs = attrs[: tab_m.start()] + attrs[tab_m.end() :]
        if new_attrs and not new_attrs[0].isspace():
            new_attrs = " " + new_attrs
        return f"<{tag_name}{new_attrs}>"

    if "focusable-disabled" not in disabled:
        updated = _DISABLED_CONTROL_WITH_TABINDEX_RE.sub(_fix_focusable_disabled, updated)

    if "tabindex-positive" not in disabled:
        updated = _START_TAG_WITH_POS_TABINDEX_RE.sub(_fix_positive_tabindex, updated)

    def _fix_deprecated_role(match: re.Match[str]) -> str:
        tag_name = match.group(2)
        if tag_name.lower() in {"script", "style"}:
            return match.group(0)
        line = updated[: match.start()].count("\n") + 1
        changes.append(FixChange(
            file_path=file_path,
            rule_id="aria-deprecated-role",
            line=line,
            description='Replaced deprecated role="directory" with role="list".',
        ))
        return f"{match.group(1)}list{match.group(4)}"

    if "aria-deprecated-role" not in disabled:
        updated = _DEPRECATED_ROLE_ATTR_RE.sub(_fix_deprecated_role, updated)

    def _expected_redundant_role(tag_lower: str, attrs: str) -> str | None:
        if tag_lower in _REDUNDANT_ROLE_TAG_MAP:
            return _REDUNDANT_ROLE_TAG_MAP[tag_lower]
        if tag_lower == "a":
            return "link" if _HREF_ATTR_RE.search(attrs) else None
        if tag_lower == "img":
            alt_m = _NON_EMPTY_ALT_ATTR_RE.search(attrs)
            return "img" if (alt_m and alt_m.group(2).strip()) else None
        if tag_lower == "th":
            scope_m = _TH_SCOPE_ATTR_RE.search(attrs)
            scope = scope_m.group(2).lower() if scope_m else ""
            return "rowheader" if scope in {"row", "rowgroup"} else "columnheader"
        return None

    def _fix_redundant_role(match: re.Match[str]) -> str:
        tag_name = match.group(1)
        attrs = match.group(2)
        expected_role = _expected_redundant_role(tag_name.lower(), attrs)
        role_m = _ROLE_ATTR_REMOVE_RE.search(attrs)
        if not expected_role or not role_m or role_m.group(2).lower() != expected_role:
            return match.group(0)
        line = updated[: match.start()].count("\n") + 1
        changes.append(FixChange(
            file_path=file_path,
            rule_id="no-redundant-role",
            line=line,
            description=f'Removed redundant role="{role_m.group(2)}" from <{tag_name.lower()}>.',
        ))
        new_attrs = attrs[: role_m.start()] + attrs[role_m.end() :]
        if new_attrs and not new_attrs[0].isspace():
            new_attrs = " " + new_attrs
        return f"<{tag_name}{new_attrs}>"

    if "no-redundant-role" not in disabled:
        updated = _REDUNDANT_ROLE_TAG_RE.sub(_fix_redundant_role, updated)

    def _fix_unsupported_aria(match: re.Match[str]) -> str:
        is_hidden_input = match.group(1) is None
        tag_name = "input" if is_hidden_input else match.group(1)
        attrs = match.group(3) if is_hidden_input else match.group(2)
        new_attrs, sub_count = _UNSUPPORTED_ARIA_ATTR_REMOVE_RE.subn("", attrs)
        if sub_count == 0:
            return match.group(0)
        line = updated[: match.start()].count("\n") + 1
        tag_desc = '<input type="hidden">' if is_hidden_input else f"<{tag_name.lower()}>"
        changes.append(FixChange(
            file_path=file_path,
            rule_id="aria-unsupported-elements",
            line=line,
            description=f"Removed unsupported ARIA role/attributes from non-rendered {tag_desc}.",
        ))
        if new_attrs and not new_attrs[0].isspace() and new_attrs != "/":
            new_attrs = " " + new_attrs
        return f"<{tag_name}{new_attrs}>"

    if "aria-unsupported-elements" not in disabled:
        updated = _ARIA_UNSUPPORTED_TAG_RE.sub(_fix_unsupported_aria, updated)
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


def preview_fixes(
    target: Path,
    default_lang: str = "en",
    config: OpenA11yConfig | None = None,
    disabled_rules: set[str] | frozenset[str] | None = None,
    ignore_patterns: tuple[str, ...] = (),
) -> list[FileFixPreview]:
    """Collect proposed safe fixes and unified diffs without writing to disk."""
    target = Path(target)
    resolved_cfg = config if config is not None else load_config(target)
    merged_disabled = set(resolved_cfg.disabled_rules)
    if disabled_rules:
        merged_disabled.update(disabled_rules)
    merged_ignores = resolved_cfg.ignore_patterns + tuple(ignore_patterns)
    base_dir = resolved_cfg.base_dir or (target if target.is_dir() else target.parent)

    previews: list[FileFixPreview] = []
    for file_path in collect_html_files(target, ignore_patterns=merged_ignores, base_dir=base_dir):
        original = file_path.read_text(encoding="utf-8", errors="replace")
        updated, changes = fix_html_text(
            original,
            str(file_path),
            default_lang=default_lang,
            disabled_rules=merged_disabled,
        )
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


def fix_path(
    target: Path,
    apply: bool = False,
    default_lang: str = "en",
    config: OpenA11yConfig | None = None,
    disabled_rules: set[str] | frozenset[str] | None = None,
    ignore_patterns: tuple[str, ...] = (),
) -> list[FixChange]:
    """Preview or apply safe accessibility fixes across a file or directory."""
    all_changes: list[FixChange] = []
    for preview in preview_fixes(
        target,
        default_lang=default_lang,
        config=config,
        disabled_rules=disabled_rules,
        ignore_patterns=ignore_patterns,
    ):
        if apply:
            Path(preview.file_path).write_text(preview.updated_text, encoding="utf-8")
        all_changes.extend(preview.changes)
    return all_changes


def interactive_fix(
    target: Path,
    default_lang: str = "en",
    input_fn: Callable[[str], str] = input,
    output_fn: Callable[[str], None] = print,
    config: OpenA11yConfig | None = None,
    disabled_rules: set[str] | frozenset[str] | None = None,
    ignore_patterns: tuple[str, ...] = (),
) -> list[FixChange]:
    """Interactively review unified diffs per file and apply approved fixes."""
    previews = preview_fixes(
        target,
        default_lang=default_lang,
        config=config,
        disabled_rules=disabled_rules,
        ignore_patterns=ignore_patterns,
    )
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
