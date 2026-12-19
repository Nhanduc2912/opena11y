"""WCAG 2.1/2.2 CSS color parser and contrast ratio calculator."""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

# Core CSS color keywords (case-insensitive) mapped to (R, G, B, A).
CSS_NAMED_COLORS: dict[str, tuple[int, int, int, float]] = {
    "transparent": (0, 0, 0, 0.0),
    "black": (0, 0, 0, 1.0),
    "silver": (192, 192, 192, 1.0),
    "gray": (128, 128, 128, 1.0),
    "grey": (128, 128, 128, 1.0),
    "white": (255, 255, 255, 1.0),
    "maroon": (128, 0, 0, 1.0),
    "red": (255, 0, 0, 1.0),
    "purple": (128, 0, 128, 1.0),
    "fuchsia": (255, 0, 255, 1.0),
    "magenta": (255, 0, 255, 1.0),
    "green": (0, 128, 0, 1.0),
    "lime": (0, 255, 0, 1.0),
    "olive": (128, 128, 0, 1.0),
    "yellow": (255, 255, 0, 1.0),
    "navy": (0, 0, 128, 1.0),
    "blue": (0, 0, 255, 1.0),
    "teal": (0, 128, 128, 1.0),
    "aqua": (0, 255, 255, 1.0),
    "cyan": (0, 255, 255, 1.0),
    "orange": (255, 165, 0, 1.0),
    "rebeccapurple": (102, 51, 153, 1.0),
    "lightgray": (211, 211, 211, 1.0),
    "lightgrey": (211, 211, 211, 1.0),
    "darkgray": (169, 169, 169, 1.0),
    "darkgrey": (169, 169, 169, 1.0),
    "dimgray": (105, 105, 105, 1.0),
    "dimgrey": (105, 105, 105, 1.0),
    "slategray": (112, 128, 144, 1.0),
    "slategrey": (112, 128, 144, 1.0),
    "darkblue": (0, 0, 139, 1.0),
    "darkgreen": (0, 100, 0, 1.0),
    "darkred": (139, 0, 0, 1.0),
    "lightblue": (173, 216, 230, 1.0),
    "lightgreen": (144, 238, 144, 1.0),
    "lightyellow": (255, 255, 224, 1.0),
    "gold": (255, 215, 0, 1.0),
    "indigo": (75, 0, 130, 1.0),
    "violet": (238, 130, 238, 1.0),
    "pink": (255, 192, 203, 1.0),
    "brown": (165, 42, 42, 1.0),
    "beige": (245, 245, 220, 1.0),
    "ivory": (255, 255, 240, 1.0),
    "coral": (255, 127, 80, 1.0),
    "crimson": (220, 20, 60, 1.0),
    "khaki": (240, 230, 140, 1.0),
    "plum": (221, 160, 221, 1.0),
    "salmon": (250, 128, 114, 1.0),
    "tan": (210, 180, 140, 1.0),
    "turquoise": (64, 224, 208, 1.0),
    "wheat": (245, 222, 179, 1.0),
}

_HEX_RE = re.compile(r"^#([0-9a-fA-F]{3,4}|[0-9a-fA-F]{6}|[0-9a-fA-F]{8})$")
_FUNC_RE = re.compile(r"^(rgba?|hsla?)\(\s*([^)]+)\s*\)$", re.IGNORECASE)
_STYLE_COMMENT_RE = re.compile(r"/\*.*?\*/", re.DOTALL)
_CSS_RULE_RE = re.compile(r"([^{}]+)\{([^{}]*)\}")
_LENGTH_RE = re.compile(r"^([0-9]+(?:\.[0-9]+)?)\s*(px|pt|rem|em)?$", re.IGNORECASE)
_IMPORTANT_RE = re.compile(r"\s*!important\s*$", re.IGNORECASE)
_CSS_IMPORT_RE = re.compile(
    r"@import\s+(?:url\(\s*)?(['\"])([^'\"]+)\1\s*\)?\s*[^;]*;",
    re.IGNORECASE,
)
_REMOTE_URI_RE = re.compile(r"^(?:[a-z][a-z0-9+.-]*:|//)", re.IGNORECASE)


@dataclass(frozen=True)
class RGBA:
    """Normalized RGBA color (channels 0-255, alpha 0.0-1.0)."""

    r: int
    g: int
    b: int
    a: float = 1.0


