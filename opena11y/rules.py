"""WCAG 2.1/2.2 accessibility rule engine for OpenA11y."""

from __future__ import annotations

import math
import re
from pathlib import Path
from typing import Callable

from opena11y.contrast import (
    BLACK,
    WHITE,
    RGBA,
    collect_root_variables,
    composite_over,
    contrast_ratio,
    expand_css_imports,
    extract_css_variables,
    find_orientation_lock_rules,
    is_bold_weight,
    is_important_value,
    is_large_text,
    load_stylesheet_file,
    meets_wcag_aa,
    parse_background_color,
    parse_border_width_px,
    parse_color,
    parse_css_length_px,
    parse_declarations,
    parse_font_shorthand,
    parse_font_size_px,
    parse_opacity,
    parse_padding_px,
    parse_stylesheet_rules,
    resolve_declarations_vars,
    split_css_tokens,
    strip_important,
)
from opena11y.models import Issue, RuleInfo, Severity
from opena11y.parser import HtmlNode


RuleFunc = Callable[[HtmlNode, str, list[str]], list[Issue]]

# WAI-ARIA 1.2 global, widget, live-region, drag-and-drop, and relationship attributes.
VALID_ARIA_ATTRS: frozenset[str] = frozenset({
    "aria-activedescendant", "aria-atomic", "aria-autocomplete", "aria-braillelabel",
    "aria-brailleroledescription", "aria-busy", "aria-checked", "aria-colcount",
    "aria-colindex", "aria-colindextext", "aria-colspan", "aria-controls",
    "aria-current", "aria-describedby", "aria-description", "aria-details",
    "aria-disabled", "aria-dropeffect", "aria-errormessage", "aria-expanded",
    "aria-flowto", "aria-grabbed", "aria-haspopup", "aria-hidden",
    "aria-invalid", "aria-keyshortcuts", "aria-label", "aria-labelledby",
    "aria-level", "aria-live", "aria-modal", "aria-multiline",
    "aria-multiselectable", "aria-orientation", "aria-owns", "aria-placeholder",
    "aria-posinset", "aria-pressed", "aria-readonly", "aria-relevant",
    "aria-required", "aria-roledescription", "aria-rowcount", "aria-rowindex",
    "aria-rowindextext", "aria-rowspan", "aria-selected", "aria-setsize",
    "aria-sort", "aria-valuemax", "aria-valuemin", "aria-valuenow",
    "aria-valuetext",
})

ARIA_ENUM_VALUES: dict[str, frozenset[str]] = {
    "aria-atomic": frozenset({"true", "false"}),
    "aria-busy": frozenset({"true", "false"}),
    "aria-disabled": frozenset({"true", "false"}),
    "aria-hidden": frozenset({"true", "false"}),
    "aria-modal": frozenset({"true", "false"}),
    "aria-multiline": frozenset({"true", "false"}),
    "aria-multiselectable": frozenset({"true", "false"}),
    "aria-readonly": frozenset({"true", "false"}),
    "aria-required": frozenset({"true", "false"}),
    "aria-expanded": frozenset({"true", "false", "undefined"}),
    "aria-selected": frozenset({"true", "false", "undefined"}),
    "aria-checked": frozenset({"true", "false", "mixed", "undefined"}),
    "aria-pressed": frozenset({"true", "false", "mixed", "undefined"}),
    "aria-live": frozenset({"off", "polite", "assertive"}),
    "aria-current": frozenset({"page", "step", "location", "date", "time", "true", "false"}),
    "aria-invalid": frozenset({"true", "false", "grammar", "spelling"}),
    "aria-haspopup": frozenset({"false", "true", "menu", "listbox", "tree", "grid", "dialog"}),
    "aria-sort": frozenset({"ascending", "descending", "none", "other"}),
    "aria-autocomplete": frozenset({"inline", "list", "both", "none"}),
    "aria-orientation": frozenset({"horizontal", "vertical", "undefined"}),
}

_ARIA_RELEVANT_TOKENS: frozenset[str] = frozenset({"additions", "removals", "text", "all"})
_ARIA_POS_INT_ATTRS: frozenset[str] = frozenset({
    "aria-posinset", "aria-colindex", "aria-rowindex", "aria-colspan", "aria-rowspan",
})
_ARIA_SIZE_INT_ATTRS: frozenset[str] = frozenset({
    "aria-setsize", "aria-colcount", "aria-rowcount",
})
_DEPRECATED_ARIA_ROLES: frozenset[str] = frozenset({"directory"})

ROLE_REQUIRED_ARIA: dict[str, tuple[str, ...]] = {
    "checkbox": ("aria-checked",),
    "menuitemcheckbox": ("aria-checked",),
    "switch": ("aria-checked",),
    "radio": ("aria-checked",),
    "menuitemradio": ("aria-checked",),
    "combobox": ("aria-expanded",),
    "heading": ("aria-level",),
    "option": ("aria-selected",),
    "slider": ("aria-valuenow",),
    "scrollbar": ("aria-valuenow",),
}

VALID_TH_SCOPES: frozenset[str] = frozenset({"col", "row", "colgroup", "rowgroup"})

VALID_ARIA_ROLES: frozenset[str] = frozenset({
    "alert", "alertdialog", "application", "article", "associationlist",
    "associationlistitemkey", "associationlistitemvalue", "banner", "blockquote",
    "button", "caption", "cell", "checkbox", "code", "columnheader", "combobox",
    "comment", "complementary", "contentinfo", "definition", "deletion", "dialog",
    "directory", "document", "emphasis", "feed", "figure", "form", "generic",
    "grid", "gridcell", "group", "heading", "img", "insertion", "link", "list",
    "listbox", "listitem", "log", "main", "mark", "marquee", "math", "menu",
    "menubar", "menuitem", "menuitemcheckbox", "menuitemradio", "meter",
    "navigation", "none", "note", "option", "paragraph", "presentation",
    "progressbar", "radio", "radiogroup", "region", "row", "rowgroup",
    "rowheader", "scrollbar", "search", "searchbox", "separator", "slider",
    "spinbutton", "status", "strong", "subscript", "suggestion", "superscript",
    "switch", "tab", "table", "tablist", "tabpanel", "term", "textbox", "time",
    "timer", "toolbar", "tooltip", "tree", "treegrid", "treeitem",
})

ABSTRACT_ARIA_ROLES: frozenset[str] = frozenset({
    "command", "composite", "input", "landmark", "range", "roletype",
    "section", "sectionhead", "select", "structure", "widget", "window",
})

ARIA_IDREF_ATTRS: frozenset[str] = frozenset({
    "aria-activedescendant",
    "aria-controls",
    "aria-describedby",
    "aria-details",
    "aria-errormessage",
    "aria-flowto",
    "aria-labelledby",
    "aria-owns",
})

VALID_AUTOCOMPLETE_FIELDS: frozenset[str] = frozenset({
    "name", "honorific-prefix", "given-name", "additional-name", "family-name",
    "honorific-suffix", "nickname", "email", "username", "new-password",
    "current-password", "one-time-code", "organization-title", "organization",
    "street-address", "address-line1", "address-line2", "address-line3",
    "address-level4", "address-level3", "address-level2", "address-level1",
    "country", "country-name", "postal-code", "cc-name", "cc-given-name",
    "cc-additional-name", "cc-family-name", "cc-number", "cc-exp",
    "cc-exp-month", "cc-exp-year", "cc-csc", "cc-type",
    "transaction-currency", "transaction-amount", "language", "bday",
    "bday-day", "bday-month", "bday-year", "sex", "tel", "tel-country-code",
    "tel-national", "tel-area-code", "tel-local", "tel-local-prefix",
    "tel-local-suffix", "tel-extension", "impp", "url", "photo", "webauthn",
})

_AUTOCOMPLETE_CONTACT_MODIFIERS: frozenset[str] = frozenset({"home", "work", "mobile", "fax", "pager"})
_AUTOCOMPLETE_CONTACT_FIELDS: frozenset[str] = frozenset({
    "tel", "tel-country-code", "tel-national", "tel-area-code", "tel-local",
    "tel-local-prefix", "tel-local-suffix", "tel-extension", "email", "impp",
})

