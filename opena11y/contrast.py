"""WCAG 2.1/2.2 CSS color parser and contrast ratio calculator."""

from __future__ import annotations

import math
import re
from dataclasses import dataclass
from pathlib import Path

# Standard CSS Color 4 named colors (case-insensitive) mapped to (R, G, B, A).
CSS_NAMED_COLORS: dict[str, tuple[int, int, int, float]] = {
    "transparent": (0, 0, 0, 0.0),
    "aliceblue": (240, 248, 255, 1.0),
    "antiquewhite": (250, 235, 215, 1.0),
    "aqua": (0, 255, 255, 1.0),
    "aquamarine": (127, 255, 212, 1.0),
    "azure": (240, 255, 255, 1.0),
    "beige": (245, 245, 220, 1.0),
    "bisque": (255, 228, 196, 1.0),
    "black": (0, 0, 0, 1.0),
    "blanchedalmond": (255, 235, 205, 1.0),
    "blue": (0, 0, 255, 1.0),
    "blueviolet": (138, 43, 226, 1.0),
    "brown": (165, 42, 42, 1.0),
    "burlywood": (222, 184, 135, 1.0),
    "cadetblue": (95, 158, 160, 1.0),
    "chartreuse": (127, 255, 0, 1.0),
    "chocolate": (210, 105, 30, 1.0),
    "coral": (255, 127, 80, 1.0),
    "cornflowerblue": (100, 149, 237, 1.0),
    "cornsilk": (255, 248, 220, 1.0),
    "crimson": (220, 20, 60, 1.0),
    "cyan": (0, 255, 255, 1.0),
    "darkblue": (0, 0, 139, 1.0),
    "darkcyan": (0, 139, 139, 1.0),
    "darkgoldenrod": (184, 134, 11, 1.0),
    "darkgray": (169, 169, 169, 1.0),
    "darkgreen": (0, 100, 0, 1.0),
    "darkgrey": (169, 169, 169, 1.0),
    "darkkhaki": (189, 183, 107, 1.0),
    "darkmagenta": (139, 0, 139, 1.0),
    "darkolivegreen": (85, 107, 47, 1.0),
    "darkorange": (255, 140, 0, 1.0),
    "darkorchid": (153, 50, 204, 1.0),
    "darkred": (139, 0, 0, 1.0),
    "darksalmon": (233, 150, 122, 1.0),
    "darkseagreen": (143, 188, 143, 1.0),
    "darkslateblue": (72, 61, 139, 1.0),
    "darkslategray": (47, 79, 79, 1.0),
    "darkslategrey": (47, 79, 79, 1.0),
    "darkturquoise": (0, 206, 209, 1.0),
    "darkviolet": (148, 0, 211, 1.0),
    "deeppink": (255, 20, 147, 1.0),
    "deepskyblue": (0, 191, 255, 1.0),
    "dimgray": (105, 105, 105, 1.0),
    "dimgrey": (105, 105, 105, 1.0),
    "dodgerblue": (30, 144, 255, 1.0),
    "firebrick": (178, 34, 34, 1.0),
    "floralwhite": (255, 250, 240, 1.0),
    "forestgreen": (34, 139, 34, 1.0),
    "fuchsia": (255, 0, 255, 1.0),
    "gainsboro": (220, 220, 220, 1.0),
    "ghostwhite": (248, 248, 255, 1.0),
    "gold": (255, 215, 0, 1.0),
    "goldenrod": (218, 165, 32, 1.0),
    "gray": (128, 128, 128, 1.0),
    "green": (0, 128, 0, 1.0),
    "greenyellow": (173, 255, 47, 1.0),
    "grey": (128, 128, 128, 1.0),
    "honeydew": (240, 255, 240, 1.0),
    "hotpink": (255, 105, 180, 1.0),
    "indianred": (205, 92, 92, 1.0),
    "indigo": (75, 0, 130, 1.0),
    "ivory": (255, 255, 240, 1.0),
    "khaki": (240, 230, 140, 1.0),
    "lavender": (230, 230, 250, 1.0),
    "lavenderblush": (255, 240, 245, 1.0),
    "lawngreen": (124, 252, 0, 1.0),
    "lemonchiffon": (255, 250, 205, 1.0),
    "lightblue": (173, 216, 230, 1.0),
    "lightcoral": (240, 128, 128, 1.0),
    "lightcyan": (224, 255, 255, 1.0),
    "lightgoldenrodyellow": (250, 250, 210, 1.0),
    "lightgray": (211, 211, 211, 1.0),
    "lightgreen": (144, 238, 144, 1.0),
    "lightgrey": (211, 211, 211, 1.0),
    "lightpink": (255, 182, 193, 1.0),
    "lightsalmon": (255, 160, 122, 1.0),
    "lightseagreen": (32, 178, 170, 1.0),
    "lightskyblue": (135, 206, 250, 1.0),
    "lightslategray": (119, 136, 153, 1.0),
    "lightslategrey": (119, 136, 153, 1.0),
    "lightsteelblue": (176, 196, 222, 1.0),
    "lightyellow": (255, 255, 224, 1.0),
    "lime": (0, 255, 0, 1.0),
    "limegreen": (50, 205, 50, 1.0),
    "linen": (250, 240, 230, 1.0),
    "magenta": (255, 0, 255, 1.0),
    "maroon": (128, 0, 0, 1.0),
    "mediumaquamarine": (102, 205, 170, 1.0),
    "mediumblue": (0, 0, 205, 1.0),
    "mediumorchid": (186, 85, 211, 1.0),
    "mediumpurple": (147, 112, 219, 1.0),
    "mediumseagreen": (60, 179, 113, 1.0),
    "mediumslateblue": (123, 104, 238, 1.0),
    "mediumspringgreen": (0, 250, 154, 1.0),
    "mediumturquoise": (72, 209, 204, 1.0),
    "mediumvioletred": (199, 21, 133, 1.0),
    "midnightblue": (25, 25, 112, 1.0),
    "mintcream": (245, 255, 250, 1.0),
    "mistyrose": (255, 228, 225, 1.0),
    "moccasin": (255, 228, 181, 1.0),
    "navajowhite": (255, 222, 173, 1.0),
    "navy": (0, 0, 128, 1.0),
    "oldlace": (253, 245, 230, 1.0),
    "olive": (128, 128, 0, 1.0),
    "olivedrab": (107, 142, 35, 1.0),
    "orange": (255, 165, 0, 1.0),
    "orangered": (255, 69, 0, 1.0),
    "orchid": (218, 112, 214, 1.0),
    "palegoldenrod": (238, 232, 170, 1.0),
    "palegreen": (152, 251, 152, 1.0),
    "paleturquoise": (175, 238, 238, 1.0),
    "palevioletred": (219, 112, 147, 1.0),
    "papayawhip": (255, 239, 213, 1.0),
    "peachpuff": (255, 218, 185, 1.0),
    "peru": (205, 133, 63, 1.0),
    "pink": (255, 192, 203, 1.0),
    "plum": (221, 160, 221, 1.0),
    "powderblue": (176, 224, 230, 1.0),
    "purple": (128, 0, 128, 1.0),
    "rebeccapurple": (102, 51, 153, 1.0),
    "red": (255, 0, 0, 1.0),
    "rosybrown": (188, 143, 143, 1.0),
    "royalblue": (65, 105, 225, 1.0),
    "saddlebrown": (139, 69, 19, 1.0),
    "salmon": (250, 128, 114, 1.0),
    "sandybrown": (244, 164, 96, 1.0),
    "seagreen": (46, 139, 87, 1.0),
    "seashell": (255, 245, 238, 1.0),
    "sienna": (160, 82, 45, 1.0),
    "silver": (192, 192, 192, 1.0),
    "skyblue": (135, 206, 235, 1.0),
    "slateblue": (106, 90, 205, 1.0),
    "slategray": (112, 128, 144, 1.0),
    "slategrey": (112, 128, 144, 1.0),
    "snow": (255, 250, 250, 1.0),
    "springgreen": (0, 255, 127, 1.0),
    "steelblue": (70, 130, 180, 1.0),
    "tan": (210, 180, 140, 1.0),
    "teal": (0, 128, 128, 1.0),
    "thistle": (216, 191, 216, 1.0),
    "tomato": (255, 99, 71, 1.0),
    "turquoise": (64, 224, 208, 1.0),
    "violet": (238, 130, 238, 1.0),
    "wheat": (245, 222, 179, 1.0),
    "white": (255, 255, 255, 1.0),
    "whitesmoke": (245, 245, 245, 1.0),
    "yellow": (255, 255, 0, 1.0),
    "yellowgreen": (154, 205, 50, 1.0),
}

_HEX_RE = re.compile(r"^#([0-9a-fA-F]{3,4}|[0-9a-fA-F]{6}|[0-9a-fA-F]{8})$")
_STYLE_COMMENT_RE = re.compile(r"/\*.*?\*/", re.DOTALL)
_LENGTH_RE = re.compile(r"^([+-]?(?:[0-9]+(?:\.[0-9]+)?|\.[0-9]+))\s*(px|pt|pc|in|cm|mm|q|rem|em)?$", re.IGNORECASE)
_IMPORTANT_RE = re.compile(r"\s*!important\s*$", re.IGNORECASE)
_CSS_IMPORT_RE = re.compile(
    r"@import\s+(?:url\(\s*(?:(['\"])([^'\"]+)\1|([^)\s'\"]+))\s*\)|(['\"])([^'\"]+)\4)\s*[^;]*;",
    re.IGNORECASE,
)
_REMOTE_URI_RE = re.compile(r"^(?:[a-z][a-z0-9+.-]*:|//)", re.IGNORECASE)
_GRADIENT_RE = re.compile(r"(?:repeating-)?(?:linear|radial|conic)-gradient\(", re.IGNORECASE)
_BG_KEYWORDS = frozenset({
    "none", "auto", "repeat", "no-repeat", "repeat-x", "repeat-y", "space", "round",
    "scroll", "fixed", "local", "center", "top", "bottom", "left", "right",
    "cover", "contain", "border-box", "padding-box", "content-box", "text",
})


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


_MATH_FN_PREFIXES = ("calc(", "min(", "max(", "clamp(")


def _parse_alpha(token: str) -> float | None:
    token = token.strip().lower()
    if token == "none":
        return 0.0
    if token.startswith(_MATH_FN_PREFIXES):
        val = _eval_relative_channel(token, {}, pct_scale=1.0)
        return _clamp_alpha(val) if val is not None else None
    try:
        if token.endswith("%"):
            return _clamp_alpha(float(token[:-1]) / 100.0)
        return _clamp_alpha(float(token))
    except ValueError:
        return None


def _parse_rgb_channel(token: str) -> int | None:
    token = token.strip().lower()
    if token == "none":
        return 0
    if token.startswith(_MATH_FN_PREFIXES):
        val = _eval_relative_channel(token, {}, pct_scale=255.0)
        return _clamp_byte(val) if val is not None else None
    try:
        if token.endswith("%"):
            return _clamp_byte(float(token[:-1]) * 255.0 / 100.0)
        return _clamp_byte(float(token))
    except ValueError:
        return None


def _parse_angle_deg(token: str) -> float | None:
    """Parse CSS angle token (deg, rad, grad, turn, unitless, or none) to degrees."""
    t = token.strip().lower()
    if t == "none":
        return 0.0
    if t.startswith(_MATH_FN_PREFIXES):
        return _eval_relative_channel(t, {}, pct_scale=None)
    try:
        if t.endswith("turn"):
            return float(t[:-4]) * 360.0
        if t.endswith("grad"):
            return float(t[:-4]) * 0.9
        if t.endswith("rad"):
            return math.degrees(float(t[:-3]))
        if t.endswith("deg"):
            return float(t[:-3])
        return float(t)
    except ValueError:
        return None