WHITE = RGBA(255, 255, 255, 1.0)
BLACK = RGBA(0, 0, 0, 1.0)


def _clamp_byte(val: float) -> int:
    return max(0, min(255, int(round(val))))


def _clamp_alpha(val: float) -> float:
    return max(0.0, min(1.0, val))


def _parse_alpha(token: str) -> float | None:
    token = token.strip()
    try:
        if token.endswith("%"):
            return _clamp_alpha(float(token[:-1]) / 100.0)
        return _clamp_alpha(float(token))
    except ValueError:
        return None


def _parse_rgb_channel(token: str) -> int | None:
    token = token.strip()
    try:
        if token.endswith("%"):
            return _clamp_byte(float(token[:-1]) * 255.0 / 100.0)
        return _clamp_byte(float(token))
    except ValueError:
        return None


def _hsl_to_rgb(h_deg: float, s_pct: float, l_pct: float) -> tuple[int, int, int]:
    h = (h_deg % 360.0) / 360.0
    s = max(0.0, min(100.0, s_pct)) / 100.0
    l_val = max(0.0, min(100.0, l_pct)) / 100.0

    if s == 0.0:
        c = _clamp_byte(l_val * 255.0)
        return c, c, c

    def hue_to_rgb(p: float, q: float, t: float) -> float:
        t = t % 1.0
        if t < 1.0 / 6.0:
            return p + (q - p) * 6.0 * t
        if t < 0.5:
            return q
        if t < 2.0 / 3.0:
            return p + (q - p) * (2.0 / 3.0 - t) * 6.0
        return p

    q = l_val * (1.0 + s) if l_val < 0.5 else l_val + s - l_val * s
    p = 2.0 * l_val - q
    r = _clamp_byte(hue_to_rgb(p, q, h + 1.0 / 3.0) * 255.0)
    g = _clamp_byte(hue_to_rgb(p, q, h) * 255.0)
    b = _clamp_byte(hue_to_rgb(p, q, h - 1.0 / 3.0) * 255.0)
    return r, g, b


def _split_func_args(raw: str) -> tuple[list[str], str | None]:
    """Split CSS function arguments supporting comma or CSS4 space/slash syntax."""
    alpha_part: str | None = None
    if "/" in raw:
        left, right = raw.split("/", 1)
        alpha_part = right.strip()
        raw = left.strip()
    if "," in raw:
        parts = [p.strip() for p in raw.split(",") if p.strip()]
        if alpha_part is None and len(parts) == 4:
            alpha_part = parts.pop()
        return parts, alpha_part
    parts = [p.strip() for p in raw.split() if p.strip()]
    if alpha_part is None and len(parts) == 4:
        alpha_part = parts.pop()
    return parts, alpha_part


def parse_color(value: str) -> RGBA | None:
    """Parse a CSS color string into RGBA, or return None if unsupported/invalid."""
    text = value.strip()
    if not text:
        return None
    # Strip !important suffix if present
    text = _IMPORTANT_RE.sub("", text).strip()
    lower = text.lower()

    if lower in CSS_NAMED_COLORS:
        r, g, b, a = CSS_NAMED_COLORS[lower]
        return RGBA(r, g, b, a)

    hex_match = _HEX_RE.match(text)
    if hex_match:
        digits = hex_match.group(1)
        if len(digits) in (3, 4):
            r = int(digits[0] * 2, 16)
            g = int(digits[1] * 2, 16)
            b = int(digits[2] * 2, 16)
            a = int(digits[3] * 2, 16) / 255.0 if len(digits) == 4 else 1.0
            return RGBA(r, g, b, a)
        r = int(digits[0:2], 16)
        g = int(digits[2:4], 16)
        b = int(digits[4:6], 16)
        a = int(digits[6:8], 16) / 255.0 if len(digits) == 8 else 1.0
        return RGBA(r, g, b, a)

    func_match = _FUNC_RE.match(text)
    if not func_match:
        return None

    fn = func_match.group(1).lower()
    channels, alpha_tok = _split_func_args(func_match.group(2))
    if len(channels) != 3:
        return None

    alpha = 1.0
    if alpha_tok is not None:
        parsed_alpha = _parse_alpha(alpha_tok)
        if parsed_alpha is None:
            return None
        alpha = parsed_alpha

    if fn in ("rgb", "rgba"):
        r = _parse_rgb_channel(channels[0])
        g = _parse_rgb_channel(channels[1])
        b = _parse_rgb_channel(channels[2])
        if r is None or g is None or b is None:
            return None
        return RGBA(r, g, b, alpha)

    if fn in ("hsl", "hsla"):
        try:
            h_tok = channels[0].lower().removesuffix("deg")
            h = float(h_tok)
            if not channels[1].endswith("%") or not channels[2].endswith("%"):
                return None
            s = float(channels[1][:-1])
            l_val = float(channels[2][:-1])
        except ValueError:
            return None
        r, g, b = _hsl_to_rgb(h, s, l_val)
        return RGBA(r, g, b, alpha)

    return None