RULES_REGISTRY: dict[str, RuleInfo] = {
    "html-lang": RuleInfo(
        rule_id="html-lang",
        title="Document must have a valid lang attribute",
        wcag="3.1.1 (Level A)",
        severity=Severity.SERIOUS,
        description="Screen readers rely on <html lang='...'> to select the correct pronunciation rules.",
        suggestion="Add a valid BCP 47 language tag on <html>, e.g. <html lang=\"en\">.",
    ),
    "html-lang-valid": RuleInfo(
        rule_id="html-lang-valid",
        title="Document lang attribute must be a valid BCP 47 language tag",
        wcag="3.1.1 (Level A)",
        severity=Severity.SERIOUS,
        description="Malformed language tags (such as 'english' or 'en_US') prevent assistive tech from choosing the right voice.",
        suggestion="Use a standard BCP 47 tag with hyphens (e.g. 'en', 'en-US', 'vi', or 'zh-Hant').",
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
    "iframe-title": RuleInfo(
        rule_id="iframe-title",
        title="<iframe> elements must have an accessible title",
        wcag="4.1.2 / 2.4.1 (Level A)",
        severity=Severity.SERIOUS,
        description="Screen readers use the iframe title attribute to identify embedded content.",
        suggestion="Add a concise title=\"...\" (or aria-label) describing the embedded frame.",
    ),
    "media-captions": RuleInfo(
        rule_id="media-captions",
        title="Video elements must provide captions",
        wcag="1.2.2 (Level A)",
        severity=Severity.SERIOUS,
        description="Deaf and hard-of-hearing users need synchronized captions for audio in video content.",
        suggestion="Add a <track kind=\"captions\" src=\"...\" srclang=\"en\"> child inside <video>.",
    ),
    "table-headers": RuleInfo(
        rule_id="table-headers",
        title="Data tables must have valid header cells",
        wcag="1.3.1 (Level A)",
        severity=Severity.SERIOUS,
        description="Tables without <th> headers or with invalid scope attributes prevent screen readers from announcing cell context.",
        suggestion="Add <th scope=\"col\"> or <th scope=\"row\"> headers (or role=\"presentation\" for layout tables).",
    ),
    "aria-valid-attr": RuleInfo(
        rule_id="aria-valid-attr",
        title="ARIA attributes and values must be valid",
        wcag="4.1.2 (Level A)",
        severity=Severity.SERIOUS,
        description="Misspelled aria-* attributes or invalid values are ignored or misinterpreted by assistive tech.",
        suggestion="Use valid WAI-ARIA 1.2 attribute names and permitted values.",
    ),
    "aria-required-attr": RuleInfo(
        rule_id="aria-required-attr",
        title="Elements with ARIA roles must have required attributes",
        wcag="4.1.2 (Level A)",
        severity=Severity.CRITICAL,
        description="Interactive ARIA roles require specific state/value attributes (e.g., aria-checked on role=\"switch\").",
        suggestion="Add the required ARIA attributes for the element's declared role.",
    ),
    "aria-valid-role": RuleInfo(
        rule_id="aria-valid-role",
        title="ARIA role values must be valid concrete WAI-ARIA roles",
        wcag="4.1.2 (Level A)",
        severity=Severity.SERIOUS,
        description="Unknown or abstract ARIA role values are ignored by assistive technologies.",
        suggestion="Use a valid concrete WAI-ARIA role (such as button, dialog, navigation, or status).",
    ),
    "aria-reference-exists": RuleInfo(
        rule_id="aria-reference-exists",
        title="ARIA ID reference attributes must point to existing elements",
        wcag="1.3.1 / 4.1.2 (Level A)",
        severity=Severity.SERIOUS,
        description="Dangling references in aria-labelledby, aria-describedby, or aria-controls break accessible names and relationships.",
        suggestion="Ensure every referenced ID exists on an element in the document.",
    ),
    "skip-link": RuleInfo(
        rule_id="skip-link",
        title="Pages with navigation should provide a skip link",
        wcag="2.4.1 (Level A)",
        severity=Severity.MODERATE,
        description="Keyboard-only users need an early skip link to bypass repeated navigation blocks.",
        suggestion="Add <a href=\"#main-content\">Skip to main content</a> before <nav> targeting an element id.",
    ),
    "tabindex-positive": RuleInfo(
        rule_id="tabindex-positive",
        title="Avoid positive tabindex values",
        wcag="2.4.3 (Level A)",
        severity=Severity.SERIOUS,
        description="tabindex values greater than 0 override natural DOM focus order and confuse keyboard users.",
        suggestion="Use tabindex=\"0\" or tabindex=\"-1\" and order interactive elements logically in the DOM.",
    ),
    "color-contrast": RuleInfo(
        rule_id="color-contrast",
        title="Text must meet WCAG AA color contrast ratios",
        wcag="1.4.3 (Level AA)",
        severity=Severity.SERIOUS,
        description="Low contrast between text and background makes content difficult or impossible to read.",
        suggestion="Adjust foreground/background colors to reach at least 4.5:1 (or 3.0:1 for large text).",
    ),
    "target-size": RuleInfo(
        rule_id="target-size",
        title="Interactive targets should be at least 24x24 CSS pixels",
        wcag="2.5.8 (Level AA)",
        severity=Severity.MODERATE,
        description="Small buttons, links, and controls under 24x24px are difficult to tap or click for users with motor impairments.",
        suggestion="Increase width/height or padding to at least 24px x 24px.",
    ),
    "focus-appearance": RuleInfo(
        rule_id="focus-appearance",
        title="Interactive elements must maintain a visible focus indicator",
        wcag="2.4.7 / 2.4.13 (Level AA)",
        severity=Severity.SERIOUS,
        description="Removing focus outlines without a visible replacement prevents keyboard users from seeing where focus is.",
        suggestion="Keep the focus outline or provide a high-contrast (>= 3:1) replacement on :focus-visible.",
    ),
    "landmark-nesting": RuleInfo(
        rule_id="landmark-nesting",
        title="ARIA landmarks must not be improperly nested",
        wcag="1.3.1 / 4.1.2 (Level A)",
        severity=Severity.MODERATE,
        description="Top-level landmarks (main, banner, contentinfo, complementary) must not be nested inside other landmarks.",
        suggestion="Move top-level landmarks to direct children of <body> and avoid nesting landmarks inside each other.",
    ),
    "landmark-unique": RuleInfo(
        rule_id="landmark-unique",
        title="Multiple landmarks of the same type must have unique labels",
        wcag="1.3.1 / 2.4.1 (Level A)",
        severity=Severity.MODERATE,
        description="When a page has multiple landmarks with the same role (e.g., two <nav> regions), screen-reader users need distinct labels.",
        suggestion="Ensure there is at most one <main> and give multiple landmarks of the same role distinct aria-label values.",
    ),
    "autocomplete-valid": RuleInfo(
        rule_id="autocomplete-valid",
        title="Form autocomplete attribute values must be valid",
        wcag="1.3.5 (Level AA)",
        severity=Severity.MODERATE,
        description="Invalid autocomplete tokens prevent browsers and assistive tools from identifying input purpose.",
        suggestion="Use standard HTML autocomplete tokens (e.g., email, given-name, tel, current-password, or off).",
    ),
    "meta-refresh": RuleInfo(
        rule_id="meta-refresh",
        title="Avoid timed meta refresh redirects or reloads",
        wcag="2.2.1 (Level A)",
        severity=Severity.SERIOUS,
        description="Timed <meta http-equiv=\"refresh\"> reloads or redirects disorient screen-reader and keyboard users without warning.",
        suggestion="Remove timed meta refresh tags or use server-side HTTP redirects instead.",
    ),
    "media-autoplay": RuleInfo(
        rule_id="media-autoplay",
        title="Auto-playing audio or unmuted video must be muted",
        wcag="1.4.2 (Level A)",
        severity=Severity.SERIOUS,
        description="Audio that starts playing automatically interferes with screen-reader speech output.",
        suggestion="Remove autoplay or add the muted attribute (or provide explicit playback controls).",
    ),
    "svg-img-alt": RuleInfo(
        rule_id="svg-img-alt",
        title="Inline <svg role=\"img\"> elements must have an accessible name",
        wcag="1.1.1 (Level A)",
        severity=Severity.SERIOUS,
        description="SVGs exposed as images without a <title>, aria-label, or aria-labelledby cannot be understood by assistive technology.",
        suggestion="Add a child <title>...</title> element, aria-label, or aria-labelledby on <svg role=\"img\">.",
    ),
    "aria-hidden-focus": RuleInfo(
        rule_id="aria-hidden-focus",
        title="aria-hidden elements must not be or contain focusable elements",
        wcag="4.1.2 / 2.4.3 (Level A)",
        severity=Severity.SERIOUS,
        description="Keyboard users can still tab into focusable elements inside aria-hidden='true' while screen readers remain silent.",
        suggestion="Remove aria-hidden='true', add tabindex='-1' and disabled, or use the HTML hidden attribute.",
    ),
    "nested-interactive": RuleInfo(
        rule_id="nested-interactive",
        title="Interactive controls must not be nested inside other interactive elements",
        wcag="4.1.2 (Level A)",
        severity=Severity.SERIOUS,
        description="Nesting buttons, links, or form controls inside another interactive ancestor breaks focus and click activation.",
        suggestion="Place interactive controls as siblings instead of nesting them inside <a>, <button>, or interactive roles.",
    ),
    "heading-empty": RuleInfo(
        rule_id="heading-empty",
        title="Headings must not be empty",
        wcag="1.3.1 / 2.4.6 (Level AA)",
        severity=Severity.MODERATE,
        description="Empty <h1>-<h6> elements clutter screen-reader heading navigation without conveying structure.",
        suggestion="Add descriptive heading text (or alt text on an inner image) or remove the empty heading tag.",
    ),
    "label-content-name-mismatch": RuleInfo(
        rule_id="label-content-name-mismatch",
        title="Accessible name must contain the visible text label",
        wcag="2.5.3 (Level A)",
        severity=Severity.SERIOUS,
        description="When aria-label replaces visible button or link text without including it, speech-input users cannot activate the control by name.",
        suggestion="Ensure aria-label starts with or includes the visible label text verbatim.",
    ),
    "clickable-non-interactive": RuleInfo(
        rule_id="clickable-non-interactive",
        title="Clickable elements must be keyboard-accessible interactive controls",
        wcag="4.1.2 / 2.1.1 (Level A)",
        severity=Severity.SERIOUS,
        description="Adding click handlers to non-interactive elements (like <div> or <span>) without a role and tabindex excludes keyboard and screen-reader users.",
        suggestion="Use a native <button> or <a> element, or add an interactive role and tabindex=\"0\" with keyboard support.",
    ),
    "dialog-name": RuleInfo(
        rule_id="dialog-name",
        title="Dialogs must have an accessible name",
        wcag="4.1.2 (Level A)",
        severity=Severity.SERIOUS,
        description="Screen-reader users need a title or label announced when focus enters a dialog or modal.",
        suggestion="Add aria-label or aria-labelledby pointing to the dialog heading.",
    ),
    "list-structure": RuleInfo(
        rule_id="list-structure",
        title="Lists must only directly contain list items",
        wcag="1.3.1 (Level A)",
        severity=Severity.MODERATE,
        description="Invalid elements inside <ul>/<ol> or orphaned <li> elements break list item counts and navigation in screen readers.",
        suggestion="Ensure <ul> and <ol> only directly contain <li> elements, and <li> is nested inside <ul>, <ol>, or <menu>.",
    ),
    "object-alt": RuleInfo(
        rule_id="object-alt",
        title="Embedded <object> elements must have alternative text",
        wcag="1.1.1 (Level A)",
        severity=Severity.SERIOUS,
        description="Non-text <object> embeds without accessible labels or fallback text cannot be perceived by screen-reader users.",
        suggestion="Add aria-label, aria-labelledby, title, or descriptive fallback content inside <object>.",
    ),
    "no-marquee-blink": RuleInfo(
        rule_id="no-marquee-blink",
        title="Avoid deprecated <marquee> and <blink> elements",
        wcag="2.2.2 (Level A)",
        severity=Severity.SERIOUS,
        description="Continuously moving or blinking content distracts users and cannot be paused or stopped reliably.",
        suggestion="Remove <marquee>/<blink> elements and use static text or CSS transitions respecting prefers-reduced-motion.",
    ),
    "input-image-alt": RuleInfo(
        rule_id="input-image-alt",
        title="Image submit buttons must have alternative text",
        wcag="1.1.1 / 4.1.2 (Level A)",
        severity=Severity.CRITICAL,
        description="<input type=\"image\"> acts as both an image and a button; without alt text its action is unknown.",
        suggestion="Add a non-empty alt=\"...\" attribute describing the button's action.",
    ),
    "definition-list": RuleInfo(
        rule_id="definition-list",
        title="Definition lists must contain valid <dt>/<dd> structure",
        wcag="1.3.1 (Level A)",
        severity=Severity.MODERATE,
        description="Invalid children inside <dl> or orphaned <dt>/<dd> elements break screen-reader term/definition pairing.",
        suggestion="Place only <dt>, <dd>, or grouping <div> elements directly inside <dl>.",
    ),
    "area-alt": RuleInfo(
        rule_id="area-alt",
        title="Image map <area> links must have alternative text",
        wcag="1.1.1 / 2.4.4 (Level A)",
        severity=Severity.CRITICAL,
        description="Active <area href=\"...\"> regions without alt text cannot be understood by screen-reader users.",
        suggestion="Add descriptive alt=\"...\" (or aria-label / aria-labelledby) on every <area href=\"...\">.",
    ),
    "server-image-map": RuleInfo(
        rule_id="server-image-map",
        title="Avoid server-side image maps (ismap)",
        wcag="2.1.1 (Level A)",
        severity=Severity.SERIOUS,
        description="Server-side <img ismap> requires pointer click coordinates and cannot be operated using only a keyboard.",
        suggestion="Replace <img ismap> with a client-side <map> using <area alt=\"...\"> links or standard buttons.",
    ),
    "td-headers-attr": RuleInfo(
        rule_id="td-headers-attr",
        title="Table cell headers attribute must reference valid header cells",
        wcag="1.3.1 (Level A)",
        severity=Severity.SERIOUS,
        description="Dangling or self-referential <td headers=\"...\"> IDs break complex data table announcements.",
        suggestion="Ensure every ID in headers=\"...\" points to another cell (typically <th>) inside the same <table>.",
    ),
    "role-img-alt": RuleInfo(
        rule_id="role-img-alt",
        title="Elements with role=\"img\" must have an accessible name",
        wcag="1.1.1 (Level A)",
        severity=Severity.SERIOUS,
        description="Non-<img> elements marked role=\"img\" (such as icon <span> or <div>) need an accessible name.",
        suggestion="Add aria-label, aria-labelledby, or title on role=\"img\" (or aria-hidden=\"true\" if decorative).",
    ),
    "accesskey-duplicate": RuleInfo(
        rule_id="accesskey-duplicate",
        title="accesskey attribute values must be unique",
        wcag="2.4.1 / 4.1.1 (Level A)",
        severity=Severity.MODERATE,
        description="Duplicate accesskey shortcuts conflict across controls and behave unpredictably across browsers.",
        suggestion="Assign a distinct accesskey value to each control or avoid accesskey collisions.",
    ),
    "meter-progressbar-name": RuleInfo(
        rule_id="meter-progressbar-name",
        title="Meter and progress indicators must have an accessible name",
        wcag="1.1.1 / 4.1.2 (Level A)",
        severity=Severity.SERIOUS,
        description="Unnamed <meter>, <progress>, role=\"meter\", or role=\"progressbar\" widgets fail to convey what is being measured.",
        suggestion="Add aria-label, aria-labelledby, title, or an associated <label> for <meter>/<progress>.",
    ),
    "aria-command-name": RuleInfo(
        rule_id="aria-command-name",
        title="ARIA command widgets must have an accessible name",
        wcag="4.1.2 (Level A)",
        severity=Severity.SERIOUS,
        description="Elements with role=\"button\", \"link\", or \"menuitem\" without discernible text cannot be announced meaningfully.",
        suggestion="Add visible text, aria-label, aria-labelledby, or title on the ARIA command element.",
    ),
    "aria-input-field-name": RuleInfo(
        rule_id="aria-input-field-name",
        title="ARIA input and toggle widgets must have an accessible name",
        wcag="4.1.2 (Level A)",
        severity=Severity.SERIOUS,
        description="Custom ARIA inputs, sliders, comboboxes, switches, and checkboxes need an accessible name.",
        suggestion="Add aria-label, aria-labelledby, or title (or visible label text for toggle roles).",
    ),
    "aria-prohibited-attr": RuleInfo(
        rule_id="aria-prohibited-attr",
        title="Avoid aria-label/aria-labelledby on roles that prohibit naming",
        wcag="4.1.2 (Level A)",
        severity=Severity.SERIOUS,
        description="Screen readers ignore or mishandle aria-label/aria-labelledby on presentational, generic, or text-formatting roles.",
        suggestion="Remove aria-label/aria-labelledby or assign an appropriate landmark/widget role.",
    ),
    "aria-required-parent": RuleInfo(
        rule_id="aria-required-parent",
        title="ARIA child roles must be nested inside their required parent role",
        wcag="1.3.1 / 4.1.2 (Level A)",
        severity=Severity.SERIOUS,
        description="Owned roles like tab, menuitem, option, treeitem, and listitem require a specific parent container role.",
        suggestion="Nest the element inside its required parent role (e.g. role=\"tab\" inside role=\"tablist\").",
    ),
    "aria-required-children": RuleInfo(
        rule_id="aria-required-children",
        title="ARIA composite containers must contain their required child roles",
        wcag="1.3.1 / 4.1.2 (Level A)",
        severity=Severity.SERIOUS,
        description="Containers like tablist, menu, listbox, tree, and radiogroup must own elements with matching child roles.",
        suggestion="Add child elements with the expected ARIA role (or connect them via aria-owns).",
    ),
    "fieldset-legend": RuleInfo(
        rule_id="fieldset-legend",
        title="<fieldset> groups must have an accessible <legend> or label",
        wcag="1.3.1 / 3.3.2 (Level A)",
        severity=Severity.MODERATE,
        description="Grouped form controls inside <fieldset> need a non-empty <legend> so users understand the group context.",
        suggestion="Add a descriptive <legend>...</legend> as the first child of <fieldset> (or aria-label).",
    ),
    "summary-name": RuleInfo(
        rule_id="summary-name",
        title="<summary> disclosures must have an accessible name",
        wcag="4.1.2 (Level A)",
        severity=Severity.SERIOUS,
        description="Empty <summary> elements inside <details> fail to announce what the disclosure toggles.",
        suggestion="Add visible text, aria-label, or aria-labelledby to <summary>.",
    ),
    "aria-hidden-body": RuleInfo(
        rule_id="aria-hidden-body",
        title="<body> element must not have aria-hidden=\"true\"",
        wcag="4.1.2 (Level A)",
        severity=Severity.CRITICAL,
        description="Setting aria-hidden=\"true\" on <body> hides the entire page from screen readers.",
        suggestion="Remove aria-hidden=\"true\" from the <body> element.",
    ),
    "presentation-role-conflict": RuleInfo(
        rule_id="presentation-role-conflict",
        title="Presentational roles must not conflict with focusability or global ARIA attributes",
        wcag="1.3.1 / 4.1.2 (Level A)",
        severity=Severity.SERIOUS,
        description="Elements with role=\"presentation\" or role=\"none\" lose their presentational semantics if focusable or given global ARIA attributes.",
        suggestion="Remove role=\"presentation\"/\"none\", or remove focusability and global ARIA attributes.",
    ),
    "empty-table-header": RuleInfo(
        rule_id="empty-table-header",
        title="Table header <th> elements must have discernible text",
        wcag="1.3.1 (Level A)",
        severity=Severity.MODERATE,
        description="Empty <th> header cells fail to communicate column or row labels to screen-reader users.",
        suggestion="Add descriptive header text, aria-label, or use <td> if the cell is not a header.",
    ),
    "aria-treeitem-name": RuleInfo(
        rule_id="aria-treeitem-name",
        title="ARIA treeitem nodes must have an accessible name",
        wcag="4.1.2 (Level A)",
        severity=Severity.SERIOUS,
        description="Elements with role=\"treeitem\" without discernible text or label cannot be identified in tree views.",
        suggestion="Add visible text, aria-label, aria-labelledby, or title on role=\"treeitem\".",
    ),
    "aria-tooltip-name": RuleInfo(
        rule_id="aria-tooltip-name",
        title="ARIA tooltip elements must have an accessible name",
        wcag="4.1.2 (Level A)",
        severity=Severity.SERIOUS,
        description="Elements with role=\"tooltip\" without text or an accessible label announce nothing to screen readers.",
        suggestion="Add visible tooltip text, aria-label, aria-labelledby, or title on role=\"tooltip\".",
    ),
    "image-redundant-alt": RuleInfo(
        rule_id="image-redundant-alt",
        title="Images inside links or buttons should not repeat adjacent label text",
        wcag="1.1.1 / 2.4.4 (Level A)",
        severity=Severity.MINOR,
        description="When an image's alt text duplicates the surrounding link or button text, screen readers read the text twice.",
        suggestion="Use alt=\"\" for decorative icons alongside visible text, or provide distinct descriptive alt text.",
    ),
    "scrollable-region-focusable": RuleInfo(
        rule_id="scrollable-region-focusable",
        title="Scrollable regions must be keyboard accessible",
        wcag="2.1.1 (Level A)",
        severity=Severity.SERIOUS,
        description="Containers with overflow scroll/auto and no focusable element cannot be scrolled using the keyboard.",
        suggestion="Add tabindex=\"0\" (and a landmark/region label) or ensure a focusable control is inside the scrollable container.",
    ),
    "html-xml-lang-mismatch": RuleInfo(
        rule_id="html-xml-lang-mismatch",
        title="<html> lang and xml:lang primary language subtags must match",
        wcag="3.1.1 (Level A)",
        severity=Severity.MODERATE,
        description="Conflicting lang and xml:lang attributes on <html> confuse assistive technologies about the document language.",
        suggestion="Ensure lang and xml:lang share the same primary language subtag (e.g. lang=\"en\" xml:lang=\"en\").",
    ),
    "avoid-inline-spacing": RuleInfo(
        rule_id="avoid-inline-spacing",
        title="Inline styles must not lock text spacing with !important",
        wcag="1.4.12 (Level AA)",
        severity=Severity.SERIOUS,
        description="Using !important on inline line-height, letter-spacing, or word-spacing prevents users from adjusting text spacing.",
        suggestion="Remove !important from inline line-height, letter-spacing, and word-spacing declarations.",
    ),
    "aria-roledescription": RuleInfo(
        rule_id="aria-roledescription",
        title="aria-roledescription must only be used on elements with a valid role",
        wcag="4.1.2 (Level A)",
        severity=Severity.MODERATE,
        description="Setting aria-roledescription on generic or presentational elements has no meaningful base role for screen readers.",
        suggestion="Add an appropriate semantic element or WAI-ARIA role, or remove aria-roledescription.",
    ),
    "aria-numeric-range": RuleInfo(
        rule_id="aria-numeric-range",
        title="ARIA range widget values must be valid and within min/max bounds",
        wcag="4.1.2 (Level A)",
        severity=Severity.SERIOUS,
        description="Invalid or out-of-bounds aria-valuenow, aria-valuemin, or aria-valuemax values mislead assistive technologies.",
        suggestion="Provide finite numeric values where aria-valuemin <= aria-valuenow <= aria-valuemax.",
    ),
    "aria-activedescendant-has-tabindex": RuleInfo(
        rule_id="aria-activedescendant-has-tabindex",
        title="Elements with aria-activedescendant must be focusable",
        wcag="2.1.1 / 4.1.2 (Level A)",
        severity=Severity.SERIOUS,
        description="Composite widgets using aria-activedescendant cannot be operated via keyboard unless the host element is focusable.",
        suggestion="Add tabindex=\"0\" (or tabindex=\"-1\" for programmatically focused popups) or use a natively focusable element.",
    ),
    "optgroup-label": RuleInfo(
        rule_id="optgroup-label",
        title="<optgroup> elements must have a non-empty label attribute",
        wcag="1.3.1 / 4.1.2 (Level A)",
        severity=Severity.MODERATE,
        description="Option groups inside <select> without a label attribute cannot be announced to screen-reader users.",
        suggestion="Add a descriptive label=\"...\" attribute to <optgroup>.",
    ),
    "link-in-text-block": RuleInfo(
        rule_id="link-in-text-block",
        title="Links in text blocks must be visually distinguishable without color alone",
        wcag="1.4.1 (Level A)",
        severity=Severity.SERIOUS,
        description="Removing underlines from inline links without adding another visual cue or >= 3:1 contrast against surrounding text fails low-vision users.",
        suggestion="Keep text-decoration: underline, add a border/outline/bold cue, or ensure >= 3.0:1 contrast with surrounding text.",
    ),
    "table-scope-attr": RuleInfo(
        rule_id="table-scope-attr",
        title="scope attribute must only be used on <th> header cells",
        wcag="1.3.1 (Level A)",
        severity=Severity.MODERATE,
        description="Using scope on <td> or non-header elements is invalid HTML and does not associate table headers for screen readers.",
        suggestion="Move the scope attribute onto <th> elements or remove scope from <td>.",
    ),
    "form-field-multiple-labels": RuleInfo(
        rule_id="form-field-multiple-labels",
        title="Form controls must not have multiple <label for> elements",
        wcag="1.3.1 / 4.1.2 (Level A)",
        severity=Severity.MODERATE,
        description="Multiple <label> elements referencing the same form control id cause inconsistent accessible names across assistive tech.",
        suggestion="Use a single <label for=\"...\"> per control and reference supplementary text via aria-describedby.",
    ),
    "iframe-unique-name": RuleInfo(
        rule_id="iframe-unique-name",
        title="Multiple <iframe> elements must have unique accessible names",
        wcag="4.1.2 / 2.4.1 (Level A)",
        severity=Severity.MODERATE,
        description="Duplicate title or aria-label values on multiple <iframe> elements prevent screen-reader users from telling frames apart.",
        suggestion="Give each <iframe> a distinct title or aria-label describing its specific content.",
    ),
    "aria-modal-dialog": RuleInfo(
        rule_id="aria-modal-dialog",
        title="aria-modal may only be used on dialog elements or roles",
        wcag="4.1.2 (Level A)",
        severity=Severity.MODERATE,
        description="Setting aria-modal on non-dialog elements conflicts with WAI-ARIA semantics and confuses assistive technology.",
        suggestion="Use <dialog> or role=\"dialog\" / role=\"alertdialog\" with aria-modal, or remove aria-modal.",
    ),
    "label-empty": RuleInfo(
        rule_id="label-empty",
        title="<label> elements must contain discernible text",
        wcag="1.3.1 / 4.1.2 (Level A)",
        severity=Severity.SERIOUS,
        description="An empty <label> fails to announce the purpose of its associated form control to screen-reader users.",
        suggestion="Add descriptive visible text inside <label> (or an aria-label / inner image alt text).",
    ),
    "img-alt-placeholder": RuleInfo(
        rule_id="img-alt-placeholder",
        title="Image alt text must not be a filename or generic placeholder",
        wcag="1.1.1 (Level A)",
        severity=Severity.MODERATE,
        description="Filenames (like 'photo.jpg') or placeholders (like 'image' or 'placeholder') fail to convey the image's meaning.",
        suggestion="Replace the filename or placeholder with concise alt text describing the image's purpose (or alt=\"\" if decorative).",
    ),
    "aria-level-valid": RuleInfo(
        rule_id="aria-level-valid",
        title="aria-level must be a positive integer >= 1",
        wcag="1.3.1 / 4.1.2 (Level A)",
        severity=Severity.SERIOUS,
        description="Invalid or non-positive aria-level values break heading and tree hierarchy announcements in assistive technology.",
        suggestion="Set aria-level to a positive integer starting at 1 (e.g., aria-level=\"2\").",
    ),
    "region-name": RuleInfo(
        rule_id="region-name",
        title="role='region' landmarks must have an accessible name",
        wcag="1.3.1 / 2.4.1 (Level A)",
        severity=Severity.MODERATE,
        description="An element with role='region' is only exposed as a landmark region if it has an accessible name.",
        suggestion="Add aria-label, aria-labelledby, or title to the role=\"region\" element.",
    ),
    "details-summary": RuleInfo(
        rule_id="details-summary",
        title="<details> elements must contain a <summary> child",
        wcag="4.1.2 / 2.4.6 (Level A)",
        severity=Severity.MODERATE,
        description="Without a <summary> child, browsers generate a generic 'Details' toggle label that lacks context for screen-reader users.",
        suggestion="Add a descriptive <summary>...</summary> as the first child of <details>.",
    ),
    "track-srclang": RuleInfo(
        rule_id="track-srclang",
        title="Subtitles <track> elements must specify srclang",
        wcag="1.2.2 (Level A)",
        severity=Severity.MODERATE,
        description="Subtitle tracks without a srclang attribute prevent browsers and assistive tools from identifying the track language.",
        suggestion="Add a valid BCP 47 srclang attribute (e.g., srclang=\"en\") on <track kind=\"subtitles\">.",
    ),
    "aria-braille-equivalent": RuleInfo(
        rule_id="aria-braille-equivalent",
        title="Braille ARIA labels require a standard accessible name or role description",
        wcag="4.1.2 (Level A)",
        severity=Severity.SERIOUS,
        description="aria-braillelabel and aria-brailleroledescription supplement speech output and must pair with a non-braille equivalent.",
        suggestion="Provide a standard accessible name alongside aria-braillelabel, and aria-roledescription alongside aria-brailleroledescription.",
    ),
    "identical-links-same-purpose": RuleInfo(
        rule_id="identical-links-same-purpose",
        title="Links with identical text must not point to different destinations",
        wcag="2.4.4 (Level A)",
        severity=Severity.MODERATE,
        description="Multiple links sharing generic text like 'Read more' to different URLs cannot be distinguished in screen-reader link lists.",
        suggestion="Use unique descriptive link text or differentiate links with aria-label or aria-describedby.",
    ),
    "no-autofocus": RuleInfo(
        rule_id="no-autofocus",
        title="Avoid autofocus outside dialog containers",
        wcag="3.2.1 / 2.4.3 (Level A)",
        severity=Severity.MODERATE,
        description="The autofocus attribute moves focus unexpectedly on page load, disorienting keyboard and screen-reader users.",
        suggestion="Remove autofocus from standard page controls (reserve it for modal dialogs when appropriate).",
    ),
    "label-title-only": RuleInfo(
        rule_id="label-title-only",
        title="Form controls should not rely solely on title for their label",
        wcag="1.3.1 / 3.3.2 (Level A)",
        severity=Severity.MODERATE,
        description="Using only a title attribute leaves touch-screen, keyboard, and voice users without a persistent visible label.",
        suggestion="Add a visible <label for=\"id\"> (or wrapping <label>) instead of relying solely on the title attribute.",
    ),
    "table-duplicate-name": RuleInfo(
        rule_id="table-duplicate-name",
        title="Data table <caption> must not duplicate summary or aria-label",
        wcag="1.3.1 (Level A)",
        severity=Severity.MINOR,
        description="Identical <caption> and summary/aria-label text causes screen readers to announce the table name twice.",
        suggestion="Keep <caption> concise and unique, or omit redundant summary/aria-label attributes.",
    ),
    "presentation-table-semantics": RuleInfo(
        rule_id="presentation-table-semantics",
        title="Presentational layout tables must not use data-table semantics",
        wcag="1.3.1 (Level A)",
        severity=Severity.SERIOUS,
        description="Using <th>, <caption>, summary, scope, or headers inside a role=\"presentation\"/\"none\" table sends conflicting table semantics.",
        suggestion="Remove <th>, <caption>, summary, scope, and headers from layout tables, or remove role=\"presentation\"/\"none\" for data tables.",
    ),
    "aria-deprecated-role": RuleInfo(
        rule_id="aria-deprecated-role",
        title="Avoid deprecated WAI-ARIA roles",
        wcag="4.1.2 (Level A)",
        severity=Severity.MINOR,
        description="Deprecated ARIA roles such as role=\"directory\" are phased out in WAI-ARIA 1.2+ and poorly supported by modern assistive technology.",
        suggestion="Replace role=\"directory\" with role=\"list\" or native <ul>/<ol> elements.",
    ),
    "aria-errormessage-invalid": RuleInfo(
        rule_id="aria-errormessage-invalid",
        title="aria-errormessage requires aria-invalid to be active",
        wcag="3.3.1 / 4.1.2 (Level A)",
        severity=Severity.SERIOUS,
        description="Assistive technologies only expose aria-errormessage when aria-invalid is set to true, grammar, or spelling.",
        suggestion="Set aria-invalid=\"true\" (or \"grammar\"/\"spelling\") when displaying an error referenced by aria-errormessage.",
    ),
    "focusable-disabled": RuleInfo(
        rule_id="focusable-disabled",
        title="Disabled form controls must not be keyboard-focusable via tabindex",
        wcag="4.1.2 (Level A)",
        severity=Severity.SERIOUS,
        description="Adding a non-negative tabindex to a natively disabled control puts an inoperable element into the Tab order.",
        suggestion="Remove tabindex from disabled controls (or use aria-disabled=\"true\" if the control should remain focusable).",
    ),
    "native-aria-conflict": RuleInfo(
        rule_id="native-aria-conflict",
        title="ARIA state attributes must not contradict native HTML attributes",
        wcag="4.1.2 (Level A)",
        severity=Severity.SERIOUS,
        description="Contradictory pairs such as disabled with aria-disabled='false' or required with aria-required='false' confuse assistive technologies.",
        suggestion="Remove the redundant ARIA state attribute or align it with the native HTML attribute.",
    ),
    "aria-allowed-attr": RuleInfo(
        rule_id="aria-allowed-attr",
        title="Role-specific ARIA attributes must match the element's role",
        wcag="4.1.2 (Level A)",
        severity=Severity.SERIOUS,
        description="Using ARIA widget/state attributes (such as aria-checked, aria-pressed, or aria-selected) on an incompatible role breaks assistive tech semantics.",
        suggestion="Use only ARIA attributes supported by the element's explicit or implicit WAI-ARIA role.",
    ),
    "canvas-alt": RuleInfo(
        rule_id="canvas-alt",
        title="<canvas> elements must provide accessible fallback content",
        wcag="1.1.1 (Level A)",
        severity=Severity.SERIOUS,
        description="Screen readers cannot inspect bitmap graphics drawn on <canvas> without fallback text or an accessible label.",
        suggestion="Add descriptive fallback content inside <canvas>...</canvas>, set aria-label/aria-labelledby, or mark decorative canvases aria-hidden=\"true\".",
    ),
    "select-option-empty": RuleInfo(
        rule_id="select-option-empty",
        title="<option> elements inside <select> must have a non-empty label",
        wcag="1.3.1 / 4.1.2 (Level A)",
        severity=Severity.SERIOUS,
        description="An empty <option> provides no text for screen-reader users navigating dropdown choices.",
        suggestion="Provide visible text inside <option>...</option> or a non-empty label attribute.",
    ),
    "table-caption-empty": RuleInfo(
        rule_id="table-caption-empty",
        title="Table <caption> elements must not be empty",
        wcag="1.3.1 (Level A)",
        severity=Severity.MODERATE,
        description="An empty <caption> announces a nameless table caption to screen-reader users.",
        suggestion="Provide concise text inside <caption>...</caption> describing the table, or remove the empty <caption> element.",
    ),
    "bdo-dir": RuleInfo(
        rule_id="bdo-dir",
        title="<bdo> elements must specify dir='ltr' or dir='rtl'",
        wcag="1.3.2 (Level A)",
        severity=Severity.MODERATE,
        description="The bidirectional override element <bdo> requires dir='ltr' or dir='rtl' to establish explicit reading order.",
        suggestion="Add dir=\"ltr\" or dir=\"rtl\" to the <bdo> element.",
    ),
    "accessible-auth-paste": RuleInfo(
        rule_id="accessible-auth-paste",
        title="Form and password inputs must not block pasting",
        wcag="3.3.8 (Level AA)",
        severity=Severity.SERIOUS,
        description="Blocking onpaste prevents password managers and assistive tools from entering credentials or verification codes.",
        suggestion="Remove paste-blocking onpaste handlers (return false / preventDefault) so users can paste passwords and OTPs.",
    ),
    "anchor-is-valid": RuleInfo(
        rule_id="anchor-is-valid",
        title="Links must use valid navigation targets instead of placeholder hrefs",
        wcag="2.1.1 / 4.1.2 (Level A)",
        severity=Severity.SERIOUS,
        description="Links with empty href, href='#', or javascript: URLs behave like buttons without proper button semantics or Space-key activation.",
        suggestion="Provide a real URL or fragment ID (e.g. '#main'), or use a native <button type=\"button\"> for actions.",
    ),
    "no-redundant-role": RuleInfo(
        rule_id="no-redundant-role",
        title="Avoid redundant explicit ARIA roles on native HTML elements",
        wcag="4.1.2 (Level A)",
        severity=Severity.MINOR,
        description="Explicitly repeating an element's implicit role (such as <nav role=\"navigation\">) adds noise without improving accessibility.",
        suggestion="Remove the redundant role attribute and rely on the native HTML element semantics.",
    ),
    "aria-unsupported-elements": RuleInfo(
        rule_id="aria-unsupported-elements",
        title="Non-rendered metadata elements must not use ARIA roles or attributes",
        wcag="4.1.2 (Level A)",
        severity=Severity.SERIOUS,
        description="Elements like <meta>, <link>, <script>, <style>, <title>, <head>, and <template> are not exposed in the accessibility tree.",
        suggestion="Remove role and aria-* attributes from non-rendered metadata elements.",
    ),
    "html-dir-valid": RuleInfo(
        rule_id="html-dir-valid",
        title="HTML dir attributes must use valid direction keywords",
        wcag="1.3.2 (Level A)",
        severity=Severity.MODERATE,
        description="Invalid dir values (anything other than 'ltr', 'rtl', or 'auto') fail to communicate reading direction.",
        suggestion="Set dir to 'ltr', 'rtl', or 'auto' (or remove the invalid dir attribute).",
    ),
    "tabindex-valid": RuleInfo(
        rule_id="tabindex-valid",
        title="tabindex attributes must contain a valid integer",
        wcag="2.4.3 / 4.1.2 (Level A)",
        severity=Severity.SERIOUS,
        description="Empty or non-numeric tabindex values are ignored or behave inconsistently across browsers.",
        suggestion="Use an integer tabindex (typically '0' or '-1') or remove the invalid tabindex attribute.",
    ),
    "label-for-exists": RuleInfo(
        rule_id="label-for-exists",
        title="<label for> must reference an existing labelable form control",
        wcag="1.3.1 / 4.1.2 (Level A)",
        severity=Severity.MODERATE,
        description="Dangling or mis-targeted <label for='...'> attributes break programmatic label association and click-to-focus.",
        suggestion="Ensure the for attribute matches the id of a labelable control (<input>, <select>, <textarea>, <meter>, <progress>, <output>, or <button>).",
    ),
    "aria-owns-cycle": RuleInfo(
        rule_id="aria-owns-cycle",
        title="aria-owns must not reference itself or an ancestor element",
        wcag="1.3.1 / 4.1.2 (Level A)",
        severity=Severity.SERIOUS,
        description="Circular aria-owns relationships corrupt the accessibility tree and can crash or stall screen readers.",
        suggestion="Ensure aria-owns only references descendant or sibling element IDs outside the element's ancestor chain.",
    ),
    "aria-text": RuleInfo(
        rule_id="aria-text",
        title="Elements with role=\"text\" must not contain focusable descendants",
        wcag="4.1.2 (Level A)",
        severity=Severity.SERIOUS,
        description="role=\"text\" flattens descendant nodes into static text for screen readers, hiding nested focusable controls from assistive technology.",
        suggestion="Remove role=\"text\" or move links, buttons, and focusable elements outside the role=\"text\" container.",
    ),
    "embed-alt": RuleInfo(
        rule_id="embed-alt",
        title="<embed> elements must have an accessible name",
        wcag="1.1.1 (Level A)",
        severity=Severity.SERIOUS,
        description="Embedded plugin/media objects without title, aria-label, or aria-labelledby cannot be identified by screen-reader users.",
        suggestion="Add a descriptive title, aria-label, or aria-labelledby on <embed> (or aria-hidden=\"true\" if decorative).",
    ),
    "focusable-no-name": RuleInfo(
        rule_id="focusable-no-name",
        title="Keyboard-focusable elements must have an accessible name",
        wcag="4.1.2 (Level A)",
        severity=Severity.SERIOUS,
        description="Elements placed in the Tab order via tabindex >= 0 without text or an accessible label create silent focus stops for screen-reader users.",
        suggestion="Add visible text, aria-label, aria-labelledby, or title, or remove tabindex=\"0\" if the element is not interactive.",
    ),
    "label-multiple-controls": RuleInfo(
        rule_id="label-multiple-controls",
        title="<label> elements must not wrap multiple form controls",
        wcag="1.3.1 / 4.1.2 (Level A)",
        severity=Severity.MODERATE,
        description="A <label> can only programmatically label a single control; wrapping multiple inputs leaves additional controls unlabeled.",
        suggestion="Use a separate <label for=\"...\"> for each form control and wrap related controls in a <fieldset> with <legend>.",
    ),
    "valid-lang": RuleInfo(
        rule_id="valid-lang",
        title="Element lang attributes must use valid BCP 47 language tags",
        wcag="3.1.2 (Level AA)",
        severity=Severity.MODERATE,
        description="Invalid lang attributes on inline or block elements prevent screen readers from switching pronunciation profiles accurately.",
        suggestion="Use a valid BCP 47 language tag (e.g. lang=\"fr\" or lang=\"en-US\"), or lang=\"\" if the language is unknown.",
    ),
    "fieldset-legend-first": RuleInfo(
        rule_id="fieldset-legend-first",
        title="<legend> must be the first child element inside <fieldset>",
        wcag="1.3.1 (Level A)",
        severity=Severity.MODERATE,
        description="When <legend> is not the first child of <fieldset>, assistive technologies may fail to announce it as the group label.",
        suggestion="Move <legend> so it is the very first child element inside <fieldset>.",
    ),
    "figcaption-empty": RuleInfo(
        rule_id="figcaption-empty",
        title="<figcaption> elements must not be empty",
        wcag="1.1.1 / 1.3.1 (Level A)",
        severity=Severity.MINOR,
        description="An empty <figcaption> creates a redundant caption container without conveying any description for the figure.",
        suggestion="Provide descriptive caption text inside <figcaption>, or remove the empty <figcaption> element.",
    ),
    "usemap-exists": RuleInfo(
        rule_id="usemap-exists",
        title="Client-side image map usemap must reference an existing <map>",
        wcag="1.1.1 / 2.4.4 / 4.1.2 (Level A)",
        severity=Severity.SERIOUS,
        description="An <img> or <object> with usemap pointing to a missing or malformed map name leaves interactive image-map regions unreachable.",
        suggestion="Set usemap=\"#map-name\" to match an existing <map name=\"map-name\"> element with <area> links.",
    ),
    "frame-title": RuleInfo(
        rule_id="frame-title",
        title="<frame> elements must have an accessible title",
        wcag="4.1.2 / 2.4.1 (Level A)",
        severity=Severity.SERIOUS,
        description="Screen readers rely on the <frame> title attribute to identify and navigate between frame regions.",
        suggestion="Add a concise, descriptive title=\"...\" (or aria-label) to each <frame> element.",
    ),
    "css-orientation-lock": RuleInfo(
        rule_id="css-orientation-lock",
        title="CSS must not lock content to a single screen orientation",
        wcag="1.3.4 (Level AA)",
        severity=Severity.SERIOUS,
        description="Hiding or rotating page content inside @media (orientation: ...) queries blocks users whose devices are mounted in portrait or landscape.",
        suggestion="Remove orientation-locking display: none or 90deg transform rules and use responsive layout instead.",
    ),
    "role-img-focusable": RuleInfo(
        rule_id="role-img-focusable",
        title="Presentational-children ARIA roles must not contain focusable descendants",
        wcag="4.1.2 (Level A)",
        severity=Severity.SERIOUS,
        description="Roles with presentational children (img, progressbar, meter) hide descendant semantics from screen readers, trapping keyboard focus.",
        suggestion="Move links, buttons, and focusable controls outside role=\"img\", role=\"progressbar\", or role=\"meter\" containers.",
    ),
    "aria-conditional-attr": RuleInfo(
        rule_id="aria-conditional-attr",
        title="ARIA attributes must satisfy role-specific conditional constraints",
        wcag="4.1.2 (Level A)",
        severity=Severity.SERIOUS,
        description="Using ARIA attributes in disallowed combinations or contexts (such as aria-expanded on non-treegrid rows or aria-checked with aria-selected on options) confuses assistive tech.",
        suggestion="Follow WAI-ARIA 1.2 conditional attribute rules (use treegrid for expandable rows, and use aria-selected without aria-checked on option).",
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


def _is_hidden_node(node: HtmlNode) -> bool:
    if node.has_attr("hidden") or node.has_attr("inert"):
        return True
    if (node.attr("aria-hidden") or "").strip().lower() == "true":
        return True
    return False


_BCP47_TAG_RE = re.compile(r"^[a-zA-Z]{2,3}(?:-[a-zA-Z0-9]{1,8})*$")


def check_html_lang(root: HtmlNode, file_path: str, lines: list[str]) -> list[Issue]:
    issues: list[Issue] = []
    html_nodes = [n for n in root.walk() if n.tag == "html"]
    for node in html_nodes:
        lang = node.attr("lang")
        if not lang or not lang.strip():
            issues.append(_make_issue("html-lang", "<html> element is missing a non-empty lang attribute.", file_path, node.line, node.column, lines))
    return issues


def check_html_lang_valid(root: HtmlNode, file_path: str, lines: list[str]) -> list[Issue]:
    issues: list[Issue] = []
    for node in root.walk():
        if node.tag != "html":
            continue
        lang = (node.attr("lang") or "").strip()
        if not lang or lang.lower() == "dynamic":
            continue
        if not _BCP47_TAG_RE.match(lang):
            issues.append(_make_issue(
                "html-lang-valid",
                f"Invalid BCP 47 language tag lang='{lang}' on <html>.",
                file_path,
                node.line,
                node.column,
                lines,
            ))
    return issues


def _has_ancestor_tag(node: HtmlNode, tag_name: str) -> bool:
    curr = node.parent
    while curr is not None:
        if curr.tag == tag_name:
            return True
        curr = curr.parent
    return False


def check_page_title(root: HtmlNode, file_path: str, lines: list[str]) -> list[Issue]:
    html_nodes = [n for n in root.walk() if n.tag == "html"]
    if not html_nodes:
        return []
    titles = [n for n in root.walk() if n.tag == "title" and not _has_ancestor_tag(n, "svg")]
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
            if role in {"presentation", "none"} or _is_hidden_node(node):
                continue
            if not node.has_attr("alt") or node.attr("alt") is None:
                issues.append(_make_issue("img-alt", "<img> element is missing an alt attribute.", file_path, node.line, node.column, lines))
    return issues


def _collect_label_for_ids(nodes: list[HtmlNode]) -> set[str]:
    return {
        (n.attr("for") or "").strip()
        for n in nodes
        if n.tag == "label" and (n.attr("for") or "").strip()
    }


def _has_associated_label(node: HtmlNode, label_for_ids: set[str]) -> bool:
    if (
        (node.attr("aria-label") or "").strip()
        or (node.attr("aria-labelledby") or "").strip()
        or (node.attr("title") or "").strip()
    ):
        return True
    node_id = (node.attr("id") or "").strip()
    if node_id and node_id in label_for_ids:
        return True
    return _has_ancestor_tag(node, "label")


def check_form_label(root: HtmlNode, file_path: str, lines: list[str]) -> list[Issue]:
    all_nodes = root.walk()
    label_for_ids = _collect_label_for_ids(all_nodes)
    issues: list[Issue] = []
    for node in all_nodes:
        if node.tag not in {"input", "select", "textarea"} or _is_hidden_subtree(node):
            continue
        if node.tag == "input":
            input_type = (node.attr("type") or "text").strip().lower()
            if input_type in {"hidden", "submit", "reset", "button", "image"}:
                continue
        if not _has_associated_label(node, label_for_ids):
            issues.append(_make_issue("form-label", f"<{node.tag}> control has no associated label or aria-label.", file_path, node.line, node.column, lines))
    return issues


def check_heading_order(root: HtmlNode, file_path: str, lines: list[str]) -> list[Issue]:
    issues: list[Issue] = []
    prev_level = 0
    for node in root.walk():
        if _is_hidden_subtree(node):
            continue
        level: int | None = None
        tag_desc = f"<{node.tag}>"
        if node.tag in {"h1", "h2", "h3", "h4", "h5", "h6"} and _primary_role(node) not in {"presentation", "none"}:
            level = int(node.tag[1])
        elif _primary_role(node) == "heading":
            raw_lvl = (node.attr("aria-level") or "").strip()
            if raw_lvl == "":
                level = 2
            elif _TABINDEX_INT_RE.match(raw_lvl) and int(raw_lvl) >= 1:
                level = int(raw_lvl)
            tag_desc = f'<{node.tag} role="heading">'
        if level is not None:
            if prev_level > 0 and level > prev_level + 1:
                issues.append(_make_issue(
                    "heading-order",
                    f"Heading {tag_desc} skips level(s) after <h{prev_level}>.",
                    file_path,
                    node.line,
                    node.column,
                    lines,
                ))
            prev_level = level
    return issues


def _accessible_text(node: HtmlNode, *, respect_aria_hidden: bool = True) -> str:
    """Return text within node excluding non-rendered and hidden subtrees."""
    if respect_aria_hidden and _is_hidden_node(node):
        return ""
    if not respect_aria_hidden and (node.has_attr("hidden") or node.has_attr("inert")):
        return ""
    if node.tag in {"script", "style", "template", "noscript"}:
        return ""
    parts = list(node.text_parts)
    for child in node.children:
        child_text = _accessible_text(child, respect_aria_hidden=respect_aria_hidden)
        if child_text:
            parts.append(child_text)
    return " ".join(" ".join(parts).split())


def _iter_visible_descendants(node: HtmlNode) -> list[HtmlNode]:
    """Return descendants excluding aria-hidden/hidden/inert/non-rendered subtrees."""
    out: list[HtmlNode] = []
    stack = list(reversed(node.children))
    while stack:
        curr = stack.pop()
        if _is_hidden_node(curr) or curr.tag in {"script", "style", "template", "noscript"}:
            continue
        out.append(curr)
        stack.extend(reversed(curr.children))
    return out


def _has_accessible_name(node: HtmlNode) -> bool:
    if (node.attr("aria-label") or "").strip() or (node.attr("aria-labelledby") or "").strip() or (node.attr("title") or "").strip():
        return True
    if _accessible_text(node, respect_aria_hidden=True):
        return True
    for child in _iter_visible_descendants(node):
        if child.tag == "img" and _primary_role(child) not in {"presentation", "none"} and (child.attr("alt") or "").strip():
            return True
        if child.tag == "svg" and _primary_role(child) not in {"presentation", "none"} and (
            (child.attr("aria-label") or "").strip()
            or (child.attr("aria-labelledby") or "").strip()
            or any(c.tag == "title" and _accessible_text(c) for c in child.children)
        ):
            return True
    return False


def check_link_name(root: HtmlNode, file_path: str, lines: list[str]) -> list[Issue]:
    issues: list[Issue] = []
    for node in root.walk():
        if node.tag == "a" and node.has_attr("href") and not _is_hidden_subtree(node):
            if not _has_accessible_name(node):
                issues.append(_make_issue("link-name", "<a> link has no discernible text or aria-label.", file_path, node.line, node.column, lines))
    return issues


def check_button_name(root: HtmlNode, file_path: str, lines: list[str]) -> list[Issue]:
    issues: list[Issue] = []
    for node in root.walk():
        if _is_hidden_subtree(node):
            continue
        if node.tag == "button":
            if not _has_accessible_name(node):
                issues.append(_make_issue("button-name", "<button> element has no discernible text or aria-label.", file_path, node.line, node.column, lines))
        elif node.tag == "input":
            input_type = (node.attr("type") or "").strip().lower()
            if input_type in {"button", "submit", "reset"}:
                has_aria_or_title = bool(
                    (node.attr("aria-label") or "").strip()
                    or (node.attr("aria-labelledby") or "").strip()
                    or (node.attr("title") or "").strip()
                )
                val = node.attr("value")
                has_value = bool((val or "").strip())
                # <input type="button"> always needs an explicit value/label; submit/reset fail if value="" is explicitly empty
                if not has_aria_or_title and ((input_type == "button" and not has_value) or (node.has_attr("value") and not has_value)):
                    issues.append(_make_issue(
                        "button-name",
                        f"<input type=\"{input_type}\"> button has no discernible value or aria-label.",
                        file_path,
                        node.line,
                        node.column,
                        lines,
                    ))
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


def _has_zoom_blocking_directive(content: str) -> bool:
    for raw_part in re.split(r"[,;]", content):
        part = raw_part.strip().lower().replace(" ", "")
        if not part or "=" not in part:
            continue
        key, val = part.split("=", 1)
        if key == "user-scalable" and val in {"no", "0", "false"}:
            return True
        if key == "maximum-scale":
            try:
                if float(val) < 2.0:
                    return True
            except ValueError:
                continue
    return False


def check_meta_viewport_zoom(root: HtmlNode, file_path: str, lines: list[str]) -> list[Issue]:
    issues: list[Issue] = []
    for node in root.walk():
        if node.tag == "meta" and (node.attr("name") or "").strip().lower() == "viewport":
            content = node.attr("content") or ""
            if _has_zoom_blocking_directive(content):
                issues.append(_make_issue("meta-viewport-zoom", "Viewport meta tag disables or restricts user zooming.", file_path, node.line, node.column, lines))
    return issues


def check_meta_refresh(root: HtmlNode, file_path: str, lines: list[str]) -> list[Issue]:
    issues: list[Issue] = []
    for node in root.walk():
        if node.tag != "meta":
            continue
        if (node.attr("http-equiv") or "").strip().lower() != "refresh":
            continue
        content = (node.attr("content") or "").strip()
        delay_part = content.split(";", 1)[0].strip()
        try:
            delay = float(delay_part)
        except ValueError:
            continue
        if delay > 0:
            issues.append(_make_issue(
                "meta-refresh",
                f"<meta http-equiv=\"refresh\"> uses a {delay:g}s timed reload/redirect.",
                file_path,
                node.line,
                node.column,
                lines,
            ))
    return issues


def check_media_autoplay(root: HtmlNode, file_path: str, lines: list[str]) -> list[Issue]:
    issues: list[Issue] = []
    for node in root.walk():
        if node.tag not in {"audio", "video"} or _is_hidden_node(node):
            continue
        if node.has_attr("autoplay") and not node.has_attr("muted"):
            issues.append(_make_issue(
                "media-autoplay",
                f"<{node.tag} autoplay> plays audio automatically without muted attribute.",
                file_path,
                node.line,
                node.column,
                lines,
            ))
    return issues


def check_svg_img_alt(root: HtmlNode, file_path: str, lines: list[str]) -> list[Issue]:
    issues: list[Issue] = []
    for node in root.walk():
        if node.tag != "svg" or _is_hidden_node(node):
            continue
        role_tokens = (node.attr("role") or "").strip().lower().split()
        if "img" not in role_tokens:
            continue
        has_attr_name = bool(
            (node.attr("aria-label") or "").strip()
            or (node.attr("aria-labelledby") or "").strip()
            or (node.attr("title") or "").strip()
        )
        has_title_child = any(child.tag == "title" and child.full_text() for child in node.children)
        if not has_attr_name and not has_title_child:
            issues.append(_make_issue(
                "svg-img-alt",
                '<svg role="img"> is missing an accessible name (<title>, aria-label, or aria-labelledby).',
                file_path,
                node.line,
                node.column,
                lines,
            ))
    return issues


def _is_valid_autocomplete_value(raw_value: str) -> bool:
    cleaned = raw_value.strip().lower()
    if cleaned == "dynamic":
        return True
    tokens = cleaned.split()
    if not tokens:
        return False
    if tokens in (["off"], ["on"]):
        return True
    if tokens[-1] == "webauthn":
        if len(tokens) == 1:
            return True
        tokens = tokens[:-1]

    idx = 0
    if idx < len(tokens) and tokens[idx].startswith("section-") and len(tokens[idx]) > len("section-"):
        idx += 1
    if idx < len(tokens) and tokens[idx] in {"shipping", "billing"}:
        idx += 1
    contact_mod: str | None = None
    if idx < len(tokens) and tokens[idx] in _AUTOCOMPLETE_CONTACT_MODIFIERS:
        contact_mod = tokens[idx]
        idx += 1

    if idx != len(tokens) - 1:
        return False
    field = tokens[idx]
    if field not in VALID_AUTOCOMPLETE_FIELDS:
        return False
    if contact_mod is not None and field not in _AUTOCOMPLETE_CONTACT_FIELDS:
        return False
    return True


def check_autocomplete_valid(root: HtmlNode, file_path: str, lines: list[str]) -> list[Issue]:
    issues: list[Issue] = []
    for node in root.walk():
        if node.tag not in {"input", "select", "textarea"} or _is_hidden_node(node):
            continue
        if node.tag == "input" and (node.attr("type") or "text").strip().lower() == "hidden":
            continue
        if not node.has_attr("autocomplete"):
            continue
        raw_val = node.attr("autocomplete") or ""
        if not _is_valid_autocomplete_value(raw_val):
            issues.append(_make_issue(
                "autocomplete-valid",
                f"Invalid autocomplete='{raw_val.strip()}' on <{node.tag}>.",
                file_path,
                node.line,
                node.column,
                lines,
            ))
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


def check_iframe_title(root: HtmlNode, file_path: str, lines: list[str]) -> list[Issue]:
    issues: list[Issue] = []
    for node in root.walk():
        if node.tag != "iframe":
            continue
        role = (node.attr("role") or "").strip().lower()
        if role in {"presentation", "none"} or _is_hidden_node(node):
            continue
        has_name = bool(
            (node.attr("title") or "").strip()
            or (node.attr("aria-label") or "").strip()
            or (node.attr("aria-labelledby") or "").strip()
        )
        if not has_name:
            issues.append(_make_issue("iframe-title", "<iframe> element is missing a non-empty title attribute.", file_path, node.line, node.column, lines))
    return issues


def check_media_captions(root: HtmlNode, file_path: str, lines: list[str]) -> list[Issue]:
    issues: list[Issue] = []
    for node in root.walk():
        if node.tag != "video":
            continue
        if node.has_attr("muted") or _is_hidden_node(node):
            continue
        has_captions = any(
            child.tag == "track"
            and (child.attr("kind") or "").strip().lower() in {"captions", "subtitles"}
            for child in node.walk()
        )
        if not has_captions and not (node.attr("aria-describedby") or "").strip():
            issues.append(_make_issue("media-captions", "<video> element has no <track kind=\"captions\"> or subtitles track.", file_path, node.line, node.column, lines))
    return issues


def check_table_headers(root: HtmlNode, file_path: str, lines: list[str]) -> list[Issue]:
    issues: list[Issue] = []
    for node in root.walk():
        if node.tag != "table":
            continue
        role = (node.attr("role") or "").strip().lower()
        if role in {"presentation", "none"} or _is_hidden_node(node):
            continue
        # Only inspect cells belonging directly to this table (avoid nested table cross-talk)
        ths: list[HtmlNode] = []
        stack = list(node.children)
        while stack:
            curr = stack.pop(0)
            if curr.tag == "table":
                continue
            if curr.tag == "th":
                ths.append(curr)
            stack[0:0] = curr.children
        if not ths:
            issues.append(_make_issue("table-headers", "Data <table> does not contain any <th> header cells.", file_path, node.line, node.column, lines))
            continue
        for th in ths:
            if th.has_attr("scope"):
                scope = (th.attr("scope") or "").strip().lower()
                if scope not in VALID_TH_SCOPES:
                    issues.append(_make_issue(
                        "table-headers",
                        f"<th> has invalid scope='{th.attr('scope')}' (expected col, row, colgroup, or rowgroup).",
                        file_path,
                        th.line,
                        th.column,
                        lines,
                    ))
    return issues


def check_aria_valid_attr(root: HtmlNode, file_path: str, lines: list[str]) -> list[Issue]:
    issues: list[Issue] = []
    for node in root.walk():
        for attr_name, attr_val in node.attrs.items():
            if not attr_name.startswith("aria-"):
                continue
            if attr_name not in VALID_ARIA_ATTRS:
                issues.append(_make_issue(
                    "aria-valid-attr",
                    f"Unknown or invalid ARIA attribute '{attr_name}' on <{node.tag}>.",
                    file_path,
                    node.line,
                    node.column,
                    lines,
                ))
                continue
            if attr_name == "aria-relevant":
                val_clean = (attr_val or "").strip().lower()
                if val_clean == "dynamic":
                    continue
                tokens = val_clean.split()
                if not tokens or any(tok not in _ARIA_RELEVANT_TOKENS for tok in tokens):
                    issues.append(_make_issue(
                        "aria-valid-attr",
                        f"Invalid value '{attr_val or ''}' for aria-relevant on <{node.tag}>.",
                        file_path,
                        node.line,
                        node.column,
                        lines,
                    ))
                continue
            allowed = ARIA_ENUM_VALUES.get(attr_name)
            if allowed is not None:
                val_clean = (attr_val or "").strip().lower()
                if val_clean == "dynamic":
                    continue
                if val_clean not in allowed:
                    issues.append(_make_issue(
                        "aria-valid-attr",
                        f"Invalid value '{attr_val or ''}' for {attr_name} on <{node.tag}>.",
                        file_path,
                        node.line,
                        node.column,
                        lines,
                    ))
                continue
            if attr_name in _ARIA_POS_INT_ATTRS or attr_name in _ARIA_SIZE_INT_ATTRS:
                val_clean = (attr_val or "").strip()
                if val_clean.lower() == "dynamic":
                    continue
                is_valid_int = False
                if _TABINDEX_INT_RE.match(val_clean):
                    num = int(val_clean)
                    is_valid_int = num >= 1 or (attr_name in _ARIA_SIZE_INT_ATTRS and num == -1)
                if not is_valid_int:
                    expected = "an integer >= 1 (or -1 if unknown)" if attr_name in _ARIA_SIZE_INT_ATTRS else "a positive integer >= 1"
                    issues.append(_make_issue(
                        "aria-valid-attr",
                        f"Invalid value '{attr_val or ''}' for {attr_name} on <{node.tag}>; expected {expected}.",
                        file_path,
                        node.line,
                        node.column,
                        lines,
                    ))
    return issues


def check_aria_required_attr(root: HtmlNode, file_path: str, lines: list[str]) -> list[Issue]:
    issues: list[Issue] = []
    for node in root.walk():
        raw_role = (node.attr("role") or "").strip().lower()
        if not raw_role:
            continue
        primary_role = raw_role.split()[0]
        if primary_role == "separator" and _is_keyboard_focusable(node) and not (node.attr("aria-valuenow") or "").strip():
            issues.append(_make_issue(
                "aria-required-attr",
                f"Element <{node.tag}> with focusable role='separator' is missing required attribute(s): aria-valuenow.",
                file_path,
                node.line,
                node.column,
                lines,
            ))
            continue
        required = ROLE_REQUIRED_ARIA.get(primary_role)
        if not required:
            continue
        # Native <input> controls and <h1>-<h6>/<option> carry implicit state/value semantics
        if node.tag == "input":
            input_type = (node.attr("type") or "").strip().lower()
            if primary_role in {"checkbox", "radio"} and input_type == primary_role:
                continue
            if primary_role == "switch" and input_type == "checkbox":
                continue
            if primary_role == "slider" and input_type == "range":
                continue
            if primary_role == "spinbutton" and input_type == "number":
                continue
        if primary_role == "heading" and node.tag in {"h1", "h2", "h3", "h4", "h5", "h6"}:
            continue
        if primary_role == "option" and node.tag == "option":
            continue
        missing = [attr for attr in required if not (node.attr(attr) or "").strip()]
        if missing:
            issues.append(_make_issue(
                "aria-required-attr",
                f"Element <{node.tag}> with role='{primary_role}' is missing required attribute(s): {', '.join(missing)}.",
                file_path,
                node.line,
                node.column,
                lines,
            ))
    return issues


def check_aria_valid_role(root: HtmlNode, file_path: str, lines: list[str]) -> list[Issue]:
    issues: list[Issue] = []
    for node in root.walk():
        if not node.has_attr("role"):
            continue
        raw_role = (node.attr("role") or "").strip().lower()
        if not raw_role:
            issues.append(_make_issue(
                "aria-valid-role",
                f"Element <{node.tag}> has an empty role attribute.",
                file_path,
                node.line,
                node.column,
                lines,
            ))
            continue
        for token in raw_role.split():
            if token == "dynamic":
                continue
            if token in ABSTRACT_ARIA_ROLES:
                issues.append(_make_issue(
                    "aria-valid-role",
                    f"Abstract ARIA role '{token}' on <{node.tag}> must not be used directly in markup.",
                    file_path,
                    node.line,
                    node.column,
                    lines,
                ))
            elif token not in VALID_ARIA_ROLES:
                issues.append(_make_issue(
                    "aria-valid-role",
                    f"Unknown or invalid ARIA role '{token}' on <{node.tag}>.",
                    file_path,
                    node.line,
                    node.column,
                    lines,
                ))
    return issues


def check_aria_reference_exists(root: HtmlNode, file_path: str, lines: list[str]) -> list[Issue]:
    all_ids = {(n.attr("id") or "").strip() for n in root.walk() if (n.attr("id") or "").strip()}
    issues: list[Issue] = []
    for node in root.walk():
        for attr_name in sorted(ARIA_IDREF_ATTRS):
            if not node.has_attr(attr_name):
                continue
            raw_val = (node.attr(attr_name) or "").strip()
            if not raw_val:
                issues.append(_make_issue(
                    "aria-reference-exists",
                    f"ARIA attribute {attr_name} on <{node.tag}> is empty; provide a valid target id.",
                    file_path,
                    node.line,
                    node.column,
                    lines,
                ))
                continue
            missing = [tok for tok in raw_val.split() if tok != "dynamic" and tok not in all_ids]
            if missing:
                issues.append(_make_issue(
                    "aria-reference-exists",
                    f"ARIA attribute {attr_name} on <{node.tag}> references missing id(s): {', '.join(missing)}.",
                    file_path,
                    node.line,
                    node.column,
                    lines,
                ))
    return issues


def check_skip_link(root: HtmlNode, file_path: str, lines: list[str]) -> list[Issue]:
    nodes = root.walk()
    main_idx = next(
        (idx for idx, n in enumerate(nodes) if n.tag == "main" or (n.attr("role") or "").strip().lower() == "main"),
        None,
    )
    if main_idx is None:
        return []
    before_main = nodes[:main_idx]
    has_nav_before_main = any(
        n.tag == "nav" or (n.attr("role") or "").strip().lower() == "navigation"
        for n in before_main
    )
    if not has_nav_before_main:
        return []
    all_ids = {(n.attr("id") or "").strip() for n in nodes if (n.attr("id") or "").strip()}
    for n in before_main:
        if n.tag == "a":
            href = (n.attr("href") or "").strip()
            if href.startswith("#") and len(href) > 1 and href[1:] in all_ids:
                return []
    nav_node = next(
        n for n in before_main if n.tag == "nav" or (n.attr("role") or "").strip().lower() == "navigation"
    )
    return [_make_issue(
        "skip-link",
        "Document has <nav> before <main> without a valid skip link targeting an element id.",
        file_path,
        nav_node.line,
        nav_node.column,
        lines,
    )]


def check_tabindex_positive(root: HtmlNode, file_path: str, lines: list[str]) -> list[Issue]:
    issues: list[Issue] = []
    for node in root.walk():
        if not node.has_attr("tabindex"):
            continue
        raw = (node.attr("tabindex") or "").strip()
        try:
            val = int(raw)
        except ValueError:
            continue
        if val > 0:
            issues.append(_make_issue(
                "tabindex-positive",
                f"Element <{node.tag}> uses positive tabindex='{val}', disrupting keyboard focus order.",
                file_path,
                node.line,
                node.column,
                lines,
            ))
    return issues


def _collect_stylesheet_sources(root: HtmlNode, file_path: str = "") -> list[tuple[HtmlNode, dict[str, dict[str, str]]]]:
    """Collect parsed CSS rules per <style> or local <link rel='stylesheet'> node."""
    sources: list[tuple[HtmlNode, dict[str, dict[str, str]]]] = []
    base_dir = Path(file_path).parent if file_path else None
    visited: set[Path] = set()
    for node in root.walk():
        if node.tag == "style":
            css_text = " ".join(node.text_parts)
            if base_dir is not None:
                css_text = expand_css_imports(css_text, base_dir, visited=visited)
            parsed = parse_stylesheet_rules(css_text)
            if parsed:
                sources.append((node, parsed))
        elif node.tag == "link" and base_dir is not None:
            rel_tokens = (node.attr("rel") or "").strip().lower().split()
            href = (node.attr("href") or "").strip()
            if "stylesheet" in rel_tokens and href:
                css_text = load_stylesheet_file(href, base_dir, visited=visited)
                if css_text:
                    parsed = parse_stylesheet_rules(css_text)
                    if parsed:
                        sources.append((node, parsed))
    return sources


def _collect_stylesheet_rules(root: HtmlNode, file_path: str = "") -> dict[str, dict[str, str]]:
    merged: dict[str, dict[str, str]] = {}
    for _, parsed in _collect_stylesheet_sources(root, file_path):
        for sel, decls in parsed.items():
            merged.setdefault(sel, {}).update(decls)
    return merged


_ATTR_SEL_RE = re.compile(
    r"""\[([a-zA-Z0-9_:-]+)(?:\s*(~|\||\^|\$|\*)?=\s*(?:"([^"]*)"|'([^']*)'|([^\]]*?))(?:\s+([iIsS]))?)?\s*\]"""
)
_STATIC_PSEUDO_CLASSES = frozenset({
    "root", "disabled", "enabled", "checked", "empty",
    "first-child", "last-child", "only-child",
    "first-of-type", "last-of-type", "only-of-type",
})
_FUNC_PSEUDO_RE = re.compile(r"^:(not|is|where|nth-child|nth-last-child|nth-of-type|nth-last-of-type|has)\(", re.IGNORECASE)
_SIMPLE_PSEUDO_RE = re.compile(r"^:([a-zA-Z0-9_-]+)")
_NTH_EXPR_RE = re.compile(r"^(?:([+-]?\d*)n)?\s*([+-]?\s*\d+)?$", re.IGNORECASE)


def _split_selector_list_commas(text: str) -> list[str]:
    """Split a selector argument list (e.g. inside :is()/:not()) on top-level commas."""
    parts: list[str] = []
    paren_depth = 0
    bracket_depth = 0
    in_quote: str | None = None
    start = 0
    i = 0
    n = len(text)
    while i < n:
        ch = text[i]
        if in_quote is not None:
            if ch == "\\" and i + 1 < n:
                i += 2
                continue
            if ch == in_quote:
                in_quote = None
        else:
            if ch in ("'", '"'):
                in_quote = ch
            elif ch == "(":
                paren_depth += 1
            elif ch == ")":
                paren_depth = max(0, paren_depth - 1)
            elif ch == "[":
                bracket_depth += 1
            elif ch == "]":
                bracket_depth = max(0, bracket_depth - 1)
            elif ch == "," and paren_depth == 0 and bracket_depth == 0:
                part = text[start:i].strip()
                if part:
                    parts.append(part)
                start = i + 1
        i += 1
    tail = text[start:].strip()
    if tail:
        parts.append(tail)
    return parts


def _read_selector_paren(text: str, open_idx: int) -> int:
    depth = 0
    bracket_depth = 0
    in_quote: str | None = None
    i = open_idx
    n = len(text)
    while i < n:
        ch = text[i]
        if in_quote is not None:
            if ch == "\\" and i + 1 < n:
                i += 2
                continue
            if ch == in_quote:
                in_quote = None
        else:
            if ch in ("'", '"'):
                in_quote = ch
            elif ch == "[":
                bracket_depth += 1
            elif ch == "]":
                bracket_depth = max(0, bracket_depth - 1)
            elif bracket_depth == 0:
                if ch == "(":
                    depth += 1
                elif ch == ")":
                    depth -= 1
                    if depth == 0:
                        return i
        i += 1
    return -1


def _matches_attr_selector(node: HtmlNode, attr_m: re.Match[str]) -> bool:
    attr_name = attr_m.group(1).lower()
    if not node.has_attr(attr_name):
        return False
    raw_expected = (
        attr_m.group(3)
        if attr_m.group(3) is not None
        else (attr_m.group(4) if attr_m.group(4) is not None else attr_m.group(5))
    )
    if raw_expected is None:
        return True
    op = attr_m.group(2) or "="
    flag = (attr_m.group(6) or "").lower()
    raw_actual = node.attr(attr_name) or ""
    if flag == "s":
        actual = raw_actual.strip()
        expected = raw_expected.strip()
    else:
        actual = raw_actual.strip().lower()
        expected = raw_expected.strip().lower()

    if op == "=":
        return actual == expected
    if op == "~":
        return bool(expected) and expected in actual.split()
    if op == "|":
        return actual == expected or actual.startswith(expected + "-")
    if op == "^":
        return bool(expected) and actual.startswith(expected)
    if op == "$":
        return bool(expected) and actual.endswith(expected)
    if op == "*":
        return bool(expected) and expected in actual
    return False


def _element_siblings(node: HtmlNode) -> list[HtmlNode]:
    if node.parent is None:
        return []
    return [c for c in node.parent.children if not c.tag.startswith("#")]


def _matches_nth_expr(pos: int, expr: str) -> bool:
    cleaned = expr.strip().lower()
    if cleaned == "odd":
        return pos % 2 == 1
    if cleaned == "even":
        return pos % 2 == 0
    if re.fullmatch(r"[+-]?\d+", cleaned):
        return pos == int(cleaned)
    m = _NTH_EXPR_RE.match(cleaned)
    if not m or (not m.group(1) and "n" not in cleaned):
        return False
    a_raw = m.group(1)
    if "n" in cleaned:
        if a_raw in (None, "", "+"):
            step = 1
        elif a_raw == "-":
            step = -1
        else:
            step = int(a_raw)
    else:
        step = 0
    b_raw = (m.group(2) or "").replace(" ", "")
    offset = int(b_raw) if b_raw else 0
    if step == 0:
        return pos == offset
    diff = pos - offset
    if diff == 0:
        return True
    return diff % step == 0 and (diff // step) >= 0


def _matches_nth_pseudo(node: HtmlNode, pseudo_name: str, expr: str) -> bool:
    if node.parent is None or node.parent.tag.startswith("#"):
        return False
    siblings = _element_siblings(node)
    if pseudo_name in {"nth-of-type", "nth-last-of-type"}:
        siblings = [s for s in siblings if s.tag == node.tag]
    try:
        idx = siblings.index(node)
    except ValueError:
        return False
    pos = (len(siblings) - idx) if pseudo_name in {"nth-last-child", "nth-last-of-type"} else (idx + 1)
    return _matches_nth_expr(pos, expr)


def _matches_simple_pseudo(node: HtmlNode, pseudo: str) -> bool | None:
    p = pseudo.lower()
    if p == "root":
        return node.tag == "html"
    if p == "disabled":
        return node.tag in {"button", "input", "select", "textarea", "option", "optgroup", "fieldset"} and node.has_attr("disabled")
    if p == "enabled":
        return node.tag in {"button", "input", "select", "textarea", "option", "optgroup", "fieldset"} and not node.has_attr("disabled")
    if p == "checked":
        return node.tag in {"input", "option"} and (node.has_attr("checked") or node.has_attr("selected"))
    if p == "empty":
        return not node.children and not node.text_parts
    if p in {"first-child", "last-child", "only-child", "first-of-type", "last-of-type", "only-of-type"}:
        if node.parent is None or node.parent.tag.startswith("#"):
            return False
        siblings = _element_siblings(node)
        if p.endswith("-of-type"):
            siblings = [s for s in siblings if s.tag == node.tag]
        if not siblings:
            return False
        if p.startswith("first-"):
            return siblings[0] is node
        if p.startswith("last-"):
            return siblings[-1] is node
        return len(siblings) == 1 and siblings[0] is node
    return None


def _parse_selector_chain(selector: str) -> tuple[list[str], list[str]] | None:
    tokens = _tokenize_complex_selector(selector)
    if not tokens:
        return None
    compounds: list[str] = []
    combinators: list[str] = []
    expect_comb = False
    for tok in tokens:
        if tok in {">", "+", "~"}:
            if not expect_comb:
                return None
            combinators.append(tok)
            expect_comb = False
        else:
            if expect_comb:
                combinators.append(" ")
            compounds.append(tok)
            expect_comb = True
    if len(compounds) != len(combinators) + 1:
        return None
    return compounds, combinators


def _matches_has_branch(anchor: HtmlNode, branch: str) -> bool:
    stripped = branch.strip()
    if not stripped:
        return False
    lead_comb = " "
    if stripped[0] in {">", "+", "~"}:
        lead_comb = stripped[0]
        stripped = stripped[1:].strip()
    parsed = _parse_selector_chain(stripped)
    if parsed is None:
        return False
    compounds, combinators = parsed

    def _candidates(curr: HtmlNode, comb: str) -> list[HtmlNode]:
        if comb == ">":
            return [c for c in curr.children if not c.tag.startswith("#")]
        if comb == " ":
            return [d for d in curr.walk() if d is not curr and not d.tag.startswith("#")]
        siblings = _element_siblings(curr)
        try:
            pos = siblings.index(curr)
        except ValueError:
            return []
        if comb == "+":
            return [siblings[pos + 1]] if pos + 1 < len(siblings) else []
        if comb == "~":
            return siblings[pos + 1 :]
        return []

    def _match_forward(curr: HtmlNode, comb: str, idx: int) -> bool:
        for cand in _candidates(curr, comb):
            if _matches_compound_selector(cand, compounds[idx]) is not None:
                if idx == len(compounds) - 1:
                    return True
                if _match_forward(cand, combinators[idx], idx + 1):
                    return True
        return False

    return _match_forward(anchor, lead_comb, 0)


def _matches_compound_selector(node: HtmlNode, compound: str) -> tuple[int, int, int] | None:
    """Match a single compound CSS selector (tag#id.cls[attr=val]:pseudo) and return specificity."""
    if not compound or node.tag.startswith("#"):
        return None
    rest = compound.strip()
    id_count = 0
    class_attr_count = 0
    tag_count = 0

    tag_m = re.match(r"^(\*|[a-zA-Z][a-zA-Z0-9-]*)", rest)
    if tag_m:
        sel_tag = tag_m.group(1).lower()
        if sel_tag != "*":
            if node.tag != sel_tag:
                return None
            tag_count += 1
        rest = rest[tag_m.end():]

    node_id = (node.attr("id") or "").strip().lower()
    node_classes = {c.lower() for c in (node.attr("class") or "").split()}

    while rest:
        if rest[0] == "#":
            m = re.match(r"^#([a-zA-Z0-9_-]+)", rest)
            if not m or node_id != m.group(1).lower():
                return None
            id_count += 1
            rest = rest[m.end():]
        elif rest[0] == ".":
            m = re.match(r"^\.([a-zA-Z0-9_-]+)", rest)
            if not m or m.group(1).lower() not in node_classes:
                return None
            class_attr_count += 1
            rest = rest[m.end():]
        elif rest[0] == "[":
            attr_m = _ATTR_SEL_RE.match(rest)
            if not attr_m or not _matches_attr_selector(node, attr_m):
                return None
            class_attr_count += 1
            rest = rest[attr_m.end():]
        elif rest[0] == ":":
            if rest.startswith("::"):
                return None
            func_m = _FUNC_PSEUDO_RE.match(rest)
            if func_m:
                pseudo_name = func_m.group(1).lower()
                open_paren = func_m.end() - 1
                close_paren = _read_selector_paren(rest, open_paren)
                if close_paren == -1:
                    return None
                inner = rest[open_paren + 1 : close_paren].strip()
                if pseudo_name in {"nth-child", "nth-last-child", "nth-of-type", "nth-last-of-type"}:
                    if not _matches_nth_pseudo(node, pseudo_name, inner):
                        return None
                    class_attr_count += 1
                    rest = rest[close_paren + 1 :]
                    continue
                branches = _split_selector_list_commas(inner)
                if not branches:
                    return None
                if pseudo_name == "has":
                    has_specs = []
                    for br in branches:
                        if _matches_has_branch(node, br):
                            sp = _estimate_selector_specificity(br.lstrip(">+~ "))
                            if sp is not None:
                                has_specs.append(sp)
                    if not has_specs:
                        return None
                    max_sp = max(has_specs)
                    id_count += max_sp[0]
                    class_attr_count += max_sp[1]
                    tag_count += max_sp[2]
                    rest = rest[close_paren + 1 :]
                    continue
                branch_specs = [_match_selector_specificity(node, br) for br in branches]
                if pseudo_name == "not":
                    if any(sp is not None for sp in branch_specs):
                        return None
                    # Dynamic/unknown inner pseudo-classes (e.g. :not(:focus-visible)) should not match static styles
                    if any(":" in br and not any(f":{p}" in br.lower() for p in _STATIC_PSEUDO_CLASSES) and not _FUNC_PSEUDO_RE.search(br) for br in branches):
                        return None
                    # Compute specificity from inner branches (max specificity)
                    all_specs = []
                    for br in branches:
                        sp = _estimate_selector_specificity(br)
                        if sp is None:
                            return None
                        all_specs.append(sp)
                    max_sp = max(all_specs)
                    id_count += max_sp[0]
                    class_attr_count += max_sp[1]
                    tag_count += max_sp[2]
                elif pseudo_name == "is":
                    matched_specs = [sp for sp in branch_specs if sp is not None]
                    if not matched_specs:
                        return None
                    max_sp = max(matched_specs)
                    id_count += max_sp[0]
                    class_attr_count += max_sp[1]
                    tag_count += max_sp[2]
                else:  # :where(...) has zero specificity
                    if not any(sp is not None for sp in branch_specs):
                        return None
                rest = rest[close_paren + 1 :]
                continue

            simple_m = _SIMPLE_PSEUDO_RE.match(rest)
            if not simple_m:
                return None
            matched_pseudo = _matches_simple_pseudo(node, simple_m.group(1))
            if matched_pseudo is not True:
                return None
            class_attr_count += 1
            rest = rest[simple_m.end():]
        else:
            return None

    return (id_count, class_attr_count, tag_count)


def _estimate_selector_specificity(selector: str) -> tuple[int, int, int] | None:
    """Estimate specificity of a selector even when it does not match the current node."""
    tokens = _tokenize_complex_selector(selector)
    if not tokens:
        return None
    total = [0, 0, 0]
    for tok in tokens:
        if tok in {">", "+", "~"}:
            continue
        rest = tok
        tag_m = re.match(r"^(\*|[a-zA-Z][a-zA-Z0-9-]*)", rest)
        if tag_m:
            if tag_m.group(1) != "*":
                total[2] += 1
            rest = rest[tag_m.end():]
        while rest:
            if rest[0] == "#":
                m = re.match(r"^#([a-zA-Z0-9_-]+)", rest)
                if not m:
                    return None
                total[0] += 1
                rest = rest[m.end():]
            elif rest[0] == ".":
                m = re.match(r"^\.([a-zA-Z0-9_-]+)", rest)
                if not m:
                    return None
                total[1] += 1
                rest = rest[m.end():]
            elif rest[0] == "[":
                attr_m = _ATTR_SEL_RE.match(rest)
                if not attr_m:
                    return None
                total[1] += 1
                rest = rest[attr_m.end():]
            elif rest[0] == ":":
                func_m = _FUNC_PSEUDO_RE.match(rest)
                if func_m:
                    close_paren = _read_selector_paren(rest, func_m.end() - 1)
                    if close_paren == -1:
                        return None
                    pseudo_l = func_m.group(1).lower()
                    if pseudo_l in {"nth-child", "nth-last-child", "nth-of-type", "nth-last-of-type"}:
                        total[1] += 1
                    elif pseudo_l != "where":
                        inner = rest[func_m.end() : close_paren]
                        sub_specs = [
                            _estimate_selector_specificity(b.lstrip(">+~ ") if pseudo_l == "has" else b)
                            for b in _split_selector_list_commas(inner)
                        ]
                        valid = [s for s in sub_specs if s is not None]
                        if valid:
                            mx = max(valid)
                            total[0] += mx[0]
                            total[1] += mx[1]
                            total[2] += mx[2]
                    rest = rest[close_paren + 1 :]
                    continue
                simple_m = _SIMPLE_PSEUDO_RE.match(rest)
                if not simple_m:
                    return None
                if simple_m.group(1).lower() not in _STATIC_PSEUDO_CLASSES:
                    return None
                total[1] += 1
                rest = rest[simple_m.end():]
            else:
                return None
    return (total[0], total[1], total[2])


def _tokenize_complex_selector(selector: str) -> list[str]:
    """Split a complex selector outside [...] and (...) on '>' and whitespace."""
    tokens: list[str] = []
    bracket_depth = 0
    paren_depth = 0
    in_quote: str | None = None
    buf: list[str] = []
    i = 0
    n = len(selector)
    while i < n:
        ch = selector[i]
        if in_quote is not None:
            buf.append(ch)
            if ch == "\\" and i + 1 < n:
                i += 1
                buf.append(selector[i])
            elif ch == in_quote:
                in_quote = None
        else:
            if ch in ("'", '"'):
                in_quote = ch
                buf.append(ch)
            elif ch == "[":
                bracket_depth += 1
                buf.append(ch)
            elif ch == "]":
                bracket_depth = max(0, bracket_depth - 1)
                buf.append(ch)
            elif ch == "(":
                paren_depth += 1
                buf.append(ch)
            elif ch == ")":
                paren_depth = max(0, paren_depth - 1)
                buf.append(ch)
            elif bracket_depth == 0 and paren_depth == 0 and ch in (">", "+", "~"):
                if buf:
                    tokens.append("".join(buf))
                    buf = []
                tokens.append(ch)
            elif bracket_depth == 0 and paren_depth == 0 and ch.isspace():
                if buf:
                    tokens.append("".join(buf))
                    buf = []
            else:
                buf.append(ch)
        i += 1
    if buf:
        tokens.append("".join(buf))
    return tokens


def _match_selector_specificity(node: HtmlNode, selector: str) -> tuple[int, int, int] | None:
    """Match a simple, compound, child (>), sibling (+/~), or descendant CSS selector against node."""
    tokens = _tokenize_complex_selector(selector)
    if not tokens:
        return None

    compounds: list[str] = []
    combinators: list[str] = []
    expect_comb = False
    for tok in tokens:
        if tok in {">", "+", "~"}:
            if not expect_comb:
                return None
            combinators.append(tok)
            expect_comb = False
        else:
            if expect_comb:
                combinators.append(" ")
            compounds.append(tok)
            expect_comb = True

    if len(compounds) != len(combinators) + 1:
        return None

    def _match_chain(curr: HtmlNode, idx: int) -> tuple[int, int, int] | None:
        spec = _matches_compound_selector(curr, compounds[idx])
        if spec is None:
            return None
        if idx == 0:
            return spec
        comb = combinators[idx - 1]
        if comb == ">":
            parent = curr.parent
            if parent is None:
                return None
            prev_spec = _match_chain(parent, idx - 1)
            if prev_spec is None:
                return None
            return (spec[0] + prev_spec[0], spec[1] + prev_spec[1], spec[2] + prev_spec[2])
        if comb == " ":
            anc = curr.parent
            while anc is not None:
                prev_spec = _match_chain(anc, idx - 1)
                if prev_spec is not None:
                    return (spec[0] + prev_spec[0], spec[1] + prev_spec[1], spec[2] + prev_spec[2])
                anc = anc.parent
            return None
        siblings = _element_siblings(curr)
        try:
            pos = siblings.index(curr)
        except ValueError:
            return None
        if comb == "+":
            if pos == 0:
                return None
            prev_spec = _match_chain(siblings[pos - 1], idx - 1)
            if prev_spec is None:
                return None
            return (spec[0] + prev_spec[0], spec[1] + prev_spec[1], spec[2] + prev_spec[2])
        if comb == "~":
            for sib_idx in range(pos - 1, -1, -1):
                prev_spec = _match_chain(siblings[sib_idx], idx - 1)
                if prev_spec is not None:
                    return (spec[0] + prev_spec[0], spec[1] + prev_spec[1], spec[2] + prev_spec[2])
            return None
        return None

    return _match_chain(node, len(compounds) - 1)


def _node_css_declarations(node: HtmlNode, sheet_rules: dict[str, dict[str, str]]) -> dict[str, str]:
    matched: list[tuple[tuple[int, int, int], int, dict[str, str]]] = []
    for order, (sel, rule_decls) in enumerate(sheet_rules.items()):
        spec = _match_selector_specificity(node, sel)
        if spec is not None:
            matched.append((spec, order, rule_decls))
    matched.sort(key=lambda item: (item[0], item[1]))

    normal_decls: dict[str, str] = {}
    important_decls: dict[str, str] = {}
    for _, _, rule_decls in matched:
        for prop, val in rule_decls.items():
            if is_important_value(val):
                important_decls.pop(prop, None)
                important_decls[prop] = strip_important(val)
            else:
                normal_decls.pop(prop, None)
                normal_decls[prop] = val

    inline = node.attr("style")
    if inline:
        for prop, val in parse_declarations(inline).items():
            if is_important_value(val):
                important_decls.pop(prop, None)
                important_decls[prop] = strip_important(val)
            else:
                normal_decls.pop(prop, None)
                normal_decls[prop] = val

    merged = dict(normal_decls)
    for prop, val in important_decls.items():
        merged.pop(prop, None)
        merged[prop] = val
    return merged


def _extract_font_props(decls: dict[str, str]) -> tuple[str | None, str | None]:
    """Return (font_size, font_weight) respecting CSS cascade order across font and longhands."""
    size_val: str | None = None
    weight_val: str | None = None
    for prop, val in decls.items():
        if prop == "font":
            sh_weight, sh_size = parse_font_shorthand(val)
            if sh_size is not None:
                size_val = sh_size
                weight_val = sh_weight or "normal"
        elif prop == "font-size":
            size_val = val
        elif prop == "font-weight":
            weight_val = val
    return size_val, weight_val


def _resolve_root_font_px(root: HtmlNode, sheet_rules: dict[str, dict[str, str]], root_vars: dict[str, str]) -> float:
    html_node = next((n for n in root.walk() if n.tag == "html"), None)
    if html_node is not None:
        raw_decls = _node_css_declarations(html_node, sheet_rules)
        decls = resolve_declarations_vars(raw_decls, root_vars)
        size_val, _ = _extract_font_props(decls)
        if size_val:
            px = parse_font_size_px(size_val, rem_px=16.0, em_px=16.0)
            if px is not None and px > 0:
                return px
    for sel in (":root", "html"):
        raw = sheet_rules.get(sel)
        if raw:
            decls = resolve_declarations_vars(raw, root_vars)
            size_val, _ = _extract_font_props(decls)
            if size_val:
                px = parse_font_size_px(size_val, rem_px=16.0, em_px=16.0)
                if px is not None and px > 0:
                    return px
    return 16.0


def _resolve_node_font_px(
    decls: dict[str, str],
    parent_font_px: float,
    root_font_px: float,
) -> float:
    size_val, _ = _extract_font_props(decls)
    if size_val:
        px = parse_font_size_px(size_val, rem_px=root_font_px, em_px=parent_font_px)
        if px is not None and px > 0:
            return px
    return parent_font_px


def _walk_nodes_with_context(
    root: HtmlNode,
    sheet_rules: dict[str, dict[str, str]],
) -> list[tuple[HtmlNode, dict[str, str], dict[str, str], float, float]]:
    """Walk DOM tree collecting declarations, CSS vars, root font px, and computed node font px."""
    results: list[tuple[HtmlNode, dict[str, str], dict[str, str], float, float]] = []
    root_vars = collect_root_variables(sheet_rules)
    root_font_px = _resolve_root_font_px(root, sheet_rules, root_vars)

    def _visit(node: HtmlNode, inherited_vars: dict[str, str], parent_font_px: float) -> None:
        raw_decls = _node_css_declarations(node, sheet_rules)
        local_vars = extract_css_variables(raw_decls)
        node_vars = {**inherited_vars, **local_vars} if local_vars else inherited_vars
        resolved_decls = resolve_declarations_vars(raw_decls, node_vars)
        node_font_px = _resolve_node_font_px(resolved_decls, parent_font_px, root_font_px)
        results.append((node, resolved_decls, node_vars, root_font_px, node_font_px))
        for child in node.children:
            _visit(child, node_vars, node_font_px)

    _visit(root, root_vars, root_font_px)
    return results


def _walk_nodes_with_decls(
    root: HtmlNode,
    sheet_rules: dict[str, dict[str, str]],
) -> list[tuple[HtmlNode, dict[str, str], dict[str, str]]]:
    """Walk DOM tree collecting resolved declarations and inherited CSS variables per node."""
    return [
        (node, resolved_decls, node_vars)
        for node, resolved_decls, node_vars, _, _ in _walk_nodes_with_context(root, sheet_rules)
    ]


def _resolve_bg_from_decls(
    decls: dict[str, str],
    inherited_bg: RGBA,
    current_color: RGBA,
) -> tuple[RGBA, bool]:
    """Resolve effective background RGBA across background-color, background-image, and background shorthand."""
    bg_color: RGBA | None = None
    bg_image: RGBA | None = None
    explicit = False

    for prop, val in decls.items():
        if prop not in {"background-color", "background-image", "background"}:
            continue
        b_clean = _clean_css_val(val)
        if prop == "background-image":
            if b_clean in {"none", "initial", "unset", "inherit"}:
                bg_image = None
            else:
                parsed_img = parse_background_color(val, current_color=current_color)
                if parsed_img is not None and parsed_img.a > 0.0:
                    bg_image = parsed_img
                    explicit = True
            continue
        if b_clean == "inherit":
            bg_color = inherited_bg
            if prop == "background":
                bg_image = None
            explicit = True
            continue
        if prop == "background" and b_clean in {"none", "transparent"}:
            bg_color = None
            bg_image = None
            continue
        parsed_bg = (
            parse_color(val, current_color=current_color)
            if prop == "background-color"
            else parse_background_color(val, current_color=current_color)
        )
        if parsed_bg is None:
            if prop == "background":
                bg_image = None
            continue
        if parsed_bg.a <= 0.0:
            bg_color = None
            if prop == "background":
                bg_image = None
        else:
            bg_color = parsed_bg
            if prop == "background":
                bg_image = None
            explicit = True

    bg = inherited_bg
    if bg_color is not None and bg_color.a > 0.0:
        bg = composite_over(bg_color, bg) if bg_color.a < 1.0 else bg_color
    if bg_image is not None and bg_image.a > 0.0:
        bg = composite_over(bg_image, bg) if bg_image.a < 1.0 else bg_image
    return bg, explicit


def _resolve_node_fg_bg(
    decls: dict[str, str],
    inherited_fg: RGBA,
    inherited_bg: RGBA,
    has_explicit_color: bool,
) -> tuple[RGBA, RGBA, bool]:
    """Resolve effective foreground and background RGBA colors for a node in CSS cascade order."""
    fg = inherited_fg
    explicit = has_explicit_color

    if "color" in decls:
        c_clean = _clean_css_val(decls["color"])
        if c_clean == "inherit":
            fg = inherited_fg
            explicit = True
        elif c_clean == "initial":
            fg = BLACK
            explicit = True
        else:
            parsed_fg = parse_color(decls["color"], current_color=inherited_fg)
            if parsed_fg is not None:
                fg = parsed_fg
                explicit = True

    bg, bg_explicit = _resolve_bg_from_decls(decls, inherited_bg, fg)
    return fg, bg, (explicit or bg_explicit)


def check_color_contrast(root: HtmlNode, file_path: str, lines: list[str]) -> list[Issue]:
    sheet_rules = _collect_stylesheet_rules(root, file_path)
    root_vars = collect_root_variables(sheet_rules)
    root_font_px = _resolve_root_font_px(root, sheet_rules, root_vars)
    issues: list[Issue] = []

    def visit(
        node: HtmlNode,
        inherited_fg: RGBA,
        inherited_bg: RGBA,
        inherited_font: dict[str, str],
        has_explicit_color: bool,
        inherited_vars: dict[str, str],
        inherited_opacity: float,
        parent_font_px: float,
        inherited_visible: bool = True,
        inherited_disabled: bool = False,
    ) -> None:
        if node.tag in {"head", "script", "style", "noscript", "template", "svg"} or _is_hidden_node(node):
            return

        aria_disabled_val = (node.attr("aria-disabled") or "").strip().lower()
        is_self_disabled = node.has_attr("disabled") or aria_disabled_val == "true"
        is_disabled = inherited_disabled or is_self_disabled
        child_disabled = inherited_disabled or aria_disabled_val == "true" or (
            node.tag == "fieldset" and node.has_attr("disabled")
        )

        raw_decls = _node_css_declarations(node, sheet_rules)
        local_vars = extract_css_variables(raw_decls)
        node_vars = {**inherited_vars, **local_vars} if local_vars else inherited_vars
        decls = resolve_declarations_vars(raw_decls, node_vars)
        if _clean_css_val(decls.get("display", "")) == "none":
            return

        visible = inherited_visible
        if "visibility" in decls:
            vis_val = _clean_css_val(decls["visibility"])
            if vis_val in {"hidden", "collapse"}:
                visible = False
            elif vis_val == "visible":
                visible = True

        fg, bg, explicit = _resolve_node_fg_bg(decls, inherited_fg, inherited_bg, has_explicit_color)
        opacity = inherited_opacity
        node_font_px = _resolve_node_font_px(decls, parent_font_px, root_font_px)

        if "opacity" in decls:
            parsed_opacity = parse_opacity(decls["opacity"])
            if parsed_opacity is not None:
                opacity = inherited_opacity * parsed_opacity
                if 0.0 < opacity < 1.0:
                    explicit = True

        if opacity <= 0.0:
            return

        merged_font = dict(inherited_font)
        sh_size, sh_weight = _extract_font_props(decls)
        if sh_size:
            merged_font["font-size"] = sh_size
        if sh_weight:
            merged_font["font-weight"] = sh_weight
        if "font-size" in merged_font and (
            sh_size is not None or merged_font["font-size"] != f"{node_font_px:g}px"
        ):
            if parse_font_size_px(merged_font["font-size"], rem_px=root_font_px, em_px=parent_font_px) is not None:
                merged_font["font-size"] = f"{node_font_px:g}px"

        if visible and explicit and not is_disabled and node.text_parts and not node.tag.startswith("#"):
            effective_fg = RGBA(fg.r, fg.g, fg.b, fg.a * opacity) if opacity < 1.0 else fg
            large = is_large_text(node.tag, merged_font, rem_px=root_font_px, em_px=node_font_px)
            ratio = contrast_ratio(effective_fg, bg)
            if not meets_wcag_aa(ratio, large_text=large):
                required = 3.0 if large else 4.5
                issues.append(_make_issue(
                    "color-contrast",
                    f"Insufficient color contrast {ratio:.2f}:1 on <{node.tag}> (WCAG AA requires >= {required:.1f}:1).",
                    file_path,
                    node.line,
                    node.column,
                    lines,
                ))

        for child in node.children:
            next_disabled = False if (node.tag == "fieldset" and child.tag == "legend") else child_disabled
            visit(child, fg, bg, merged_font, explicit, node_vars, opacity, node_font_px, visible, next_disabled)

    visit(root, BLACK, WHITE, {}, False, root_vars, 1.0, root_font_px, True)
    return issues


_INTERACTIVE_ROLES = frozenset({
    "button", "link", "checkbox", "radio", "switch", "tab", "menuitem",
})


def _is_interactive_target(node: HtmlNode) -> bool:
    if node.tag == "button":
        return True
    if node.tag == "a" and node.has_attr("href"):
        return True
    if node.tag == "input":
        input_type = (node.attr("type") or "text").strip().lower()
        return input_type != "hidden"
    if node.tag in {"select", "textarea", "summary"}:
        return True
    raw_role = (node.attr("role") or "").strip().lower()
    if raw_role and raw_role.split()[0] in _INTERACTIVE_ROLES:
        return True
    return False


def _is_visually_hidden_style(node: HtmlNode, decls: dict[str, str], eff_w: float | None, eff_h: float | None) -> bool:
    cls_tokens = set((node.attr("class") or "").lower().split())
    if cls_tokens & {"sr-only", "visually-hidden", "screen-reader-text"}:
        return True
    if eff_w is not None and eff_h is not None and eff_w <= 1.0 and eff_h <= 1.0:
        overflow = (decls.get("overflow") or "").strip().lower()
        if overflow == "hidden" or "clip" in decls or "clip-path" in decls:
            return True
    return False


def check_target_size(root: HtmlNode, file_path: str, lines: list[str]) -> list[Issue]:
    sheet_rules = _collect_stylesheet_rules(root, file_path)
    issues: list[Issue] = []
    hidden_subtrees: set[int] = set()

    for node, decls, _, root_font_px, node_font_px in _walk_nodes_with_context(root, sheet_rules):
        if (node.parent is not None and id(node.parent) in hidden_subtrees) or _clean_css_val(decls.get("display", "")) == "none":
            hidden_subtrees.add(id(node))
            continue
        if _clean_css_val(decls.get("visibility", "")) in {"hidden", "collapse"}:
            continue
        if _is_hidden_node(node) or not _is_interactive_target(node):
            continue
        raw_w: float | None = None
        raw_h: float | None = None
        min_w: float | None = None
        min_h: float | None = None
        for prop, val in decls.items():
            if prop in {"width", "inline-size"}:
                raw_w = parse_css_length_px(val, rem_px=root_font_px, em_px=node_font_px)
            elif prop in {"height", "block-size"}:
                raw_h = parse_css_length_px(val, rem_px=root_font_px, em_px=node_font_px)
            elif prop in {"min-width", "min-inline-size"}:
                min_w = parse_css_length_px(val, rem_px=root_font_px, em_px=node_font_px)
            elif prop in {"min-height", "min-block-size"}:
                min_h = parse_css_length_px(val, rem_px=root_font_px, em_px=node_font_px)
        if raw_w is None and raw_h is None:
            continue
        pad_t, pad_r, pad_b, pad_l = parse_padding_px(decls, rem_px=root_font_px, em_px=node_font_px)
        brd_t, brd_r, brd_b, brd_l = parse_border_width_px(decls, rem_px=root_font_px, em_px=node_font_px)
        box_sizing = (decls.get("box-sizing") or "").lower().replace("!important", "").strip()
        is_border_box = box_sizing == "border-box"

        extra_w = pad_l + pad_r + brd_l + brd_r
        extra_h = pad_t + pad_b + brd_t + brd_b

        eff_w = (raw_w if is_border_box else raw_w + extra_w) if raw_w is not None else None
        if eff_w is not None and min_w is not None:
            eff_min_w = min_w if is_border_box else min_w + extra_w
            eff_w = max(eff_w, eff_min_w)

        eff_h = (raw_h if is_border_box else raw_h + extra_h) if raw_h is not None else None
        if eff_h is not None and min_h is not None:
            eff_min_h = min_h if is_border_box else min_h + extra_h
            eff_h = max(eff_h, eff_min_h)

        if _is_visually_hidden_style(node, decls, eff_w, eff_h):
            continue

        too_narrow = eff_w is not None and eff_w < 24.0
        too_short = eff_h is not None and eff_h < 24.0
        if too_narrow or too_short:
            w_desc = f"{eff_w:.0f}px" if eff_w is not None else "auto"
            h_desc = f"{eff_h:.0f}px" if eff_h is not None else "auto"
            issues.append(_make_issue(
                "target-size",
                f"Interactive <{node.tag}> target size ({w_desc} x {h_desc}) is smaller than the WCAG 2.2 minimum of 24px x 24px.",
                file_path,
                node.line,
                node.column,
                lines,
            ))
    return issues


def _clean_css_val(val: str) -> str:
    return val.lower().replace("!important", "").strip()


def _suppresses_outline(decls: dict[str, str]) -> bool:
    if "outline" in decls:
        val = _clean_css_val(decls["outline"])
        first_tok = val.split()[0] if val.split() else ""
        if first_tok in {"none", "0", "0px"}:
            return True
    if "outline-style" in decls and _clean_css_val(decls["outline-style"]) == "none":
        return True
    if "outline-width" in decls:
        width_px = parse_css_length_px(decls["outline-width"])
        if width_px is not None and width_px == 0.0:
            return True
    return False


def _has_focus_replacement(decls: dict[str, str]) -> bool:
    if "box-shadow" in decls and _clean_css_val(decls["box-shadow"]) not in {"", "none", "0"}:
        return True
    for prop in ("border", "border-color", "border-width"):
        if prop in decls and _clean_css_val(decls[prop]) not in {"", "none", "0", "0px"}:
            return True
    for prop in ("background", "background-color"):
        if prop in decls and _clean_css_val(decls[prop]) not in {"", "none", "transparent"}:
            return True
    if "text-decoration" in decls and _clean_css_val(decls["text-decoration"]) not in {"", "none"}:
        return True
    return False


def _selector_base_fg(
    sel: str,
    merged_rules: dict[str, dict[str, str]],
    variables: dict[str, str],
) -> RGBA:
    base = sel.split(":", 1)[0].strip()
    for candidate in (sel, base, "body", ":root"):
        raw_decls = merged_rules.get(candidate)
        if not raw_decls:
            continue
        decls = resolve_declarations_vars(raw_decls, variables)
        if "color" in decls:
            parsed = parse_color(decls["color"])
            if parsed is not None:
                return parsed
    return BLACK


def _extract_outline_color(decls: dict[str, str], current_color: RGBA = BLACK) -> RGBA | None:
    if "outline-color" in decls:
        parsed = parse_color(decls["outline-color"], current_color=current_color)
        if parsed is not None:
            return parsed
    if "outline" in decls:
        cleaned = _clean_css_val(decls["outline"])
        for tok in split_css_tokens(cleaned):
            parsed = parse_color(tok, current_color=current_color)
            if parsed is not None and parsed.a > 0.0:
                return parsed
    return None


def _extract_focus_replacement_color(decls: dict[str, str], current_color: RGBA = BLACK) -> RGBA | None:
    if "box-shadow" in decls:
        last_color: RGBA | None = None
        for tok in split_css_tokens(_clean_css_val(decls["box-shadow"])):
            cleaned_tok = tok.strip(",")
            if not cleaned_tok:
                continue
            parsed = parse_color(cleaned_tok, current_color=current_color)
            if parsed is not None and parsed.a > 0.0:
                last_color = parsed
        if last_color is not None:
            return last_color
    for prop in ("border-color", "border"):
        if prop in decls:
            for tok in split_css_tokens(_clean_css_val(decls[prop])):
                parsed = parse_color(tok, current_color=current_color)
                if parsed is not None and parsed.a > 0.0:
                    return parsed
    return None


def _is_focus_selector(sel: str) -> bool:
    if ":not(:focus-visible)" in sel:
        return False
    return ":focus" in sel or ":focus-visible" in sel


def _selector_vars(
    sel: str,
    merged_rules: dict[str, dict[str, str]],
    root_vars: dict[str, str],
) -> dict[str, str]:
    base = sel.split(":", 1)[0].strip()
    base_decls = merged_rules.get(base)
    if not base_decls:
        return root_vars
    base_vars = extract_css_variables(base_decls)
    return {**root_vars, **base_vars} if base_vars else root_vars


def _selector_base_bg(
    sel: str,
    merged_rules: dict[str, dict[str, str]],
    variables: dict[str, str],
) -> RGBA:
    base = sel.split(":", 1)[0].strip()
    sel_fg = _selector_base_fg(sel, merged_rules, variables)
    for candidate in (base, "body", ":root"):
        raw_decls = merged_rules.get(candidate)
        if not raw_decls:
            continue
        decls = resolve_declarations_vars(raw_decls, variables)
        bg, explicit = _resolve_bg_from_decls(decls, WHITE, sel_fg)
        if explicit:
            return bg
    return WHITE


def check_focus_appearance(root: HtmlNode, file_path: str, lines: list[str]) -> list[Issue]:
    sources = _collect_stylesheet_sources(root, file_path)
    merged_rules: dict[str, dict[str, str]] = {}
    for _, rules_map in sources:
        for sel, decls in rules_map.items():
            merged_rules.setdefault(sel, {}).update(decls)
    root_vars = collect_root_variables(merged_rules)

    focus_visible_restores: dict[str, dict[str, str]] = {}
    for sel, raw_decls in merged_rules.items():
        if ":focus-visible" not in sel:
            continue
        sel_vars = _selector_vars(sel, merged_rules, root_vars)
        decls = resolve_declarations_vars(raw_decls, sel_vars)
        if not _suppresses_outline(decls) or _has_focus_replacement(decls):
            focus_visible_restores[sel] = decls

    issues: list[Issue] = []

    for source_node, rules_map in sources:
        for sel, raw_decls in rules_map.items():
            if not _is_focus_selector(sel):
                continue
            sel_vars = _selector_vars(sel, merged_rules, root_vars)
            decls = resolve_declarations_vars(raw_decls, sel_vars)
            if _suppresses_outline(decls) and not _has_focus_replacement(decls):
                if ":focus-visible" not in sel:
                    fv_sel = sel.replace(":focus", ":focus-visible")
                    if fv_sel in focus_visible_restores or "*:focus-visible" in focus_visible_restores or ":focus-visible" in focus_visible_restores:
                        continue
                issues.append(_make_issue(
                    "focus-appearance",
                    f"Selector '{sel}' removes focus outline without a visible replacement.",
                    file_path,
                    source_node.line,
                    source_node.column,
                    lines,
                ))
                continue

            sel_fg = _selector_base_fg(sel, merged_rules, sel_vars)
            indicator_color = (
                _extract_focus_replacement_color(decls, current_color=sel_fg)
                if _suppresses_outline(decls)
                else _extract_outline_color(decls, current_color=sel_fg)
            )
            if indicator_color is not None:
                bg = _selector_base_bg(sel, merged_rules, sel_vars)
                ratio = contrast_ratio(indicator_color, bg)
                if ratio < 3.0:
                    issues.append(_make_issue(
                        "focus-appearance",
                        f"Focus indicator contrast for '{sel}' is {ratio:.2f}:1 (WCAG 2.2 requires >= 3.0:1).",
                        file_path,
                        source_node.line,
                        source_node.column,
                        lines,
                    ))

    focus_prefixes = tuple(
        re.sub(r":focus(?:-visible)?\b", "", sel).strip()
        for sel in merged_rules
        if _is_focus_selector(sel)
    )
    for node, base_decls, node_vars in _walk_nodes_with_decls(root, merged_rules):
        if _is_hidden_node(node):
            continue
        is_focusable = _is_interactive_target(node)
        if not is_focusable and node.has_attr("tabindex"):
            try:
                is_focusable = int((node.attr("tabindex") or "").strip()) >= 0
            except ValueError:
                is_focusable = False
        if not is_focusable:
            continue

        inline = node.attr("style")
        if inline:
            inline_decls = resolve_declarations_vars(parse_declarations(inline), node_vars)
            if _suppresses_outline(inline_decls) and not _has_focus_replacement(inline_decls):
                issues.append(_make_issue(
                    "focus-appearance",
                    f"Inline style on <{node.tag}> suppresses focus outline without a visible replacement.",
                    file_path,
                    node.line,
                    node.column,
                    lines,
                ))
                continue

        if _suppresses_outline(base_decls) and not _has_focus_replacement(base_decls):
            has_focus_rule = any(
                prefix == "" or _match_selector_specificity(node, prefix) is not None
                for prefix in focus_prefixes
            )
            if not has_focus_rule:
                issues.append(_make_issue(
                    "focus-appearance",
                    f"Element <{node.tag}> suppresses focus outline without a :focus or :focus-visible replacement.",
                    file_path,
                    node.line,
                    node.column,
                    lines,
                ))

    return issues


_LANDMARK_ROLES = frozenset({
    "banner", "complementary", "contentinfo", "form", "main", "navigation", "region", "search",
})
_TOP_LEVEL_LANDMARKS = frozenset({"main", "banner", "contentinfo", "complementary"})
_SECTIONING_TAGS = frozenset({"article", "aside", "main", "nav", "section"})


def _is_hidden_subtree(node: HtmlNode) -> bool:
    curr: HtmlNode | None = node
    while curr is not None:
        if _is_hidden_node(curr):
            return True
        curr = curr.parent
    return False


def _build_id_map(root: HtmlNode) -> dict[str, HtmlNode]:
    id_map: dict[str, HtmlNode] = {}
    for node in root.walk():
        node_id = (node.attr("id") or "").strip()
        if node_id and node_id not in id_map:
            id_map[node_id] = node
    return id_map


def _landmark_label(node: HtmlNode, id_map: dict[str, HtmlNode]) -> str:
    aria_label = (node.attr("aria-label") or "").strip()
    if aria_label:
        return " ".join(aria_label.split())
    labelledby = (node.attr("aria-labelledby") or "").strip()
    if labelledby:
        if labelledby == "dynamic":
            return "dynamic"
        parts = [id_map[ref].full_text() for ref in labelledby.split() if ref in id_map]
        joined = " ".join(" ".join(parts).split())
        if joined:
            return joined
    title = (node.attr("title") or "").strip()
    if title:
        return " ".join(title.split())
    return ""


def _landmark_role(node: HtmlNode, id_map: dict[str, HtmlNode]) -> str | None:
    raw_role = (node.attr("role") or "").strip().lower()
    if raw_role:
        primary = raw_role.split()[0]
        if primary in _LANDMARK_ROLES:
            return primary
        return None

    if node.tag == "main":
        return "main"
    if node.tag == "nav":
        return "navigation"
    if node.tag == "aside":
        return "complementary"
    if node.tag == "search":
        return "search"
    if node.tag in ("header", "footer"):
        parent = node.parent
        while parent is not None:
            if parent.tag in _SECTIONING_TAGS:
                return None
            parent = parent.parent
        return "banner" if node.tag == "header" else "contentinfo"
    if node.tag in ("section", "form"):
        if _landmark_label(node, id_map):
            return "region" if node.tag == "section" else "form"
    return None


def check_landmark_nesting(root: HtmlNode, file_path: str, lines: list[str]) -> list[Issue]:
    id_map = _build_id_map(root)
    issues: list[Issue] = []

    def visit(node: HtmlNode, ancestor_landmarks: list[str]) -> None:
        if _is_hidden_node(node):
            return
        role = _landmark_role(node, id_map)
        if role is not None and ancestor_landmarks:
            outer = ancestor_landmarks[-1]
            if role in _TOP_LEVEL_LANDMARKS:
                issues.append(_make_issue(
                    "landmark-nesting",
                    f"Landmark '{role}' (<{node.tag}>) should not be nested inside '{outer}' landmark.",
                    file_path,
                    node.line,
                    node.column,
                    lines,
                ))
            elif role == "navigation" and "navigation" in ancestor_landmarks:
                issues.append(_make_issue(
                    "landmark-nesting",
                    f"Nested 'navigation' landmark (<{node.tag}>) inside another 'navigation' landmark.",
                    file_path,
                    node.line,
                    node.column,
                    lines,
                ))
        next_ancestors = ancestor_landmarks + [role] if role is not None else ancestor_landmarks
        for child in node.children:
            visit(child, next_ancestors)

    visit(root, [])
    return issues


def check_landmark_unique(root: HtmlNode, file_path: str, lines: list[str]) -> list[Issue]:
    id_map = _build_id_map(root)
    by_role: dict[str, list[tuple[HtmlNode, str]]] = {}

    for node in root.walk():
        if _is_hidden_subtree(node):
            continue
        role = _landmark_role(node, id_map)
        if role is None:
            continue
        label = _landmark_label(node, id_map)
        by_role.setdefault(role, []).append((node, label))

    issues: list[Issue] = []
    for role, entries in by_role.items():
        if len(entries) < 2:
            continue
        if role == "main":
            for node, _ in entries[1:]:
                issues.append(_make_issue(
                    "landmark-unique",
                    f"Document contains multiple 'main' landmarks (second <{node.tag}> found here); keep at most one visible main landmark.",
                    file_path,
                    node.line,
                    node.column,
                    lines,
                ))
            continue

        seen_labels: dict[str, int] = {}
        for node, label in entries:
            if not label:
                issues.append(_make_issue(
                    "landmark-unique",
                    f"Multiple '{role}' landmarks exist; add a unique aria-label or aria-labelledby to <{node.tag}>.",
                    file_path,
                    node.line,
                    node.column,
                    lines,
                ))
                continue
            if label == "dynamic":
                continue
            norm_label = label.casefold()
            if norm_label in seen_labels:
                issues.append(_make_issue(
                    "landmark-unique",
                    f"Duplicate label '{label}' across multiple '{role}' landmarks (first seen on line {seen_labels[norm_label]}).",
                    file_path,
                    node.line,
                    node.column,
                    lines,
                ))
            else:
                seen_labels[norm_label] = node.line

    return issues


def _is_hidden_by_html_attr(node: HtmlNode) -> bool:
    curr: HtmlNode | None = node
    while curr is not None:
        if curr.has_attr("hidden") or curr.has_attr("inert"):
            return True
        curr = curr.parent
    return False


def _is_keyboard_focusable(node: HtmlNode) -> bool:
    if _is_hidden_by_html_attr(node):
        return False
    if node.tag in {"button", "input", "select", "textarea"} and node.has_attr("disabled"):
        return False
    if node.has_attr("tabindex"):
        raw_tab = (node.attr("tabindex") or "").strip()
        try:
            return int(raw_tab) >= 0
        except ValueError:
            pass
    if node.tag in {"a", "area"} and node.has_attr("href"):
        return True
    if node.tag == "input":
        return (node.attr("type") or "text").strip().lower() != "hidden"
    return node.tag in {"button", "select", "textarea", "summary"}


def check_aria_hidden_focus(root: HtmlNode, file_path: str, lines: list[str]) -> list[Issue]:
    issues: list[Issue] = []

    def visit(node: HtmlNode, inside_aria_hidden: bool) -> None:
        if node.has_attr("hidden"):
            return
        self_aria_hidden = (node.attr("aria-hidden") or "").strip().lower() == "true"
        in_hidden_ctx = inside_aria_hidden or self_aria_hidden
        if in_hidden_ctx and _is_keyboard_focusable(node):
            issues.append(_make_issue(
                "aria-hidden-focus",
                f"Focusable <{node.tag}> is inside or uses aria-hidden='true', trapping keyboard focus silently.",
                file_path,
                node.line,
                node.column,
                lines,
            ))
        for child in node.children:
            visit(child, in_hidden_ctx)

    visit(root, False)
    return issues


def check_nested_interactive(root: HtmlNode, file_path: str, lines: list[str]) -> list[Issue]:
    issues: list[Issue] = []

    def visit(node: HtmlNode, interactive_ancestor: HtmlNode | None) -> None:
        if _is_hidden_node(node):
            return
        is_interactive = _is_interactive_target(node)
        if is_interactive and interactive_ancestor is not None:
            issues.append(_make_issue(
                "nested-interactive",
                f"Interactive <{node.tag}> must not be nested inside <{interactive_ancestor.tag}>.",
                file_path,
                node.line,
                node.column,
                lines,
            ))
        next_ancestor = node if is_interactive else interactive_ancestor
        for child in node.children:
            visit(child, next_ancestor)

    visit(root, None)
    return issues


def check_heading_empty(root: HtmlNode, file_path: str, lines: list[str]) -> list[Issue]:
    issues: list[Issue] = []
    for node in root.walk():
        is_native = node.tag in {"h1", "h2", "h3", "h4", "h5", "h6"} and _primary_role(node) not in {"presentation", "none"}
        is_aria = _primary_role(node) == "heading"
        if is_native or is_aria:
            if _is_hidden_subtree(node):
                continue
            if not _has_accessible_name(node):
                desc = f"<{node.tag}>" if is_native else f'<{node.tag} role="heading">'
                issues.append(_make_issue(
                    "heading-empty",
                    f"Heading {desc} has no accessible text.",
                    file_path,
                    node.line,
                    node.column,
                    lines,
                ))
    return issues


def _normalize_label_text(text: str) -> str:
    cleaned = "".join(ch.lower() if (ch.isalnum() or ch.isspace()) else " " for ch in text)
    return " ".join(cleaned.split())


def check_label_content_name_mismatch(root: HtmlNode, file_path: str, lines: list[str]) -> list[Issue]:
    issues: list[Issue] = []
    for node in root.walk():
        if _is_hidden_subtree(node):
            continue
        is_control = _is_interactive_target(node)
        if not is_control and node.tag == "input":
            input_type = (node.attr("type") or "").strip().lower()
            is_control = input_type in {"button", "submit", "reset"}
        if not is_control:
            continue
        aria_label = (node.attr("aria-label") or "").strip()
        if not aria_label or aria_label.lower() == "dynamic":
            continue
        visible = _accessible_text(node, respect_aria_hidden=False)
        if not visible or "dynamic" in visible.lower():
            continue
        if not any(ch.isalnum() for ch in visible):
            continue
        norm_visible = _normalize_label_text(visible)
        norm_label = _normalize_label_text(aria_label)
        if norm_visible and norm_visible not in norm_label:
            issues.append(_make_issue(
                "label-content-name-mismatch",
                f"<{node.tag}> aria-label='{aria_label}' does not contain visible text '{visible}'.",
                file_path,
                node.line,
                node.column,
                lines,
            ))
    return issues


_CLICKABLE_NATIVE_TAGS = frozenset({
    "a", "area", "button", "details", "input", "label", "select", "summary", "textarea",
})
_CLICKABLE_INTERACTIVE_ROLES = _INTERACTIVE_ROLES | frozenset({
    "gridcell", "menuitemcheckbox", "menuitemradio", "option", "treeitem",
})


def check_clickable_non_interactive(root: HtmlNode, file_path: str, lines: list[str]) -> list[Issue]:
    issues: list[Issue] = []
    for node in root.walk():
        if node.tag.startswith("#") or _is_hidden_subtree(node):
            continue
        if not node.has_attr("onclick"):
            continue
        if node.tag in _CLICKABLE_NATIVE_TAGS:
            continue
        raw_role = (node.attr("role") or "").strip().lower()
        primary_role = raw_role.split()[0] if raw_role else ""
        has_interactive_role = primary_role in _CLICKABLE_INTERACTIVE_ROLES
        is_focusable = False
        if node.has_attr("tabindex"):
            try:
                is_focusable = int((node.attr("tabindex") or "").strip()) >= 0
            except ValueError:
                is_focusable = False
        if not has_interactive_role or not is_focusable:
            issues.append(_make_issue(
                "clickable-non-interactive",
                f"Non-interactive <{node.tag}> has an onclick handler without an interactive role and keyboard tabindex.",
                file_path,
                node.line,
                node.column,
                lines,
            ))
    return issues


def check_dialog_name(root: HtmlNode, file_path: str, lines: list[str]) -> list[Issue]:
    issues: list[Issue] = []
    for node in root.walk():
        if _is_hidden_subtree(node):
            continue
        raw_role = (node.attr("role") or "").strip().lower().split()
        is_dialog = node.tag == "dialog" or any(r in {"dialog", "alertdialog"} for r in raw_role)
        if not is_dialog:
            continue
        has_name = bool(
            (node.attr("aria-label") or "").strip()
            or (node.attr("aria-labelledby") or "").strip()
            or (node.attr("title") or "").strip()
        )
        if not has_name:
            issues.append(_make_issue(
                "dialog-name",
                f"Dialog <{node.tag}> is missing an accessible name (aria-label, aria-labelledby, or title).",
                file_path,
                node.line,
                node.column,
                lines,
            ))
    return issues


def check_list_structure(root: HtmlNode, file_path: str, lines: list[str]) -> list[Issue]:
    issues: list[Issue] = []
    for node in root.walk():
        if _is_hidden_subtree(node):
            continue
        node_role = (node.attr("role") or "").strip().lower().split()
        if node.tag in {"ul", "ol"}:
            if any(r in {"presentation", "none"} for r in node_role) or (node_role and "list" not in node_role):
                continue
            for child in node.children:
                if child.tag.startswith("#") or _is_hidden_node(child):
                    continue
                child_role = (child.attr("role") or "").strip().lower().split()
                if child.tag in {"li", "script", "template"} or any(r in {"listitem", "presentation", "none"} for r in child_role):
                    continue
                issues.append(_make_issue(
                    "list-structure",
                    f"<{node.tag}> contains invalid direct child <{child.tag}>; only <li> elements are allowed.",
                    file_path,
                    child.line,
                    child.column,
                    lines,
                ))
        elif node.tag == "li":
            if any(r in {"presentation", "none"} for r in node_role):
                continue
            parent = node.parent
            parent_role = (parent.attr("role") or "").strip().lower().split() if parent is not None else []
            valid_parent = parent is not None and (
                parent.tag in {"ul", "ol", "menu"} or "list" in parent_role
            )
            if not valid_parent:
                issues.append(_make_issue(
                    "list-structure",
                    "<li> element is not directly inside a <ul>, <ol>, or <menu> list container.",
                    file_path,
                    node.line,
                    node.column,
                    lines,
                ))
    return issues


def check_object_alt(root: HtmlNode, file_path: str, lines: list[str]) -> list[Issue]:
    issues: list[Issue] = []
    for node in root.walk():
        if node.tag != "object" or _is_hidden_subtree(node):
            continue
        role_tokens = (node.attr("role") or "").strip().lower().split()
        if any(r in {"presentation", "none"} for r in role_tokens):
            continue
        if not _has_accessible_name(node):
            issues.append(_make_issue(
                "object-alt",
                "<object> element is missing alternative text or an accessible label.",
                file_path,
                node.line,
                node.column,
                lines,
            ))
    return issues


def check_no_marquee_blink(root: HtmlNode, file_path: str, lines: list[str]) -> list[Issue]:
    issues: list[Issue] = []
    for node in root.walk():
        if node.tag in {"marquee", "blink"} and not _is_hidden_subtree(node):
            issues.append(_make_issue(
                "no-marquee-blink",
                f"Deprecated <{node.tag}> element produces distracting motion that users cannot pause.",
                file_path,
                node.line,
                node.column,
                lines,
            ))
    return issues


def check_input_image_alt(root: HtmlNode, file_path: str, lines: list[str]) -> list[Issue]:
    issues: list[Issue] = []
    for node in root.walk():
        if node.tag != "input" or _is_hidden_subtree(node):
            continue
        if (node.attr("type") or "").strip().lower() != "image":
            continue
        has_name = bool(
            (node.attr("alt") or "").strip()
            or (node.attr("aria-label") or "").strip()
            or (node.attr("aria-labelledby") or "").strip()
            or (node.attr("title") or "").strip()
        )
        if not has_name:
            issues.append(_make_issue(
                "input-image-alt",
                '<input type="image"> button is missing non-empty alt text.',
                file_path,
                node.line,
                node.column,
                lines,
            ))
    return issues


def check_definition_list(root: HtmlNode, file_path: str, lines: list[str]) -> list[Issue]:
    issues: list[Issue] = []
    for node in root.walk():
        if _is_hidden_subtree(node):
            continue
        node_role = (node.attr("role") or "").strip().lower().split()
        if node.tag == "dl":
            if any(r in {"presentation", "none"} for r in node_role) or (node_role and "list" not in node_role):
                continue
            for child in node.children:
                if child.tag.startswith("#") or _is_hidden_node(child):
                    continue
                if child.tag in {"dt", "dd", "script", "template"}:
                    continue
                if child.tag == "div":
                    for grand in child.children:
                        if grand.tag.startswith("#") or _is_hidden_node(grand):
                            continue
                        if grand.tag not in {"dt", "dd", "script", "template"}:
                            issues.append(_make_issue(
                                "definition-list",
                                f"<div> inside <dl> contains invalid child <{grand.tag}>; only <dt> and <dd> are allowed.",
                                file_path,
                                grand.line,
                                grand.column,
                                lines,
                            ))
                    continue
                issues.append(_make_issue(
                    "definition-list",
                    f"<dl> contains invalid direct child <{child.tag}>; only <dt>, <dd>, or <div> groups are allowed.",
                    file_path,
                    child.line,
                    child.column,
                    lines,
                ))
        elif node.tag in {"dt", "dd"}:
            if any(r in {"presentation", "none"} for r in node_role):
                continue
            parent = node.parent
            valid_parent = parent is not None and (
                parent.tag == "dl"
                or (parent.tag == "div" and parent.parent is not None and parent.parent.tag == "dl")
            )
            if not valid_parent:
                issues.append(_make_issue(
                    "definition-list",
                    f"<{node.tag}> element is not inside a <dl> definition list.",
                    file_path,
                    node.line,
                    node.column,
                    lines,
                ))
    return issues


def check_area_alt(root: HtmlNode, file_path: str, lines: list[str]) -> list[Issue]:
    issues: list[Issue] = []
    for node in root.walk():
        if node.tag != "area" or not node.has_attr("href") or _is_hidden_subtree(node):
            continue
        role_tokens = (node.attr("role") or "").strip().lower().split()
        if any(r in {"presentation", "none"} for r in role_tokens):
            continue
        has_name = bool(
            (node.attr("alt") or "").strip()
            or (node.attr("aria-label") or "").strip()
            or (node.attr("aria-labelledby") or "").strip()
        )
        if not has_name:
            issues.append(_make_issue(
                "area-alt",
                "<area href=\"...\"> image map link is missing non-empty alt text.",
                file_path,
                node.line,
                node.column,
                lines,
            ))
    return issues


def check_server_image_map(root: HtmlNode, file_path: str, lines: list[str]) -> list[Issue]:
    issues: list[Issue] = []
    for node in root.walk():
        if node.tag == "img" and node.has_attr("ismap") and not _is_hidden_subtree(node):
            issues.append(_make_issue(
                "server-image-map",
                "<img ismap> uses a server-side image map that is not keyboard accessible.",
                file_path,
                node.line,
                node.column,
                lines,
            ))
    return issues


def check_td_headers_attr(root: HtmlNode, file_path: str, lines: list[str]) -> list[Issue]:
    issues: list[Issue] = []
    for table in root.walk():
        if table.tag != "table" or _is_hidden_subtree(table):
            continue
        role_tokens = (table.attr("role") or "").strip().lower().split()
        if any(r in {"presentation", "none"} for r in role_tokens):
            continue
        table_cells: list[HtmlNode] = []
        stack = list(table.children)
        while stack:
            curr = stack.pop(0)
            if curr.tag == "table":
                continue
            if curr.tag in {"th", "td"}:
                table_cells.append(curr)
            stack[0:0] = curr.children

        cell_ids = {(c.attr("id") or "").strip() for c in table_cells if (c.attr("id") or "").strip()}
        for cell in table_cells:
            if not cell.has_attr("headers"):
                continue
            raw_headers = (cell.attr("headers") or "").strip()
            if not raw_headers:
                issues.append(_make_issue(
                    "td-headers-attr",
                    f"<{cell.tag}> has an empty headers attribute.",
                    file_path,
                    cell.line,
                    cell.column,
                    lines,
                ))
                continue
            own_id = (cell.attr("id") or "").strip()
            bad_refs = [
                tok
                for tok in raw_headers.split()
                if tok != "dynamic" and (tok not in cell_ids or tok == own_id)
            ]
            if bad_refs:
                issues.append(_make_issue(
                    "td-headers-attr",
                    f"<{cell.tag}> headers attribute references invalid/missing table cell id(s): {', '.join(bad_refs)}.",
                    file_path,
                    cell.line,
                    cell.column,
                    lines,
                ))
    return issues


def check_role_img_alt(root: HtmlNode, file_path: str, lines: list[str]) -> list[Issue]:
    issues: list[Issue] = []
    for node in root.walk():
        if node.tag in {"img", "svg"} or _is_hidden_subtree(node):
            continue
        role_tokens = (node.attr("role") or "").strip().lower().split()
        if "img" not in role_tokens:
            continue
        has_name = bool(
            (node.attr("aria-label") or "").strip()
            or (node.attr("aria-labelledby") or "").strip()
            or (node.attr("title") or "").strip()
        )
        if not has_name:
            issues.append(_make_issue(
                "role-img-alt",
                f'<{node.tag} role="img"> is missing an accessible name (aria-label, aria-labelledby, or title).',
                file_path,
                node.line,
                node.column,
                lines,
            ))
    return issues


def check_accesskey_duplicate(root: HtmlNode, file_path: str, lines: list[str]) -> list[Issue]:
    seen: dict[str, int] = {}
    issues: list[Issue] = []
    for node in root.walk():
        if _is_hidden_subtree(node) or not node.has_attr("accesskey"):
            continue
        raw_key = (node.attr("accesskey") or "").strip()
        if not raw_key or raw_key.lower() == "dynamic":
            continue
        norm_key = raw_key.casefold()
        if norm_key in seen:
            issues.append(_make_issue(
                "accesskey-duplicate",
                f"Duplicate accesskey='{raw_key}' on <{node.tag}> (first seen on line {seen[norm_key]}).",
                file_path,
                node.line,
                node.column,
                lines,
            ))
        else:
            seen[norm_key] = node.line
    return issues


def check_meter_progressbar_name(root: HtmlNode, file_path: str, lines: list[str]) -> list[Issue]:
    all_nodes = root.walk()
    label_for_ids = _collect_label_for_ids(all_nodes)
    issues: list[Issue] = []
    for node in all_nodes:
        if _is_hidden_subtree(node):
            continue
        role_tokens = (node.attr("role") or "").strip().lower().split()
        is_native = node.tag in {"meter", "progress"}
        is_aria_role = any(r in {"meter", "progressbar"} for r in role_tokens)
        if not is_native and not is_aria_role:
            continue
        if is_native and _has_associated_label(node, label_for_ids):
            continue
        has_attr_name = bool(
            (node.attr("aria-label") or "").strip()
            or (node.attr("aria-labelledby") or "").strip()
            or (node.attr("title") or "").strip()
        )
        if not has_attr_name:
            issues.append(_make_issue(
                "meter-progressbar-name",
                f"<{node.tag}> indicator is missing an accessible name (aria-label, aria-labelledby, or title).",
                file_path,
                node.line,
                node.column,
                lines,
            ))
    return issues


_ARIA_COMMAND_ROLES = frozenset({"button", "link", "menuitem"})
_ARIA_TOGGLE_INPUT_ROLES = frozenset({
    "checkbox", "radio", "switch", "menuitemcheckbox", "menuitemradio",
})
_ARIA_VALUE_INPUT_ROLES = frozenset({
    "textbox", "searchbox", "combobox", "listbox", "slider", "spinbutton",
})
_PROHIBITED_NAMING_ROLES = frozenset({
    "presentation", "none", "generic", "caption", "code", "deletion",
    "emphasis", "insertion", "mark", "paragraph", "strong", "subscript",
    "superscript", "suggestion", "term", "time",
})
_IMPLICIT_GENERIC_NAMING_PROHIBITED_TAGS = frozenset({
    "div", "span", "p", "strong", "em", "b", "i", "u", "s", "code",
    "pre", "blockquote", "sub", "sup", "del", "ins", "mark", "small",
    "kbd", "samp", "var", "abbr", "cite", "q", "time",
})
_REQUIRED_PARENT_RULES: dict[str, tuple[frozenset[str], frozenset[str]]] = {
    "tab": (frozenset({"tablist"}), frozenset()),
    "listitem": (frozenset({"list"}), frozenset({"ul", "ol", "menu"})),
    "option": (frozenset({"listbox"}), frozenset({"select", "datalist", "optgroup"})),
    "menuitem": (frozenset({"menu", "menubar"}), frozenset()),
    "menuitemcheckbox": (frozenset({"menu", "menubar"}), frozenset()),
    "menuitemradio": (frozenset({"menu", "menubar"}), frozenset()),
    "treeitem": (frozenset({"tree", "group"}), frozenset()),
    "row": (frozenset({"table", "grid", "treegrid", "rowgroup"}), frozenset({"table"})),
    "rowgroup": (frozenset({"table", "grid", "treegrid"}), frozenset({"table"})),
    "cell": (frozenset({"row"}), frozenset({"tr"})),
    "gridcell": (frozenset({"row"}), frozenset({"tr"})),
    "columnheader": (frozenset({"row"}), frozenset({"tr"})),
    "rowheader": (frozenset({"row"}), frozenset({"tr"})),
}
_REQUIRED_CHILDREN_RULES: dict[str, tuple[frozenset[str], frozenset[str]]] = {
    "tablist": (frozenset({"tab"}), frozenset()),
    "list": (frozenset({"listitem"}), frozenset({"li"})),
    "listbox": (frozenset({"option"}), frozenset({"option"})),
    "menu": (frozenset({"menuitem", "menuitemcheckbox", "menuitemradio"}), frozenset()),
    "menubar": (frozenset({"menuitem", "menuitemcheckbox", "menuitemradio"}), frozenset()),
    "tree": (frozenset({"treeitem"}), frozenset()),
    "radiogroup": (frozenset({"radio"}), frozenset({"input[type=radio]"})),
    "table": (frozenset({"row", "rowgroup"}), frozenset({"tr", "thead", "tbody", "tfoot"})),
    "grid": (frozenset({"row", "rowgroup"}), frozenset({"tr", "thead", "tbody", "tfoot"})),
    "treegrid": (frozenset({"row", "rowgroup"}), frozenset({"tr", "thead", "tbody", "tfoot"})),
    "row": (frozenset({"cell", "gridcell", "columnheader", "rowheader"}), frozenset({"td", "th"})),
    "rowgroup": (frozenset({"row"}), frozenset({"tr"})),
    "feed": (frozenset({"article"}), frozenset({"article"})),
}


def _primary_role(node: HtmlNode) -> str:
    raw = (node.attr("role") or "").strip().lower()
    return raw.split()[0] if raw else ""


def check_aria_command_name(root: HtmlNode, file_path: str, lines: list[str]) -> list[Issue]:
    issues: list[Issue] = []
    for node in root.walk():
        if _is_hidden_subtree(node):
            continue
        role = _primary_role(node)
        if role not in _ARIA_COMMAND_ROLES:
            continue
        if node.tag in {"button", "input"} or (node.tag in {"a", "area"} and node.has_attr("href")):
            continue
        if not _has_accessible_name(node):
            issues.append(_make_issue(
                "aria-command-name",
                f'<{node.tag} role="{role}"> command element has no accessible name.',
                file_path,
                node.line,
                node.column,
                lines,
            ))
    return issues


def check_aria_input_field_name(root: HtmlNode, file_path: str, lines: list[str]) -> list[Issue]:
    issues: list[Issue] = []
    for node in root.walk():
        if _is_hidden_subtree(node) or node.tag in {"input", "select", "textarea"}:
            continue
        role = _primary_role(node)
        if role in _ARIA_TOGGLE_INPUT_ROLES:
            has_name = _has_accessible_name(node)
        elif role in _ARIA_VALUE_INPUT_ROLES:
            has_name = bool(
                (node.attr("aria-label") or "").strip()
                or (node.attr("aria-labelledby") or "").strip()
                or (node.attr("title") or "").strip()
            )
        else:
            continue
        if not has_name:
            issues.append(_make_issue(
                "aria-input-field-name",
                f'<{node.tag} role="{role}"> widget is missing an accessible name.',
                file_path,
                node.line,
                node.column,
                lines,
            ))
    return issues


def check_aria_prohibited_attr(root: HtmlNode, file_path: str, lines: list[str]) -> list[Issue]:
    issues: list[Issue] = []
    for node in root.walk():
        if node.tag.startswith("#") or _is_hidden_subtree(node):
            continue
        label_val = (node.attr("aria-label") or "").strip()
        labelledby_val = (node.attr("aria-labelledby") or "").strip()
        has_label = bool(label_val and label_val.lower() != "dynamic")
        has_labelledby = bool(labelledby_val and labelledby_val.lower() != "dynamic")
        if not has_label and not has_labelledby:
            continue
        role = _primary_role(node)
        prohibited = False
        reason = ""
        if role:
            if role in _PROHIBITED_NAMING_ROLES:
                prohibited = True
                reason = f'role="{role}"'
        elif node.tag in _IMPLICIT_GENERIC_NAMING_PROHIBITED_TAGS and not node.has_attr("tabindex"):
            prohibited = True
            reason = f"<{node.tag}> without a landmark or widget role"
        if prohibited:
            bad_attr = "aria-label" if has_label else "aria-labelledby"
            issues.append(_make_issue(
                "aria-prohibited-attr",
                f"{bad_attr} is prohibited on {reason}.",
                file_path,
                node.line,
                node.column,
                lines,
            ))
    return issues


def check_aria_required_parent(root: HtmlNode, file_path: str, lines: list[str]) -> list[Issue]:
    all_nodes = root.walk()
    owned_by: dict[str, list[HtmlNode]] = {}
    for owner in all_nodes:
        raw_owns = (owner.attr("aria-owns") or "").strip()
        if not raw_owns:
            continue
        for ref_id in raw_owns.split():
            owned_by.setdefault(ref_id, []).append(owner)

    issues: list[Issue] = []
    for node in all_nodes:
        if _is_hidden_subtree(node):
            continue
        role = _primary_role(node)
        if role not in _REQUIRED_PARENT_RULES:
            continue
        # Native <option> inside <select>/<datalist> already has implicit context unless overridden externally
        if role == "option" and node.tag == "option" and _has_ancestor_tag(node, "select"):
            continue
        req_roles, req_tags = _REQUIRED_PARENT_RULES[role]

        # Check DOM ancestors first
        found_parent = False
        curr = node.parent
        while curr is not None and not curr.tag.startswith("#"):
            curr_role = _primary_role(curr)
            if curr_role in req_roles or (not curr_role and curr.tag in req_tags):
                found_parent = True
                break
            curr = curr.parent

        # Also honor aria-owns relationships
        if not found_parent:
            node_id = (node.attr("id") or "").strip()
            for owner in owned_by.get(node_id, ()):
                owner_role = _primary_role(owner)
                if owner_role in req_roles or (not owner_role and owner.tag in req_tags):
                    found_parent = True
                    break

        if not found_parent:
            expected = "/".join(sorted(req_roles))
            issues.append(_make_issue(
                "aria-required-parent",
                f'<{node.tag} role="{role}"> must be contained within a required parent role ({expected}).',
                file_path,
                node.line,
                node.column,
                lines,
            ))
    return issues


def check_aria_required_children(root: HtmlNode, file_path: str, lines: list[str]) -> list[Issue]:
    issues: list[Issue] = []
    for node in root.walk():
        if _is_hidden_subtree(node):
            continue
        role = _primary_role(node)
        if role not in _REQUIRED_CHILDREN_RULES:
            continue
        if (node.attr("aria-owns") or "").strip():
            continue
        if "dynamic" in node.full_text().lower():
            continue
        req_roles, req_tags = _REQUIRED_CHILDREN_RULES[role]
        has_valid_child = False
        for desc in node.walk():
            if desc is node or _is_hidden_subtree(desc):
                continue
            desc_role = _primary_role(desc)
            if desc_role in req_roles:
                has_valid_child = True
                break
            if not desc_role:
                if desc.tag in req_tags:
                    has_valid_child = True
                    break
                if "input[type=radio]" in req_tags and desc.tag == "input" and (desc.attr("type") or "").strip().lower() == "radio":
                    has_valid_child = True
                    break
        if not has_valid_child:
            expected = ", ".join(sorted(req_roles))
            issues.append(_make_issue(
                "aria-required-children",
                f'<{node.tag} role="{role}"> is missing required child role(s) ({expected}).',
                file_path,
                node.line,
                node.column,
                lines,
            ))
    return issues


def check_fieldset_legend(root: HtmlNode, file_path: str, lines: list[str]) -> list[Issue]:
    issues: list[Issue] = []
    for node in root.walk():
        if node.tag != "fieldset" or _is_hidden_subtree(node):
            continue
        role = _primary_role(node)
        if role in {"presentation", "none"}:
            continue
        if (node.attr("aria-label") or "").strip() or (node.attr("aria-labelledby") or "").strip():
            continue
        # Look for direct/nested <legend> belonging to this <fieldset> (stop at inner <fieldset>)
        legends: list[HtmlNode] = []
        stack = list(node.children)
        while stack:
            curr = stack.pop(0)
            if curr.tag == "fieldset":
                continue
            if curr.tag == "legend":
                legends.append(curr)
                continue
            stack[0:0] = curr.children
        has_named_legend = any(
            not _is_hidden_subtree(leg) and _has_accessible_name(leg)
            for leg in legends
        )
        if not has_named_legend:
            issues.append(_make_issue(
                "fieldset-legend",
                "<fieldset> is missing a non-empty <legend> (or aria-label / aria-labelledby).",
                file_path,
                node.line,
                node.column,
                lines,
            ))
    return issues


def check_summary_name(root: HtmlNode, file_path: str, lines: list[str]) -> list[Issue]:
    issues: list[Issue] = []
    for node in root.walk():
        if node.tag != "summary" or _is_hidden_subtree(node):
            continue
        if not _has_accessible_name(node):
            issues.append(_make_issue(
                "summary-name",
                "<summary> disclosure toggle has no discernible text or aria-label.",
                file_path,
                node.line,
                node.column,
                lines,
            ))
    return issues


_GLOBAL_ARIA_ATTRS: frozenset[str] = frozenset({
    "aria-atomic", "aria-braillelabel", "aria-brailleroledescription", "aria-busy",
    "aria-controls", "aria-current", "aria-describedby", "aria-description",
    "aria-details", "aria-dropeffect", "aria-errormessage", "aria-flowto",
    "aria-grabbed", "aria-haspopup", "aria-invalid", "aria-keyshortcuts",
    "aria-label", "aria-labelledby", "aria-live", "aria-owns",
    "aria-relevant", "aria-roledescription",
})


def check_aria_hidden_body(root: HtmlNode, file_path: str, lines: list[str]) -> list[Issue]:
    issues: list[Issue] = []
    for node in root.walk():
        if node.tag in {"html", "body"} and (node.attr("aria-hidden") or "").strip().lower() == "true":
            issues.append(_make_issue(
                "aria-hidden-body",
                f'<{node.tag}> element has aria-hidden="true", hiding the entire document from screen readers.',
                file_path,
                node.line,
                node.column,
                lines,
            ))
    return issues


def check_presentation_role_conflict(root: HtmlNode, file_path: str, lines: list[str]) -> list[Issue]:
    issues: list[Issue] = []
    for node in root.walk():
        if node.tag.startswith("#") or _is_hidden_subtree(node):
            continue
        role = _primary_role(node)
        if role not in {"presentation", "none"}:
            continue
        has_global_aria = any(
            (node.attr(attr) or "").strip() not in {"", "dynamic"}
            for attr in _GLOBAL_ARIA_ATTRS
            if node.has_attr(attr)
        )
        is_focusable = _is_keyboard_focusable(node)
        if is_focusable or has_global_aria:
            reason = "is keyboard-focusable" if is_focusable else "has global ARIA attributes"
            issues.append(_make_issue(
                "presentation-role-conflict",
                f'<{node.tag} role="{role}"> {reason}, causing a WAI-ARIA presentation role conflict.',
                file_path,
                node.line,
                node.column,
                lines,
            ))
    return issues


def check_empty_table_header(root: HtmlNode, file_path: str, lines: list[str]) -> list[Issue]:
    issues: list[Issue] = []
    for node in root.walk():
        if node.tag != "th" or _is_hidden_subtree(node):
            continue
        if _primary_role(node) in {"presentation", "none"}:
            continue
        if not _has_accessible_name(node):
            issues.append(_make_issue(
                "empty-table-header",
                "<th> table header cell has no discernible text or accessible name.",
                file_path,
                node.line,
                node.column,
                lines,
            ))
    return issues


def check_aria_treeitem_name(root: HtmlNode, file_path: str, lines: list[str]) -> list[Issue]:
    issues: list[Issue] = []
    for node in root.walk():
        if _is_hidden_subtree(node) or _primary_role(node) != "treeitem":
            continue
        if not _has_accessible_name(node):
            issues.append(_make_issue(
                "aria-treeitem-name",
                f'<{node.tag} role="treeitem"> has no accessible name.',
                file_path,
                node.line,
                node.column,
                lines,
            ))
    return issues


def check_aria_tooltip_name(root: HtmlNode, file_path: str, lines: list[str]) -> list[Issue]:
    issues: list[Issue] = []
    for node in root.walk():
        if _is_hidden_subtree(node) or _primary_role(node) != "tooltip":
            continue
        if not _has_accessible_name(node):
            issues.append(_make_issue(
                "aria-tooltip-name",
                f'<{node.tag} role="tooltip"> has no accessible name.',
                file_path,
                node.line,
                node.column,
                lines,
            ))
    return issues


def check_image_redundant_alt(root: HtmlNode, file_path: str, lines: list[str]) -> list[Issue]:
    issues: list[Issue] = []
    for node in root.walk():
        if _is_hidden_subtree(node):
            continue
        role = _primary_role(node)
        is_control = (
            node.tag == "button"
            or (node.tag == "a" and node.has_attr("href"))
            or role in {"button", "link"}
        )
        if not is_control:
            continue
        visible = _normalize_label_text(node.full_text())
        if not visible or "dynamic" in visible:
            continue
        for desc in node.walk():
            if desc is node or desc.tag != "img" or _is_hidden_subtree(desc):
                continue
            if _primary_role(desc) in {"presentation", "none"}:
                continue
            raw_alt = (desc.attr("alt") or "").strip()
            if not raw_alt or raw_alt.lower() == "dynamic":
                continue
            if _normalize_label_text(raw_alt) == visible:
                issues.append(_make_issue(
                    "image-redundant-alt",
                    f'<img alt="{raw_alt}"> duplicates the surrounding <{node.tag}> text.',
                    file_path,
                    desc.line,
                    desc.column,
                    lines,
                ))
    return issues


def check_scrollable_region_focusable(root: HtmlNode, file_path: str, lines: list[str]) -> list[Issue]:
    sheet_rules = _collect_stylesheet_rules(root, file_path)
    issues: list[Issue] = []
    hidden_subtrees: set[int] = set()

    for node, decls, _, _, _ in _walk_nodes_with_context(root, sheet_rules):
        if (node.parent is not None and id(node.parent) in hidden_subtrees) or _clean_css_val(decls.get("display", "")) == "none":
            hidden_subtrees.add(id(node))
            continue
        if node.tag.startswith("#") or node.tag in {"html", "body", "head", "script", "style", "noscript", "template", "svg", "textarea", "select"}:
            continue
        if _is_hidden_subtree(node) or _clean_css_val(decls.get("visibility", "")) in {"hidden", "collapse"}:
            continue

        is_scrollable = False
        for prop in ("overflow", "overflow-x", "overflow-y"):
            val = _clean_css_val(decls.get(prop, ""))
            if any(tok in {"auto", "scroll"} for tok in val.split()):
                is_scrollable = True
                break
        if not is_scrollable:
            continue

        if not node.full_text() and not node.children:
            continue

        has_focusable = any(
            not _is_hidden_subtree(desc) and _is_keyboard_focusable(desc)
            for desc in node.walk()
        )
        if not has_focusable:
            issues.append(_make_issue(
                "scrollable-region-focusable",
                f"Scrollable <{node.tag}> container is not keyboard focusable and has no focusable descendant.",
                file_path,
                node.line,
                node.column,
                lines,
            ))
    return issues


def check_html_xml_lang_mismatch(root: HtmlNode, file_path: str, lines: list[str]) -> list[Issue]:
    issues: list[Issue] = []
    for node in root.walk():
        if node.tag != "html":
            continue
        lang = (node.attr("lang") or "").strip()
        xml_lang = (node.attr("xml:lang") or "").strip()
        if not lang or not xml_lang or "dynamic" in {lang.lower(), xml_lang.lower()}:
            continue
        lang_primary = re.split(r"[-_]", lang, maxsplit=1)[0].lower()
        xml_primary = re.split(r"[-_]", xml_lang, maxsplit=1)[0].lower()
        if lang_primary and xml_primary and lang_primary != xml_primary:
            issues.append(_make_issue(
                "html-xml-lang-mismatch",
                f"<html> lang='{lang}' does not match xml:lang='{xml_lang}'.",
                file_path,
                node.line,
                node.column,
                lines,
            ))
    return issues


_INLINE_TEXT_SPACING_PROPS = frozenset({"line-height", "letter-spacing", "word-spacing"})


def check_avoid_inline_spacing(root: HtmlNode, file_path: str, lines: list[str]) -> list[Issue]:
    issues: list[Issue] = []
    for node in root.walk():
        if node.tag.startswith("#") or node.tag in {"head", "script", "style", "template", "svg"} or _is_hidden_subtree(node):
            continue
        inline = node.attr("style")
        if not inline:
            continue
        decls = parse_declarations(inline)
        locked = [prop for prop in sorted(_INLINE_TEXT_SPACING_PROPS) if prop in decls and is_important_value(decls[prop])]
        if locked:
            issues.append(_make_issue(
                "avoid-inline-spacing",
                f"Inline style on <{node.tag}> locks {', '.join(locked)} with !important, blocking user text-spacing overrides.",
                file_path,
                node.line,
                node.column,
                lines,
            ))
    return issues


_IMPLICIT_ROLE_TAGS: frozenset[str] = frozenset({
    "article", "aside", "button", "datalist", "details", "dialog", "fieldset",
    "figure", "footer", "h1", "h2", "h3", "h4", "h5", "h6", "header", "hr",
    "img", "li", "main", "math", "menu", "meter", "nav", "ol", "optgroup",
    "option", "output", "progress", "search", "select", "summary", "svg",
    "table", "tbody", "td", "textarea", "tfoot", "th", "thead", "tr", "ul",
})


def _has_semantic_role_for_roledescription(node: HtmlNode, id_map: dict[str, HtmlNode]) -> bool:
    role = _primary_role(node)
    if role:
        return role not in {"presentation", "none", "generic"} and role in VALID_ARIA_ROLES
    if node.tag in _IMPLICIT_ROLE_TAGS:
        return True
    if node.tag in {"a", "area"} and node.has_attr("href"):
        return True
    if node.tag == "input":
        return (node.attr("type") or "text").strip().lower() != "hidden"
    if node.tag in {"section", "form"}:
        return bool(_landmark_label(node, id_map))
    return False


def check_aria_roledescription(root: HtmlNode, file_path: str, lines: list[str]) -> list[Issue]:
    id_map = _build_id_map(root)
    issues: list[Issue] = []
    for node in root.walk():
        if node.tag.startswith("#") or _is_hidden_subtree(node):
            continue
        raw_desc = (node.attr("aria-roledescription") or "").strip()
        if not raw_desc or raw_desc.lower() == "dynamic":
            continue
        if not _has_semantic_role_for_roledescription(node, id_map):
            issues.append(_make_issue(
                "aria-roledescription",
                f"aria-roledescription='{raw_desc}' on <{node.tag}> requires a valid explicit or implicit ARIA role.",
                file_path,
                node.line,
                node.column,
                lines,
            ))
    return issues


_NUMERIC_RANGE_ROLES: frozenset[str] = frozenset({"slider", "spinbutton", "scrollbar", "progressbar", "meter"})


def _parse_finite_float(raw: str) -> float | None:
    try:
        val = float(raw)
    except ValueError:
        return None
    return val if math.isfinite(val) else None


def check_aria_numeric_range(root: HtmlNode, file_path: str, lines: list[str]) -> list[Issue]:
    issues: list[Issue] = []
    for node in root.walk():
        if _is_hidden_subtree(node):
            continue
        role = _primary_role(node)
        is_range_input = node.tag == "input" and (node.attr("type") or "").strip().lower() == "range"
        is_target = role in _NUMERIC_RANGE_ROLES or node.tag in {"meter", "progress"} or is_range_input
        if not is_target:
            continue

        parsed: dict[str, float] = {}
        bad_attr: str | None = None
        for attr_name in ("aria-valuemin", "aria-valuenow", "aria-valuemax"):
            if not node.has_attr(attr_name):
                continue
            raw_val = (node.attr(attr_name) or "").strip()
            if not raw_val or raw_val.lower() == "dynamic":
                continue
            num = _parse_finite_float(raw_val)
            if num is None:
                bad_attr = f"{attr_name}='{raw_val}' is not a valid number"
                break
            parsed[attr_name] = num

        if bad_attr is not None:
            issues.append(_make_issue(
                "aria-numeric-range",
                f"<{node.tag}> {bad_attr}.",
                file_path,
                node.line,
                node.column,
                lines,
            ))
            continue

        vmin = parsed.get("aria-valuemin")
        vnow = parsed.get("aria-valuenow")
        vmax = parsed.get("aria-valuemax")
        if vmin is not None and vmax is not None and vmin > vmax:
            issues.append(_make_issue(
                "aria-numeric-range",
                f"<{node.tag}> has aria-valuemin={vmin:g} greater than aria-valuemax={vmax:g}.",
                file_path,
                node.line,
                node.column,
                lines,
            ))
        elif vnow is not None and ((vmin is not None and vnow < vmin) or (vmax is not None and vnow > vmax)):
            issues.append(_make_issue(
                "aria-numeric-range",
                f"<{node.tag}> aria-valuenow={vnow:g} is outside [{vmin if vmin is not None else '-inf'}, {vmax if vmax is not None else '+inf'}].",
                file_path,
                node.line,
                node.column,
                lines,
            ))
    return issues


def check_aria_activedescendant_has_tabindex(root: HtmlNode, file_path: str, lines: list[str]) -> list[Issue]:
    issues: list[Issue] = []
    for node in root.walk():
        if node.tag.startswith("#") or _is_hidden_subtree(node):
            continue
        active = (node.attr("aria-activedescendant") or "").strip()
        if not active:
            continue
        if _is_keyboard_focusable(node):
            continue
        raw_tab = (node.attr("tabindex") or "").strip().lower()
        if raw_tab == "dynamic":
            continue
        if node.has_attr("tabindex"):
            try:
                if int(raw_tab) >= -1:
                    continue
            except ValueError:
                pass
        ce = (node.attr("contenteditable") or "").strip().lower()
        if node.has_attr("contenteditable") and ce in {"", "true", "plaintext-only"}:
            continue
        issues.append(_make_issue(
            "aria-activedescendant-has-tabindex",
            f"<{node.tag}> uses aria-activedescendant without being focusable (add tabindex=\"0\" or \"-1\").",
            file_path,
            node.line,
            node.column,
            lines,
        ))
    return issues


def check_optgroup_label(root: HtmlNode, file_path: str, lines: list[str]) -> list[Issue]:
    issues: list[Issue] = []
    for node in root.walk():
        if node.tag != "optgroup" or _is_hidden_subtree(node):
            continue
        if not (node.attr("label") or "").strip():
            issues.append(_make_issue(
                "optgroup-label",
                "<optgroup> element is missing a non-empty label attribute.",
                file_path,
                node.line,
                node.column,
                lines,
            ))
    return issues


_TEXT_BLOCK_TAGS = frozenset({"p", "li", "td", "th", "blockquote", "dd", "figcaption"})


def _text_block_ancestor(node: HtmlNode) -> HtmlNode | None:
    curr = node.parent
    while curr is not None and not curr.tag.startswith("#"):
        if curr.tag in _TEXT_BLOCK_TAGS:
            return curr
        curr = curr.parent
    return None


def _has_non_color_link_cue(
    link_decls: dict[str, str],
    block_decls: dict[str, str],
    link_bg: RGBA,
    block_bg: RGBA,
) -> bool:
    for prop in ("border-bottom", "border-bottom-style", "border", "border-style", "outline", "outline-style"):
        if prop in link_decls:
            cleaned = _clean_css_val(link_decls[prop])
            first_tok = cleaned.split()[0] if cleaned.split() else ""
            if first_tok not in {"", "none", "0", "0px"}:
                return True
    if link_bg != block_bg:
        return True
    _, link_weight = _extract_font_props(link_decls)
    _, block_weight = _extract_font_props(block_decls)
    if is_bold_weight(link_weight) and not is_bold_weight(block_weight):
        return True
    return False


def check_link_in_text_block(root: HtmlNode, file_path: str, lines: list[str]) -> list[Issue]:
    candidates = [
        n for n in root.walk()
        if n.tag == "a" and n.has_attr("href") and not _is_hidden_subtree(n) and _text_block_ancestor(n) is not None
    ]
    if not candidates:
        return []

    sheet_rules = _collect_stylesheet_rules(root, file_path)
    root_vars = collect_root_variables(sheet_rules)
    node_visual: dict[int, tuple[dict[str, str], RGBA, RGBA, bool]] = {}

    def _visit(
        node: HtmlNode,
        inherited_fg: RGBA,
        inherited_bg: RGBA,
        inherited_vars: dict[str, str],
        inherited_hidden: bool,
    ) -> None:
        if node.tag in {"head", "script", "style", "noscript", "template", "svg"} or _is_hidden_node(node):
            return
        raw_decls = _node_css_declarations(node, sheet_rules)
        local_vars = extract_css_variables(raw_decls)
        node_vars = {**inherited_vars, **local_vars} if local_vars else inherited_vars
        decls = resolve_declarations_vars(raw_decls, node_vars)
        if _clean_css_val(decls.get("display", "")) == "none":
            return
        vis_hidden = inherited_hidden
        if "visibility" in decls:
            vis = _clean_css_val(decls["visibility"])
            if vis in {"hidden", "collapse"}:
                vis_hidden = True
            elif vis == "visible":
                vis_hidden = False

        fg, bg, _ = _resolve_node_fg_bg(decls, inherited_fg, inherited_bg, False)

        node_visual[id(node)] = (decls, fg, bg, vis_hidden)
        for child in node.children:
            _visit(child, fg, bg, node_vars, vis_hidden)

    _visit(root, BLACK, WHITE, root_vars, False)

    issues: list[Issue] = []
    for link in candidates:
        link_info = node_visual.get(id(link))
        block = _text_block_ancestor(link)
        block_info = node_visual.get(id(block)) if block is not None else None
        if link_info is None or block_info is None:
            continue
        link_decls, link_fg, link_bg, link_vis_hidden = link_info
        block_decls, block_fg, block_bg, _ = block_info
        if link_vis_hidden:
            continue
        link_text = link.full_text()
        block_text = block.full_text() if block is not None else ""
        if not link_text or len(block_text) <= len(link_text) + 1:
            continue

        td_val = ""
        for prop, val in link_decls.items():
            if prop in {"text-decoration", "text-decoration-line"}:
                td_val = _clean_css_val(val)
        td_tokens = td_val.split()
        if "none" not in td_tokens or "underline" in td_tokens:
            continue
        if _has_non_color_link_cue(link_decls, block_decls, link_bg, block_bg):
            continue
        if contrast_ratio(link_fg, block_fg) >= 3.0:
            continue
        issues.append(_make_issue(
            "link-in-text-block",
            "Inline <a> link removes underline without another visual indicator or >= 3.0:1 contrast against surrounding text.",
            file_path,
            link.line,
            link.column,
            lines,
        ))
    return issues


def check_table_scope_attr(root: HtmlNode, file_path: str, lines: list[str]) -> list[Issue]:
    issues: list[Issue] = []
    for node in root.walk():
        if node.tag.startswith("#") or _is_hidden_subtree(node):
            continue
        if node.has_attr("scope") and node.tag != "th":
            issues.append(_make_issue(
                "table-scope-attr",
                f"<{node.tag}> uses invalid scope attribute; scope is only valid on <th> elements.",
                file_path,
                node.line,
                node.column,
                lines,
            ))
    return issues


def check_form_field_multiple_labels(root: HtmlNode, file_path: str, lines: list[str]) -> list[Issue]:
    seen_for: dict[str, int] = {}
    issues: list[Issue] = []
    for node in root.walk():
        if node.tag != "label" or _is_hidden_subtree(node):
            continue
        target_id = (node.attr("for") or "").strip()
        if not target_id or target_id.lower() == "dynamic":
            continue
        if target_id in seen_for:
            issues.append(_make_issue(
                "form-field-multiple-labels",
                f'Multiple <label for="{target_id}"> elements target the same control (first seen on line {seen_for[target_id]}).',
                file_path,
                node.line,
                node.column,
                lines,
            ))
        else:
            seen_for[target_id] = node.line
    return issues


def check_iframe_unique_name(root: HtmlNode, file_path: str, lines: list[str]) -> list[Issue]:
    seen_names: dict[str, int] = {}
    issues: list[Issue] = []
    for node in root.walk():
        if node.tag != "iframe" or _is_hidden_subtree(node):
            continue
        if _primary_role(node) in {"presentation", "none"}:
            continue
        raw_name = (node.attr("title") or "").strip() or (node.attr("aria-label") or "").strip()
        if not raw_name or raw_name.lower() == "dynamic":
            continue
        norm_name = " ".join(raw_name.split()).casefold()
        if norm_name in seen_names:
            issues.append(_make_issue(
                "iframe-unique-name",
                f'<iframe> shares duplicate accessible name "{raw_name}" (first seen on line {seen_names[norm_name]}).',
                file_path,
                node.line,
                node.column,
                lines,
            ))
        else:
            seen_names[norm_name] = node.line
    return issues


def check_aria_modal_dialog(root: HtmlNode, file_path: str, lines: list[str]) -> list[Issue]:
    issues: list[Issue] = []
    for node in root.walk():
        if node.tag.startswith("#") or _is_hidden_subtree(node):
            continue
        if not node.has_attr("aria-modal"):
            continue
        raw_modal = (node.attr("aria-modal") or "").strip().lower()
        if raw_modal == "dynamic":
            continue
        role = _primary_role(node)
        if node.tag == "dialog" or role in {"dialog", "alertdialog"}:
            continue
        issues.append(_make_issue(
            "aria-modal-dialog",
            f'aria-modal="{raw_modal}" on <{node.tag}> requires <dialog> or role="dialog"/"alertdialog".',
            file_path,
            node.line,
            node.column,
            lines,
        ))
    return issues


def check_label_empty(root: HtmlNode, file_path: str, lines: list[str]) -> list[Issue]:
    issues: list[Issue] = []
    for node in root.walk():
        if node.tag != "label" or _is_hidden_subtree(node):
            continue
        if _primary_role(node) in {"presentation", "none"}:
            continue
        if not _has_accessible_name(node):
            issues.append(_make_issue(
                "label-empty",
                "<label> element has no discernible text or accessible name.",
                file_path,
                node.line,
                node.column,
                lines,
            ))
    return issues


_ALT_FILENAME_RE = re.compile(
    r"^[^\s/\\]+\.(?:png|jpe?g|gif|webp|svg|bmp|ico|avif|tiff?)$",
    re.IGNORECASE,
)
_ALT_PLACEHOLDER_WORDS = frozenset({
    "image", "img", "photo", "picture", "graphic", "placeholder", "untitled", "alt",
})


def check_img_alt_placeholder(root: HtmlNode, file_path: str, lines: list[str]) -> list[Issue]:
    issues: list[Issue] = []
    for node in root.walk():
        if _is_hidden_subtree(node):
            continue
        is_image_input = node.tag == "input" and (node.attr("type") or "").strip().lower() == "image"
        if node.tag != "img" and not is_image_input:
            continue
        if _primary_role(node) in {"presentation", "none"}:
            continue
        raw_alt = node.attr("alt")
        if raw_alt is not None and raw_alt != "" and not raw_alt.strip():
            issues.append(_make_issue(
                "img-alt-placeholder",
                f'<{node.tag}> alt attribute contains only whitespace; use alt="" for decorative images or descriptive text.',
                file_path,
                node.line,
                node.column,
                lines,
            ))
            continue
        alt = (raw_alt or "").strip()
        if not alt or alt.lower() == "dynamic":
            continue
        if _ALT_FILENAME_RE.match(alt) or alt.casefold() in _ALT_PLACEHOLDER_WORDS:
            issues.append(_make_issue(
                "img-alt-placeholder",
                f'<{node.tag}> alt="{alt}" appears to be a filename or generic placeholder instead of meaningful description.',
                file_path,
                node.line,
                node.column,
                lines,
            ))
    return issues


def check_aria_level_valid(root: HtmlNode, file_path: str, lines: list[str]) -> list[Issue]:
    issues: list[Issue] = []
    for node in root.walk():
        if node.tag.startswith("#") or _is_hidden_subtree(node):
            continue
        if not node.has_attr("aria-level"):
            continue
        raw = (node.attr("aria-level") or "").strip()
        if raw.lower() == "dynamic":
            continue
        valid = bool(re.fullmatch(r"[+-]?\d+", raw)) and int(raw) >= 1
        if not valid:
            issues.append(_make_issue(
                "aria-level-valid",
                f"aria-level='{raw}' on <{node.tag}> must be a positive integer >= 1.",
                file_path,
                node.line,
                node.column,
                lines,
            ))
    return issues


def check_region_name(root: HtmlNode, file_path: str, lines: list[str]) -> list[Issue]:
    id_map = _build_id_map(root)
    issues: list[Issue] = []
    for node in root.walk():
        if node.tag.startswith("#") or _is_hidden_subtree(node):
            continue
        if _primary_role(node) != "region":
            continue
        if not _landmark_label(node, id_map):
            issues.append(_make_issue(
                "region-name",
                f'<{node.tag} role="region"> landmark is missing an accessible name (aria-label, aria-labelledby, or title).',
                file_path,
                node.line,
                node.column,
                lines,
            ))
    return issues


def check_details_summary(root: HtmlNode, file_path: str, lines: list[str]) -> list[Issue]:
    issues: list[Issue] = []
    for node in root.walk():
        if node.tag != "details" or _is_hidden_subtree(node):
            continue
        if _primary_role(node) in {"presentation", "none"}:
            continue
        has_summary = any(
            child.tag == "summary" and not _is_hidden_node(child)
            for child in node.children
        )
        if not has_summary:
            issues.append(_make_issue(
                "details-summary",
                "<details> element is missing a direct <summary> child.",
                file_path,
                node.line,
                node.column,
                lines,
            ))
    return issues


def check_track_srclang(root: HtmlNode, file_path: str, lines: list[str]) -> list[Issue]:
    issues: list[Issue] = []
    for node in root.walk():
        if node.tag != "track" or _is_hidden_subtree(node):
            continue
        kind = (node.attr("kind") or "subtitles").strip().lower()
        if kind != "subtitles":
            continue
        if not (node.attr("srclang") or "").strip():
            issues.append(_make_issue(
                "track-srclang",
                '<track kind="subtitles"> is missing a non-empty srclang attribute.',
                file_path,
                node.line,
                node.column,
                lines,
            ))
    return issues


def check_aria_braille_equivalent(root: HtmlNode, file_path: str, lines: list[str]) -> list[Issue]:
    issues: list[Issue] = []
    for node in root.walk():
        if node.tag.startswith("#") or _is_hidden_subtree(node):
            continue
        braille_label = (node.attr("aria-braillelabel") or "").strip()
        if braille_label and braille_label.lower() != "dynamic":
            has_alt = bool((node.attr("alt") or "").strip())
            if not _has_accessible_name(node) and not has_alt:
                issues.append(_make_issue(
                    "aria-braille-equivalent",
                    f"<{node.tag}> uses aria-braillelabel without a non-braille accessible name.",
                    file_path,
                    node.line,
                    node.column,
                    lines,
                ))
        braille_role = (node.attr("aria-brailleroledescription") or "").strip()
        if braille_role and braille_role.lower() != "dynamic":
            if not (node.attr("aria-roledescription") or "").strip():
                issues.append(_make_issue(
                    "aria-braille-equivalent",
                    f"<{node.tag}> uses aria-brailleroledescription without a non-empty aria-roledescription.",
                    file_path,
                    node.line,
                    node.column,
                    lines,
                ))
    return issues


def _accessible_name_text(node: HtmlNode, id_map: dict[str, HtmlNode]) -> str:
    aria_label = (node.attr("aria-label") or "").strip()
    if aria_label:
        return " ".join(aria_label.split())
    labelledby = (node.attr("aria-labelledby") or "").strip()
    if labelledby:
        if labelledby.lower() == "dynamic":
            return "dynamic"
        parts = [_accessible_text(id_map[ref]) for ref in labelledby.split() if ref in id_map]
        joined = " ".join(" ".join(parts).split())
        if joined:
            return joined
    text = _accessible_text(node, respect_aria_hidden=True)
    if text:
        return text
    for child in _iter_visible_descendants(node):
        if child.tag == "img" and _primary_role(child) not in {"presentation", "none"} and (child.attr("alt") or "").strip():
            return " ".join((child.attr("alt") or "").split())
        if child.tag == "svg" and _primary_role(child) not in {"presentation", "none"}:
            svg_label = (child.attr("aria-label") or "").strip()
            if svg_label:
                return " ".join(svg_label.split())
            for sub in child.children:
                if sub.tag == "title" and _accessible_text(sub):
                    return _accessible_text(sub)
    title = (node.attr("title") or "").strip()
    return " ".join(title.split()) if title else ""


def check_identical_links_same_purpose(root: HtmlNode, file_path: str, lines: list[str]) -> list[Issue]:
    id_map = _build_id_map(root)
    seen_by_name: dict[str, tuple[str, int]] = {}
    issues: list[Issue] = []
    for node in root.walk():
        if node.tag != "a" or not node.has_attr("href") or _is_hidden_subtree(node):
            continue
        if _primary_role(node) in {"presentation", "none"}:
            continue
        if (node.attr("aria-describedby") or "").strip():
            continue
        href = (node.attr("href") or "").strip()
        if not href or href == "#" or href.lower().startswith("javascript:") or href.lower() == "dynamic":
            continue
        name = _accessible_name_text(node, id_map)
        if not name or "dynamic" in name.lower():
            continue
        norm_name = name.casefold()
        prev = seen_by_name.get(norm_name)
        if prev is None:
            seen_by_name[norm_name] = (href, node.line)
        elif prev[0] != href:
            issues.append(_make_issue(
                "identical-links-same-purpose",
                f'Link text "{name}" points to "{href}" but was already used for "{prev[0]}" on line {prev[1]}.',
                file_path,
                node.line,
                node.column,
                lines,
            ))
    return issues


def check_no_autofocus(root: HtmlNode, file_path: str, lines: list[str]) -> list[Issue]:
    issues: list[Issue] = []
    for node in root.walk():
        if node.tag.startswith("#") or _is_hidden_subtree(node):
            continue
        if not node.has_attr("autofocus") or node.has_attr("disabled"):
            continue
        inside_dialog = False
        curr: HtmlNode | None = node
        while curr is not None and not curr.tag.startswith("#"):
            if curr.tag == "dialog" or _primary_role(curr) in {"dialog", "alertdialog"}:
                inside_dialog = True
                break
            curr = curr.parent
        if not inside_dialog:
            issues.append(_make_issue(
                "no-autofocus",
                f"<{node.tag}> uses autofocus outside a dialog, shifting keyboard focus unexpectedly.",
                file_path,
                node.line,
                node.column,
                lines,
            ))
    return issues


def check_label_title_only(root: HtmlNode, file_path: str, lines: list[str]) -> list[Issue]:
    all_nodes = root.walk()
    label_for_ids = _collect_label_for_ids(all_nodes)
    issues: list[Issue] = []
    for node in all_nodes:
        if node.tag not in {"input", "select", "textarea"} or _is_hidden_subtree(node):
            continue
        if _primary_role(node) in {"presentation", "none"}:
            continue
        if node.tag == "input":
            input_type = (node.attr("type") or "text").strip().lower()
            if input_type in {"hidden", "submit", "reset", "button", "image"}:
                continue
        title = (node.attr("title") or "").strip()
        if not title:
            continue
        node_id = (node.attr("id") or "").strip()
        has_proper_label = bool(
            (node.attr("aria-label") or "").strip()
            or (node.attr("aria-labelledby") or "").strip()
            or (node_id and node_id in label_for_ids)
            or _has_ancestor_tag(node, "label")
        )
        if not has_proper_label:
            issues.append(_make_issue(
                "label-title-only",
                f"<{node.tag}> relies solely on title='{title}' for its accessible label.",
                file_path,
                node.line,
                node.column,
                lines,
            ))
    return issues


def _direct_table_descendants(table: HtmlNode) -> list[HtmlNode]:
    """Return descendants belonging directly to table, stopping at nested <table>."""
    nodes: list[HtmlNode] = []
    stack = list(table.children)
    while stack:
        curr = stack.pop(0)
        if curr.tag == "table":
            continue
        nodes.append(curr)
        stack[0:0] = curr.children
    return nodes


def check_table_duplicate_name(root: HtmlNode, file_path: str, lines: list[str]) -> list[Issue]:
    issues: list[Issue] = []
    for table in root.walk():
        if table.tag != "table" or _is_hidden_subtree(table):
            continue
        if _primary_role(table) in {"presentation", "none"}:
            continue
        table_desc = _direct_table_descendants(table)
        caption = next((n for n in table_desc if n.tag == "caption" and not _is_hidden_node(n)), None)
        if caption is None:
            continue
        cap_text = " ".join(caption.full_text().split())
        if not cap_text or "dynamic" in cap_text.lower():
            continue
        cap_norm = cap_text.casefold()
        for attr_name in ("summary", "aria-label"):
            alt_text = " ".join((table.attr(attr_name) or "").split())
            if alt_text and alt_text.lower() != "dynamic" and alt_text.casefold() == cap_norm:
                issues.append(_make_issue(
                    "table-duplicate-name",
                    f"<table> <caption> duplicates {attr_name}='{alt_text}'.",
                    file_path,
                    table.line,
                    table.column,
                    lines,
                ))
                break
    return issues


def check_presentation_table_semantics(root: HtmlNode, file_path: str, lines: list[str]) -> list[Issue]:
    issues: list[Issue] = []
    for table in root.walk():
        if table.tag != "table" or _is_hidden_subtree(table):
            continue
        role = _primary_role(table)
        if role not in {"presentation", "none"}:
            continue
        if (table.attr("summary") or "").strip():
            issues.append(_make_issue(
                "presentation-table-semantics",
                f'<table role="{role}"> must not define a summary attribute.',
                file_path,
                table.line,
                table.column,
                lines,
            ))
        for desc in _direct_table_descendants(table):
            if _is_hidden_node(desc):
                continue
            if desc.tag in {"caption", "th"}:
                issues.append(_make_issue(
                    "presentation-table-semantics",
                    f'<{desc.tag}> semantic table element used inside <table role="{role}">.',
                    file_path,
                    desc.line,
                    desc.column,
                    lines,
                ))
            elif desc.tag == "td" and (desc.has_attr("scope") or desc.has_attr("headers")):
                bad_attr = "scope" if desc.has_attr("scope") else "headers"
                issues.append(_make_issue(
                    "presentation-table-semantics",
                    f'<td {bad_attr}> attribute used inside <table role="{role}">.',
                    file_path,
                    desc.line,
                    desc.column,
                    lines,
                ))
    return issues


def check_aria_deprecated_role(root: HtmlNode, file_path: str, lines: list[str]) -> list[Issue]:
    issues: list[Issue] = []
    for node in root.walk():
        if node.tag.startswith("#") or _is_hidden_subtree(node):
            continue
        raw_role = (node.attr("role") or "").strip().lower()
        if not raw_role:
            continue
        for token in raw_role.split():
            if token in _DEPRECATED_ARIA_ROLES:
                issues.append(_make_issue(
                    "aria-deprecated-role",
                    f'<{node.tag}> uses deprecated WAI-ARIA role="{token}".',
                    file_path,
                    node.line,
                    node.column,
                    lines,
                ))
                break
    return issues


def check_aria_errormessage_invalid(root: HtmlNode, file_path: str, lines: list[str]) -> list[Issue]:
    issues: list[Issue] = []
    for node in root.walk():
        if node.tag.startswith("#") or _is_hidden_subtree(node):
            continue
        err_ref = (node.attr("aria-errormessage") or "").strip()
        if not err_ref or err_ref.lower() == "dynamic":
            continue
        invalid_val = (node.attr("aria-invalid") or "").strip().lower()
        if invalid_val == "dynamic":
            continue
        if invalid_val not in {"true", "grammar", "spelling"}:
            issues.append(_make_issue(
                "aria-errormessage-invalid",
                f'<{node.tag}> uses aria-errormessage="{err_ref}" without aria-invalid="true" (or "grammar"/"spelling").',
                file_path,
                node.line,
                node.column,
                lines,
            ))
    return issues


_DISABLED_FORM_TAGS: frozenset[str] = frozenset({"button", "input", "select", "textarea", "fieldset"})


def check_focusable_disabled(root: HtmlNode, file_path: str, lines: list[str]) -> list[Issue]:
    issues: list[Issue] = []
    for node in root.walk():
        if node.tag not in _DISABLED_FORM_TAGS or _is_hidden_subtree(node):
            continue
        if not node.has_attr("disabled") or not node.has_attr("tabindex"):
            continue
        raw_tab = (node.attr("tabindex") or "").strip()
        if raw_tab.lower() == "dynamic":
            continue
        try:
            if int(raw_tab) >= 0:
                issues.append(_make_issue(
                    "focusable-disabled",
                    f'Disabled <{node.tag}> uses tabindex="{raw_tab}", making an inoperable control keyboard-focusable.',
                    file_path,
                    node.line,
                    node.column,
                    lines,
                ))
        except ValueError:
            continue
    return issues


def check_native_aria_conflict(root: HtmlNode, file_path: str, lines: list[str]) -> list[Issue]:
    issues: list[Issue] = []
    state_pairs = (
        ("disabled", "aria-disabled"),
        ("required", "aria-required"),
        ("readonly", "aria-readonly"),
        ("hidden", "aria-hidden"),
    )
    for node in root.walk():
        if node.tag.startswith("#"):
            continue
        if node.parent is not None and _is_hidden_subtree(node.parent):
            continue
        if (node.attr("aria-hidden") or "").strip().lower() == "true":
            continue
        for native_attr, aria_attr in state_pairs:
            if node.has_attr(native_attr):
                aria_val = (node.attr(aria_attr) or "").strip().lower()
                if aria_val == "false":
                    issues.append(_make_issue(
                        "native-aria-conflict",
                        f'<{node.tag}> has native {native_attr} attribute conflicting with {aria_attr}="false".',
                        file_path,
                        node.line,
                        node.column,
                        lines,
                    ))
        if (
            node.tag == "input"
            and (node.attr("type") or "").strip().lower() in {"checkbox", "radio"}
            and node.has_attr("checked")
            and (node.attr("aria-checked") or "").strip().lower() == "false"
        ):
            issues.append(_make_issue(
                "native-aria-conflict",
                '<input> has native checked attribute conflicting with aria-checked="false".',
                file_path,
                node.line,
                node.column,
                lines,
            ))
    return issues


_ARIA_ATTR_ALLOWED_ROLES: dict[str, frozenset[str]] = {
    "aria-pressed": frozenset({"button"}),
    "aria-checked": frozenset({
        "checkbox", "menuitemcheckbox", "menuitemradio", "option", "radio", "switch", "treeitem",
    }),
    "aria-selected": frozenset({
        "columnheader", "gridcell", "option", "row", "rowheader", "tab", "treeitem",
    }),
    "aria-sort": frozenset({"columnheader", "rowheader"}),
    "aria-valuenow": frozenset({"meter", "progressbar", "scrollbar", "separator", "slider", "spinbutton"}),
    "aria-valuemin": frozenset({"meter", "progressbar", "scrollbar", "separator", "slider", "spinbutton"}),
    "aria-valuemax": frozenset({"meter", "progressbar", "scrollbar", "separator", "slider", "spinbutton"}),
    "aria-valuetext": frozenset({"meter", "progressbar", "scrollbar", "separator", "slider", "spinbutton"}),
    "aria-multiline": frozenset({"searchbox", "textbox"}),
    "aria-multiselectable": frozenset({"grid", "listbox", "tablist", "tree", "treegrid"}),
    "aria-orientation": frozenset({
        "listbox", "menu", "menubar", "radiogroup", "scrollbar",
        "separator", "slider", "tablist", "toolbar", "tree", "treegrid",
    }),
    "aria-autocomplete": frozenset({"combobox", "searchbox", "textbox"}),
    "aria-placeholder": frozenset({"combobox", "searchbox", "spinbutton", "textbox"}),
    "aria-expanded": frozenset({
        "application", "button", "checkbox", "combobox", "columnheader", "gridcell",
        "link", "listbox", "menuitem", "menuitemcheckbox", "menuitemradio", "row",
        "rowheader", "switch", "tab", "treeitem",
    }),
    "aria-level": frozenset({"comment", "heading", "listitem", "row", "treeitem"}),
    "aria-posinset": frozenset({
        "article", "associationlistitemkey", "comment", "listitem", "menuitem",
        "menuitemcheckbox", "menuitemradio", "option", "radio", "row", "tab", "treeitem",
    }),
    "aria-setsize": frozenset({
        "article", "associationlistitemkey", "comment", "listitem", "menuitem",
        "menuitemcheckbox", "menuitemradio", "option", "radio", "row", "tab", "treeitem",
    }),
    "aria-colcount": frozenset({"grid", "table", "treegrid"}),
    "aria-rowcount": frozenset({"grid", "table", "treegrid"}),
    "aria-colindex": frozenset({"cell", "columnheader", "gridcell", "rowheader"}),
    "aria-rowindex": frozenset({"cell", "columnheader", "gridcell", "row", "rowheader"}),
    "aria-colspan": frozenset({"cell", "columnheader", "gridcell", "rowheader"}),
    "aria-rowspan": frozenset({"cell", "columnheader", "gridcell", "rowheader"}),
    "aria-colindextext": frozenset({"cell", "columnheader", "gridcell", "rowheader"}),
    "aria-rowindextext": frozenset({"cell", "columnheader", "gridcell", "row", "rowheader"}),
    "aria-readonly": frozenset({
        "checkbox", "columnheader", "combobox", "grid", "gridcell", "listbox",
        "radiogroup", "rowheader", "searchbox", "slider", "spinbutton", "switch",
        "textbox", "treegrid",
    }),
    "aria-activedescendant": frozenset({
        "application", "combobox", "grid", "group", "listbox", "menu", "menubar",
        "radiogroup", "row", "searchbox", "spinbutton", "tablist", "textbox",
        "toolbar", "tree", "treegrid",
    }),
}


def _implicit_aria_role(node: HtmlNode) -> str:
    """Return the implicit WAI-ARIA role for a native HTML element, or '' if none."""
    tag = node.tag
    if tag in {"button", "summary"}:
        return "button"
    if tag == "input":
        itype = (node.attr("type") or "text").strip().lower()
        if itype in {"button", "submit", "reset", "image"}:
            return "button"
        if itype == "checkbox":
            return "checkbox"
        if itype == "radio":
            return "radio"
        if itype == "range":
            return "slider"
        if itype == "number":
            return "spinbutton"
        if itype == "search":
            return "combobox" if node.has_attr("list") else "searchbox"
        if itype in {"text", "email", "tel", "url", "password", ""}:
            return "combobox" if node.has_attr("list") else "textbox"
        return ""
    if tag == "textarea":
        return "textbox"
    if tag == "select":
        if node.has_attr("multiple"):
            return "listbox"
        raw_size = (node.attr("size") or "").strip()
        try:
            if raw_size and int(raw_size) > 1:
                return "listbox"
        except ValueError:
            pass
        return "combobox"
    if tag == "option":
        return "option"
    if tag == "meter":
        return "meter"
    if tag == "progress":
        return "progressbar"
    if tag == "hr":
        return "separator"
    if tag == "th":
        scope = (node.attr("scope") or "").strip().lower()
        return "rowheader" if scope in {"row", "rowgroup"} else "columnheader"
    if tag == "td":
        anc = node.parent
        while anc is not None:
            if anc.tag == "table":
                return "gridcell" if _primary_role(anc) in {"grid", "treegrid"} else "cell"
            anc = anc.parent
        return "cell"
    if tag == "tr":
        return "row"
    if tag in {"ul", "ol", "menu"}:
        return "list"
    if tag == "li":
        return "listitem"
    if tag in {"h1", "h2", "h3", "h4", "h5", "h6"}:
        return "heading"
    if tag in {"a", "area"} and node.has_attr("href"):
        return "link"
    if tag == "img":
        return "" if (node.has_attr("alt") and (node.attr("alt") or "") == "") else "img"
    if tag == "nav":
        return "navigation"
    if tag == "main":
        return "main"
    if tag == "aside":
        return "complementary"
    if tag == "search":
        return "search"
    if tag in {"header", "footer"}:
        anc = node.parent
        while anc is not None:
            if anc.tag in _SECTIONING_TAGS:
                return ""
            anc = anc.parent
        return "banner" if tag == "header" else "contentinfo"
    if tag == "dialog":
        return "dialog"
    if tag == "table":
        return "table"
    if tag in {"section", "form"}:
        has_name = bool(
            (node.attr("aria-label") or "").strip()
            or (node.attr("aria-labelledby") or "").strip()
            or (node.attr("title") or "").strip()
        )
        if has_name:
            return "region" if tag == "section" else "form"
    return ""


def _effective_aria_role(node: HtmlNode) -> str | None:
    explicit = _primary_role(node)
    if explicit:
        return None if explicit == "dynamic" else explicit
    return _implicit_aria_role(node)


def check_aria_allowed_attr(root: HtmlNode, file_path: str, lines: list[str]) -> list[Issue]:
    issues: list[Issue] = []
    for node in root.walk():
        if node.tag.startswith("#") or _is_hidden_subtree(node):
            continue
        eff_role = _effective_aria_role(node)
        if eff_role is None:
            continue
        for attr_name in sorted(node.attrs):
            allowed_roles = _ARIA_ATTR_ALLOWED_ROLES.get(attr_name)
            if allowed_roles is None:
                continue
            raw_val = (node.attr(attr_name) or "").strip().lower()
            if raw_val == "dynamic":
                continue
            if eff_role not in allowed_roles:
                role_desc = f'role="{eff_role}"' if eff_role else f"<{node.tag}> (no matching ARIA role)"
                issues.append(_make_issue(
                    "aria-allowed-attr",
                    f"{attr_name} is not allowed on {role_desc}.",
                    file_path,
                    node.line,
                    node.column,
                    lines,
                ))
    return issues


def check_canvas_alt(root: HtmlNode, file_path: str, lines: list[str]) -> list[Issue]:
    issues: list[Issue] = []
    for node in root.walk():
        if node.tag != "canvas" or _is_hidden_subtree(node):
            continue
        if _primary_role(node) in {"presentation", "none"}:
            continue
        if not _has_accessible_name(node):
            issues.append(_make_issue(
                "canvas-alt",
                "<canvas> element has no accessible fallback content or label.",
                file_path,
                node.line,
                node.column,
                lines,
            ))
    return issues


def check_select_option_empty(root: HtmlNode, file_path: str, lines: list[str]) -> list[Issue]:
    issues: list[Issue] = []
    for node in root.walk():
        if node.tag != "option" or _is_hidden_subtree(node):
            continue
        if not _has_ancestor_tag(node, "select") or _has_ancestor_tag(node, "datalist"):
            continue
        if _primary_role(node) in {"presentation", "none"}:
            continue
        label_attr = (node.attr("label") or "").strip()
        if not label_attr and not node.full_text():
            issues.append(_make_issue(
                "select-option-empty",
                "<option> inside <select> has no visible text or label attribute.",
                file_path,
                node.line,
                node.column,
                lines,
            ))
    return issues


def check_table_caption_empty(root: HtmlNode, file_path: str, lines: list[str]) -> list[Issue]:
    issues: list[Issue] = []
    for table in root.walk():
        if table.tag != "table" or _is_hidden_subtree(table):
            continue
        if _primary_role(table) in {"presentation", "none"}:
            continue
        for desc in _direct_table_descendants(table):
            if desc.tag != "caption" or _is_hidden_node(desc):
                continue
            if not _has_accessible_name(desc):
                issues.append(_make_issue(
                    "table-caption-empty",
                    "<table> contains an empty <caption> element.",
                    file_path,
                    desc.line,
                    desc.column,
                    lines,
                ))
    return issues


def check_bdo_dir(root: HtmlNode, file_path: str, lines: list[str]) -> list[Issue]:
    issues: list[Issue] = []
    for node in root.walk():
        if node.tag != "bdo" or _is_hidden_subtree(node):
            continue
        raw_dir = (node.attr("dir") or "").strip().lower()
        if raw_dir == "dynamic":
            continue
        if raw_dir not in {"ltr", "rtl"}:
            issues.append(_make_issue(
                "bdo-dir",
                '<bdo> element is missing a valid dir="ltr" or dir="rtl" attribute.',
                file_path,
                node.line,
                node.column,
                lines,
            ))
    return issues


_PASTE_BLOCK_RE = re.compile(r"(?:return\s+false\b|preventdefault\b)", re.IGNORECASE)
_ARIA_UNSUPPORTED_TAGS: frozenset[str] = frozenset({
    "head", "meta", "link", "script", "style", "title", "base", "template", "noscript",
})


def check_accessible_auth_paste(root: HtmlNode, file_path: str, lines: list[str]) -> list[Issue]:
    issues: list[Issue] = []
    for node in root.walk():
        if node.tag not in {"input", "textarea", "form"} or _is_hidden_subtree(node):
            continue
        if not node.has_attr("onpaste"):
            continue
        raw_paste = (node.attr("onpaste") or "").strip()
        if not raw_paste or raw_paste.lower() == "dynamic":
            continue
        if _PASTE_BLOCK_RE.search(raw_paste) or raw_paste.lower() == "false":
            issues.append(_make_issue(
                "accessible-auth-paste",
                f"<{node.tag}> blocks pasting via onpaste, preventing password managers and users from pasting credentials.",
                file_path,
                node.line,
                node.column,
                lines,
            ))
    return issues


def check_anchor_is_valid(root: HtmlNode, file_path: str, lines: list[str]) -> list[Issue]:
    issues: list[Issue] = []
    for node in root.walk():
        if node.tag != "a" or _is_hidden_subtree(node):
            continue
        if _primary_role(node) in {"button", "presentation", "none"}:
            continue
        if not node.has_attr("href"):
            if node.has_attr("onclick"):
                issues.append(_make_issue(
                    "anchor-is-valid",
                    "<a> with onclick handler is missing an href attribute; use <button type=\"button\"> instead.",
                    file_path,
                    node.line,
                    node.column,
                    lines,
                ))
            continue
        href = (node.attr("href") or "").strip()
        href_low = href.lower()
        if href_low == "dynamic":
            continue
        if href == "" or href == "#" or href_low.startswith("javascript:"):
            issues.append(_make_issue(
                "anchor-is-valid",
                f'<a> uses invalid placeholder href="{href}"; provide a valid destination URL or use <button>.',
                file_path,
                node.line,
                node.column,
                lines,
            ))
    return issues


def check_no_redundant_role(root: HtmlNode, file_path: str, lines: list[str]) -> list[Issue]:
    issues: list[Issue] = []
    for node in root.walk():
        if node.tag.startswith("#") or _is_hidden_subtree(node):
            continue
        explicit = _primary_role(node)
        if not explicit or explicit == "dynamic":
            continue
        implicit = _implicit_aria_role(node)
        if implicit and explicit == implicit:
            issues.append(_make_issue(
                "no-redundant-role",
                f'<{node.tag}> has redundant role="{explicit}" that matches its implicit native semantics.',
                file_path,
                node.line,
                node.column,
                lines,
            ))
    return issues


_LABELABLE_TAGS: frozenset[str] = frozenset({
    "button", "input", "meter", "output", "progress", "select", "textarea",
})
_TABINDEX_INT_RE = re.compile(r"^[+-]?\d+$")


def check_html_dir_valid(root: HtmlNode, file_path: str, lines: list[str]) -> list[Issue]:
    issues: list[Issue] = []
    for node in root.walk():
        if node.tag.startswith("#") or node.tag == "bdo" or _is_hidden_subtree(node):
            continue
        if not node.has_attr("dir"):
            continue
        raw_dir = (node.attr("dir") or "").strip().lower()
        if raw_dir == "dynamic":
            continue
        if raw_dir not in {"ltr", "rtl", "auto"}:
            issues.append(_make_issue(
                "html-dir-valid",
                f'<{node.tag}> has invalid dir="{node.attr("dir") or ""}"; expected "ltr", "rtl", or "auto".',
                file_path,
                node.line,
                node.column,
                lines,
            ))
    return issues


def check_tabindex_valid(root: HtmlNode, file_path: str, lines: list[str]) -> list[Issue]:
    issues: list[Issue] = []
    for node in root.walk():
        if node.tag.startswith("#") or _is_hidden_subtree(node):
            continue
        if not node.has_attr("tabindex"):
            continue
        raw_tab = (node.attr("tabindex") or "").strip()
        if raw_tab.lower() == "dynamic":
            continue
        if not _TABINDEX_INT_RE.match(raw_tab):
            issues.append(_make_issue(
                "tabindex-valid",
                f'<{node.tag}> has invalid tabindex="{node.attr("tabindex") or ""}"; expected an integer.',
                file_path,
                node.line,
                node.column,
                lines,
            ))
    return issues


def check_label_for_exists(root: HtmlNode, file_path: str, lines: list[str]) -> list[Issue]:
    id_map = _build_id_map(root)
    issues: list[Issue] = []
    for node in root.walk():
        if node.tag != "label" or _is_hidden_subtree(node):
            continue
        if not node.has_attr("for"):
            continue
        target_id = (node.attr("for") or "").strip()
        if target_id.lower() == "dynamic":
            continue
        if not target_id:
            issues.append(_make_issue(
                "label-for-exists",
                '<label> has an empty for attribute.',
                file_path,
                node.line,
                node.column,
                lines,
            ))
            continue
        target = id_map.get(target_id)
        if target is None:
            issues.append(_make_issue(
                "label-for-exists",
                f'<label for="{target_id}"> references missing element id "{target_id}".',
                file_path,
                node.line,
                node.column,
                lines,
            ))
            continue
        is_hidden_input = target.tag == "input" and (target.attr("type") or "").strip().lower() == "hidden"
        is_custom = "-" in target.tag
        if (target.tag not in _LABELABLE_TAGS and not is_custom) or is_hidden_input:
            issues.append(_make_issue(
                "label-for-exists",
                f'<label for="{target_id}"> points to non-labelable <{target.tag}>.',
                file_path,
                node.line,
                node.column,
                lines,
            ))
    return issues


def check_aria_owns_cycle(root: HtmlNode, file_path: str, lines: list[str]) -> list[Issue]:
    issues: list[Issue] = []
    for node in root.walk():
        if node.tag.startswith("#") or _is_hidden_subtree(node):
            continue
        raw_owns = (node.attr("aria-owns") or "").strip()
        if not raw_owns or raw_owns.lower() == "dynamic":
            continue
        ancestor_ids: set[str] = set()
        curr: HtmlNode | None = node
        while curr is not None and not curr.tag.startswith("#"):
            cid = (curr.attr("id") or "").strip()
            if cid:
                ancestor_ids.add(cid)
            curr = curr.parent
        circular = [tok for tok in raw_owns.split() if tok != "dynamic" and tok in ancestor_ids]
        if circular:
            issues.append(_make_issue(
                "aria-owns-cycle",
                f"<{node.tag}> aria-owns creates a circular reference to self/ancestor id(s): {', '.join(circular)}.",
                file_path,
                node.line,
                node.column,
                lines,
            ))
    return issues


def check_aria_unsupported_elements(root: HtmlNode, file_path: str, lines: list[str]) -> list[Issue]:
    issues: list[Issue] = []
    for node in root.walk():
        is_hidden_input = node.tag == "input" and (node.attr("type") or "").strip().lower() == "hidden"
        if node.tag not in _ARIA_UNSUPPORTED_TAGS and not is_hidden_input:
            continue
        bad_attrs = [
            attr for attr in sorted(node.attrs)
            if attr == "role" or attr.startswith("aria-")
        ]
        if bad_attrs:
            tag_desc = '<input type="hidden">' if is_hidden_input else f"<{node.tag}>"
            issues.append(_make_issue(
                "aria-unsupported-elements",
                f"Non-rendered {tag_desc} element must not carry ARIA attributes ({', '.join(bad_attrs)}).",
                file_path,
                node.line,
                node.column,
                lines,
            ))
    return issues


_DEDICATED_NAMED_ROLES: frozenset[str] = (
    _ARIA_COMMAND_ROLES
    | _ARIA_TOGGLE_INPUT_ROLES
    | _ARIA_VALUE_INPUT_ROLES
    | frozenset({"treeitem", "tooltip", "dialog", "alertdialog", "meter", "progressbar", "img", "presentation", "none"})
)
_NATIVE_NAMED_TAGS: frozenset[str] = frozenset({
    "a", "area", "button", "input", "select", "textarea", "summary", "iframe",
})


def _find_focusable_descendant(node: HtmlNode) -> HtmlNode | None:
    for desc in node.walk():
        if desc is node or _is_hidden_subtree(desc):
            continue
        if _is_keyboard_focusable(desc):
            return desc
    return None


def check_aria_text(root: HtmlNode, file_path: str, lines: list[str]) -> list[Issue]:
    issues: list[Issue] = []
    for node in root.walk():
        if node.tag.startswith("#") or _is_hidden_subtree(node):
            continue
        if _primary_role(node) != "text":
            continue
        desc = _find_focusable_descendant(node)
        if desc is not None:
            issues.append(_make_issue(
                "aria-text",
                f'<{node.tag} role="text"> contains focusable <{desc.tag}> descendant.',
                file_path,
                node.line,
                node.column,
                lines,
            ))
    return issues


_PRESENTATIONAL_CHILDREN_ROLES: frozenset[str] = frozenset({"img", "progressbar", "meter"})


def check_role_img_focusable(root: HtmlNode, file_path: str, lines: list[str]) -> list[Issue]:
    issues: list[Issue] = []
    for node in root.walk():
        if node.tag.startswith("#") or _is_hidden_subtree(node):
            continue
        role = _primary_role(node)
        if role not in _PRESENTATIONAL_CHILDREN_ROLES:
            continue
        desc = _find_focusable_descendant(node)
        if desc is not None:
            issues.append(_make_issue(
                "role-img-focusable",
                f'<{node.tag} role="{role}"> has presentational children and must not contain focusable <{desc.tag}>.',
                file_path,
                node.line,
                node.column,
                lines,
            ))
    return issues


def check_frame_title(root: HtmlNode, file_path: str, lines: list[str]) -> list[Issue]:
    issues: list[Issue] = []
    for node in root.walk():
        if node.tag != "frame" or _is_hidden_subtree(node):
            continue
        if _primary_role(node) in {"presentation", "none"}:
            continue
        has_name = bool(
            (node.attr("title") or "").strip()
            or (node.attr("aria-label") or "").strip()
            or (node.attr("aria-labelledby") or "").strip()
        )
        if not has_name:
            issues.append(_make_issue(
                "frame-title",
                "<frame> element is missing a non-empty title attribute.",
                file_path,
                node.line,
                node.column,
                lines,
            ))
    return issues


def check_css_orientation_lock(root: HtmlNode, file_path: str, lines: list[str]) -> list[Issue]:
    issues: list[Issue] = []
    base_dir = Path(file_path).parent if file_path else None
    visited: set[Path] = set()
    for node in root.walk():
        css_text = ""
        if node.tag == "style":
            css_text = " ".join(node.text_parts)
            if base_dir is not None:
                css_text = expand_css_imports(css_text, base_dir, visited=visited)
        elif node.tag == "link" and base_dir is not None:
            rel_tokens = (node.attr("rel") or "").strip().lower().split()
            href = (node.attr("href") or "").strip()
            if "stylesheet" in rel_tokens and href:
                css_text = load_stylesheet_file(href, base_dir, visited=visited)
        if not css_text:
            continue
        for sel, reason in find_orientation_lock_rules(css_text):
            issues.append(_make_issue(
                "css-orientation-lock",
                f"CSS @media orientation rule on '{sel}' locks orientation via {reason}.",
                file_path,
                node.line,
                node.column,
                lines,
            ))
    return issues


def check_aria_conditional_attr(root: HtmlNode, file_path: str, lines: list[str]) -> list[Issue]:
    issues: list[Issue] = []
    for node in root.walk():
        if node.tag.startswith("#") or _is_hidden_subtree(node):
            continue
        eff_role = _effective_aria_role(node)
        if eff_role == "row" and node.has_attr("aria-expanded"):
            raw_exp = (node.attr("aria-expanded") or "").strip().lower()
            if raw_exp != "dynamic":
                anc = node.parent
                in_treegrid = False
                while anc is not None and not anc.tag.startswith("#"):
                    anc_role = _effective_aria_role(anc)
                    if anc_role in {"table", "grid", "treegrid"}:
                        in_treegrid = anc_role == "treegrid"
                        break
                    anc = anc.parent
                if not in_treegrid:
                    issues.append(_make_issue(
                        "aria-conditional-attr",
                        f'<{node.tag}> with role="row" uses aria-expanded outside a role="treegrid" container.',
                        file_path,
                        node.line,
                        node.column,
                        lines,
                    ))
        if eff_role == "option" and node.has_attr("aria-checked") and node.has_attr("aria-selected"):
            raw_chk = (node.attr("aria-checked") or "").strip().lower()
            raw_sel = (node.attr("aria-selected") or "").strip().lower()
            if "dynamic" not in {raw_chk, raw_sel}:
                issues.append(_make_issue(
                    "aria-conditional-attr",
                    f'<{node.tag}> with role="option" must not combine aria-checked and aria-selected.',
                    file_path,
                    node.line,
                    node.column,
                    lines,
                ))
    return issues


def check_embed_alt(root: HtmlNode, file_path: str, lines: list[str]) -> list[Issue]:
    issues: list[Issue] = []
    for node in root.walk():
        if node.tag != "embed" or _is_hidden_subtree(node):
            continue
        if _primary_role(node) in {"presentation", "none"}:
            continue
        has_name = bool(
            (node.attr("title") or "").strip()
            or (node.attr("aria-label") or "").strip()
            or (node.attr("aria-labelledby") or "").strip()
        )
        if not has_name:
            issues.append(_make_issue(
                "embed-alt",
                "<embed> element is missing an accessible name (title, aria-label, or aria-labelledby).",
                file_path,
                node.line,
                node.column,
                lines,
            ))
    return issues


def check_focusable_no_name(root: HtmlNode, file_path: str, lines: list[str]) -> list[Issue]:
    issues: list[Issue] = []
    for node in root.walk():
        if node.tag.startswith("#") or node.tag in _NATIVE_NAMED_TAGS or _is_hidden_subtree(node):
            continue
        if not node.has_attr("tabindex"):
            continue
        raw_tab = (node.attr("tabindex") or "").strip()
        if not _TABINDEX_INT_RE.match(raw_tab) or int(raw_tab) < 0:
            continue
        role = _primary_role(node)
        if role in _DEDICATED_NAMED_ROLES:
            continue
        if not _has_accessible_name(node):
            issues.append(_make_issue(
                "focusable-no-name",
                f'Focusable <{node.tag} tabindex="{raw_tab}"> has no discernible text or accessible name.',
                file_path,
                node.line,
                node.column,
                lines,
            ))
    return issues


def check_label_multiple_controls(root: HtmlNode, file_path: str, lines: list[str]) -> list[Issue]:
    issues: list[Issue] = []
    for node in root.walk():
        if node.tag != "label" or _is_hidden_subtree(node):
            continue
        controls: list[HtmlNode] = []
        stack = list(node.children)
        while stack:
            curr = stack.pop(0)
            if curr.tag == "label" or _is_hidden_node(curr):
                continue
            is_hidden_input = curr.tag == "input" and (curr.attr("type") or "").strip().lower() == "hidden"
            if curr.tag in _LABELABLE_TAGS and not is_hidden_input:
                controls.append(curr)
            stack[0:0] = curr.children
        if len(controls) > 1:
            issues.append(_make_issue(
                "label-multiple-controls",
                f"<label> wraps {len(controls)} form controls; associate each <label> with at most one control.",
                file_path,
                node.line,
                node.column,
                lines,
            ))
    return issues


def check_valid_lang(root: HtmlNode, file_path: str, lines: list[str]) -> list[Issue]:
    issues: list[Issue] = []
    for node in root.walk():
        if node.tag.startswith("#") or node.tag == "html" or _is_hidden_subtree(node):
            continue
        if not node.has_attr("lang"):
            continue
        raw_lang = (node.attr("lang") or "").strip()
        if not raw_lang or raw_lang.lower() == "dynamic":
            continue
        if not _BCP47_TAG_RE.match(raw_lang):
            issues.append(_make_issue(
                "valid-lang",
                f'<{node.tag}> has invalid BCP 47 language tag lang="{raw_lang}".',
                file_path,
                node.line,
                node.column,
                lines,
            ))
    return issues


def check_fieldset_legend_first(root: HtmlNode, file_path: str, lines: list[str]) -> list[Issue]:
    issues: list[Issue] = []
    for node in root.walk():
        if node.tag != "fieldset" or _is_hidden_subtree(node):
            continue
        if _primary_role(node) in {"presentation", "none"}:
            continue
        elem_children = [c for c in node.children if not c.tag.startswith("#")]
        if not elem_children:
            continue
        if elem_children[0].tag == "legend":
            continue
        # Find first <legend> belonging directly to this <fieldset> (stop at nested <fieldset>)
        first_legend: HtmlNode | None = None
        stack = list(elem_children)
        while stack:
            curr = stack.pop(0)
            if curr.tag == "fieldset":
                continue
            if curr.tag == "legend":
                first_legend = curr
                break
            stack[0:0] = [c for c in curr.children if not c.tag.startswith("#")]
        if first_legend is not None:
            issues.append(_make_issue(
                "fieldset-legend-first",
                "<legend> must be the first child element inside <fieldset>.",
                file_path,
                first_legend.line,
                first_legend.column,
                lines,
            ))
    return issues


def check_figcaption_empty(root: HtmlNode, file_path: str, lines: list[str]) -> list[Issue]:
    issues: list[Issue] = []
    for node in root.walk():
        if node.tag != "figcaption" or _is_hidden_subtree(node):
            continue
        if _primary_role(node) in {"presentation", "none"}:
            continue
        if not _has_accessible_name(node):
            issues.append(_make_issue(
                "figcaption-empty",
                "<figcaption> element has no discernible text or accessible name.",
                file_path,
                node.line,
                node.column,
                lines,
            ))
    return issues


def check_usemap_exists(root: HtmlNode, file_path: str, lines: list[str]) -> list[Issue]:
    map_names: set[str] = set()
    all_nodes = root.walk()
    for node in all_nodes:
        if node.tag == "map":
            for attr_key in ("name", "id"):
                val = (node.attr(attr_key) or "").strip()
                if val:
                    map_names.add(val)

    issues: list[Issue] = []
    for node in all_nodes:
        if node.tag not in {"img", "object"} or _is_hidden_subtree(node):
            continue
        if not node.has_attr("usemap"):
            continue
        raw_usemap = (node.attr("usemap") or "").strip()
        if raw_usemap.lower() == "dynamic":
            continue
        if not raw_usemap.startswith("#") or len(raw_usemap) == 1:
            issues.append(_make_issue(
                "usemap-exists",
                f'<{node.tag}> has invalid usemap="{raw_usemap}"; expected "#map-name".',
                file_path,
                node.line,
                node.column,
                lines,
            ))
            continue
        target_name = raw_usemap[1:]
        if target_name not in map_names:
            issues.append(_make_issue(
                "usemap-exists",
                f'<{node.tag} usemap="{raw_usemap}"> references missing <map name="{target_name}">.',
                file_path,
                node.line,
                node.column,
                lines,
            ))
    return issues


ALL_RULE_CHECKS: dict[str, RuleFunc] = {
    "html-lang": check_html_lang,
    "html-lang-valid": check_html_lang_valid,
    "page-title": check_page_title,
    "img-alt": check_img_alt,
    "input-image-alt": check_input_image_alt,
    "area-alt": check_area_alt,
    "server-image-map": check_server_image_map,
    "object-alt": check_object_alt,
    "svg-img-alt": check_svg_img_alt,
    "role-img-alt": check_role_img_alt,
    "form-label": check_form_label,
    "autocomplete-valid": check_autocomplete_valid,
    "meter-progressbar-name": check_meter_progressbar_name,
    "heading-order": check_heading_order,
    "heading-empty": check_heading_empty,
    "link-name": check_link_name,
    "button-name": check_button_name,
    "label-content-name-mismatch": check_label_content_name_mismatch,
    "nested-interactive": check_nested_interactive,
    "clickable-non-interactive": check_clickable_non_interactive,
    "dialog-name": check_dialog_name,
    "landmark-main": check_landmark_main,
    "landmark-nesting": check_landmark_nesting,
    "landmark-unique": check_landmark_unique,
    "list-structure": check_list_structure,
    "definition-list": check_definition_list,
    "meta-viewport-zoom": check_meta_viewport_zoom,
    "meta-refresh": check_meta_refresh,
    "no-marquee-blink": check_no_marquee_blink,
    "duplicate-id": check_duplicate_id,
    "accesskey-duplicate": check_accesskey_duplicate,
    "iframe-title": check_iframe_title,
    "media-captions": check_media_captions,
    "media-autoplay": check_media_autoplay,
    "table-headers": check_table_headers,
    "td-headers-attr": check_td_headers_attr,
    "aria-valid-attr": check_aria_valid_attr,
    "aria-required-attr": check_aria_required_attr,
    "aria-valid-role": check_aria_valid_role,
    "aria-reference-exists": check_aria_reference_exists,
    "aria-hidden-focus": check_aria_hidden_focus,
    "aria-command-name": check_aria_command_name,
    "aria-input-field-name": check_aria_input_field_name,
    "aria-prohibited-attr": check_aria_prohibited_attr,
    "aria-required-parent": check_aria_required_parent,
    "aria-required-children": check_aria_required_children,
    "fieldset-legend": check_fieldset_legend,
    "summary-name": check_summary_name,
    "aria-hidden-body": check_aria_hidden_body,
    "presentation-role-conflict": check_presentation_role_conflict,
    "empty-table-header": check_empty_table_header,
    "aria-treeitem-name": check_aria_treeitem_name,
    "aria-tooltip-name": check_aria_tooltip_name,
    "image-redundant-alt": check_image_redundant_alt,
    "scrollable-region-focusable": check_scrollable_region_focusable,
    "html-xml-lang-mismatch": check_html_xml_lang_mismatch,
    "avoid-inline-spacing": check_avoid_inline_spacing,
    "aria-roledescription": check_aria_roledescription,
    "aria-numeric-range": check_aria_numeric_range,
    "aria-activedescendant-has-tabindex": check_aria_activedescendant_has_tabindex,
    "optgroup-label": check_optgroup_label,
    "link-in-text-block": check_link_in_text_block,
    "table-scope-attr": check_table_scope_attr,
    "form-field-multiple-labels": check_form_field_multiple_labels,
    "iframe-unique-name": check_iframe_unique_name,
    "aria-modal-dialog": check_aria_modal_dialog,
    "label-empty": check_label_empty,
    "img-alt-placeholder": check_img_alt_placeholder,
    "aria-level-valid": check_aria_level_valid,
    "region-name": check_region_name,
    "details-summary": check_details_summary,
    "track-srclang": check_track_srclang,
    "aria-braille-equivalent": check_aria_braille_equivalent,
    "identical-links-same-purpose": check_identical_links_same_purpose,
    "no-autofocus": check_no_autofocus,
    "label-title-only": check_label_title_only,
    "table-duplicate-name": check_table_duplicate_name,
    "presentation-table-semantics": check_presentation_table_semantics,
    "aria-deprecated-role": check_aria_deprecated_role,
    "aria-errormessage-invalid": check_aria_errormessage_invalid,
    "focusable-disabled": check_focusable_disabled,
    "native-aria-conflict": check_native_aria_conflict,
    "aria-allowed-attr": check_aria_allowed_attr,
    "canvas-alt": check_canvas_alt,
    "select-option-empty": check_select_option_empty,
    "table-caption-empty": check_table_caption_empty,
    "bdo-dir": check_bdo_dir,
    "accessible-auth-paste": check_accessible_auth_paste,
    "anchor-is-valid": check_anchor_is_valid,
    "no-redundant-role": check_no_redundant_role,
    "aria-unsupported-elements": check_aria_unsupported_elements,
    "html-dir-valid": check_html_dir_valid,
    "tabindex-valid": check_tabindex_valid,
    "label-for-exists": check_label_for_exists,
    "aria-owns-cycle": check_aria_owns_cycle,
    "aria-text": check_aria_text,
    "embed-alt": check_embed_alt,
    "focusable-no-name": check_focusable_no_name,
    "label-multiple-controls": check_label_multiple_controls,
    "valid-lang": check_valid_lang,
    "fieldset-legend-first": check_fieldset_legend_first,
    "figcaption-empty": check_figcaption_empty,
    "usemap-exists": check_usemap_exists,
    "frame-title": check_frame_title,
    "css-orientation-lock": check_css_orientation_lock,
    "role-img-focusable": check_role_img_focusable,
    "aria-conditional-attr": check_aria_conditional_attr,
    "skip-link": check_skip_link,
    "tabindex-positive": check_tabindex_positive,
    "color-contrast": check_color_contrast,
    "target-size": check_target_size,
    "focus-appearance": check_focus_appearance,
}


def run_rules(
    root: HtmlNode,
    file_path: str,
    html_text: str,
    disabled_rules: set[str] | None = None,
) -> list[Issue]:
    """Run enabled WCAG rules on a parsed HTML tree and return sorted issues."""
    lines = html_text.splitlines()
    disabled = disabled_rules or set()
    issues: list[Issue] = []
    for rule_id, check in ALL_RULE_CHECKS.items():
        if rule_id in disabled:
            continue
        issues.extend(check(root, file_path, lines))
    issues.sort(key=lambda i: (i.line, i.column, i.rule_id))
    return issues
