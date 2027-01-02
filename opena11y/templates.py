"""Template adapters for extracting auditable HTML trees from JSX, TSX, Vue, Svelte, and Astro files."""

from __future__ import annotations

import re


TEMPLATE_EXTENSIONS = frozenset({".jsx", ".tsx", ".vue", ".svelte", ".astro"})

COMPONENT_ONLY_SKIP_RULES = frozenset({
    "html-lang",
    "page-title",
    "landmark-main",
    "skip-link",
    "aria-required-parent",
})

_JSX_ATTR_MAP = {
    "classname": "class",
    "htmlfor": "for",
    "tabindex": "tabindex",
    "readonly": "readonly",
    "arialabel": "aria-label",
    "arialabelledby": "aria-labelledby",
    "ariadescribedby": "aria-describedby",
    "autocomplete": "autocomplete",
    "srclang": "srclang",
    "httpequiv": "http-equiv",
    "charset": "charset",
    "crossorigin": "crossorigin",
    "usemap": "usemap",
    "ismap": "ismap",
    "accesskey": "accesskey",
    "colspan": "colspan",
    "rowspan": "rowspan",
    "autoplay": "autoplay",
    "autofocus": "autofocus",
    "muted": "muted",
    "disabled": "disabled",
    "inert": "inert",
    "contenteditable": "contenteditable",
    "frameborder": "frameborder",
    "datetime": "datetime",
    "onclick": "onclick",
    "onkeydown": "onkeydown",
    "onkeyup": "onkeyup",
    "onkeypress": "onkeypress",
    "onpaste": "onpaste",
}

_VUE_TEMPLATE_OPEN_RE = re.compile(r"<template(?:\s[^>]*)?>", re.IGNORECASE)
_VUE_TEMPLATE_CLOSE_RE = re.compile(r"</template\s*>", re.IGNORECASE)
_VUE_BIND_ATTR_RE = re.compile(
    r"(?<!\S)(?:v-bind:|:)([a-zA-Z0-9_-]+)\s*=\s*(['\"])(.*?)\2",
    re.DOTALL,
)
_VUE_EVENT_ATTR_RE = re.compile(
    r"(?<!\S)(?:v-on:|@)(click|keydown|keyup|keypress|paste)((?:\.[a-zA-Z0-9_-]+)*)\s*=\s*(['\"])(.*?)\3",
    re.IGNORECASE | re.DOTALL,
)
_PASTE_BLOCK_EXPR_RE = re.compile(r"(?:preventdefault|return\s+false\b)", re.IGNORECASE)
_VUE_TEXT_DIRECTIVE_TAG_RE = re.compile(
    r"<([a-zA-Z][a-zA-Z0-9-]*)(\s+[^>]*?(?<![a-zA-Z0-9_:-])(?:v-text|v-html)\s*=\s*(?:\"[^\"]*\"|'[^']*')[^>]*?)(?<!/)>",
    re.IGNORECASE | re.DOTALL,
)
_VUE_INTERPOLATION_RE = re.compile(r"\{\{.*?\}\}", re.DOTALL)
_NUMERIC_LITERAL_RE = re.compile(r"^[+-]?(?:\d+(?:\.\d+)?|\.\d+)$")
_SVELTE_SCRIPT_RE = re.compile(r"<script(?:\s[^>]*)?>.*?</script\s*>", re.IGNORECASE | re.DOTALL)
_ASTRO_FRONTMATTER_RE = re.compile(r"\A[ \t]*---[ \t]*\r?\n.*?\r?\n---(?=[ \t]*(?:\r?\n|$))", re.DOTALL)
_ASTRO_SCRIPT_RE = re.compile(r"<script(?:\s[^>]*)?>.*?</script\s*>", re.IGNORECASE | re.DOTALL)
_SVELTE_SHORTHAND_ATTRS = frozenset({
    "alt", "title", "id", "for", "href", "src", "role", "autocomplete", "type",
    "tabindex", "accesskey", "headers", "lang", "dir", "value", "disabled",
    "hidden", "inert", "muted", "autoplay", "autofocus", "readonly",
})