def composite_over(fg: RGBA, bg: RGBA) -> RGBA:
    """Alpha-composite foreground color over an opaque/semi-opaque background."""
    if fg.a >= 1.0:
        return RGBA(fg.r, fg.g, fg.b, 1.0)
    out_a = fg.a + bg.a * (1.0 - fg.a)
    if out_a <= 0.0:
        return RGBA(0, 0, 0, 0.0)
    r = (fg.r * fg.a + bg.r * bg.a * (1.0 - fg.a)) / out_a
    g = (fg.g * fg.a + bg.g * bg.a * (1.0 - fg.a)) / out_a
    b = (fg.b * fg.a + bg.b * bg.a * (1.0 - fg.a)) / out_a
    return RGBA(_clamp_byte(r), _clamp_byte(g), _clamp_byte(b), out_a)


def _linearize_channel(channel_8bit: int) -> float:
    srgb = channel_8bit / 255.0
    if srgb <= 0.04045:
        return srgb / 12.92
    return ((srgb + 0.055) / 1.055) ** 2.4


def relative_luminance(color: RGBA) -> float:
    """Compute WCAG 2.x relative luminance in [0.0, 1.0]."""
    r = _linearize_channel(color.r)
    g = _linearize_channel(color.g)
    b = _linearize_channel(color.b)
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def contrast_ratio(fg: RGBA, bg: RGBA) -> float:
    """Compute WCAG contrast ratio in [1.0, 21.0], compositing alpha if needed."""
    effective_bg = composite_over(bg, WHITE) if bg.a < 1.0 else bg
    effective_fg = composite_over(fg, effective_bg) if fg.a < 1.0 else fg
    lum1 = relative_luminance(effective_fg)
    lum2 = relative_luminance(effective_bg)
    lighter = max(lum1, lum2)
    darker = min(lum1, lum2)
    return (lighter + 0.05) / (darker + 0.05)


def meets_wcag_aa(ratio: float, large_text: bool = False) -> bool:
    """Return True if ratio meets WCAG AA (4.5:1 normal, 3.0:1 large text)."""
    return ratio >= (3.0 if large_text else 4.5)


def meets_wcag_aaa(ratio: float, large_text: bool = False) -> bool:
    """Return True if ratio meets WCAG AAA (7.0:1 normal, 4.5:1 large text)."""
    return ratio >= (4.5 if large_text else 7.0)


def parse_declarations(css_block: str) -> dict[str, str]:
    """Parse CSS property declarations from an inline style or rule block."""
    decls: dict[str, str] = {}
    cleaned = _STYLE_COMMENT_RE.sub("", css_block)
    for item in cleaned.split(";"):
        if ":" not in item:
            continue
        prop, val = item.split(":", 1)
        raw_prop = prop.strip()
        prop_name = raw_prop if raw_prop.startswith("--") else raw_prop.lower()
        prop_val = val.strip()
        if prop_name and prop_val:
            decls[prop_name] = prop_val
    return decls


def extract_css_variables(decls: dict[str, str]) -> dict[str, str]:
    """Extract custom properties (--token) from a declaration mapping."""
    return {
        prop: _IMPORTANT_RE.sub("", val).strip()
        for prop, val in decls.items()
        if prop.startswith("--") and val.strip()
    }