def _parse_percent_or_number(token: str, pct_scale: float = 1.0) -> float | None:
    """Parse a CSS number, percentage (scaled by pct_scale / 100), or none."""
    t = token.strip().lower()
    if t == "none":
        return 0.0
    if t.startswith(_MATH_FN_PREFIXES):
        return _eval_relative_channel(t, {}, pct_scale=pct_scale)
    try:
        if t.endswith("%"):
            return float(t[:-1]) * (pct_scale / 100.0)
        return float(t)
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


def _hwb_to_rgb(h_deg: float, w_pct: float, b_pct: float) -> tuple[int, int, int]:
    """Convert CSS Color 4 hwb(h, w%, b%) to 8-bit sRGB channels."""
    w = max(0.0, w_pct) / 100.0
    b = max(0.0, b_pct) / 100.0
    if w + b >= 1.0:
        gray = _clamp_byte((w / (w + b)) * 255.0)
        return gray, gray, gray
    r0, g0, b0 = _hsl_to_rgb(h_deg, 100.0, 50.0)
    scale = 1.0 - w - b
    return (
        _clamp_byte((r0 / 255.0 * scale + w) * 255.0),
        _clamp_byte((g0 / 255.0 * scale + w) * 255.0),
        _clamp_byte((b0 / 255.0 * scale + w) * 255.0),
    )


def _srgb_gamma_encode_unclamped(linear: float) -> float:
    sign = -1.0 if linear < 0.0 else 1.0
    av = abs(linear)
    if av <= 0.0031308:
        return 12.92 * linear
    return sign * (1.055 * (av ** (1.0 / 2.4)) - 0.055)


def _srgb_gamma_encode_float(linear: float) -> float:
    c = max(0.0, min(1.0, linear))
    if c <= 0.0031308:
        return 12.92 * c
    return 1.055 * (c ** (1.0 / 2.4)) - 0.055


def _srgb_gamma_encode(linear: float) -> int:
    return _clamp_byte(_srgb_gamma_encode_float(linear) * 255.0)


def _srgb_linearize_float(val: float) -> float:
    sign = -1.0 if val < 0.0 else 1.0
    av = abs(val)
    if av <= 0.04045:
        return val / 12.92
    return sign * (((av + 0.055) / 1.055) ** 2.4)


def _xyz_d50_to_d65(x: float, y: float, z: float) -> tuple[float, float, float]:
    """Bradford chromatic adaptation from D50 to D65."""
    return (
        0.9554734527042182 * x - 0.023098536874261423 * y + 0.0632593086610217 * z,
        -0.028369706963208136 * x + 1.0099954580058226 * y + 0.021041398966943008 * z,
        0.012314001688319899 * x - 0.020507696433477912 * y + 1.3303659366080753 * z,
    )


def _xyz_d65_to_rgb(x: float, y: float, z: float) -> tuple[int, int, int]:
    """Convert CIE XYZ (D65) to clamped 8-bit sRGB."""
    r_lin = 3.2409699419045213 * x - 1.5373831775700935 * y - 0.4986107602930033 * z
    g_lin = -0.9692436362808798 * x + 1.8759675015077206 * y + 0.04155505740717561 * z
    b_lin = 0.05563007969699361 * x - 0.20397695888897657 * y + 1.0569715142428786 * z
    return (
        _srgb_gamma_encode(r_lin),
        _srgb_gamma_encode(g_lin),
        _srgb_gamma_encode(b_lin),
    )


def _lab_to_rgb(lightness: float, a_axis: float, b_axis: float) -> tuple[int, int, int]:
    """Convert CSS Color 4 CIE Lab (D50, L in [0,100]) to clamped 8-bit sRGB."""
    kappa = 24389.0 / 27.0
    epsilon = 216.0 / 24389.0
    fy = (lightness + 16.0) / 116.0
    fx = a_axis / 500.0 + fy
    fz = fy - b_axis / 200.0

    xr = fx ** 3 if (fx ** 3) > epsilon else (116.0 * fx - 16.0) / kappa
    yr = ((lightness + 16.0) / 116.0) ** 3 if lightness > (kappa * epsilon) else lightness / kappa
    zr = fz ** 3 if (fz ** 3) > epsilon else (116.0 * fz - 16.0) / kappa

    x50 = xr * 0.9642956764295677
    y50 = yr * 1.0
    z50 = zr * 0.8251046025104602
    x65, y65, z65 = _xyz_d50_to_d65(x50, y50, z50)
    return _xyz_d65_to_rgb(x65, y65, z65)


def _oklab_to_rgb(lightness: float, a_axis: float, b_axis: float) -> tuple[int, int, int]:
    """Convert CSS Color 4 Oklab (L in [0,1], a, b) to clamped 8-bit sRGB."""
    l_root = lightness + 0.3963377774 * a_axis + 0.2158037573 * b_axis
    m_root = lightness - 0.1055613458 * a_axis - 0.0638541728 * b_axis
    s_root = lightness - 0.0894841775 * a_axis - 1.2914855480 * b_axis

    l_lms = l_root * l_root * l_root
    m_lms = m_root * m_root * m_root
    s_lms = s_root * s_root * s_root

    r_lin = 4.0767416621 * l_lms - 3.3077115913 * m_lms + 0.2309699292 * s_lms
    g_lin = -1.2684380046 * l_lms + 2.6097574011 * m_lms - 0.3413193965 * s_lms
    b_lin = -0.0041960863 * l_lms - 0.7034186147 * m_lms + 1.7076147010 * s_lms

    return (
        _srgb_gamma_encode(r_lin),
        _srgb_gamma_encode(g_lin),
        _srgb_gamma_encode(b_lin),
    )


def _split_func_args(raw: str) -> tuple[list[str], str | None]:
    """Split CSS function arguments supporting comma or CSS4 space/slash syntax."""
    raw_left, alpha_part = _split_top_level_slash(raw)
    commas = _split_top_level_commas(raw_left)
    if len(commas) > 1:
        parts = [p for p in commas if p]
        if alpha_part is None and len(parts) == 4:
            alpha_part = parts.pop()
        return parts, alpha_part
    parts = [p for p in split_css_tokens(raw_left) if p]
    if alpha_part is None and len(parts) == 4:
        alpha_part = parts.pop()
    return parts, alpha_part


def _split_top_level_commas(text: str) -> list[str]:
    """Split text by commas outside nested parentheses and quotes."""
    parts: list[str] = []
    depth = 0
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
                depth += 1
            elif ch == ")":
                depth = max(0, depth - 1)
            elif ch == "," and depth == 0:
                parts.append(text[start:i].strip())
                start = i + 1
        i += 1
    parts.append(text[start:].strip())
    return parts


def split_css_tokens(text: str) -> list[str]:
    """Split CSS value tokens on whitespace outside parentheses."""
    tokens: list[str] = []
    depth = 0
    start: int | None = None
    for i, ch in enumerate(text):
        if ch == "(":
            if start is None:
                start = i
            depth += 1
        elif ch == ")":
            depth = max(0, depth - 1)
        elif ch.isspace() and depth == 0:
            if start is not None:
                tokens.append(text[start:i])
                start = None
        elif start is None:
            start = i
    if start is not None:
        tokens.append(text[start:])
    return tokens


def _parse_color_mix_component(
    component: str,
    current_color: RGBA | None = None,
) -> tuple[RGBA, float | None] | None:
    tokens = split_css_tokens(component.strip())
    if not tokens or len(tokens) > 2:
        return None
    if len(tokens) == 1:
        color = parse_color(tokens[0], current_color=current_color)
        return (color, None) if color is not None else None

    first, second = tokens[0], tokens[1]
    if first.endswith("%"):
        pct = _parse_percent_or_number(first, pct_scale=100.0)
        color = parse_color(second, current_color=current_color)
    elif second.endswith("%"):
        pct = _parse_percent_or_number(second, pct_scale=100.0)
        color = parse_color(first, current_color=current_color)
    else:
        return None
    if color is None or pct is None or pct < 0.0 or pct > 100.0:
        return None
    return color, pct


def _rgb_to_hsl(r: int, g: int, b: int) -> tuple[float, float, float, bool]:
    """Convert 8-bit sRGB channels to (h_deg, s_pct, l_pct, is_achromatic)."""
    r_, g_, b_ = r / 255.0, g / 255.0, b / 255.0
    mx = max(r_, g_, b_)
    mn = min(r_, g_, b_)
    l_val = (mx + mn) * 0.5
    if mx == mn:
        return 0.0, 0.0, l_val * 100.0, True
    d = mx - mn
    s = d / (2.0 - mx - mn) if l_val > 0.5 else d / (mx + mn)
    if mx == r_:
        h = ((g_ - b_) / d + (6.0 if g_ < b_ else 0.0)) * 60.0
    elif mx == g_:
        h = ((b_ - r_) / d + 2.0) * 60.0
    else:
        h = ((r_ - g_) / d + 4.0) * 60.0
    return h % 360.0, s * 100.0, l_val * 100.0, False


def _xyz_d65_to_d50(x: float, y: float, z: float) -> tuple[float, float, float]:
    """Bradford chromatic adaptation from D65 to D50."""
    return (
        1.0479298208405488 * x + 0.022946793341019088 * y - 0.05019222954313557 * z,
        0.029627815688159344 * x + 0.990434484573249 * y - 0.01707382502938514 * z,
        -0.009243058152591178 * x + 0.015055144896577895 * y + 0.7518742899580008 * z,
    )


def _rgb_to_xyz_d65(r: int, g: int, b: int) -> tuple[float, float, float]:
    """Convert 8-bit sRGB channels to CIE XYZ (D65)."""
    r_lin = _linearize_channel(r)
    g_lin = _linearize_channel(g)
    b_lin = _linearize_channel(b)
    return (
        0.41239079926595934 * r_lin + 0.357584339383878 * g_lin + 0.1804807884018343 * b_lin,
        0.21263900587151027 * r_lin + 0.715168678767756 * g_lin + 0.07219231536073371 * b_lin,
        0.01933081871559182 * r_lin + 0.11919477979462598 * g_lin + 0.9505321522496607 * b_lin,
    )


def _rgb_to_display_p3(r: int, g: int, b: int) -> tuple[float, float, float]:
    x, y, z = _rgb_to_xyz_d65(r, g, b)
    r_lin = 2.493496911941425 * x - 0.9313836179191239 * y - 0.40271078445071684 * z
    g_lin = -0.8294889695615747 * x + 1.7626640603183463 * y + 0.023624685841943577 * z
    b_lin = 0.03584583024378447 * x - 0.07617238926804182 * y + 0.9568845240076872 * z
    return (
        _srgb_gamma_encode_unclamped(r_lin),
        _srgb_gamma_encode_unclamped(g_lin),
        _srgb_gamma_encode_unclamped(b_lin),
    )


def _display_p3_to_rgb(c1: float, c2: float, c3: float) -> tuple[int, int, int]:
    r_lin = _srgb_linearize_float(c1)
    g_lin = _srgb_linearize_float(c2)
    b_lin = _srgb_linearize_float(c3)
    x65 = 0.4865709486482162 * r_lin + 0.26566769316909306 * g_lin + 0.1982172852343625 * b_lin
    y65 = 0.2289745640697488 * r_lin + 0.6917385218365064 * g_lin + 0.079286914093745 * b_lin
    z65 = 0.04511338185890264 * g_lin + 1.043944368900976 * b_lin
    return _xyz_d65_to_rgb(x65, y65, z65)


def _rgb_to_a98(r: int, g: int, b: int) -> tuple[float, float, float]:
    x, y, z = _rgb_to_xyz_d65(r, g, b)
    r_lin = 1.9668218218893714 * x - 0.5486509327579772 * y - 0.29743451988296424 * z
    g_lin = -0.9551962721912953 * x + 1.938361983365805 * y + 0.02708434265463801 * z
    b_lin = 0.01448358565558654 * x - 0.1292978858720944 * y + 1.0091844260004338 * z
    exp = 256.0 / 563.0
    return (
        math.copysign(abs(r_lin) ** exp, r_lin),
        math.copysign(abs(g_lin) ** exp, g_lin),
        math.copysign(abs(b_lin) ** exp, b_lin),
    )