_HTML_TAG_NAMES = frozenset({
    "a", "abbr", "address", "area", "article", "aside", "audio",
    "b", "base", "bdi", "bdo", "blockquote", "body", "br", "button",
    "canvas", "caption", "cite", "code", "col", "colgroup",
    "data", "datalist", "dd", "del", "details", "dfn", "dialog", "div", "dl", "dt",
    "em", "embed",
    "fieldset", "figcaption", "figure", "footer", "form",
    "h1", "h2", "h3", "h4", "h5", "h6", "head", "header", "hgroup", "hr", "html",
    "i", "iframe", "img", "input", "ins",
    "kbd",
    "label", "legend", "li", "link",
    "main", "map", "mark", "menu", "meta", "meter",
    "nav", "noscript",
    "object", "ol", "optgroup", "option", "output",
    "p", "param", "picture", "pre", "progress",
    "q",
    "rp", "rt", "ruby",
    "s", "samp", "script", "search", "section", "select", "slot", "small", "source",
    "span", "strong", "style", "sub", "summary", "sup", "svg",
    "table", "tbody", "td", "template", "textarea", "tfoot", "th", "thead", "time",
    "title", "tr", "track",
    "u", "ul",
    "var", "video",
    "wbr",
})


def _preserve_newlines(text: str) -> str:
    return "\n" * text.count("\n")


_VUE_STYLE_BLOCK_RE = re.compile(r"<style(?:\s[^>]*)?>.*?</style\s*>", re.IGNORECASE | re.DOTALL)
_NON_CSS_STYLE_RE = re.compile(
    r"^<style\b[^>]*?(?:(?<![a-zA-Z0-9_:-])src\s*=|(?<![a-zA-Z0-9_:-])lang\s*=\s*(['\"])\s*(?:scss|sass|less|stylus|postcss)\s*\1)",
    re.IGNORECASE,
)


def _extract_vue_styles(segment: str) -> str:
    """Preserve plain CSS <style> blocks in Vue SFC segments while keeping line offsets."""
    out: list[str] = []
    cursor = 0
    for match in _VUE_STYLE_BLOCK_RE.finditer(segment):
        out.append(_preserve_newlines(segment[cursor : match.start()]))
        block = match.group(0)
        if _NON_CSS_STYLE_RE.match(block):
            out.append(_preserve_newlines(block))
        else:
            out.append(block)
        cursor = match.end()
    out.append(_preserve_newlines(segment[cursor:]))
    return "".join(out)


def _extract_vue_template(source: str) -> str:
    """Extract <template>...</template> and CSS <style> blocks while preserving line numbers."""
    open_match = _VUE_TEMPLATE_OPEN_RE.search(source)
    if not open_match:
        return ""
    close_matches = list(_VUE_TEMPLATE_CLOSE_RE.finditer(source, open_match.end()))
    if not close_matches:
        return ""
    close_match = close_matches[-1]
    before_styles = _extract_vue_styles(source[: open_match.start()])
    tpl_open_newlines = _preserve_newlines(source[open_match.start() : open_match.end()])
    inner = source[open_match.end() : close_match.start()]
    after_styles = _extract_vue_styles(source[close_match.end() :])

    def _replace_bind(match: re.Match[str]) -> str:
        attr_name = match.group(1).lower()
        val = match.group(3).strip()
        if attr_name.startswith("aria-") or attr_name in {
            "alt", "title", "for", "href", "src", "role", "autocomplete", "type", "id",
            "accesskey", "headers", "lang", "dir", "value", "usemap",
        }:
            # Preserve string literal if quoted inside binding, otherwise mark dynamic
            if (val.startswith("'") and val.endswith("'")) or (val.startswith('"') and val.endswith('"')):
                literal = val[1:-1].replace('"', "&quot;")
                return f'{attr_name}="{literal}"'
            if attr_name.startswith("aria-") and (val in ("true", "false") or _NUMERIC_LITERAL_RE.match(val)):
                return f'{attr_name}="{val}"'
            return f'{attr_name}="dynamic"'
        if attr_name == "style" and val.startswith("{") and val.endswith("}"):
            css_decl = _extract_jsx_style_css(val)
            newlines = _preserve_newlines(match.group(0))
            if css_decl:
                return f'style="{css_decl}"{newlines}'
            return newlines
        if attr_name in {"muted", "autoplay", "autofocus", "hidden", "disabled", "readonly", "ismap", "inert"}:
            if val in ("true", "'true'", '"true"'):
                return f"{attr_name}{_preserve_newlines(match.group(0))}"
            return _preserve_newlines(match.group(0))
        if attr_name == "tabindex" and val.lstrip("-").isdigit():
            return f'tabindex="{val}"'
        return _preserve_newlines(match.group(0))

    def _replace_event(match: re.Match[str]) -> str:
        event_name = match.group(1).lower()
        modifiers = match.group(2).lower()
        expr = match.group(4)
        val = (
            "preventDefault"
            if event_name == "paste" and ("prevent" in modifiers.split(".") or _PASTE_BLOCK_EXPR_RE.search(expr))
            else "dynamic"
        )
        return f'on{event_name}="{val}"{_preserve_newlines(match.group(0))}'

    normalized = _VUE_BIND_ATTR_RE.sub(_replace_bind, inner)
    normalized = _VUE_EVENT_ATTR_RE.sub(_replace_event, normalized)
    normalized = _VUE_TEXT_DIRECTIVE_TAG_RE.sub(r"<\1\2>dynamic", normalized)
    normalized = _VUE_INTERPOLATION_RE.sub(
        lambda m: "dynamic" + _preserve_newlines(m.group(0)),
        normalized,
    )
    return before_styles + tpl_open_newlines + normalized + after_styles