def collect_root_variables(sheet_rules: dict[str, dict[str, str]]) -> dict[str, str]:
    """Collect global CSS custom properties in cascade order (*, :root, html, body)."""
    variables: dict[str, str] = {}
    for selector in ("*", ":root", "html", "body"):
        decls = sheet_rules.get(selector)
        if decls:
            variables.update(extract_css_variables(decls))
    return variables


def _find_matching_paren(text: str, open_idx: int) -> int:
    """Return index of the ')' matching '(' at open_idx, or -1 if unbalanced."""
    depth = 0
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
            elif ch == "(":
                depth += 1
            elif ch == ")":
                depth -= 1
                if depth == 0:
                    return i
        i += 1
    return -1


def _split_var_args(inner: str) -> tuple[str, str | None]:
    """Split var(--name, fallback) into (name, fallback) respecting nested parens."""
    depth = 0
    in_quote: str | None = None
    for i, ch in enumerate(inner):
        if in_quote is not None:
            if ch == "\\" and i + 1 < len(inner):
                continue
            if ch == in_quote:
                in_quote = None
        else:
            if ch in ("'", '"'):
                in_quote = ch
            elif ch == "(":
                depth += 1
            elif ch == ")":
                depth = max(0, depth - 1)
            elif ch == "," and depth == 0:
                return inner[:i].strip(), inner[i + 1 :].strip()
    return inner.strip(), None


def resolve_css_var(
    value: str,
    variables: dict[str, str],
    max_depth: int = 8,
    _seen: frozenset[str] = frozenset(),
) -> str:
    """Resolve CSS var(--token[, fallback]) references with cycle protection."""
    if max_depth <= 0 or "var(" not in value.lower():
        return value

    out: list[str] = []
    i = 0
    n = len(value)
    lower = value.lower()

    while i < n:
        idx = lower.find("var(", i)
        if idx == -1:
            out.append(value[i:])
            break
        if idx > 0 and (value[idx - 1].isalnum() or value[idx - 1] in ("-", "_")):
            out.append(value[i : idx + 4])
            i = idx + 4
            continue
        out.append(value[i:idx])
        close_idx = _find_matching_paren(value, idx + 3)
        if close_idx == -1:
            out.append(value[idx:])
            break

        raw_call = value[idx : close_idx + 1]
        inner = value[idx + 4 : close_idx]
        var_name, fallback = _split_var_args(inner)

        resolved: str | None = None
        if var_name.startswith("--") and var_name in variables and var_name not in _seen:
            candidate = resolve_css_var(
                variables[var_name],
                variables,
                max_depth=max_depth - 1,
                _seen=_seen | {var_name},
            ).strip()
            if candidate and not (var_name in candidate and "var(" in candidate.lower()):
                resolved = candidate

        if resolved is None and fallback is not None:
            fb_resolved = resolve_css_var(
                fallback,
                variables,
                max_depth=max_depth - 1,
                _seen=_seen,
            ).strip()
            if fb_resolved:
                resolved = fb_resolved

        out.append(resolved if resolved is not None else raw_call)
        i = close_idx + 1

    return "".join(out)


def resolve_declarations_vars(decls: dict[str, str], variables: dict[str, str]) -> dict[str, str]:
    """Return a copy of declarations with var(--token) references resolved."""
    if not decls:
        return {}
    local_vars = extract_css_variables(decls)
    merged_vars = {**variables, **local_vars} if local_vars else variables
    resolved: dict[str, str] = {}
    for prop, val in decls.items():
        if prop.startswith("--"):
            resolved[prop] = val
        elif "var(" in val.lower():
            resolved[prop] = resolve_css_var(val, merged_vars)
        else:
            resolved[prop] = val
    return resolved


def parse_stylesheet_rules(css_text: str) -> dict[str, dict[str, str]]:
    """Extract simple selector -> declarations mapping from CSS text."""
    rules: dict[str, dict[str, str]] = {}
    cleaned = _STYLE_COMMENT_RE.sub("", css_text)
    for match in _CSS_RULE_RE.finditer(cleaned):
        selectors_raw = match.group(1).strip()
        body_raw = match.group(2).strip()
        if not body_raw or selectors_raw.startswith("@"):
            continue
        decls = parse_declarations(body_raw)
        if not decls:
            continue
        for sel in selectors_raw.split(","):
            sel_clean = sel.strip().lower()
            if sel_clean:
                existing = rules.setdefault(sel_clean, {})
                existing.update(decls)
    return rules


