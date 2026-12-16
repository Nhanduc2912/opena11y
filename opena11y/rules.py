"""WCAG 2.1/2.2 accessibility rule engine for OpenA11y."""

from __future__ import annotations

from typing import Callable

from opena11y.models import Issue, RuleInfo, Severity
from opena11y.parser import HtmlNode


RuleFunc = Callable[[HtmlNode, str, list[str]], list[Issue]]

RULES_REGISTRY: dict[str, RuleInfo] = {
    "html-lang": RuleInfo(
        rule_id="html-lang",
        title="Document must have a valid lang attribute",
        wcag="3.1.1 (Level A)",
        severity=Severity.SERIOUS,
        description="Screen readers rely on <html lang='...'> to select the correct pronunciation rules.",
        suggestion="Add a valid BCP 47 language tag on <html>, e.g. <html lang=\"en\">.",
    ),
    "page-title": RuleInfo(
        rule_id="page-title",
        title="Document must contain a non-empty <title>",
        wcag="2.4.2 (Level A)",
        severity=Severity.SERIOUS,
        description="A descriptive <title> helps users identify the page in browser tabs and screen readers.",
        suggestion="Add a concise, descriptive <title> inside <head>.",
    ),
    "img-alt": RuleInfo(
        rule_id="img-alt",
        title="Images must have an alt attribute",
        wcag="1.1.1 (Level A)",
        severity=Severity.CRITICAL,
        description="Images without alt text cannot be understood by blind or low-vision users.",
        suggestion="Add descriptive alt=\"...\" text, or alt=\"\" if the image is purely decorative.",
    ),
    "form-label": RuleInfo(
        rule_id="form-label",
        title="Form controls must have an accessible label",
        wcag="1.3.1 / 4.1.2 (Level A)",
        severity=Severity.CRITICAL,
        description="Inputs without labels prevent screen-reader and voice-control users from knowing what to enter.",
        suggestion="Associate a <label for=\"id\">, wrap the input in <label>, or add aria-label.",
    ),
    "heading-order": RuleInfo(
        rule_id="heading-order",
        title="Heading levels should not skip levels",
        wcag="1.3.1 (Level A)",
        severity=Severity.MODERATE,
        description="Skipping heading levels (e.g., <h1> directly to <h3>) breaks document outline navigation.",
        suggestion="Use sequential heading levels (h1 -> h2 -> h3) without skipping.",
    ),
    "link-name": RuleInfo(
        rule_id="link-name",
        title="Links must have discernible text",
        wcag="2.4.4 / 4.1.2 (Level A)",
        severity=Severity.SERIOUS,
        description="Empty links or icon-only links without aria-label are announced only as 'link'.",
        suggestion="Provide visible link text, aria-label, or an inner <img> with non-empty alt text.",
    ),
    "button-name": RuleInfo(
        rule_id="button-name",
        title="Buttons must have discernible text",
        wcag="4.1.2 (Level A)",
        severity=Severity.CRITICAL,
        description="Buttons without text or aria-label are unusable for assistive technology.",
        suggestion="Add visible button text or an aria-label attribute.",
    ),
    "landmark-main": RuleInfo(
        rule_id="landmark-main",
        title="Document should have a <main> landmark",
        wcag="1.3.1 / 2.4.1 (Level A)",
        severity=Severity.MODERATE,
        description="A <main> landmark lets keyboard and screen-reader users jump directly to primary content.",
        suggestion="Wrap the primary page content in a <main> element (or role=\"main\").",
    ),
    "meta-viewport-zoom": RuleInfo(
        rule_id="meta-viewport-zoom",
        title="Viewport meta tag must not disable zooming",
        wcag="1.4.4 (Level AA)",
        severity=Severity.CRITICAL,
        description="Setting user-scalable=no or maximum-scale=1 blocks low-vision users from zooming.",
        suggestion="Remove user-scalable=no and ensure maximum-scale is >= 2 (or omitted).",
    ),
    "duplicate-id": RuleInfo(
        rule_id="duplicate-id",
        title="id attributes must be unique",
        wcag="4.1.1 (Level A)",
        severity=Severity.SERIOUS,
        description="Duplicate IDs break label associations, ARIA references, and anchor navigation.",
        suggestion="Ensure every id attribute value is unique within the document.",
    ),
}