_JSX_STYLE_PROP_MAP: dict[str, tuple[str, bool]] = {
    "color": ("color", False),
    "background": ("background", False),
    "backgroundColor": ("background-color", False),
    "backgroundImage": ("background-image", False),
    "opacity": ("opacity", False),
    "display": ("display", False),
    "visibility": ("visibility", False),
    "fontSize": ("font-size", True),
    "fontWeight": ("font-weight", False),
    "font": ("font", False),
    "width": ("width", True),
    "height": ("height", True),
    "minWidth": ("min-width", True),
    "minHeight": ("min-height", True),
    "inlineSize": ("inline-size", True),
    "blockSize": ("block-size", True),
    "minInlineSize": ("min-inline-size", True),
    "minBlockSize": ("min-block-size", True),
    "padding": ("padding", True),
    "paddingTop": ("padding-top", True),
    "paddingRight": ("padding-right", True),
    "paddingBottom": ("padding-bottom", True),
    "paddingLeft": ("padding-left", True),
    "paddingInline": ("padding-inline", True),
    "paddingBlock": ("padding-block", True),
    "paddingInlineStart": ("padding-inline-start", True),
    "paddingInlineEnd": ("padding-inline-end", True),
    "paddingBlockStart": ("padding-block-start", True),
    "paddingBlockEnd": ("padding-block-end", True),
    "boxSizing": ("box-sizing", False),
    "border": ("border", False),
    "borderColor": ("border-color", False),
    "borderWidth": ("border-width", True),
    "outline": ("outline", False),
    "outlineColor": ("outline-color", False),
    "outlineStyle": ("outline-style", False),
    "outlineWidth": ("outline-width", True),
    "outlineOffset": ("outline-offset", True),
    "boxShadow": ("box-shadow", False),
    "textDecoration": ("text-decoration", False),
    "textDecorationLine": ("text-decoration-line", False),
    "lineHeight": ("line-height", False),
    "letterSpacing": ("letter-spacing", True),
    "wordSpacing": ("word-spacing", True),
    "overflow": ("overflow", False),
    "clipPath": ("clip-path", False),
}


def _extract_jsx_style_css(expr_strip: str) -> str:
    """Convert literal properties in JSX style={{ ... }} into inline CSS declarations."""
    css_parts: list[str] = []
    for var_m in re.finditer(r"['\"`](--[a-zA-Z0-9_-]+)['\"`]\s*:\s*['\"`]([^'\"`${}]+)['\"`]", expr_strip):
        css_parts.append(f"{var_m.group(1)}: {var_m.group(2)}")
    for js_prop, (css_prop, numeric_px) in _JSX_STYLE_PROP_MAP.items():
        str_m = re.search(rf"\b{js_prop}\s*:\s*(?:'([^']*)'|\"([^\"]*)\"|`([^`$]*)`)", expr_strip)
        if str_m:
            val = str_m.group(1) if str_m.group(1) is not None else (str_m.group(2) if str_m.group(2) is not None else str_m.group(3))
            if val is not None and "${" not in val:
                css_parts.append(f"{css_prop}: {val}")
                continue
        num_m = re.search(rf"\b{js_prop}\s*:\s*([0-9]+(?:\.[0-9]+)?)\b", expr_strip)
        if num_m:
            suffix = "px" if numeric_px and float(num_m.group(1)) != 0.0 else ""
            css_parts.append(f"{css_prop}: {num_m.group(1)}{suffix}")
    return "; ".join(css_parts)


def _read_braced_expr(src: str, start_brace: int) -> tuple[str, int]:
    """Read balanced {...} JSX expression starting at index of '{'."""
    depth = 0
    i = start_brace
    n = len(src)
    in_quote: str | None = None
    while i < n:
        ch = src[i]
        if in_quote is not None:
            if ch == "\\" and i + 1 < n:
                i += 2
                continue
            if ch == in_quote:
                in_quote = None
            i += 1
            continue
        if ch in ('"', "'", "`"):
            in_quote = ch
        elif ch == "{":
            depth += 1
        elif ch == "}":
            depth -= 1
            if depth == 0:
                return src[start_brace + 1 : i], i + 1
        i += 1
    return src[start_brace + 1 :], n