def _a98_to_rgb(c1: float, c2: float, c3: float) -> tuple[int, int, int]:
    exp = 563.0 / 256.0
    r_lin = math.copysign(abs(c1) ** exp, c1)
    g_lin = math.copysign(abs(c2) ** exp, c2)
    b_lin = math.copysign(abs(c3) ** exp, c3)
    x65 = 0.5766690429101305 * r_lin + 0.1855582379065463 * g_lin + 0.1882286462349947 * b_lin
    y65 = 0.29734497525053605 * r_lin + 0.6273635662554661 * g_lin + 0.07529145849399788 * b_lin
    z65 = 0.02703136138641234 * r_lin + 0.07068885253582723 * g_lin + 0.9913375368376388 * b_lin
    return _xyz_d65_to_rgb(x65, y65, z65)


def _rgb_to_prophoto(r: int, g: int, b: int) -> tuple[float, float, float]:
    x65, y65, z65 = _rgb_to_xyz_d65(r, g, b)
    x50, y50, z50 = _xyz_d65_to_d50(x65, y65, z65)
    r_lin = 1.3457989731028281 * x50 - 0.25558010007997534 * y50 - 0.05110628506753401 * z50
    g_lin = -0.5446224939028347 * x50 + 1.5082327413132781 * y50 + 0.02053603239147973 * z50
    b_lin = 1.2119675456389454 * z50
    def _enc(v: float) -> float:
        av = abs(v)
        if av < (1.0 / 512.0):
            return 16.0 * v
        return math.copysign(av ** (1.0 / 1.8), v)
    return _enc(r_lin), _enc(g_lin), _enc(b_lin)


def _prophoto_to_rgb(c1: float, c2: float, c3: float) -> tuple[int, int, int]:
    def _lin(v: float) -> float:
        av = abs(v)
        if av < (16.0 / 512.0):
            return v / 16.0
        return math.copysign(av ** 1.8, v)
    r_lin, g_lin, b_lin = _lin(c1), _lin(c2), _lin(c3)
    x50 = 0.7977604896723027 * r_lin + 0.13518583717574031 * g_lin + 0.0313493495815248 * b_lin
    y50 = 0.2880711282292934 * r_lin + 0.7118432178101014 * g_lin + 0.00008565396060525902 * b_lin
    z50 = 0.8251046025104602 * b_lin
    x65, y65, z65 = _xyz_d50_to_d65(x50, y50, z50)
    return _xyz_d65_to_rgb(x65, y65, z65)


def _rgb_to_rec2020(r: int, g: int, b: int) -> tuple[float, float, float]:
    x, y, z = _rgb_to_xyz_d65(r, g, b)
    r_lin = 1.7166511879712674 * x - 0.35567078377639233 * y - 0.25336628137365974 * z
    g_lin = -0.6666843518324892 * x + 1.6164812366349395 * y + 0.01576854581391113 * z
    b_lin = 0.017639857445310783 * x - 0.042770613257808524 * y + 0.9421031212354738 * z
    rec_alpha = 1.09929682680944
    rec_beta = 0.018053968510807
    def _enc(v: float) -> float:
        av = abs(v)
        if av < rec_beta:
            return 4.5 * v
        return math.copysign(rec_alpha * (av ** 0.45) - (rec_alpha - 1.0), v)
    return _enc(r_lin), _enc(g_lin), _enc(b_lin)


def _rec2020_to_rgb(c1: float, c2: float, c3: float) -> tuple[int, int, int]:
    rec_alpha = 1.09929682680944
    rec_beta = 0.018053968510807
    def _lin(v: float) -> float:
        av = abs(v)
        if av < rec_beta * 4.5:
            return v / 4.5
        return math.copysign(((av + rec_alpha - 1.0) / rec_alpha) ** (1.0 / 0.45), v)
    r_lin, g_lin, b_lin = _lin(c1), _lin(c2), _lin(c3)
    x65 = 0.6369580483012914 * r_lin + 0.14461690358620832 * g_lin + 0.1688809751641721 * b_lin
    y65 = 0.2627002120112671 * r_lin + 0.6779980715188708 * g_lin + 0.05930171646986196 * b_lin
    z65 = 0.028072693049087428 * g_lin + 1.060985057710791 * b_lin
    return _xyz_d65_to_rgb(x65, y65, z65)


def _rgb_to_lab(r: int, g: int, b: int) -> tuple[float, float, float]:
    """Convert 8-bit sRGB channels to CIE Lab (D50, L in [0, 100])."""
    x65, y65, z65 = _rgb_to_xyz_d65(r, g, b)
    x50, y50, z50 = _xyz_d65_to_d50(x65, y65, z65)
    xr = x50 / 0.9642956764295677
    yr = y50 / 1.0
    zr = z50 / 0.8251046025104602

    kappa = 24389.0 / 27.0
    epsilon = 216.0 / 24389.0

    def _f(t: float) -> float:
        return t ** (1.0 / 3.0) if t > epsilon else (kappa * t + 16.0) / 116.0

    fx, fy, fz = _f(xr), _f(yr), _f(zr)
    return 116.0 * fy - 16.0, 500.0 * (fx - fy), 200.0 * (fy - fz)


def _interpolate_hue(
    h1: float,
    h2: float,
    w1: float,
    w2: float,
    method: str,
    achromatic1: bool,
    achromatic2: bool,
) -> float:
    """Interpolate hue angles according to CSS Color 4 hue interpolation rules."""
    if achromatic1 and achromatic2:
        return 0.0
    if achromatic1:
        return h2 % 360.0
    if achromatic2:
        return h1 % 360.0

    a1 = h1 % 360.0
    a2 = h2 % 360.0
    diff = a2 - a1
    if method == "shorter":
        if diff > 180.0:
            a1 += 360.0
        elif diff < -180.0:
            a2 += 360.0
    elif method == "longer":
        if 0.0 < diff < 180.0:
            a1 += 360.0
        elif -180.0 < diff <= 0.0:
            a2 += 360.0
    elif method == "increasing":
        if a2 < a1:
            a2 += 360.0
    elif method == "decreasing":
        if a1 < a2:
            a1 += 360.0
    return (a1 * w1 + a2 * w2) % 360.0


def _rgb_to_oklab(r: int, g: int, b: int) -> tuple[float, float, float]:
    """Convert 8-bit sRGB channels to Oklab (L in [0, 1], a, b)."""
    r_lin = _linearize_channel(r)
    g_lin = _linearize_channel(g)
    b_lin = _linearize_channel(b)

    l_lms = 0.4122214708 * r_lin + 0.5363325363 * g_lin + 0.0514459929 * b_lin
    m_lms = 0.2119034982 * r_lin + 0.6806995451 * g_lin + 0.1073969566 * b_lin
    s_lms = 0.0883024619 * r_lin + 0.2817188376 * g_lin + 0.6299787005 * b_lin

    l_root = math.copysign(abs(l_lms) ** (1.0 / 3.0), l_lms)
    m_root = math.copysign(abs(m_lms) ** (1.0 / 3.0), m_lms)
    s_root = math.copysign(abs(s_lms) ** (1.0 / 3.0), s_lms)

    lightness = 0.2104542553 * l_root + 0.7936177850 * m_root - 0.0040720468 * s_root
    a_axis = 1.9779984951 * l_root - 2.4285922050 * m_root + 0.4505937099 * s_root
    b_axis = 0.0259040371 * l_root + 0.7827717662 * m_root - 0.8086757660 * s_root
    return lightness, a_axis, b_axis