def parse_css_length_px(value: str) -> float | None:
    """Convert a CSS length value (px, pt, rem, em) into CSS pixels."""
    cleaned = _IMPORTANT_RE.sub("", value.strip()).strip()
    match = _LENGTH_RE.match(cleaned)
    if not match:
        return None
    val = float(match.group(1))
    unit = (match.group(2) or "px").lower()
    if unit == "px":
        return val
    if unit == "pt":
        return val * (96.0 / 72.0)
    if unit in ("rem", "em"):
        return val * 16.0
    return None


def parse_font_size_px(font_size: str) -> float | None:
    """Convert common CSS font-size units (px, pt, rem, em) into pixels."""
    return parse_css_length_px(font_size)


def parse_padding_px(decls: dict[str, str]) -> tuple[float, float, float, float]:
    """Return (top, right, bottom, left) padding in CSS pixels from declarations."""
    top = right = bottom = left = 0.0
    shorthand = decls.get("padding")
    if shorthand:
        cleaned = _IMPORTANT_RE.sub("", shorthand.strip()).strip()
        tokens = cleaned.split()
        parsed = [parse_css_length_px(tok) for tok in tokens]
        if parsed and all(v is not None for v in parsed):
            vals = [v for v in parsed if v is not None]
            if len(vals) == 1:
                top = right = bottom = left = vals[0]
            elif len(vals) == 2:
                top = bottom = vals[0]
                right = left = vals[1]
            elif len(vals) == 3:
                top, right, bottom = vals[0], vals[1], vals[2]
                left = right
            elif len(vals) >= 4:
                top, right, bottom, left = vals[0], vals[1], vals[2], vals[3]
    for side, idx in (("padding-top", 0), ("padding-right", 1), ("padding-bottom", 2), ("padding-left", 3)):
        if side in decls:
            val = parse_css_length_px(decls[side])
            if val is not None:
                if idx == 0:
                    top = val
                elif idx == 1:
                    right = val
                elif idx == 2:
                    bottom = val
                else:
                    left = val
    return top, right, bottom, left


def _resolve_local_stylesheet_path(href: str, base_dir: Path) -> Path | None:
    raw = href.strip()
    if not raw or _REMOTE_URI_RE.match(raw):
        return None
    clean = raw.split("?", 1)[0].split("#", 1)[0].strip()
    if not clean:
        return None
    candidate = base_dir / clean
    if candidate.is_file():
        return candidate
    if clean.startswith("/"):
        rooted = base_dir / clean.lstrip("/")
        if rooted.is_file():
            return rooted
    return None


def load_stylesheet_file(
    href: str,
    base_dir: Path,
    visited: set[Path] | None = None,
) -> str:
    """Load a local CSS stylesheet and recursively inline relative @import files."""
    resolved = _resolve_local_stylesheet_path(href, base_dir)
    if resolved is None:
        return ""
    real_path = resolved.resolve()
    seen = visited if visited is not None else set()
    if real_path in seen:
        return ""
    seen.add(real_path)

    css_text = real_path.read_text(encoding="utf-8", errors="replace")

    def _expand_import(match: re.Match[str]) -> str:
        imported_href = match.group(2)
        return load_stylesheet_file(imported_href, real_path.parent, seen)

    return _CSS_IMPORT_RE.sub(_expand_import, css_text)


def is_bold_weight(font_weight: str | None) -> bool:
    """Return True if a CSS font-weight represents bold (>= 700)."""
    if not font_weight:
        return False
    w = font_weight.strip().lower()
    if w in ("bold", "bolder"):
        return True
    try:
        return float(w) >= 700.0
    except ValueError:
        return False


def is_large_text(tag: str, decls: dict[str, str]) -> bool:
    """Determine if element text qualifies as WCAG large text (>=18pt/24px or >=14pt/18.67px bold)."""
    size_str = decls.get("font-size")
    size_px = parse_font_size_px(size_str) if size_str else None
    if size_px is None:
        if tag in ("h1", "h2"):
            return True
        return False
    if size_px >= 24.0:
        return True
    if size_px >= 18.66 and is_bold_weight(decls.get("font-weight")):
        return True
    return False