def _normalize_jsx_attrs(raw_attrs: str) -> str:
    """Normalize JSX attribute syntax (className, htmlFor, ={expr}) into HTML attributes."""
    out: list[str] = []
    i = 0
    n = len(raw_attrs)
    while i < n:
        ch = raw_attrs[i]
        if ch.isspace():
            out.append(ch)
            i += 1
            continue
        if ch == "{":
            expr, next_i = _read_braced_expr(raw_attrs, i)
            out.append(_preserve_newlines(expr))
            i = next_i
            continue

        # Parse attribute name
        name_start = i
        while i < n and (raw_attrs[i].isalnum() or raw_attrs[i] in "-_:"):
            i += 1
        attr_name = raw_attrs[name_start:i]
        if not attr_name:
            out.append(raw_attrs[i])
            i += 1
            continue

        mapped_name = _JSX_ATTR_MAP.get(attr_name.lower(), attr_name)
        ws_start = i
        while i < n and raw_attrs[i].isspace():
            i += 1
        if i >= n or raw_attrs[i] != "=":
            out.append(mapped_name)
            out.append(raw_attrs[ws_start:i])
            continue

        i += 1  # skip '='
        while i < n and raw_attrs[i].isspace():
            i += 1
        if i >= n:
            out.append(mapped_name)
            break

        if raw_attrs[i] in ('"', "'"):
            quote = raw_attrs[i]
            val_start = i + 1
            i += 1
            while i < n and raw_attrs[i] != quote:
                if raw_attrs[i] == "\\" and i + 1 < n:
                    i += 2
                    continue
                i += 1
            val = raw_attrs[val_start:i]
            if i < n:
                i += 1
            out.append(f'{mapped_name}="{val}"')
        elif raw_attrs[i] == "{":
            expr, next_i = _read_braced_expr(raw_attrs, i)
            expr_strip = expr.strip()
            newlines = _preserve_newlines(expr)
            if (expr_strip.startswith('"') and expr_strip.endswith('"')) or (
                expr_strip.startswith("'") and expr_strip.endswith("'")
            ) or (
                expr_strip.startswith("`") and expr_strip.endswith("`") and "${" not in expr_strip
            ):
                literal = expr_strip[1:-1].replace('"', "&quot;")
                out.append(f'{mapped_name}="{literal}"{newlines}')
            elif mapped_name.lower() == "tabindex" and expr_strip.lstrip("-").isdigit():
                out.append(f'tabindex="{expr_strip}"{newlines}')
            elif mapped_name.lower() == "style" and expr_strip.startswith("{") and expr_strip.endswith("}"):
                css_decl = _extract_jsx_style_css(expr_strip)
                if css_decl:
                    out.append(f'style="{css_decl}"{newlines}')
                else:
                    out.append(newlines)
            elif mapped_name.lower() in {"muted", "autoplay", "autofocus", "hidden", "disabled", "readonly", "inert"} and expr_strip in ("true", "false"):
                if expr_strip == "true":
                    out.append(f"{mapped_name.lower()}{newlines}")
                else:
                    out.append(newlines)
            elif mapped_name.lower().startswith("aria-") and (expr_strip in ("true", "false") or _NUMERIC_LITERAL_RE.match(expr_strip)):
                out.append(f'{mapped_name}="{expr_strip}"{newlines}')
            elif mapped_name.lower() == "onpaste" and _PASTE_BLOCK_EXPR_RE.search(expr_strip):
                out.append(f'onpaste="preventDefault"{newlines}')
            else:
                out.append(f'{mapped_name}="dynamic"{newlines}')
            i = next_i
        else:
            val_start = i
            while i < n and not raw_attrs[i].isspace():
                i += 1
            out.append(f"{mapped_name}={raw_attrs[val_start:i]}")

    return "".join(out)