def _parse_color_mix(text: str, current_color: RGBA | None = None) -> RGBA | None:
    """Parse CSS Color 5 color-mix(in <space> [<hue> hue], c1 [p1%], c2 [p2%])."""
    lower = text.lower()
    if not lower.startswith("color-mix(") or _find_matching_paren(text, 9) != len(text) - 1:
        return None
    inner = text[10:-1].strip()
    args = _split_top_level_commas(inner)
    if len(args) != 3:
        return None

    method_tokens = args[0].lower().split()
    if len(method_tokens) < 2 or method_tokens[0] != "in":
        return None
    color_space = method_tokens[1]
    hue_method = "shorter"
    polar_spaces = {"hsl", "hwb", "lch", "oklch"}
    rect_spaces = {
        "srgb", "srgb-linear", "display-p3", "a98-rgb", "prophoto-rgb", "rec2020",
        "xyz", "xyz-d65", "xyz-d50", "lab", "oklab",
    }

    if color_space in rect_spaces:
        if len(method_tokens) != 2:
            return None
    elif color_space in polar_spaces:
        if len(method_tokens) == 4 and method_tokens[3] == "hue" and method_tokens[2] in {
            "shorter", "longer", "increasing", "decreasing"
        }:
            hue_method = method_tokens[2]
        elif len(method_tokens) != 2:
            return None
    else:
        return None

    comp1 = _parse_color_mix_component(args[1], current_color=current_color)
    comp2 = _parse_color_mix_component(args[2], current_color=current_color)
    if comp1 is None or comp2 is None:
        return None

    c1, p1 = comp1
    c2, p2 = comp2
    if p1 is None and p2 is None:
        p1, p2 = 50.0, 50.0
    elif p1 is None:
        assert p2 is not None
        p1 = 100.0 - p2
    elif p2 is None:
        p2 = 100.0 - p1

    total = p1 + p2
    if p1 < 0.0 or p2 < 0.0 or total <= 0.0:
        return None

    alpha_mult = total / 100.0 if total < 100.0 else 1.0
    w1 = p1 / total
    w2 = p2 / total
    a_interp = c1.a * w1 + c2.a * w2
    if a_interp <= 0.0:
        return RGBA(0, 0, 0, 0.0)
    out_alpha = _clamp_alpha(a_interp * alpha_mult)

    if color_space == "srgb":
        r = (c1.r * c1.a * w1 + c2.r * c2.a * w2) / a_interp
        g = (c1.g * c1.a * w1 + c2.g * c2.a * w2) / a_interp
        b = (c1.b * c1.a * w1 + c2.b * c2.a * w2) / a_interp
        return RGBA(_clamp_byte(r), _clamp_byte(g), _clamp_byte(b), out_alpha)

    if color_space == "hsl":
        h1, s1, l1, ach1 = _rgb_to_hsl(c1.r, c1.g, c1.b)
        h2, s2, l2, ach2 = _rgb_to_hsl(c2.r, c2.g, c2.b)
        h_mix = _interpolate_hue(h1, h2, w1, w2, hue_method, ach1, ach2)
        s_mix = (s1 * c1.a * w1 + s2 * c2.a * w2) / a_interp
        l_mix = (l1 * c1.a * w1 + l2 * c2.a * w2) / a_interp
        r, g, b = _hsl_to_rgb(h_mix, s_mix, l_mix)
        return RGBA(r, g, b, out_alpha)

    if color_space == "hwb":
        h1, s1, l1, ach1 = _rgb_to_hsl(c1.r, c1.g, c1.b)
        h2, s2, l2, ach2 = _rgb_to_hsl(c2.r, c2.g, c2.b)
        w1_hw = min(c1.r, c1.g, c1.b) / 255.0 * 100.0
        b1_hw = (1.0 - max(c1.r, c1.g, c1.b) / 255.0) * 100.0
        w2_hw = min(c2.r, c2.g, c2.b) / 255.0 * 100.0
        b2_hw = (1.0 - max(c2.r, c2.g, c2.b) / 255.0) * 100.0
        h_mix = _interpolate_hue(h1, h2, w1, w2, hue_method, ach1 or (w1_hw + b1_hw >= 100.0), ach2 or (w2_hw + b2_hw >= 100.0))
        w_mix = (w1_hw * c1.a * w1 + w2_hw * c2.a * w2) / a_interp
        b_mix = (b1_hw * c1.a * w1 + b2_hw * c2.a * w2) / a_interp
        r, g, b = _hwb_to_rgb(h_mix, w_mix, b_mix)
        return RGBA(r, g, b, out_alpha)

    if color_space == "lab":
        l1, a1, b1 = _rgb_to_lab(c1.r, c1.g, c1.b)
        l2, a2, b2 = _rgb_to_lab(c2.r, c2.g, c2.b)
        l_mix = (l1 * c1.a * w1 + l2 * c2.a * w2) / a_interp
        a_mix = (a1 * c1.a * w1 + a2 * c2.a * w2) / a_interp
        b_mix = (b1 * c1.a * w1 + b2 * c2.a * w2) / a_interp
        r, g, b = _lab_to_rgb(l_mix, a_mix, b_mix)
        return RGBA(r, g, b, out_alpha)

    if color_space == "lch":
        l1, a1, b1 = _rgb_to_lab(c1.r, c1.g, c1.b)
        l2, a2, b2 = _rgb_to_lab(c2.r, c2.g, c2.b)
        ch1 = math.hypot(a1, b1)
        ch2 = math.hypot(a2, b2)
        h1 = math.degrees(math.atan2(b1, a1)) % 360.0
        h2 = math.degrees(math.atan2(b2, a2)) % 360.0
        h_mix = _interpolate_hue(h1, h2, w1, w2, hue_method, ch1 < 1e-4, ch2 < 1e-4)
        l_mix = (l1 * c1.a * w1 + l2 * c2.a * w2) / a_interp
        ch_mix = (ch1 * c1.a * w1 + ch2 * c2.a * w2) / a_interp
        hue_rad = math.radians(h_mix)
        r, g, b = _lab_to_rgb(l_mix, ch_mix * math.cos(hue_rad), ch_mix * math.sin(hue_rad))
        return RGBA(r, g, b, out_alpha)

    if color_space == "oklab":
        l1, a1, b1 = _rgb_to_oklab(c1.r, c1.g, c1.b)
        l2, a2, b2 = _rgb_to_oklab(c2.r, c2.g, c2.b)
        l_mix = (l1 * c1.a * w1 + l2 * c2.a * w2) / a_interp
        a_mix = (a1 * c1.a * w1 + a2 * c2.a * w2) / a_interp
        b_mix = (b1 * c1.a * w1 + b2 * c2.a * w2) / a_interp
        r, g, b = _oklab_to_rgb(l_mix, a_mix, b_mix)
        return RGBA(r, g, b, out_alpha)

    if color_space == "oklch":
        l1, a1, b1 = _rgb_to_oklab(c1.r, c1.g, c1.b)
        l2, a2, b2 = _rgb_to_oklab(c2.r, c2.g, c2.b)
        ch1 = math.hypot(a1, b1)
        ch2 = math.hypot(a2, b2)
        h1 = math.degrees(math.atan2(b1, a1)) % 360.0
        h2 = math.degrees(math.atan2(b2, a2)) % 360.0
        h_mix = _interpolate_hue(h1, h2, w1, w2, hue_method, ch1 < 1e-6, ch2 < 1e-6)
        l_mix = (l1 * c1.a * w1 + l2 * c2.a * w2) / a_interp
        ch_mix = (ch1 * c1.a * w1 + ch2 * c2.a * w2) / a_interp
        hue_rad = math.radians(h_mix)
        r, g, b = _oklab_to_rgb(l_mix, ch_mix * math.cos(hue_rad), ch_mix * math.sin(hue_rad))
        return RGBA(r, g, b, out_alpha)

    if color_space in {"display-p3", "a98-rgb", "prophoto-rgb", "rec2020", "xyz", "xyz-d65", "xyz-d50"}:
        if color_space == "display-p3":
            conv_in, conv_out = _rgb_to_display_p3, _display_p3_to_rgb
        elif color_space == "a98-rgb":
            conv_in, conv_out = _rgb_to_a98, _a98_to_rgb
        elif color_space == "prophoto-rgb":
            conv_in, conv_out = _rgb_to_prophoto, _prophoto_to_rgb
        elif color_space == "rec2020":
            conv_in, conv_out = _rgb_to_rec2020, _rec2020_to_rgb
        elif color_space == "xyz-d50":
            conv_in = lambda r, g, b: _xyz_d65_to_d50(*_rgb_to_xyz_d65(r, g, b))
            conv_out = lambda x, y, z: _xyz_d65_to_rgb(*_xyz_d50_to_d65(x, y, z))
        else:
            conv_in, conv_out = _rgb_to_xyz_d65, _xyz_d65_to_rgb
        u1, v1, z1 = conv_in(c1.r, c1.g, c1.b)
        u2, v2, z2 = conv_in(c2.r, c2.g, c2.b)
        u_mix = (u1 * c1.a * w1 + u2 * c2.a * w2) / a_interp
        v_mix = (v1 * c1.a * w1 + v2 * c2.a * w2) / a_interp
        z_mix = (z1 * c1.a * w1 + z2 * c2.a * w2) / a_interp
        r, g, b = conv_out(u_mix, v_mix, z_mix)
        return RGBA(r, g, b, out_alpha)

    r_lin = (_linearize_channel(c1.r) * c1.a * w1 + _linearize_channel(c2.r) * c2.a * w2) / a_interp
    g_lin = (_linearize_channel(c1.g) * c1.a * w1 + _linearize_channel(c2.g) * c2.a * w2) / a_interp
    b_lin = (_linearize_channel(c1.b) * c1.a * w1 + _linearize_channel(c2.b) * c2.a * w2) / a_interp
    return RGBA(
        _srgb_gamma_encode(r_lin),
        _srgb_gamma_encode(g_lin),
        _srgb_gamma_encode(b_lin),
        out_alpha,
    )


def _parse_color_function(text: str, current_color: RGBA | None = None) -> RGBA | None:
    """Parse CSS Color 4/5 color(<space> c1 c2 c3 [/ alpha]) including relative syntax."""
    lower = text.lower()
    if not lower.startswith("color(") or _find_matching_paren(text, 5) != len(text) - 1:
        return None
    inner = text[6:-1].strip()
    if re.match(r"^from\b", inner, re.IGNORECASE):
        return _parse_relative_color("color", inner, current_color=current_color)
    alpha = 1.0
    left, right = _split_top_level_slash(inner)
    if right is not None:
        parsed_alpha = _parse_alpha(right)
        if parsed_alpha is None:
            return None
        alpha = parsed_alpha
        inner = left
    tokens = split_css_tokens(inner)
    if len(tokens) != 4:
        return None
    space = tokens[0].lower()
    c1 = _parse_percent_or_number(tokens[1], pct_scale=1.0)
    c2 = _parse_percent_or_number(tokens[2], pct_scale=1.0)
    c3 = _parse_percent_or_number(tokens[3], pct_scale=1.0)
    if c1 is None or c2 is None or c3 is None:
        return None
    return _color_space_to_rgba(space, c1, c2, c3, alpha)


def _color_space_to_rgba(space: str, c1: float, c2: float, c3: float, alpha: float) -> RGBA | None:
    if space == "srgb":
        return RGBA(_clamp_byte(c1 * 255.0), _clamp_byte(c2 * 255.0), _clamp_byte(c3 * 255.0), alpha)
    if space == "srgb-linear":
        return RGBA(_srgb_gamma_encode(c1), _srgb_gamma_encode(c2), _srgb_gamma_encode(c3), alpha)
    if space == "display-p3":
        r, g, b = _display_p3_to_rgb(c1, c2, c3)
        return RGBA(r, g, b, alpha)
    if space == "a98-rgb":
        r, g, b = _a98_to_rgb(c1, c2, c3)
        return RGBA(r, g, b, alpha)
    if space == "prophoto-rgb":
        r, g, b = _prophoto_to_rgb(c1, c2, c3)
        return RGBA(r, g, b, alpha)
    if space == "rec2020":
        r, g, b = _rec2020_to_rgb(c1, c2, c3)
        return RGBA(r, g, b, alpha)
    if space in {"xyz", "xyz-d65"}:
        r, g, b = _xyz_d65_to_rgb(c1, c2, c3)
        return RGBA(r, g, b, alpha)
    if space == "xyz-d50":
        x65, y65, z65 = _xyz_d50_to_d65(c1, c2, c3)
        r, g, b = _xyz_d65_to_rgb(x65, y65, z65)
        return RGBA(r, g, b, alpha)
    return None


def _split_top_level_slash(text: str) -> tuple[str, str | None]:
    depth = 0
    for i, ch in enumerate(text):
        if ch == "(":
            depth += 1
        elif ch == ")":
            depth = max(0, depth - 1)
        elif ch == "/" and depth == 0:
            return text[:i].strip(), text[i + 1 :].strip()
    return text.strip(), None


def _eval_relative_channel(expr: str, env: dict[str, float], pct_scale: float | None = 1.0) -> float | None:
    """Evaluate a CSS Color 5 relative color channel expression with optional calc/min/max/clamp."""
    cleaned = expr.strip()
    if not cleaned:
        return None
    if cleaned.lower() == "none":
        return 0.0

    n = len(cleaned)
    pos = 0

    def _skip_ws() -> None:
        nonlocal pos
        while pos < n and cleaned[pos].isspace():
            pos += 1

    def _parse_expr() -> float | None:
        nonlocal pos
        left = _parse_term()
        if left is None:
            return None
        while True:
            _skip_ws()
            if pos >= n or cleaned[pos] not in "+-":
                break
            op = cleaned[pos]
            pos += 1
            right = _parse_term()
            if right is None:
                return None
            left = left + right if op == "+" else left - right
        return left

    def _parse_term() -> float | None:
        nonlocal pos
        left = _parse_factor()
        if left is None:
            return None
        while True:
            _skip_ws()
            if pos >= n or cleaned[pos] not in "*/":
                break
            op = cleaned[pos]
            pos += 1
            right = _parse_factor()
            if right is None:
                return None
            if op == "*":
                left *= right
            else:
                if right == 0.0:
                    return None
                left /= right
        return left

    def _parse_factor() -> float | None:
        nonlocal pos
        _skip_ws()
        if pos >= n:
            return None
        sign = 1.0
        if cleaned[pos] in "+-":
            if cleaned[pos] == "-":
                sign = -1.0
            pos += 1
            _skip_ws()
            if pos >= n:
                return None

        if cleaned[pos] == "(":
            close_idx = _find_matching_paren(cleaned, pos)
            if close_idx == -1:
                return None
            inner_sub = cleaned[pos + 1 : close_idx]
            pos = close_idx + 1
            val = _eval_relative_channel(inner_sub, env, pct_scale=pct_scale)
            return sign * val if val is not None else None

        fn_m = re.match(r"^(calc|min|max|clamp)\(", cleaned[pos:], re.IGNORECASE)
        if fn_m:
            fn_name = fn_m.group(1).lower()
            open_idx = pos + len(fn_name)
            close_idx = _find_matching_paren(cleaned, open_idx)
            if close_idx == -1:
                return None
            inner_sub = cleaned[open_idx + 1 : close_idx]
            pos = close_idx + 1
            if fn_name == "calc":
                val = _eval_relative_channel(inner_sub, env, pct_scale=pct_scale)
                return sign * val if val is not None else None
            args = _split_top_level_commas(inner_sub)
            if not args or any(not a for a in args):
                return None
            vals = [_eval_relative_channel(a, env, pct_scale=pct_scale) for a in args]
            if any(v is None for v in vals):
                return None
            nums = [v for v in vals if v is not None]
            if fn_name == "min":
                return sign * min(nums)
            if fn_name == "max":
                return sign * max(nums)
            if len(nums) != 3:
                return None
            return sign * max(nums[0], min(nums[1], nums[2]))

        num_m = re.match(r"^([0-9]+(?:\.[0-9]+)?|\.[0-9]+)(%|deg|rad|grad|turn)?(?![a-zA-Z0-9_%])", cleaned[pos:], re.IGNORECASE)
        if num_m:
            pos += num_m.end()
            val = float(num_m.group(1))
            unit = (num_m.group(2) or "").lower()
            if unit == "%":
                if pct_scale is None:
                    return None
                val = (val / 100.0) * pct_scale
            elif unit == "rad":
                val = math.degrees(val)
            elif unit == "grad":
                val = val * 0.9
            elif unit == "turn":
                val = val * 360.0
            return sign * val

        id_m = re.match(r"^([a-zA-Z_][a-zA-Z0-9_-]*)", cleaned[pos:])
        if id_m:
            pos += id_m.end()
            ident = id_m.group(1).lower()
            if ident in env:
                return sign * env[ident]
            if ident == "pi":
                return sign * math.pi
            if ident == "e":
                return sign * math.e
            return None
        return None

    res = _parse_expr()
    _skip_ws()
    if res is None or pos != n:
        return None
    return res