def _snippet(lines: list[str], line: int) -> str:
    if 1 <= line <= len(lines):
        return lines[line - 1].strip()[:120]
    return ""


def _make_issue(rule_id: str, message: str, file_path: str, line: int, col: int, lines: list[str]) -> Issue:
    info = RULES_REGISTRY[rule_id]
    return Issue(
        rule_id=rule_id,
        severity=info.severity,
        wcag=info.wcag,
        message=message,
        suggestion=info.suggestion,
        file_path=file_path,
        line=line,
        column=col,
        snippet=_snippet(lines, line),
    )


def check_html_lang(root: HtmlNode, file_path: str, lines: list[str]) -> list[Issue]:
    issues: list[Issue] = []
    html_nodes = [n for n in root.walk() if n.tag == "html"]
    for node in html_nodes:
        lang = node.attr("lang")
        if not lang or not lang.strip():
            issues.append(_make_issue("html-lang", "<html> element is missing a non-empty lang attribute.", file_path, node.line, node.column, lines))
    return issues


def check_page_title(root: HtmlNode, file_path: str, lines: list[str]) -> list[Issue]:
    html_nodes = [n for n in root.walk() if n.tag == "html"]
    if not html_nodes:
        return []
    titles = [n for n in root.walk() if n.tag == "title"]
    if not titles:
        node = html_nodes[0]
        return [_make_issue("page-title", "Document is missing a <title> element.", file_path, node.line, node.column, lines)]
    issues: list[Issue] = []
    for title in titles:
        if not title.full_text():
            issues.append(_make_issue("page-title", "<title> element is empty.", file_path, title.line, title.column, lines))
    return issues


def check_img_alt(root: HtmlNode, file_path: str, lines: list[str]) -> list[Issue]:
    issues: list[Issue] = []
    for node in root.walk():
        if node.tag == "img":
            role = (node.attr("role") or "").strip().lower()
            aria_hidden = (node.attr("aria-hidden") or "").strip().lower()
            if role == "presentation" or aria_hidden == "true":
                continue
            if not node.has_attr("alt") or node.attr("alt") is None:
                issues.append(_make_issue("img-alt", "<img> element is missing an alt attribute.", file_path, node.line, node.column, lines))
    return issues


def check_form_label(root: HtmlNode, file_path: str, lines: list[str]) -> list[Issue]:
    all_nodes = root.walk()
    label_for_ids = {
        (n.attr("for") or "").strip()
        for n in all_nodes
        if n.tag == "label" and (n.attr("for") or "").strip()
    }
    issues: list[Issue] = []
    for node in all_nodes:
        if node.tag not in {"input", "select", "textarea"}:
            continue
        if node.tag == "input":
            input_type = (node.attr("type") or "text").strip().lower()
            if input_type in {"hidden", "submit", "reset", "button", "image"}:
                continue
        if (node.attr("aria-label") or "").strip() or (node.attr("aria-labelledby") or "").strip() or (node.attr("title") or "").strip():
            continue
        node_id = (node.attr("id") or "").strip()
        if node_id and node_id in label_for_ids:
            continue
        # Check if wrapped inside a <label>
        parent = node.parent
        wrapped = False
        while parent is not None:
            if parent.tag == "label":
                wrapped = True
                break
            parent = parent.parent
        if not wrapped:
            issues.append(_make_issue("form-label", f"<{node.tag}> control has no associated label or aria-label.", file_path, node.line, node.column, lines))
    return issues