def _normalize_svelte_attrs(raw_attrs: str) -> str:
    """Normalize Svelte element attributes, directives, style:* bindings, and braced expressions."""
    out: list[str] = []
    style_decls: list[str] = []
    existing_style_idx: int | None = None
    existing_style_val = ""
    i = 0
    n = len(raw_attrs)
    while i < n:
        ch = raw_attrs[i]
        if ch.isspace():
            out.append(ch)
            i += 1
            continue
        if ch == "{":
            expr, next_i = _read_braced_expr(raw_attrs, i)
            stripped = expr.strip()
            newlines = _preserve_newlines(expr)
            if stripped in _SVELTE_SHORTHAND_ATTRS:
                if stripped in {"disabled", "hidden", "muted", "autoplay", "autofocus", "readonly", "inert"}:
                    out.append(f"{stripped}{newlines}")
                else:
                    out.append(f'{stripped}="dynamic"{newlines}')
            else:
                out.append(newlines)
            i = next_i
            continue

        name_start = i
        while i < n and not raw_attrs[i].isspace() and raw_attrs[i] not in ("=", ">", "/"):
            i += 1
        attr_name = raw_attrs[name_start:i]
        if not attr_name:
            out.append(raw_attrs[i])
            i += 1
            continue

        lower_name = attr_name.lower()
        directive_event = ""
        directive_prevent = False
        style_prop = ""
        style_important = False
        is_skip_directive = False
        if lower_name.startswith("on:"):
            event_parts = lower_name[3:].split("|")
            event_part = event_parts[0]
            if event_part in {"click", "keydown", "keyup", "keypress", "paste"}:
                directive_event = f"on{event_part}"
                directive_prevent = event_part == "paste" and "preventdefault" in event_parts[1:]
            else:
                is_skip_directive = True
        elif lower_name.startswith("style:"):
            style_parts = lower_name[6:].split("|")
            style_prop = style_parts[0]
            style_important = "important" in style_parts[1:]
        elif lower_name.startswith(("bind:", "class:", "use:", "transition:", "in:", "out:", "animate:", "let:")):
            is_skip_directive = True

        ws_start = i
        while i < n and raw_attrs[i].isspace():
            i += 1
        if i >= n or raw_attrs[i] != "=":
            if directive_event:
                ev_val = "preventDefault" if directive_prevent else "dynamic"
                out.append(f'{directive_event}="{ev_val}"')
            elif style_prop:
                pass
            elif not is_skip_directive:
                out.append(attr_name)
            out.append(raw_attrs[ws_start:i])
            continue

        i += 1  # skip '='
        while i < n and raw_attrs[i].isspace():
            i += 1
        if i >= n:
            if not is_skip_directive and not directive_event and not style_prop:
                out.append(attr_name)
            break

        if raw_attrs[i] in ('"', "'"):
            quote = raw_attrs[i]
            val_start = i + 1
            i += 1
            while i < n and raw_attrs[i] != quote:
                if raw_attrs[i] == "\\" and i + 1 < n:
                    i += 2
                    continue
                i += 1
            val = raw_attrs[val_start:i]
            if i < n:
                i += 1
            if directive_event:
                ev_val = "preventDefault" if (directive_prevent or (directive_event == "onpaste" and _PASTE_BLOCK_EXPR_RE.search(val))) else "dynamic"
                out.append(f'{directive_event}="{ev_val}"{_preserve_newlines(val)}')
            elif style_prop:
                suffix = " !important" if style_important else ""
                style_decls.append(f"{style_prop}: {val}{suffix}")
                out.append(_preserve_newlines(val))
            elif is_skip_directive:
                out.append(_preserve_newlines(val))
            elif lower_name == "style":
                existing_style_idx = len(out)
                existing_style_val = val
                out.append(f'style="{val}"')
            else:
                out.append(f'{attr_name}="{val}"')
        elif raw_attrs[i] == "{":
            expr, next_i = _read_braced_expr(raw_attrs, i)
            expr_strip = expr.strip()
            newlines = _preserve_newlines(expr)
            if directive_event:
                ev_val = "preventDefault" if (directive_prevent or (directive_event == "onpaste" and _PASTE_BLOCK_EXPR_RE.search(expr_strip))) else "dynamic"
                out.append(f'{directive_event}="{ev_val}"{newlines}')
            elif style_prop:
                if (expr_strip.startswith('"') and expr_strip.endswith('"')) or (
                    expr_strip.startswith("'") and expr_strip.endswith("'")
                ) or (
                    expr_strip.startswith("`") and expr_strip.endswith("`") and "${" not in expr_strip
                ):
                    literal = expr_strip[1:-1].replace('"', "&quot;")
                    suffix = " !important" if style_important else ""
                    style_decls.append(f"{style_prop}: {literal}{suffix}")
                out.append(newlines)
            elif is_skip_directive:
                out.append(newlines)
            elif (expr_strip.startswith('"') and expr_strip.endswith('"')) or (
                expr_strip.startswith("'") and expr_strip.endswith("'")
            ) or (
                expr_strip.startswith("`") and expr_strip.endswith("`") and "${" not in expr_strip
            ):
                literal = expr_strip[1:-1].replace('"', "&quot;")
                if lower_name == "style":
                    existing_style_idx = len(out)
                    existing_style_val = literal
                out.append(f'{attr_name}="{literal}"{newlines}')
            elif lower_name == "tabindex" and expr_strip.lstrip("-").isdigit():
                out.append(f'tabindex="{expr_strip}"{newlines}')
            elif lower_name in {"muted", "autoplay", "autofocus", "hidden", "disabled", "readonly", "ismap", "inert"} and expr_strip in ("true", "false"):
                if expr_strip == "true":
                    out.append(f"{lower_name}{newlines}")
                else:
                    out.append(newlines)
            elif lower_name.startswith("aria-") and (expr_strip in ("true", "false") or _NUMERIC_LITERAL_RE.match(expr_strip)):
                out.append(f'{attr_name}="{expr_strip}"{newlines}')
            else:
                out.append(f'{attr_name}="dynamic"{newlines}')
            i = next_i
        else:
            val_start = i
            while i < n and not raw_attrs[i].isspace():
                i += 1
            if directive_event:
                ev_val = "preventDefault" if directive_prevent else "dynamic"
                out.append(f'{directive_event}="{ev_val}"')
            elif style_prop:
                suffix = " !important" if style_important else ""
                style_decls.append(f"{style_prop}: {raw_attrs[val_start:i]}{suffix}")
            elif not is_skip_directive:
                out.append(f"{attr_name}={raw_attrs[val_start:i]}")

    if style_decls:
        merged_css = "; ".join(style_decls)
        if existing_style_idx is not None:
            base = existing_style_val.rstrip("; ")
            combined = f"{base}; {merged_css}" if base else merged_css
            out[existing_style_idx] = f'style="{combined}"'
        else:
            out.append(f' style="{merged_css}"')

    return "".join(out)