def _parse_relative_color(fn: str, inner: str, current_color: RGBA | None = None) -> RGBA | None:
    """Parse CSS Color 5 relative color syntax: <fn>(from <origin> [<space>] c1 c2 c3 [/ alpha])."""
    left, alpha_expr = _split_top_level_slash(inner)
    tokens = split_css_tokens(left)
    if not tokens or tokens[0].lower() != "from":
        return None
    if fn == "color":
        if len(tokens) != 6:
            return None
        origin_tok, space, ch_tokens = tokens[1], tokens[2].lower(), tokens[3:6]
    else:
        if len(tokens) != 5:
            return None
        origin_tok, space, ch_tokens = tokens[1], fn, tokens[2:5]

    origin = parse_color(origin_tok, current_color=current_color)
    if origin is None:
        return None

    if space in {"rgb", "rgba"}:
        env = {"r": float(origin.r), "g": float(origin.g), "b": float(origin.b), "alpha": origin.a}
        scales: tuple[float | None, float | None, float | None] = (255.0, 255.0, 255.0)
    elif space in {"hsl", "hsla"}:
        h, s, l_val, _ = _rgb_to_hsl(origin.r, origin.g, origin.b)
        env = {"h": h, "s": s, "l": l_val, "alpha": origin.a}
        scales = (None, 100.0, 100.0)
    elif space == "hwb":
        h, _, _, _ = _rgb_to_hsl(origin.r, origin.g, origin.b)
        w = min(origin.r, origin.g, origin.b) / 255.0 * 100.0
        b_val = (1.0 - max(origin.r, origin.g, origin.b) / 255.0) * 100.0
        env = {"h": h, "w": w, "b": b_val, "alpha": origin.a}
        scales = (None, 100.0, 100.0)
    elif space == "lab":
        l_val, a_axis, b_axis = _rgb_to_lab(origin.r, origin.g, origin.b)
        env = {"l": l_val, "a": a_axis, "b": b_axis, "alpha": origin.a}
        scales = (100.0, 125.0, 125.0)
    elif space == "lch":
        l_val, a_axis, b_axis = _rgb_to_lab(origin.r, origin.g, origin.b)
        chroma = math.hypot(a_axis, b_axis)
        hue = math.degrees(math.atan2(b_axis, a_axis)) % 360.0 if chroma > 1e-6 else 0.0
        env = {"l": l_val, "c": chroma, "h": hue, "alpha": origin.a}
        scales = (100.0, 150.0, None)
    elif space == "oklab":
        l_val, a_axis, b_axis = _rgb_to_oklab(origin.r, origin.g, origin.b)
        env = {"l": l_val, "a": a_axis, "b": b_axis, "alpha": origin.a}
        scales = (1.0, 0.4, 0.4)
    elif space == "oklch":
        l_val, a_axis, b_axis = _rgb_to_oklab(origin.r, origin.g, origin.b)
        chroma = math.hypot(a_axis, b_axis)
        hue = math.degrees(math.atan2(b_axis, a_axis)) % 360.0 if chroma > 1e-6 else 0.0
        env = {"l": l_val, "c": chroma, "h": hue, "alpha": origin.a}
        scales = (1.0, 0.4, None)
    elif space in {"srgb", "srgb-linear", "display-p3", "a98-rgb", "prophoto-rgb", "rec2020"}:
        if space == "srgb":
            c1, c2, c3 = origin.r / 255.0, origin.g / 255.0, origin.b / 255.0
        elif space == "srgb-linear":
            c1, c2, c3 = _linearize_channel(origin.r), _linearize_channel(origin.g), _linearize_channel(origin.b)
        elif space == "display-p3":
            c1, c2, c3 = _rgb_to_display_p3(origin.r, origin.g, origin.b)
        elif space == "a98-rgb":
            c1, c2, c3 = _rgb_to_a98(origin.r, origin.g, origin.b)
        elif space == "prophoto-rgb":
            c1, c2, c3 = _rgb_to_prophoto(origin.r, origin.g, origin.b)
        else:
            c1, c2, c3 = _rgb_to_rec2020(origin.r, origin.g, origin.b)
        env = {"r": c1, "g": c2, "b": c3, "alpha": origin.a}
        scales = (1.0, 1.0, 1.0)
    elif space in {"xyz", "xyz-d65", "xyz-d50"}:
        x65, y65, z65 = _rgb_to_xyz_d65(origin.r, origin.g, origin.b)
        c1, c2, c3 = _xyz_d65_to_d50(x65, y65, z65) if space == "xyz-d50" else (x65, y65, z65)
        env = {"x": c1, "y": c2, "z": c3, "alpha": origin.a}
        scales = (1.0, 1.0, 1.0)
    else:
        return None

    v1 = _eval_relative_channel(ch_tokens[0], env, pct_scale=scales[0])
    v2 = _eval_relative_channel(ch_tokens[1], env, pct_scale=scales[1])
    v3 = _eval_relative_channel(ch_tokens[2], env, pct_scale=scales[2])
    if v1 is None or v2 is None or v3 is None:
        return None

    alpha = origin.a
    if alpha_expr is not None:
        eval_alpha = _eval_relative_channel(alpha_expr, env, pct_scale=1.0)
        if eval_alpha is None:
            return None
        alpha = _clamp_alpha(eval_alpha)

    if space in {"rgb", "rgba"}:
        return RGBA(_clamp_byte(v1), _clamp_byte(v2), _clamp_byte(v3), alpha)
    if space in {"hsl", "hsla"}:
        r, g, b = _hsl_to_rgb(v1, max(0.0, v2), max(0.0, min(100.0, v3)))
        return RGBA(r, g, b, alpha)
    if space == "hwb":
        r, g, b = _hwb_to_rgb(v1, v2, v3)
        return RGBA(r, g, b, alpha)
    if space == "lab":
        r, g, b = _lab_to_rgb(max(0.0, min(100.0, v1)), v2, v3)
        return RGBA(r, g, b, alpha)
    if space == "lch":
        hue_rad = math.radians(v3)
        chroma = max(0.0, v2)
        r, g, b = _lab_to_rgb(max(0.0, min(100.0, v1)), chroma * math.cos(hue_rad), chroma * math.sin(hue_rad))
        return RGBA(r, g, b, alpha)
    if space == "oklab":
        r, g, b = _oklab_to_rgb(max(0.0, min(1.0, v1)), v2, v3)
        return RGBA(r, g, b, alpha)
    if space == "oklch":
        hue_rad = math.radians(v3)
        chroma = max(0.0, v2)
        r, g, b = _oklab_to_rgb(max(0.0, min(1.0, v1)), chroma * math.cos(hue_rad), chroma * math.sin(hue_rad))
        return RGBA(r, g, b, alpha)
    return _color_space_to_rgba(space, v1, v2, v3, alpha)


def _parse_light_dark(text: str, current_color: RGBA | None = None) -> RGBA | None:
    """Parse CSS Color 5 light-dark(light, dark) on OpenA11y's default light color scheme."""
    lower = text.lower()
    if not lower.startswith("light-dark(") or _find_matching_paren(text, 10) != len(text) - 1:
        return None
    inner = text[11:-1].strip()
    args = _split_top_level_commas(inner)
    if len(args) != 2 or not args[0] or not args[1]:
        return None
    dark_check = parse_color(args[1], current_color=current_color)
    if dark_check is None:
        return None
    return parse_color(args[0], current_color=current_color)


def parse_color(value: str, current_color: RGBA | None = None) -> RGBA | None:
    """Parse a CSS color string into RGBA, or return None if unsupported/invalid."""
    text = value.strip()
    if not text:
        return None
    # Strip !important suffix if present
    text = _IMPORTANT_RE.sub("", text).strip()
    lower = text.lower()

    if lower == "currentcolor":
        return current_color

    if lower.startswith("color-mix("):
        return _parse_color_mix(text, current_color=current_color)

    if lower.startswith("light-dark("):
        return _parse_light_dark(text, current_color=current_color)

    if lower.startswith("color("):
        return _parse_color_function(text, current_color=current_color)

    rel_m = re.match(r"^(rgba?|hsla?|hwb|lab|lch|oklab|oklch)\(", lower)
    if rel_m and _find_matching_paren(text, rel_m.end() - 1) == len(text) - 1:
        rel_inner = text[rel_m.end() : -1].strip()
        if re.match(r"^from\b", rel_inner, re.IGNORECASE):
            return _parse_relative_color(rel_m.group(1), rel_inner, current_color=current_color)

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

    func_match = re.match(r"^(rgba?|hsla?|hwb|lab|lch|oklab|oklch)\(", lower)
    if not func_match or _find_matching_paren(text, func_match.end() - 1) != len(text) - 1:
        return None

    fn = func_match.group(1)
    channels, alpha_tok = _split_func_args(text[func_match.end() : -1].strip())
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
        h = _parse_angle_deg(channels[0])
        s = _parse_percent_or_number(channels[1], pct_scale=100.0)
        l_val = _parse_percent_or_number(channels[2], pct_scale=100.0)
        if h is None or s is None or l_val is None:
            return None
        if (
            not channels[1].endswith("%")
            and channels[1].lower() != "none"
            and not (channels[1].lower().startswith(_MATH_FN_PREFIXES) and "%" in channels[1])
        ) or (
            not channels[2].endswith("%")
            and channels[2].lower() != "none"
            and not (channels[2].lower().startswith(_MATH_FN_PREFIXES) and "%" in channels[2])
        ):
            return None
        r, g, b = _hsl_to_rgb(h, s, l_val)
        return RGBA(r, g, b, alpha)

    if fn == "hwb":
        h = _parse_angle_deg(channels[0])
        w = _parse_percent_or_number(channels[1], pct_scale=100.0)
        b_pct = _parse_percent_or_number(channels[2], pct_scale=100.0)
        if h is None or w is None or b_pct is None:
            return None
        r, g, b = _hwb_to_rgb(h, w, b_pct)
        return RGBA(r, g, b, alpha)

    if fn == "lab":
        lightness = _parse_percent_or_number(channels[0], pct_scale=100.0)
        a_axis = _parse_percent_or_number(channels[1], pct_scale=125.0)
        b_axis = _parse_percent_or_number(channels[2], pct_scale=125.0)
        if lightness is None or a_axis is None or b_axis is None:
            return None
        lightness = max(0.0, min(100.0, lightness))
        r, g, b = _lab_to_rgb(lightness, a_axis, b_axis)
        return RGBA(r, g, b, alpha)

    if fn == "lch":
        lightness = _parse_percent_or_number(channels[0], pct_scale=100.0)
        chroma = _parse_percent_or_number(channels[1], pct_scale=150.0)
        hue = _parse_angle_deg(channels[2])
        if lightness is None or chroma is None or hue is None:
            return None
        lightness = max(0.0, min(100.0, lightness))
        chroma = max(0.0, chroma)
        hue_rad = math.radians(hue)
        r, g, b = _lab_to_rgb(lightness, chroma * math.cos(hue_rad), chroma * math.sin(hue_rad))
        return RGBA(r, g, b, alpha)

    if fn == "oklab":
        lightness = _parse_percent_or_number(channels[0], pct_scale=1.0)
        a_axis = _parse_percent_or_number(channels[1], pct_scale=0.4)
        b_axis = _parse_percent_or_number(channels[2], pct_scale=0.4)
        if lightness is None or a_axis is None or b_axis is None:
            return None
        lightness = max(0.0, min(1.0, lightness))
        r, g, b = _oklab_to_rgb(lightness, a_axis, b_axis)
        return RGBA(r, g, b, alpha)

    if fn == "oklch":
        lightness = _parse_percent_or_number(channels[0], pct_scale=1.0)
        chroma = _parse_percent_or_number(channels[1], pct_scale=0.4)
        hue = _parse_angle_deg(channels[2])
        if lightness is None or chroma is None or hue is None:
            return None
        lightness = max(0.0, min(1.0, lightness))
        chroma = max(0.0, chroma)
        hue_rad = math.radians(hue)
        r, g, b = _oklab_to_rgb(lightness, chroma * math.cos(hue_rad), chroma * math.sin(hue_rad))
        return RGBA(r, g, b, alpha)

    return None