def check_heading_order(root: HtmlNode, file_path: str, lines: list[str]) -> list[Issue]:
    issues: list[Issue] = []
    prev_level = 0
    for node in root.walk():
        if node.tag in {"h1", "h2", "h3", "h4", "h5", "h6"}:
            level = int(node.tag[1])
            if prev_level > 0 and level > prev_level + 1:
                issues.append(_make_issue(
                    "heading-order",
                    f"Heading <{node.tag}> skips level(s) after <h{prev_level}>.",
                    file_path,
                    node.line,
                    node.column,
                    lines,
                ))
            prev_level = level
    return issues


def _has_accessible_name(node: HtmlNode) -> bool:
    if (node.attr("aria-label") or "").strip() or (node.attr("aria-labelledby") or "").strip() or (node.attr("title") or "").strip():
        return True
    if node.full_text():
        return True
    for child in node.walk():
        if child.tag == "img" and (child.attr("alt") or "").strip():
            return True
    return False


def check_link_name(root: HtmlNode, file_path: str, lines: list[str]) -> list[Issue]:
    issues: list[Issue] = []
    for node in root.walk():
        if node.tag == "a" and node.has_attr("href"):
            if not _has_accessible_name(node):
                issues.append(_make_issue("link-name", "<a> link has no discernible text or aria-label.", file_path, node.line, node.column, lines))
    return issues


def check_button_name(root: HtmlNode, file_path: str, lines: list[str]) -> list[Issue]:
    issues: list[Issue] = []
    for node in root.walk():
        if node.tag == "button":
            if not _has_accessible_name(node):
                issues.append(_make_issue("button-name", "<button> element has no discernible text or aria-label.", file_path, node.line, node.column, lines))
    return issues


def check_landmark_main(root: HtmlNode, file_path: str, lines: list[str]) -> list[Issue]:
    nodes = root.walk()
    html_nodes = [n for n in nodes if n.tag == "html"]
    if not html_nodes:
        return []
    has_main = any(n.tag == "main" or (n.attr("role") or "").strip().lower() == "main" for n in nodes)
    if not has_main:
        node = html_nodes[0]
        return [_make_issue("landmark-main", "Document does not contain a <main> landmark.", file_path, node.line, node.column, lines)]
    return []


def check_meta_viewport_zoom(root: HtmlNode, file_path: str, lines: list[str]) -> list[Issue]:
    issues: list[Issue] = []
    for node in root.walk():
        if node.tag == "meta" and (node.attr("name") or "").strip().lower() == "viewport":
            content = (node.attr("content") or "").lower().replace(" ", "")
            if "user-scalable=no" in content or "user-scalable=0" in content or "maximum-scale=1" in content:
                issues.append(_make_issue("meta-viewport-zoom", "Viewport meta tag disables or restricts user zooming.", file_path, node.line, node.column, lines))
    return issues


def check_duplicate_id(root: HtmlNode, file_path: str, lines: list[str]) -> list[Issue]:
    seen: dict[str, int] = {}
    issues: list[Issue] = []
    for node in root.walk():
        node_id = (node.attr("id") or "").strip()
        if not node_id:
            continue
        if node_id in seen:
            issues.append(_make_issue(
                "duplicate-id",
                f"Duplicate id='{node_id}' (first seen on line {seen[node_id]}).",
                file_path,
                node.line,
                node.column,
                lines,
            ))
        else:
            seen[node_id] = node.line
    return issues


ALL_RULE_CHECKS: list[RuleFunc] = [
    check_html_lang,
    check_page_title,
    check_img_alt,
    check_form_label,
    check_heading_order,
    check_link_name,
    check_button_name,
    check_landmark_main,
    check_meta_viewport_zoom,
    check_duplicate_id,
]


def run_rules(root: HtmlNode, file_path: str, html_text: str) -> list[Issue]:
    """Run all WCAG rules on a parsed HTML tree and return sorted issues."""
    lines = html_text.splitlines()
    issues: list[Issue] = []
    for check in ALL_RULE_CHECKS:
        issues.extend(check(root, file_path, lines))
    issues.sort(key=lambda i: (i.line, i.column, i.rule_id))
    return issues