def _extract_svelte_html(source: str) -> str:
    """Extract normalized HTML and <style> blocks from a Svelte component while preserving lines."""
    stripped_scripts = _SVELTE_SCRIPT_RE.sub(lambda m: _preserve_newlines(m.group(0)), source)
    out: list[str] = []
    i = 0
    n = len(stripped_scripts)

    while i < n:
        ch = stripped_scripts[i]
        if ch == "<":
            # Preserve <style>...</style> verbatim so CSS contrast/target rules stay intact
            style_m = re.match(r"<style(?:\s[^>]*)?>.*?</style\s*>", stripped_scripts[i:], re.IGNORECASE | re.DOTALL)
            if style_m:
                block = style_m.group(0)
                out.append(_preserve_newlines(block) if _NON_CSS_STYLE_RE.match(block) else block)
                i += len(block)
                continue

            close_m = re.match(r"</([a-zA-Z][a-zA-Z0-9-]*)\s*>", stripped_scripts[i:])
            if close_m:
                tag_name = close_m.group(1)
                if tag_name.lower() in _HTML_TAG_NAMES:
                    out.append(f"</{tag_name.lower()}>")
                else:
                    out.append(_preserve_newlines(close_m.group(0)))
                i += len(close_m.group(0))
                continue

            open_m = re.match(r"<([a-zA-Z][a-zA-Z0-9-]*)(?=[\s/>])", stripped_scripts[i:])
            if open_m:
                tag_name = open_m.group(1)
                j = i + len(open_m.group(0))
                in_quote: str | None = None
                brace_depth = 0
                while j < n:
                    c = stripped_scripts[j]
                    if in_quote is not None:
                        if c == "\\" and j + 1 < n:
                            j += 2
                            continue
                        if c == in_quote:
                            in_quote = None
                        j += 1
                        continue
                    if c in ('"', "'", "`"):
                        in_quote = c
                    elif c == "{":
                        brace_depth += 1
                    elif c == "}":
                        brace_depth = max(0, brace_depth - 1)
                    elif c == ">" and brace_depth == 0:
                        break
                    j += 1

                if j < n and stripped_scripts[j] == ">":
                    raw_inner = stripped_scripts[i + len(open_m.group(0)) : j]
                    self_closing = raw_inner.rstrip().endswith("/")
                    if self_closing:
                        raw_inner = raw_inner.rstrip()[:-1]
                    if tag_name.lower() in _HTML_TAG_NAMES:
                        norm_attrs = _normalize_svelte_attrs(raw_inner)
                        suffix = "/>" if self_closing else ">"
                        out.append(f"<{tag_name.lower()}{norm_attrs}{suffix}")
                    else:
                        out.append(_preserve_newlines(stripped_scripts[i : j + 1]))
                    i = j + 1
                    continue

        if ch == "{":
            expr, next_i = _read_braced_expr(stripped_scripts, i)
            stripped = expr.strip()
            newlines = _preserve_newlines(expr)
            if not stripped:
                out.append(newlines)
            elif stripped.lower().startswith("@html"):
                out.append(f"dynamic{newlines}")
            elif stripped[0] in ("#", ":", "/", "@"):
                out.append(newlines)
            else:
                out.append(f"dynamic{newlines}")
            i = next_i
            continue

        out.append(ch)
        i += 1

    return "".join(out)