def _parse_gradient_color(text: str, current_color: RGBA | None = None) -> RGBA | None:
    """Extract a uniform/low-variance color from CSS linear/radial/conic gradients."""
    m = _GRADIENT_RE.match(text.strip())
    if not m:
        return None
    open_idx = m.end() - 1
    if _find_matching_paren(text.strip(), open_idx) != len(text.strip()) - 1:
        return None
    inner = text.strip()[open_idx + 1 : -1].strip()
    args = _split_top_level_commas(inner)
    if not args:
        return None

    stop_colors: list[RGBA] = []
    for idx, arg in enumerate(args):
        tokens = split_css_tokens(arg)
        if not tokens:
            continue
        parsed = parse_color(tokens[0], current_color=current_color)
        if parsed is not None:
            stop_colors.append(parsed)
            continue
        if idx == 0 and (
            tokens[0].lower() in {"to", "circle", "ellipse", "at", "from", "in"}
            or any(t.lower() == "at" for t in tokens)
            or tokens[0].lower().startswith(("closest-", "farthest-"))
            or re.match(r"^(?:0|[+-]?(?:\d+(?:\.\d+)?|\.\d+)(?:deg|rad|grad|turn))$", tokens[0], re.IGNORECASE)
        ):
            continue
        return None

    if not stop_colors or any(c.a <= 0.0 for c in stop_colors):
        return None
    lums = [relative_luminance(composite_over(c, WHITE) if c.a < 1.0 else c) for c in stop_colors]
    if max(lums) - min(lums) > 0.25:
        return None
    n = len(stop_colors)
    return RGBA(
        _clamp_byte(sum(c.r for c in stop_colors) / n),
        _clamp_byte(sum(c.g for c in stop_colors) / n),
        _clamp_byte(sum(c.b for c in stop_colors) / n),
        sum(c.a for c in stop_colors) / n,
    )


def _parse_background_layer(layer: str, current_color: RGBA | None = None) -> tuple[RGBA | None, bool]:
    """Return (color, is_gradient) for a single CSS background layer."""
    if _GRADIENT_RE.search(layer):
        return _parse_gradient_color(layer, current_color=current_color), True
    color: RGBA | None = None
    for tok in split_css_tokens(layer):
        low = tok.lower()
        if low in _BG_KEYWORDS or low.startswith("url(") or ("/" in tok and "(" not in tok):
            continue
        parsed = parse_color(tok, current_color=current_color)
        if parsed is not None:
            color = parsed
    return color, False


def parse_background_color(value: str, current_color: RGBA | None = None) -> RGBA | None:
    """Extract and composite solid/gradient color(s) from CSS background or background-color."""
    text = _IMPORTANT_RE.sub("", value.strip()).strip()
    if not text:
        return None
    direct = parse_color(text, current_color=current_color)
    if direct is not None:
        return direct
    layers = [layer.strip() for layer in _split_top_level_commas(text) if layer.strip()]
    if not layers:
        return None
    if len(layers) == 1:
        color, _ = _parse_background_layer(layers[0], current_color=current_color)
        return color

    acc, _ = _parse_background_layer(layers[-1], current_color=current_color)
    if acc is None:
        return None
    for layer in reversed(layers[:-1]):
        layer_color, is_grad = _parse_background_layer(layer, current_color=current_color)
        if layer_color is None:
            if is_grad:
                return None
            continue
        if layer_color.a > 0.0:
            acc = composite_over(layer_color, acc) if layer_color.a < 1.0 else layer_color
    return acc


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


def _merge_declaration(target: dict[str, str], prop: str, val: str) -> None:
    """Merge a CSS declaration into target, preserving earlier !important values and cascade order."""
    existing = target.get(prop)
    if existing is not None and is_important_value(existing) and not is_important_value(val):
        return
    target.pop(prop, None)
    target[prop] = val


def _split_css_declarations(css_block: str) -> list[str]:
    """Split CSS declarations on ';' outside quotes and parentheses."""
    items: list[str] = []
    depth = 0
    in_quote: str | None = None
    start = 0
    i = 0
    n = len(css_block)
    while i < n:
        ch = css_block[i]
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
                depth = max(0, depth - 1)
            elif ch == ";" and depth == 0:
                items.append(css_block[start:i])
                start = i + 1
        i += 1
    if start < n:
        items.append(css_block[start:])
    return items


def parse_declarations(css_block: str) -> dict[str, str]:
    """Parse CSS property declarations from an inline style or rule block."""
    decls: dict[str, str] = {}
    cleaned = _STYLE_COMMENT_RE.sub("", css_block)
    for item in _split_css_declarations(cleaned):
        if ":" not in item:
            continue
        prop, val = item.split(":", 1)
        raw_prop = prop.strip()
        prop_name = raw_prop if raw_prop.startswith("--") else raw_prop.lower()
        prop_val = val.strip()
        if prop_name and prop_val:
            _merge_declaration(decls, prop_name, prop_val)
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


def _split_top_level_selectors(text: str) -> list[str]:
    """Split a CSS selector list by commas outside parentheses and attribute brackets."""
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
                parts.append(text[start:i].strip())
                start = i + 1
        i += 1
    parts.append(text[start:].strip())
    return parts


def _normalize_selector(sel: str) -> str:
    collapsed = " ".join(sel.strip().lower().split())
    return re.sub(r"\s*>\s*", " > ", collapsed)


def _iter_css_blocks(css_text: str) -> list[tuple[str, str]]:
    """Extract top-level (prelude, body) blocks using brace-depth tracking."""
    blocks: list[tuple[str, str]] = []
    i = 0
    n = len(css_text)
    start = 0
    in_quote: str | None = None

    while i < n:
        ch = css_text[i]
        if in_quote is not None:
            if ch == "\\" and i + 1 < n:
                i += 2
                continue
            if ch == in_quote:
                in_quote = None
            i += 1
            continue
        if ch in ("'", '"'):
            in_quote = ch
            i += 1
            continue
        if ch == ";" and start <= i:
            # Skip standalone at-statements such as @import or @charset
            if css_text[start:i].lstrip().startswith("@"):
                start = i + 1
            i += 1
            continue
        if ch == "{":
            prelude = css_text[start:i].strip()
            depth = 1
            j = i + 1
            inner_quote: str | None = None
            while j < n and depth > 0:
                c = css_text[j]
                if inner_quote is not None:
                    if c == "\\" and j + 1 < n:
                        j += 2
                        continue
                    if c == inner_quote:
                        inner_quote = None
                else:
                    if c in ("'", '"'):
                        inner_quote = c
                    elif c == "{":
                        depth += 1
                    elif c == "}":
                        depth -= 1
                        if depth == 0:
                            break
                j += 1
            body = css_text[i + 1 : j]
            if prelude:
                blocks.append((prelude, body))
            i = j + 1
            start = i
            continue
        i += 1
    return blocks


def _should_skip_at_rule(prelude_lower: str) -> bool:
    if prelude_lower.startswith(("@keyframes", "@-webkit-keyframes", "@-moz-keyframes", "@font-face", "@page", "@property")):
        return True
    if prelude_lower.startswith("@media"):
        if "prefers-color-scheme" in prelude_lower and "light" not in prelude_lower:
            return True
        if "prefers-color-scheme" in prelude_lower and "dark" in prelude_lower:
            return True
        return any(
            token in prelude_lower
            for token in ("prefers-contrast", "forced-colors", "print")
        )
    return False


def _split_rule_body(body: str) -> tuple[str, list[tuple[str, str]]]:
    """Separate top-level CSS declarations from nested { ... } rule or @-rule blocks."""
    decl_segments: list[str] = []
    nested_blocks: list[tuple[str, str]] = []
    i = 0
    n = len(body)
    start = 0
    in_quote: str | None = None

    while i < n:
        ch = body[i]
        if in_quote is not None:
            if ch == "\\" and i + 1 < n:
                i += 2
                continue
            if ch == in_quote:
                in_quote = None
            i += 1
            continue
        if ch in ("'", '"'):
            in_quote = ch
            i += 1
            continue
        if ch == ";":
            decl_segments.append(body[start:i])
            start = i + 1
            i += 1
            continue
        if ch == "{":
            prelude = body[start:i].strip()
            depth = 1
            j = i + 1
            inner_quote: str | None = None
            while j < n and depth > 0:
                c = body[j]
                if inner_quote is not None:
                    if c == "\\" and j + 1 < n:
                        j += 2
                        continue
                    if c == inner_quote:
                        inner_quote = None
                else:
                    if c in ("'", '"'):
                        inner_quote = c
                    elif c == "{":
                        depth += 1
                    elif c == "}":
                        depth -= 1
                        if depth == 0:
                            break
                j += 1
            nested_body = body[i + 1 : j]
            if prelude:
                nested_blocks.append((prelude, nested_body))
            i = j + 1
            start = i
            continue
        i += 1

    if start < n:
        decl_segments.append(body[start:])
    return ";".join(seg for seg in decl_segments if seg.strip()), nested_blocks


def _resolve_nested_selector(parent_sel: str, child_sel: str) -> str:
    """Resolve a nested CSS selector relative to parent_sel (supporting '&' and implicit nesting)."""
    child_clean = child_sel.strip()
    if "&" in child_clean:
        return child_clean.replace("&", parent_sel)
    return f"{parent_sel} {child_clean}"


def _extract_scope_roots(prelude: str) -> list[str]:
    """Extract scope root selectors from '@scope (<root>) [to (<limit>)]'."""
    rest = prelude[len("@scope"):].strip()
    if not rest or not rest.startswith("("):
        return [""]
    close_idx = _find_matching_paren(rest, 0)
    if close_idx == -1:
        return [""]
    inner = rest[1:close_idx].strip()
    roots = [_normalize_selector(sel) for sel in _split_top_level_selectors(inner) if sel.strip()]
    return roots or [""]


def parse_stylesheet_rules(css_text: str) -> dict[str, dict[str, str]]:
    """Extract selector -> declarations mapping from CSS text, respecting @-rule scopes and CSS nesting."""
    rules: dict[str, dict[str, str]] = {}
    cleaned = _STYLE_COMMENT_RE.sub("", css_text)

    def _merge_rule_decls(sel_key: str, decls: dict[str, str]) -> None:
        if not decls:
            return
        existing = rules.setdefault(sel_key, {})
        for prop, val in decls.items():
            _merge_declaration(existing, prop, val)

    def _collect_block(prelude: str, body: str, parent_sel: str | None) -> None:
        body_stripped = body.strip()
        if not body_stripped:
            return
        prelude_lower = prelude.lower()
        if prelude_lower.startswith("@"):
            if _should_skip_at_rule(prelude_lower):
                return
            if prelude_lower.startswith("@scope"):
                if parent_sel is None:
                    for scope_root in _extract_scope_roots(prelude):
                        _collect(body_stripped, parent_sel=scope_root or None)
                else:
                    decl_text, nested_blocks = _split_rule_body(body_stripped)
                    _merge_rule_decls(parent_sel, parse_declarations(decl_text))
                    for n_prelude, n_body in nested_blocks:
                        _collect_block(n_prelude, n_body, parent_sel=parent_sel)
                return
            if prelude_lower.startswith(("@media", "@layer", "@supports", "@container")):
                if parent_sel is None:
                    _collect(body_stripped, parent_sel=None)
                else:
                    decl_text, nested_blocks = _split_rule_body(body_stripped)
                    _merge_rule_decls(parent_sel, parse_declarations(decl_text))
                    for n_prelude, n_body in nested_blocks:
                        _collect_block(n_prelude, n_body, parent_sel=parent_sel)
            return

        decl_text, nested_blocks = _split_rule_body(body_stripped)
        decls = parse_declarations(decl_text)
        for sel in _split_top_level_selectors(prelude):
            resolved = _resolve_nested_selector(parent_sel, sel) if parent_sel else sel
            sel_clean = _normalize_selector(resolved)
            if not sel_clean:
                continue
            _merge_rule_decls(sel_clean, decls)
            for n_prelude, n_body in nested_blocks:
                _collect_block(n_prelude, n_body, parent_sel=sel_clean)

    def _collect(text: str, parent_sel: str | None = None) -> None:
        for prelude, body in _iter_css_blocks(text):
            _collect_block(prelude, body, parent_sel=parent_sel)

    _collect(cleaned)
    return rules


_ORIENTATION_MEDIA_RE = re.compile(r"\(\s*orientation\s*:\s*(portrait|landscape)\s*\)", re.IGNORECASE)
_ROTATE_90_RE = re.compile(
    r"rotate\(\s*[+-]?(?:90deg|270deg|0\.25turn|0\.75turn|100grad|300grad)\s*\)",
    re.IGNORECASE,
)
_PAGE_LOCK_SELECTORS: frozenset[str] = frozenset({
    "html", "body", "main", "#app", "#root", '[role="main"]', "[role='main']",
})


def find_orientation_lock_rules(css_text: str) -> list[tuple[str, str]]:
    """Return (selector, reason) pairs for @media orientation rules that lock screen orientation."""
    findings: list[tuple[str, str]] = []
    cleaned = _STYLE_COMMENT_RE.sub("", css_text)

    def _inspect_orientation_body(text: str, parent_sel: str | None = None) -> None:
        for prelude, body in _iter_css_blocks(text):
            p_low = prelude.lower()
            if p_low.startswith("@"):
                if not _should_skip_at_rule(p_low):
                    _inspect_orientation_body(body, parent_sel=parent_sel)
                continue
            decl_text, nested_blocks = _split_rule_body(body)
            decls = parse_declarations(decl_text)
            for sel in _split_top_level_selectors(prelude):
                resolved = _resolve_nested_selector(parent_sel, sel) if parent_sel else sel
                sel_norm = _normalize_selector(resolved)
                if not sel_norm:
                    continue
                if sel_norm in _PAGE_LOCK_SELECTORS:
                    disp = strip_important(decls.get("display", "")).lower()
                    vis = strip_important(decls.get("visibility", "")).lower()
                    trans = strip_important(decls.get("transform", "")).lower()
                    if disp == "none":
                        findings.append((sel_norm, "display: none"))
                    elif vis in {"hidden", "collapse"}:
                        findings.append((sel_norm, f"visibility: {vis}"))
                    elif trans and _ROTATE_90_RE.search(trans):
                        findings.append((sel_norm, f"transform: {trans}"))
                for n_pre, n_body in nested_blocks:
                    _inspect_orientation_body(f"{n_pre} {{{n_body}}}", parent_sel=sel_norm)

    def _scan_blocks(text: str) -> None:
        for prelude, body in _iter_css_blocks(text):
            p_low = prelude.lower()
            if p_low.startswith("@media") and _ORIENTATION_MEDIA_RE.search(p_low):
                _inspect_orientation_body(body)
            elif p_low.startswith("@"):
                if not _should_skip_at_rule(p_low):
                    _scan_blocks(body)
            else:
                _, nested_blocks = _split_rule_body(body)
                for n_pre, n_body in nested_blocks:
                    if n_pre.lower().startswith("@media") and _ORIENTATION_MEDIA_RE.search(n_pre):
                        _inspect_orientation_body(n_body)

    _scan_blocks(cleaned)
    return findings


def parse_opacity(value: str) -> float | None:
    """Parse a CSS opacity value (number or percentage) clamped to [0.0, 1.0]."""
    cleaned = _IMPORTANT_RE.sub("", value.strip()).strip().lower()
    if not cleaned:
        return None
    try:
        if cleaned.endswith("%"):
            return _clamp_alpha(float(cleaned[:-1]) / 100.0)
        return _clamp_alpha(float(cleaned))
    except ValueError:
        return None


def is_important_value(value: str) -> bool:
    """Return True if a CSS property value carries an !important flag."""
    return bool(_IMPORTANT_RE.search(value.strip()))


def strip_important(value: str) -> str:
    """Remove trailing !important from a CSS property value."""
    return _IMPORTANT_RE.sub("", value.strip()).strip()


def _unit_length_to_px(val: float, unit: str, rem_px: float, em_px: float) -> float | None:
    u = unit.lower()
    if u == "px":
        return val
    if u == "pt":
        return val * (96.0 / 72.0)
    if u == "pc":
        return val * 16.0
    if u == "in":
        return val * 96.0
    if u == "cm":
        return val * (96.0 / 2.54)
    if u == "mm":
        return val * (96.0 / 25.4)
    if u == "q":
        return val * (96.0 / 101.6)
    if u == "rem":
        return val * rem_px
    if u == "em":
        return val * em_px
    return None


def _eval_css_math_length(
    expr: str,
    rem_px: float,
    em_px: float,
    pct_px: float | None = None,
) -> tuple[float, bool] | None:
    """Evaluate CSS math expression returning (value, is_length) or None."""
    n = len(expr)
    pos = 0

    def _skip_ws() -> None:
        nonlocal pos
        while pos < n and expr[pos].isspace():
            pos += 1

    def _parse_expr() -> tuple[float, bool] | None:
        nonlocal pos
        left = _parse_term()
        if left is None:
            return None
        while True:
            _skip_ws()
            if pos >= n or expr[pos] not in "+-":
                break
            op = expr[pos]
            pos += 1
            right = _parse_term()
            if right is None:
                return None
            l_val, l_is_len = left
            r_val, r_is_len = right
            if l_is_len != r_is_len:
                if l_is_len and r_val == 0.0:
                    r_is_len = True
                elif r_is_len and l_val == 0.0:
                    l_is_len = True
                else:
                    return None
            left = (l_val + r_val if op == "+" else l_val - r_val, l_is_len)
        return left

    def _parse_term() -> tuple[float, bool] | None:
        nonlocal pos
        left = _parse_factor()
        if left is None:
            return None
        while True:
            _skip_ws()
            if pos >= n or expr[pos] not in "*/":
                break
            op = expr[pos]
            pos += 1
            right = _parse_factor()
            if right is None:
                return None
            l_val, l_is_len = left
            r_val, r_is_len = right
            if op == "*":
                if l_is_len and r_is_len:
                    return None
                left = (l_val * r_val, l_is_len or r_is_len)
            else:
                if r_is_len or r_val == 0.0:
                    return None
                left = (l_val / r_val, l_is_len)
        return left

    def _parse_factor() -> tuple[float, bool] | None:
        nonlocal pos
        _skip_ws()
        if pos >= n:
            return None
        sign = 1.0
        if expr[pos] in "+-":
            if expr[pos] == "-":
                sign = -1.0
            pos += 1
            _skip_ws()
            if pos >= n:
                return None

        if expr[pos] == "(":
            close_idx = _find_matching_paren(expr, pos)
            if close_idx == -1:
                return None
            inner = expr[pos + 1 : close_idx]
            pos = close_idx + 1
            res = _parse_math_sub(inner)
            if res is None:
                return None
            return (sign * res[0], res[1])

        fn_m = re.match(r"^(calc|min|max|clamp)\(", expr[pos:], re.IGNORECASE)
        if fn_m:
            fn_name = fn_m.group(1).lower()
            open_idx = pos + len(fn_name)
            close_idx = _find_matching_paren(expr, open_idx)
            if close_idx == -1:
                return None
            inner = expr[open_idx + 1 : close_idx]
            pos = close_idx + 1
            if fn_name == "calc":
                res = _parse_math_sub(inner)
                return (sign * res[0], res[1]) if res is not None else None
            raw_args = _split_top_level_commas(inner)
            if not raw_args or any(not a for a in raw_args):
                return None
            eval_args: list[tuple[float, bool]] = []
            for arg in raw_args:
                res = _parse_math_sub(arg)
                if res is None:
                    return None
                eval_args.append(res)
            has_len = any(is_l for _, is_l in eval_args)
            if has_len and any((not is_l and v != 0.0) for v, is_l in eval_args):
                return None
            vals = [v for v, _ in eval_args]
            if fn_name == "min":
                chosen = min(vals)
            elif fn_name == "max":
                chosen = max(vals)
            else:
                if len(vals) != 3:
                    return None
                chosen = max(vals[0], min(vals[1], vals[2]))
            return (sign * chosen, has_len)

        tok_m = re.match(r"^([0-9]+(?:\.[0-9]+)?|\.[0-9]+)(px|pt|pc|in|cm|mm|q|rem|em|%)?(?![a-zA-Z0-9_%])", expr[pos:], re.IGNORECASE)
        if not tok_m:
            return None
        pos += tok_m.end()
        num = sign * float(tok_m.group(1))
        unit = tok_m.group(2)
        if unit:
            if unit == "%":
                if pct_px is None:
                    return None
                return (num / 100.0 * pct_px, True)
            px = _unit_length_to_px(num, unit, rem_px, em_px)
            return (px, True) if px is not None else None
        return (num, False)

    def _parse_math_sub(sub: str) -> tuple[float, bool] | None:
        return _eval_css_math_length(sub, rem_px, em_px, pct_px=pct_px)

    result = _parse_expr()
    _skip_ws()
    if result is None or pos != n:
        return None
    return result


def parse_css_length_px(
    value: str,
    *,
    rem_px: float = 16.0,
    em_px: float = 16.0,
) -> float | None:
    """Convert a CSS length value (px, pt, pc, in, cm, mm, q, rem, em, calc/min/max/clamp) into CSS pixels."""
    cleaned = _IMPORTANT_RE.sub("", value.strip()).strip()
    lower = cleaned.lower()
    if lower.startswith(("calc(", "min(", "max(", "clamp(")):
        evaluated = _eval_css_math_length(cleaned, rem_px, em_px)
        if evaluated is None:
            return None
        val, is_len = evaluated
        if is_len or val == 0.0:
            return val
        return None

    match = _LENGTH_RE.match(cleaned)
    if not match:
        return None
    val = float(match.group(1))
    unit = match.group(2) or "px"
    return _unit_length_to_px(val, unit, rem_px, em_px)


_FONT_SIZE_KEYWORDS: dict[str, float] = {
    "xx-small": 9.0,
    "x-small": 10.0,
    "small": 13.0,
    "medium": 16.0,
    "large": 18.0,
    "x-large": 24.0,
    "xx-large": 32.0,
    "xxx-large": 48.0,
}