def _extract_jsx_html(source: str) -> str:
    """Extract normalized HTML-like elements from JSX/TSX preserving line numbers."""
    out: list[str] = []
    i = 0
    n = len(source)
    tag_depth = 0

    while i < n:
        ch = source[i]
        if ch == "<":
            if source.startswith("<>", i):
                tag_depth += 1
                i += 2
                continue
            if source.startswith("</>", i):
                tag_depth = max(0, tag_depth - 1)
                i += 3
                continue

            # Closing tag </tag>
            close_m = re.match(r"</([a-zA-Z][a-zA-Z0-9-]*)\s*>", source[i:])
            if close_m:
                tag_name = close_m.group(1)
                if tag_name.lower() in _HTML_TAG_NAMES:
                    out.append(f"</{tag_name.lower()}>")
                    tag_depth = max(0, tag_depth - 1)
                else:
                    out.append(_preserve_newlines(close_m.group(0)))
                i += len(close_m.group(0))
                continue

            # Opening tag <tag ...> or <tag ... />
            open_m = re.match(r"<([a-z][a-z0-9-]*)(?=[\s/>])", source[i:])
            if open_m and open_m.group(1) in _HTML_TAG_NAMES:
                tag_name = open_m.group(1)
                j = i + len(open_m.group(0))
                in_quote: str | None = None
                brace_depth = 0
                while j < n:
                    c = source[j]
                    if in_quote is not None:
                        if c == "\\" and j + 1 < n:
                            j += 2
                            continue
                        if c == in_quote:
                            in_quote = None
                        j += 1
                        continue
                    if c in ('"', "'", "`"):
                        in_quote = c
                    elif c == "{":
                        brace_depth += 1
                    elif c == "}":
                        brace_depth = max(0, brace_depth - 1)
                    elif c == ">" and brace_depth == 0:
                        break
                    j += 1

                if j < n and source[j] == ">":
                    raw_inner = source[i + len(open_m.group(0)) : j]
                    self_closing = raw_inner.rstrip().endswith("/")
                    if self_closing:
                        raw_inner = raw_inner.rstrip()[:-1]
                    injects_html = bool(re.search(r"(?<![a-zA-Z0-9_:-])dangerouslySetInnerHTML\s*=", raw_inner))
                    norm_attrs = _normalize_jsx_attrs(raw_inner)
                    suffix = "/>" if self_closing else ">"
                    injected = "dynamic" if (injects_html and not self_closing) else ""
                    out.append(f"<{tag_name}{norm_attrs}{suffix}{injected}")
                    if not self_closing:
                        tag_depth += 1
                    i = j + 1
                    continue

        if tag_depth > 0:
            if ch == "{":
                expr, next_i = _read_braced_expr(source, i)
                stripped = expr.strip()
                newlines = _preserve_newlines(expr)
                if stripped.startswith("/*") and stripped.endswith("*/"):
                    out.append(newlines)
                elif "<" in stripped:
                    # Nested JSX expression (e.g. conditional render): keep inner JSX tags
                    out.append(_extract_jsx_html(expr))
                elif stripped:
                    out.append(f"dynamic{newlines}")
                else:
                    out.append(newlines)
                i = next_i
                continue
            out.append(ch)
            i += 1
            continue

        # Outside JSX tag tree: preserve only newlines to keep exact line numbers
        if ch == "\n":
            out.append("\n")
        i += 1

    return "".join(out)