def parse_font_size_px(
    font_size: str,
    *,
    rem_px: float = 16.0,
    em_px: float = 16.0,
) -> float | None:
    """Convert CSS font-size values (px, pt, pc, in, cm, mm, q, rem, em, %, keywords, calc/min/max/clamp) into pixels."""
    cleaned = _IMPORTANT_RE.sub("", font_size.strip()).strip().lower()
    if not cleaned:
        return None
    if cleaned in _FONT_SIZE_KEYWORDS:
        return _FONT_SIZE_KEYWORDS[cleaned]
    if cleaned == "smaller":
        return em_px / 1.2
    if cleaned == "larger":
        return em_px * 1.2
    if cleaned.endswith("%"):
        try:
            pct = float(cleaned[:-1])
        except ValueError:
            return None
        return em_px * (pct / 100.0) if pct >= 0.0 else None
    if cleaned.startswith(_MATH_FN_PREFIXES):
        evaluated = _eval_css_math_length(cleaned, rem_px, em_px, pct_px=em_px)
        if evaluated is None:
            return None
        val, is_len = evaluated
        if (is_len or val == 0.0) and val >= 0.0:
            return val
        return None
    return parse_css_length_px(font_size, rem_px=rem_px, em_px=em_px)


def _is_font_size_token(tok: str) -> bool:
    low = tok.strip().lower()
    if not low:
        return False
    if low in _FONT_SIZE_KEYWORDS or low in {"smaller", "larger"}:
        return True
    if low.endswith("%") or low.startswith(("calc(", "min(", "max(", "clamp(")):
        return parse_font_size_px(low) is not None
    m = _LENGTH_RE.match(low)
    return bool(m and m.group(2) is not None)


def parse_font_shorthand(font_value: str) -> tuple[str | None, str | None]:
    """Extract (font_weight, font_size) from a CSS font shorthand declaration."""
    cleaned = _IMPORTANT_RE.sub("", font_value.strip()).strip()
    if not cleaned:
        return None, None
    tokens = split_css_tokens(cleaned)
    size_tok: str | None = None
    weight_tok: str | None = None
    for idx, tok in enumerate(tokens):
        base_tok, _ = _split_top_level_slash(tok)
        if _is_font_size_token(base_tok):
            size_tok = base_tok
            for prev in tokens[:idx]:
                pl = prev.lower()
                if pl in {"bold", "bolder", "lighter"} or re.fullmatch(r"[1-9]\d{2}|1000", pl):
                    weight_tok = prev
            break
    return weight_tok, size_tok


def suggest_accessible_foreground(
    fg: RGBA,
    bg: RGBA,
    target_ratio: float = 4.5,
) -> RGBA | None:
    """Suggest the closest foreground color (darkened or lightened) meeting target_ratio against bg."""
    eff_bg = composite_over(bg, WHITE) if bg.a < 1.0 else bg
    eff_fg = composite_over(fg, eff_bg) if fg.a < 1.0 else fg
    if contrast_ratio(eff_fg, eff_bg) >= target_ratio:
        return RGBA(eff_fg.r, eff_fg.g, eff_fg.b, 1.0)

    def _search(anchor: RGBA) -> tuple[RGBA, float] | None:
        lo, hi = 0.0, 1.0
        best: RGBA | None = None
        for _ in range(24):
            mid = (lo + hi) * 0.5
            cand = RGBA(
                _clamp_byte(eff_fg.r + (anchor.r - eff_fg.r) * mid),
                _clamp_byte(eff_fg.g + (anchor.g - eff_fg.g) * mid),
                _clamp_byte(eff_fg.b + (anchor.b - eff_fg.b) * mid),
                1.0,
            )
            if contrast_ratio(cand, eff_bg) >= target_ratio:
                best = cand
                hi = mid
            else:
                lo = mid
        if best is None:
            return None
        dist = math.sqrt((best.r - eff_fg.r) ** 2 + (best.g - eff_fg.g) ** 2 + (best.b - eff_fg.b) ** 2)
        return best, dist

    candidates = [res for res in (_search(BLACK), _search(WHITE)) if res is not None]
    if not candidates:
        return None
    candidates.sort(key=lambda item: item[1])
    return candidates[0][0]


_BORDER_WIDTH_KEYWORDS: dict[str, float] = {
    "thin": 1.0,
    "medium": 3.0,
    "thick": 5.0,
}


def _parse_border_width_token(
    token: str,
    *,
    rem_px: float = 16.0,
    em_px: float = 16.0,
) -> float | None:
    low = _IMPORTANT_RE.sub("", token.strip()).strip().lower()
    if not low:
        return None
    if low in _BORDER_WIDTH_KEYWORDS:
        return _BORDER_WIDTH_KEYWORDS[low]
    return parse_css_length_px(low, rem_px=rem_px, em_px=em_px)


def _extract_border_shorthand_px(
    raw_val: str,
    *,
    rem_px: float = 16.0,
    em_px: float = 16.0,
) -> float | None:
    cleaned = _IMPORTANT_RE.sub("", raw_val.strip()).strip()
    if not cleaned:
        return None
    tokens = split_css_tokens(cleaned)
    lower_tokens = [tok.lower() for tok in tokens]
    if any(tok in {"none", "hidden"} for tok in lower_tokens):
        return 0.0
    for tok in tokens:
        parsed = _parse_border_width_token(tok, rem_px=rem_px, em_px=em_px)
        if parsed is not None:
            return max(0.0, parsed)
    return None


def parse_border_width_px(
    decls: dict[str, str],
    *,
    rem_px: float = 16.0,
    em_px: float = 16.0,
) -> tuple[float, float, float, float]:
    """Return (top, right, bottom, left) border widths in CSS pixels from physical and logical declarations."""
    top = right = bottom = left = 0.0

    def _parse_width_tokens(raw_val: str) -> list[float] | None:
        cleaned = _IMPORTANT_RE.sub("", raw_val.strip()).strip()
        if not cleaned:
            return None
        parsed = [_parse_border_width_token(tok, rem_px=rem_px, em_px=em_px) for tok in split_css_tokens(cleaned)]
        if not parsed or any(v is None for v in parsed):
            return None
        return [max(0.0, v) for v in parsed if v is not None]

    for prop, raw_val in decls.items():
        if prop == "border":
            val = _extract_border_shorthand_px(raw_val, rem_px=rem_px, em_px=em_px)
            if val is not None:
                top = right = bottom = left = val
        elif prop == "border-width":
            vals = _parse_width_tokens(raw_val)
            if vals:
                if len(vals) == 1:
                    top = right = bottom = left = vals[0]
                elif len(vals) == 2:
                    top = bottom = vals[0]
                    right = left = vals[1]
                elif len(vals) == 3:
                    top, right, bottom = vals[0], vals[1], vals[2]
                    left = right
                else:
                    top, right, bottom, left = vals[0], vals[1], vals[2], vals[3]
        elif prop in ("border-inline", "border-block"):
            val = _extract_border_shorthand_px(raw_val, rem_px=rem_px, em_px=em_px)
            if val is not None:
                if prop == "border-inline":
                    left = right = val
                else:
                    top = bottom = val
        elif prop == "border-inline-width":
            vals = _parse_width_tokens(raw_val)
            if vals:
                left = vals[0]
                right = vals[0] if len(vals) == 1 else vals[1]
        elif prop == "border-block-width":
            vals = _parse_width_tokens(raw_val)
            if vals:
                top = vals[0]
                bottom = vals[0] if len(vals) == 1 else vals[1]
        elif prop in ("border-top", "border-block-start"):
            val = _extract_border_shorthand_px(raw_val, rem_px=rem_px, em_px=em_px)
            if val is not None:
                top = val
        elif prop in ("border-right", "border-inline-end"):
            val = _extract_border_shorthand_px(raw_val, rem_px=rem_px, em_px=em_px)
            if val is not None:
                right = val
        elif prop in ("border-bottom", "border-block-end"):
            val = _extract_border_shorthand_px(raw_val, rem_px=rem_px, em_px=em_px)
            if val is not None:
                bottom = val
        elif prop in ("border-left", "border-inline-start"):
            val = _extract_border_shorthand_px(raw_val, rem_px=rem_px, em_px=em_px)
            if val is not None:
                left = val
        elif prop in ("border-top-width", "border-block-start-width"):
            val = _parse_border_width_token(raw_val, rem_px=rem_px, em_px=em_px)
            if val is not None:
                top = max(0.0, val)
        elif prop in ("border-right-width", "border-inline-end-width"):
            val = _parse_border_width_token(raw_val, rem_px=rem_px, em_px=em_px)
            if val is not None:
                right = max(0.0, val)
        elif prop in ("border-bottom-width", "border-block-end-width"):
            val = _parse_border_width_token(raw_val, rem_px=rem_px, em_px=em_px)
            if val is not None:
                bottom = max(0.0, val)
        elif prop in ("border-left-width", "border-inline-start-width"):
            val = _parse_border_width_token(raw_val, rem_px=rem_px, em_px=em_px)
            if val is not None:
                left = max(0.0, val)
    return top, right, bottom, left


def parse_padding_px(
    decls: dict[str, str],
    *,
    rem_px: float = 16.0,
    em_px: float = 16.0,
) -> tuple[float, float, float, float]:
    """Return (top, right, bottom, left) padding in CSS pixels from physical and logical declarations."""
    top = right = bottom = left = 0.0

    def _parse_tokens(raw_val: str) -> list[float] | None:
        cleaned = _IMPORTANT_RE.sub("", raw_val.strip()).strip()
        if not cleaned:
            return None
        parsed = [parse_css_length_px(tok, rem_px=rem_px, em_px=em_px) for tok in split_css_tokens(cleaned)]
        if not parsed or any(v is None for v in parsed):
            return None
        return [v for v in parsed if v is not None]

    for prop, raw_val in decls.items():
        if prop == "padding":
            vals = _parse_tokens(raw_val)
            if vals:
                if len(vals) == 1:
                    top = right = bottom = left = vals[0]
                elif len(vals) == 2:
                    top = bottom = vals[0]
                    right = left = vals[1]
                elif len(vals) == 3:
                    top, right, bottom = vals[0], vals[1], vals[2]
                    left = right
                else:
                    top, right, bottom, left = vals[0], vals[1], vals[2], vals[3]
        elif prop == "padding-inline":
            vals = _parse_tokens(raw_val)
            if vals:
                left = vals[0]
                right = vals[0] if len(vals) == 1 else vals[1]
        elif prop == "padding-block":
            vals = _parse_tokens(raw_val)
            if vals:
                top = vals[0]
                bottom = vals[0] if len(vals) == 1 else vals[1]
        elif prop in ("padding-top", "padding-block-start"):
            val = parse_css_length_px(raw_val, rem_px=rem_px, em_px=em_px)
            if val is not None:
                top = val
        elif prop in ("padding-right", "padding-inline-end"):
            val = parse_css_length_px(raw_val, rem_px=rem_px, em_px=em_px)
            if val is not None:
                right = val
        elif prop in ("padding-bottom", "padding-block-end"):
            val = parse_css_length_px(raw_val, rem_px=rem_px, em_px=em_px)
            if val is not None:
                bottom = val
        elif prop in ("padding-left", "padding-inline-start"):
            val = parse_css_length_px(raw_val, rem_px=rem_px, em_px=em_px)
            if val is not None:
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


def expand_css_imports(
    css_text: str,
    base_dir: Path,
    visited: set[Path] | None = None,
) -> str:
    """Expand local @import statements within CSS text recursively."""
    seen = visited if visited is not None else set()

    def _expand_import(match: re.Match[str]) -> str:
        imported_href = match.group(2) or match.group(3) or match.group(5)
        return load_stylesheet_file(imported_href, base_dir, seen)

    return _CSS_IMPORT_RE.sub(_expand_import, css_text)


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
    return expand_css_imports(css_text, real_path.parent, seen)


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


def is_large_text(
    tag: str,
    decls: dict[str, str],
    *,
    rem_px: float = 16.0,
    em_px: float = 16.0,
) -> bool:
    """Determine if element text qualifies as WCAG large text (>=18pt/24px or >=14pt/18.67px bold)."""
    size_str = decls.get("font-size")
    size_px = parse_font_size_px(size_str, rem_px=rem_px, em_px=em_px) if size_str else None
    if size_px is None:
        if tag in ("h1", "h2"):
            return True
        return False
    if size_px >= 24.0:
        return True
    if size_px >= 18.66 and is_bold_weight(decls.get("font-weight")):
        return True
    return False