def _normalize_astro_attrs(raw_attrs: str) -> tuple[str, bool]:
    """Normalize Astro attributes and directives, returning (attrs, injects_text)."""
    cleaned = raw_attrs
    injects_text = bool(re.search(r"(?<![a-zA-Z0-9_:-])set:(?:html|text)\s*=", cleaned, re.IGNORECASE))

    # Strip Astro-only directives while keeping line count intact via _normalize_jsx_attrs
    normalized = _normalize_jsx_attrs(cleaned)
    normalized = re.sub(
        r"(?<![a-zA-Z0-9_:-])class:list\s*=\s*\"[^\"]*\"",
        'class="dynamic"',
        normalized,
        flags=re.IGNORECASE,
    )
    normalized = re.sub(
        r"(?<![a-zA-Z0-9_:-])(?:set:html|set:text|is:global|is:inline|is:raw|define:vars|client:[a-zA-Z0-9_-]+|transition:[a-zA-Z0-9_-]+)(?:\s*=\s*\"[^\"]*\")?",
        lambda m: _preserve_newlines(m.group(0)),
        normalized,
        flags=re.IGNORECASE,
    )
    return normalized, injects_text


def _extract_astro_html(source: str) -> str:
    """Extract normalized HTML and <style> blocks from an Astro (.astro) component."""
    body = _ASTRO_FRONTMATTER_RE.sub(lambda m: _preserve_newlines(m.group(0)), source)
    body = _ASTRO_SCRIPT_RE.sub(lambda m: _preserve_newlines(m.group(0)), body)
    out: list[str] = []
    i = 0
    n = len(body)

    while i < n:
        ch = body[i]
        if ch == "<":
            style_m = re.match(r"<style(?:\s[^>]*)?>.*?</style\s*>", body[i:], re.IGNORECASE | re.DOTALL)
            if style_m:
                block = style_m.group(0)
                out.append(_preserve_newlines(block) if _NON_CSS_STYLE_RE.match(block) else block)
                i += len(block)
                continue

            close_m = re.match(r"</([a-zA-Z][a-zA-Z0-9-]*)\s*>", body[i:])
            if close_m:
                tag_name = close_m.group(1)
                if tag_name.lower() in _HTML_TAG_NAMES:
                    out.append(f"</{tag_name.lower()}>")
                else:
                    out.append(_preserve_newlines(close_m.group(0)))
                i += len(close_m.group(0))
                continue

            open_m = re.match(r"<([a-zA-Z][a-zA-Z0-9-]*)(?=[\s/>])", body[i:])
            if open_m:
                tag_name = open_m.group(1)
                j = i + len(open_m.group(0))
                in_quote: str | None = None
                brace_depth = 0
                while j < n:
                    c = body[j]
                    if in_quote is not None:
                        if c == "\\" and j + 1 < n:
                            j += 2
                            continue
                        if c == in_quote:
                            in_quote = None
                        j += 1
                        continue
                    if c in ('"', "'", "`"):
                        in_quote = c
                    elif c == "{":
                        brace_depth += 1
                    elif c == "}":
                        brace_depth = max(0, brace_depth - 1)
                    elif c == ">" and brace_depth == 0:
                        break
                    j += 1

                if j < n and body[j] == ">":
                    raw_inner = body[i + len(open_m.group(0)) : j]
                    self_closing = raw_inner.rstrip().endswith("/")
                    if self_closing:
                        raw_inner = raw_inner.rstrip()[:-1]
                    if tag_name.lower() in _HTML_TAG_NAMES:
                        norm_attrs, injects_text = _normalize_astro_attrs(raw_inner)
                        suffix = "/>" if self_closing else ">"
                        injected = "dynamic" if (injects_text and not self_closing) else ""
                        out.append(f"<{tag_name.lower()}{norm_attrs}{suffix}{injected}")
                    else:
                        out.append(_preserve_newlines(body[i : j + 1]))
                    i = j + 1
                    continue

        if ch == "{":
            expr, next_i = _read_braced_expr(body, i)
            stripped = expr.strip()
            newlines = _preserve_newlines(expr)
            if stripped.startswith("/*") and stripped.endswith("*/"):
                out.append(newlines)
            elif "<" in stripped:
                out.append(_extract_astro_html(expr))
            elif stripped:
                out.append(f"dynamic{newlines}")
            else:
                out.append(newlines)
            i = next_i
            continue

        out.append(ch)
        i += 1

    return "".join(out)


def extract_template_html(source: str, extension: str) -> tuple[str, bool]:
    """Convert .jsx/.tsx/.vue/.svelte/.astro source into HTML text + component_only flag."""
    ext = extension.lower()
    if ext == ".vue":
        html_text = _extract_vue_template(source)
    elif ext in {".jsx", ".tsx"}:
        html_text = _extract_jsx_html(source)
    elif ext == ".svelte":
        html_text = _extract_svelte_html(source)
    elif ext == ".astro":
        html_text = _extract_astro_html(source)
    else:
        return source, False

    has_root_html = "<html" in html_text.lower()
    return html_text, not has_root_html
