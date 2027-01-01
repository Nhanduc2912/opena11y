"""Unit tests for WCAG color parsing and contrast ratio calculations."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from opena11y.contrast import (
    BLACK,
    WHITE,
    RGBA,
    collect_root_variables,
    composite_over,
    contrast_ratio,
    is_large_text,
    load_stylesheet_file,
    meets_wcag_aa,
    meets_wcag_aaa,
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
    relative_luminance,
    resolve_css_var,
    resolve_declarations_vars,
    suggest_accessible_foreground,
)


class ContrastTests(unittest.TestCase):
    def test_parse_hex_variants(self) -> None:
        self.assertEqual(parse_color("#000"), BLACK)
        self.assertEqual(parse_color("#ffffff"), WHITE)
        self.assertEqual(parse_color("#ff0000"), RGBA(255, 0, 0, 1.0))
        self.assertEqual(parse_color("#f008"), RGBA(255, 0, 0, 0x88 / 255.0))
        self.assertIsNone(parse_color("#12345"))

    def test_parse_rgb_and_hsl(self) -> None:
        self.assertEqual(parse_color("rgb(255, 0, 128)"), RGBA(255, 0, 128, 1.0))
        self.assertEqual(parse_color("rgba(0, 0, 0, 0.5)"), RGBA(0, 0, 0, 0.5))
        self.assertEqual(parse_color("rgb(100% 0% 0% / 50%)"), RGBA(255, 0, 0, 0.5))
        self.assertEqual(parse_color("hsl(0, 100%, 50%)"), RGBA(255, 0, 0, 1.0))
        self.assertEqual(parse_color("hsla(120deg 100% 25% / 0.8)"), RGBA(0, 128, 0, 0.8))

    def test_parse_named_colors_and_important(self) -> None:
        self.assertEqual(parse_color("navy !important"), RGBA(0, 0, 128, 1.0))
        self.assertEqual(parse_color("RebeccaPurple"), RGBA(102, 51, 153, 1.0))
        self.assertEqual(parse_color("dodgerblue"), RGBA(30, 144, 255, 1.0))
        self.assertEqual(parse_color("darkslategray"), RGBA(47, 79, 79, 1.0))
        self.assertIsNone(parse_color("not-a-color"))

    def test_parse_css4_hwb_oklab_and_oklch(self) -> None:
        self.assertEqual(parse_color("hwb(0 0% 0%)"), RGBA(255, 0, 0, 1.0))
        self.assertEqual(parse_color("hwb(120deg 50% 50% / 0.5)"), RGBA(128, 128, 128, 0.5))
        self.assertEqual(parse_color("hsl(0.5turn 100% 50%)"), RGBA(0, 255, 255, 1.0))

        self.assertEqual(parse_color("oklch(0 0 0)"), BLACK)
        self.assertEqual(parse_color("oklch(100% 0 none)"), WHITE)
        red_oklch = parse_color("oklch(0.627955 0.257683 29.2339)")
        assert red_oklch is not None
        self.assertGreaterEqual(red_oklch.r, 252)
        self.assertLessEqual(red_oklch.g, 3)
        self.assertLessEqual(red_oklch.b, 3)

        green_oklab = parse_color("oklab(51.975% -0.1403 0.10768 / 80%)")
        assert green_oklab is not None
        self.assertLessEqual(green_oklab.r, 5)
        self.assertAlmostEqual(green_oklab.g, 128, delta=3)
        self.assertLessEqual(green_oklab.b, 5)
        self.assertAlmostEqual(green_oklab.a, 0.8, places=3)

        self.assertIsNone(parse_color("oklch(0.5 invalid 120)"))

    def test_luminance_and_contrast_ratios(self) -> None:
        self.assertAlmostEqual(relative_luminance(BLACK), 0.0, places=5)
        self.assertAlmostEqual(relative_luminance(WHITE), 1.0, places=5)
        self.assertAlmostEqual(contrast_ratio(BLACK, WHITE), 21.0, places=2)
        self.assertAlmostEqual(contrast_ratio(WHITE, WHITE), 1.0, places=2)

        # #767676 on white is the classic ~4.54:1 WCAG AA boundary gray
        gray_aa = parse_color("#767676")
        assert gray_aa is not None
        ratio = contrast_ratio(gray_aa, WHITE)
        self.assertTrue(meets_wcag_aa(ratio, large_text=False))
        self.assertFalse(meets_wcag_aaa(ratio, large_text=False))
        self.assertTrue(meets_wcag_aaa(ratio, large_text=True))

    def test_alpha_compositing(self) -> None:
        semi_black = RGBA(0, 0, 0, 0.5)
        blended = composite_over(semi_black, WHITE)
        self.assertEqual(blended, RGBA(128, 128, 128, 1.0))
        ratio = contrast_ratio(semi_black, WHITE)
        self.assertGreater(ratio, 3.5)
        self.assertLess(ratio, 4.5)

    def test_css_parsing_and_large_text(self) -> None:
        decls = parse_declarations("color: #333; background-color: #fff; font-size: 24px;")
        self.assertEqual(decls["color"], "#333")
        self.assertTrue(is_large_text("p", decls))
        self.assertFalse(is_large_text("p", {"font-size": "14px"}))
        self.assertTrue(is_large_text("p", {"font-size": "19px", "font-weight": "bold"}))

        sheet = parse_stylesheet_rules("body { color: #111; } .muted, span.dim { color: #999; }")
        self.assertIn("body", sheet)
        self.assertIn(".muted", sheet)
        self.assertEqual(sheet["span.dim"]["color"], "#999")

    def test_css_length_and_padding_parsing(self) -> None:
        self.assertAlmostEqual(parse_css_length_px("24px") or 0.0, 24.0)
        self.assertAlmostEqual(parse_css_length_px("1.5rem !important") or 0.0, 24.0)
        self.assertAlmostEqual(parse_css_length_px("18pt") or 0.0, 24.0)
        self.assertEqual(parse_css_length_px("0"), 0.0)
        self.assertIsNone(parse_css_length_px("auto"))

        self.assertEqual(parse_padding_px({"padding": "4px 8px"}), (4.0, 8.0, 4.0, 8.0))
        self.assertEqual(
            parse_padding_px({"padding": "4px", "padding-left": "12px"}),
            (4.0, 4.0, 4.0, 12.0),
        )

    def test_load_stylesheet_file_with_import_and_cycle_guard(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            tokens = root / "tokens.css"
            main = root / "main.css"
            tokens.write_text("@import 'main.css';\n.badge { color: #999999; }", encoding="utf-8")
            main.write_text("@import url('tokens.css');\nbody { background-color: #ffffff; }", encoding="utf-8")

            loaded = load_stylesheet_file("main.css?v=2#top", root)
            rules = parse_stylesheet_rules(loaded)
            self.assertIn("body", rules)
            self.assertIn(".badge", rules)
            self.assertEqual(load_stylesheet_file("https://cdn.example.com/app.css", root), "")

    def test_css_var_resolution_fallbacks_and_cycles(self) -> None:
        sheet = parse_stylesheet_rules(
            ":root { --fg: #111111; --muted: var(--fg); --bg: rgba(255, 255, 255, 1); --cycle-a: var(--cycle-b); --cycle-b: var(--cycle-a); }"
        )
        root_vars = collect_root_variables(sheet)
        self.assertEqual(resolve_css_var("var(--muted)", root_vars), "#111111")
        self.assertEqual(resolve_css_var("var(--missing, rgba(0, 0, 0, 0.5))", root_vars), "rgba(0, 0, 0, 0.5)")
        self.assertEqual(resolve_css_var("var(--missing, var(--fg))", root_vars), "#111111")
        # Cycle safely falls back or stays unresolved without infinite recursion
        self.assertEqual(resolve_css_var("var(--cycle-a, #222222)", root_vars), "#222222")
        self.assertEqual(resolve_css_var("var(--cycle-a)", root_vars), "var(--cycle-a)")

        resolved = resolve_declarations_vars(
            parse_declarations("--local: #767676 !important; color: var(--local); padding: var(--py, 4px) var(--px, 8px);"),
            root_vars,
        )
        self.assertEqual(resolved["color"], "#767676")
        self.assertEqual(resolved["padding"], "4px 8px")

    def test_color_mix_currentcolor_and_opacity(self) -> None:
        self.assertEqual(parse_color("color-mix(in srgb, #000000, #ffffff)"), RGBA(128, 128, 128, 1.0))
        self.assertEqual(parse_color("color-mix(in srgb, #ff0000 25%, #0000ff)"), RGBA(64, 0, 191, 1.0))
        self.assertEqual(
            parse_color("color-mix(in srgb, #000000 50%, transparent)"),
            RGBA(0, 0, 0, 0.5),
        )
        # Sub-100% sum scales alpha per CSS Color 5
        self.assertEqual(
            parse_color("color-mix(in srgb, #ff0000 30%, #0000ff 30%)"),
            RGBA(128, 0, 128, 0.6),
        )
        # Nested functions & currentcolor
        mixed_nested = parse_color("color-mix(in srgb-linear, oklch(0 0 0) 50%, currentcolor 50%)", current_color=WHITE)
        assert mixed_nested is not None
        self.assertAlmostEqual(mixed_nested.r, 188, delta=2)
        self.assertEqual(parse_color("currentcolor", current_color=BLACK), BLACK)
        self.assertIsNone(parse_color("color-mix(in unknown-space, #000, #fff)"))

        # Oklab color-mix interpolation
        oklab_mid = parse_color("color-mix(in oklab, #000000, #ffffff)")
        assert oklab_mid is not None
        self.assertGreater(oklab_mid.r, 80)
        self.assertLess(oklab_mid.r, 110)

        self.assertAlmostEqual(parse_opacity("0.4 !important") or 0.0, 0.4)
        self.assertAlmostEqual(parse_opacity("50%") or 0.0, 0.5)
        self.assertEqual(parse_opacity("1.5"), 1.0)
        self.assertIsNone(parse_opacity("auto"))

    def test_rem_em_scaling_and_important_helpers(self) -> None:
        from opena11y.contrast import is_important_value, strip_important

        self.assertAlmostEqual(parse_css_length_px("1.5rem", rem_px=20.0) or 0.0, 30.0)
        self.assertAlmostEqual(parse_css_length_px("2em", em_px=12.0) or 0.0, 24.0)
        self.assertAlmostEqual(parse_css_length_px("calc(1rem + 0.5em)", rem_px=20.0, em_px=10.0) or 0.0, 25.0)
        self.assertTrue(is_important_value("#111111 !IMPORTANT"))
        self.assertFalse(is_important_value("#111111"))
        self.assertEqual(strip_important(" #111111 !important "), "#111111")

    def test_background_shorthand_calc_and_at_rule_scoping(self) -> None:
        self.assertEqual(parse_background_color("#1e293b url('bg.png') no-repeat center / cover"), RGBA(30, 41, 59, 1.0))
        self.assertEqual(parse_background_color("url('top.png'), rgb(255 255 255 / 0.9)"), RGBA(255, 255, 255, 0.9))
        self.assertIsNone(parse_background_color("linear-gradient(#000, #fff)"))

        self.assertAlmostEqual(parse_css_length_px("calc(16px + 8px)") or 0.0, 24.0)
        self.assertAlmostEqual(parse_css_length_px("calc(2rem - 4px)") or 0.0, 28.0)
        self.assertIsNone(parse_css_length_px("calc(100% - 8px)"))

        css = """
        @keyframes fade { from { opacity: 0; } to { opacity: 1; } }
        @media (prefers-color-scheme: dark) { .card { color: #ffffff; background: #0f172a; } }
        @layer base { .card { color: #aaaaaa; background: #ffffff no-repeat center; } }
        """
        rules = parse_stylesheet_rules(css)
        self.assertIn(".card", rules)
        self.assertNotIn("from", rules)
        self.assertEqual(rules[".card"]["color"], "#aaaaaa")

    def test_css4_lab_lch_color_function_and_light_dark(self) -> None:
        self.assertEqual(parse_color("lab(0 0 0)"), BLACK)
        self.assertEqual(parse_color("lab(100% 0 0)"), WHITE)
        red_lch = parse_color("lch(54.29% 106.84 40.85)")
        assert red_lch is not None
        self.assertGreaterEqual(red_lch.r, 250)
        self.assertLessEqual(red_lch.g, 10)
        self.assertLessEqual(red_lch.b, 10)

        self.assertEqual(parse_color("color(srgb 1 0 0.5)"), RGBA(255, 0, 128, 1.0))
        self.assertEqual(parse_color("color(srgb 100% 0% 0% / 50%)"), RGBA(255, 0, 0, 0.5))
        p3_green = parse_color("color(display-p3 0 1 0)")
        assert p3_green is not None
        self.assertLessEqual(p3_green.r, 5)
        self.assertGreaterEqual(p3_green.g, 250)
        self.assertLessEqual(p3_green.b, 5)
        self.assertEqual(parse_color("color(xyz-d65 0 0 0)"), BLACK)
        self.assertIsNone(parse_color("color(unknown-space 1 0 0)"))

        self.assertEqual(
            parse_color("light-dark(rgb(15, 23, 42), #f8fafc)"),
            RGBA(15, 23, 42, 1.0),
        )
        self.assertEqual(
            parse_color("light-dark(currentcolor, #ffffff)", current_color=BLACK),
            BLACK,
        )
        self.assertIsNone(parse_color("light-dark(#000000)"))

    def test_css4_prophoto_rec2020_polar_color_mix_and_math_lengths(self) -> None:
        self.assertEqual(parse_color("color(prophoto-rgb 1 1 1)"), WHITE)
        self.assertEqual(parse_color("color(rec2020 0 0 0)"), BLACK)
        rec_red = parse_color("color(rec2020 1 0 0)")
        assert rec_red is not None
        self.assertGreaterEqual(rec_red.r, 250)

        # CSS Color 5 polar and Lab color-mix spaces
        lab_mid = parse_color("color-mix(in lab, #000000, #ffffff)")
        assert lab_mid is not None
        self.assertGreater(lab_mid.r, 100)
        self.assertLess(lab_mid.r, 140)

        hsl_mix = parse_color("color-mix(in hsl, #ff0000, #0000ff)")
        assert hsl_mix is not None
        self.assertEqual(hsl_mix, RGBA(255, 0, 255, 1.0))

        hsl_longer = parse_color("color-mix(in hsl longer hue, #ff0000, #0000ff)")
        assert hsl_longer is not None
        self.assertEqual(hsl_longer, RGBA(0, 255, 0, 1.0))

        oklch_mix = parse_color("color-mix(in oklch, #ff0000, #ffffff)")
        assert oklch_mix is not None
        self.assertGreater(oklch_mix.r, 240)
        lch_mix = parse_color("color-mix(in lch, #000000, #ffffff)")
        assert lch_mix is not None
        hwb_mix = parse_color("color-mix(in hwb, #ff0000, #ffffff)")
        assert hwb_mix is not None

        # Physical units & CSS math functions (calc *, /, nested parens, min/max/clamp)
        self.assertAlmostEqual(parse_css_length_px("1in") or 0.0, 96.0)
        self.assertAlmostEqual(parse_css_length_px("1.5pc") or 0.0, 24.0)
        self.assertAlmostEqual(parse_css_length_px("calc(1.5rem * 2 - 4px)") or 0.0, 44.0)
        self.assertAlmostEqual(parse_css_length_px("calc((16px + 8px) / 2)") or 0.0, 12.0)
        self.assertAlmostEqual(parse_css_length_px("min(24px, 2rem)") or 0.0, 24.0)
        self.assertAlmostEqual(parse_css_length_px("max(1rem, 26px)") or 0.0, 26.0)
        self.assertAlmostEqual(parse_css_length_px("clamp(12px, 1.5rem, 32px)") or 0.0, 24.0)
        self.assertIsNone(parse_css_length_px("calc(24px / 0)"))
        self.assertIsNone(parse_css_length_px("calc(2 + 2)"))

    def test_wide_gamut_color_mix_font_shorthand_percentage_and_suggest_fg(self) -> None:
        # Wide-gamut and XYZ color-mix interpolation
        p3_mix = parse_color("color-mix(in display-p3, #ff0000, #0000ff)")
        assert p3_mix is not None
        self.assertGreaterEqual(p3_mix.r, 120)
        self.assertLessEqual(p3_mix.r, 136)
        self.assertGreater(p3_mix.b, 140)

        xyz_mix = parse_color("color-mix(in xyz-d65, #000000, #ffffff)")
        assert xyz_mix is not None
        self.assertGreater(xyz_mix.r, 170)

        xyz50_mix = parse_color("color-mix(in xyz-d50, #000000, #ffffff)")
        assert xyz50_mix is not None
        self.assertGreater(xyz50_mix.r, 170)

        a98_mix = parse_color("color-mix(in a98-rgb, #00ff00, #ffffff)")
        assert a98_mix is not None
        self.assertGreaterEqual(a98_mix.g, 250)

        rec_mix = parse_color("color-mix(in rec2020, #000000, #ffffff)")
        assert rec_mix is not None
        pro_mix = parse_color("color-mix(in prophoto-rgb, #000000, #ffffff)")
        assert pro_mix is not None

        # Percentage and keyword font sizes + font shorthand
        self.assertAlmostEqual(parse_font_size_px("62.5%", rem_px=16.0, em_px=16.0) or 0.0, 10.0)
        self.assertAlmostEqual(parse_font_size_px("x-large") or 0.0, 24.0)
        self.assertAlmostEqual(parse_font_size_px("larger", em_px=15.0) or 0.0, 18.0)
        self.assertEqual(parse_font_shorthand("italic bold 19px/1.5 system-ui, sans-serif"), ("bold", "19px"))
        self.assertEqual(parse_font_shorthand("700 1.5rem/1.4 Georgia, serif"), ("700", "1.5rem"))

        # Light prefers-color-scheme should be collected while dark is skipped
        light_css = "@media (prefers-color-scheme: light) { .tag { color: #1e293b; } }"
        self.assertEqual(parse_stylesheet_rules(light_css)[".tag"]["color"], "#1e293b")

        # Suggest accessible foreground
        suggested = suggest_accessible_foreground(RGBA(170, 170, 170, 1.0), WHITE, target_ratio=4.5)
        assert suggested is not None
        self.assertGreaterEqual(contrast_ratio(suggested, WHITE), 4.5)
        self.assertEqual(suggest_accessible_foreground(BLACK, WHITE, target_ratio=4.5), BLACK)

    def test_relative_color_syntax_and_gradient_backgrounds(self) -> None:
        from opena11y.contrast import parse_background_color

        # CSS Color 5 relative color syntax across spaces
        rgb_alpha = parse_color("rgb(from #1d4ed8 r g b / 0.5)")
        self.assertEqual(rgb_alpha, RGBA(29, 78, 216, 0.5))

        hsl_lighter = parse_color("hsl(from #1d4ed8 h s calc(l + 20))")
        assert hsl_lighter is not None
        self.assertGreater(hsl_lighter.r, 29)
        self.assertGreater(hsl_lighter.b, 216)

        oklch_darker = parse_color("oklch(from #3b82f6 calc(l * 0.55) c h)")
        assert oklch_darker is not None
        self.assertLess(oklch_darker.r, 59)

        lab_rel = parse_color("lab(from #0f172a calc(l + 50) a b)")
        assert lab_rel is not None
        self.assertGreater(lab_rel.r, 15)

        hwb_rel = parse_color("hwb(from #ff0000 h 20% b)")
        assert hwb_rel is not None
        self.assertGreater(hwb_rel.g, 40)

        p3_rel = parse_color("color(from #1d4ed8 display-p3 r g b / 0.8)")
        assert p3_rel is not None
        self.assertAlmostEqual(p3_rel.a, 0.8, places=2)

        cur_rel = parse_color("oklch(from currentcolor l c h)", current_color=RGBA(15, 23, 42, 1.0))
        assert cur_rel is not None
        self.assertLess(cur_rel.r, 25)

        self.assertIsNone(parse_color("rgb(from invalidcolor r g b)"))
        self.assertIsNone(parse_color("oklch(from #000000 l c unknown_var)"))

        # Uniform / low-variance gradient background extraction
        dark_grad = parse_background_color("linear-gradient(135deg, #1e293b, #0f172a)")
        assert dark_grad is not None
        self.assertGreaterEqual(contrast_ratio(WHITE, dark_grad), 12.0)

        radial_grad = parse_background_color("radial-gradient(circle, #f8fafc 0%, #e2e8f0 100%)")
        assert radial_grad is not None
        self.assertLess(contrast_ratio(RGBA(148, 163, 184, 1.0), radial_grad), 3.0)

        # High-variance gradient remains None to avoid guessing contrast across light/dark extremes
        self.assertIsNone(parse_background_color("linear-gradient(#ffffff, #000000)"))

    def test_css_nesting_important_cascade_and_logical_padding(self) -> None:
        css = """
        .card {
          color: #111111 !important;
          color: #aaaaaa;
          & .muted {
            color: #999999;
          }
          &:focus-visible {
            outline: none;
          }
          @media (prefers-color-scheme: dark) {
            color: #ffffff;
          }
        }
        .card {
          color: #bbbbbb;
        }
        """
        rules = parse_stylesheet_rules(css)
        self.assertEqual(rules[".card"]["color"], "#111111 !important")
        self.assertEqual(rules[".card .muted"]["color"], "#999999")
        self.assertEqual(rules[".card:focus-visible"]["outline"], "none")

        self.assertEqual(
            parse_padding_px({"padding-inline": "12px", "padding-block": "4px 8px"}),
            (4.0, 12.0, 8.0, 12.0),
        )
        self.assertEqual(
            parse_padding_px({
                "padding": "2px",
                "padding-inline-start": "10px",
                "padding-block-end": "14px",
            }),
            (2.0, 2.0, 14.0, 10.0),
        )

    def test_css_container_scope_quoted_decls_and_border_width(self) -> None:
        decls = parse_declarations(
            'background: url("data:image/svg+xml;utf8,<svg></svg>") center / cover no-repeat lab(98% 0 0 / 0.9); color: #111111;'
        )
        self.assertEqual(decls["color"], "#111111")
        bg = parse_background_color(decls["background"])
        self.assertIsNotNone(bg)
        assert bg is not None
        self.assertGreater(bg.r, 240)
        self.assertAlmostEqual(bg.a, 0.9, places=2)

        css = """
        @container (min-width: 400px) {
          .tile { color: #bbbbbb; background-color: #ffffff; }
        }
        @scope (.card) to (.slot) {
          p { color: #aaaaaa; background-color: #ffffff; }
          &:hover { color: #000000; }
        }
        """
        rules = parse_stylesheet_rules(css)
        self.assertEqual(rules[".tile"]["color"], "#bbbbbb")
        self.assertEqual(rules[".card p"]["color"], "#aaaaaa")
        self.assertEqual(rules[".card:hover"]["color"], "#000000")

        self.assertEqual(
            parse_border_width_px({"border": "2px solid #000"}),
            (2.0, 2.0, 2.0, 2.0),
        )
        self.assertEqual(
            parse_border_width_px({"border": "thin solid #000", "border-inline-width": "4px 6px", "border-top": "none"}),
            (0.0, 6.0, 1.0, 4.0),
        )

        # Duplicate property in parse_declarations must move to latest cascade position
        reordered = parse_declarations("padding: 12px; padding-top: 2px; padding: 8px;")
        self.assertEqual(parse_padding_px(reordered), (8.0, 8.0, 8.0, 8.0))

    def test_color_math_percentage_font_math_and_unquoted_import(self) -> None:
        # CSS math inside color functions
        self.assertEqual(
            parse_color("rgb(calc(200 + 55), min(10, 20), max(0, 128) / calc(100% - 50%))"),
            RGBA(255, 10, 128, 0.5),
        )
        self.assertEqual(
            parse_color("hsl(calc(180deg + 0.5turn) calc(50% + 50%) clamp(20%, 50%, 60%))"),
            RGBA(255, 0, 0, 1.0),
        )
        c_oklch = parse_color("oklch(calc(0.4 + 0.2) 0.15 calc(360deg / 2) / 0.8)")
        self.assertIsNotNone(c_oklch)
        assert c_oklch is not None
        self.assertAlmostEqual(c_oklch.a, 0.8, places=2)

        c_space = parse_color("color(srgb calc(1 / 2) 0 1 / calc(0.25 * 2))")
        self.assertEqual(c_space, RGBA(128, 0, 255, 0.5))

        # Percentage inside font-size math expressions
        self.assertAlmostEqual(parse_font_size_px("calc(100% + 4px)", em_px=16.0) or 0.0, 20.0, places=2)
        self.assertAlmostEqual(parse_font_size_px("clamp(1rem, 150%, 22px)", rem_px=16.0, em_px=16.0) or 0.0, 22.0, places=2)
        self.assertAlmostEqual(parse_font_size_px("clamp(1rem, 125%, 24px)", rem_px=16.0, em_px=16.0) or 0.0, 20.0, places=2)

        # Unquoted @import url(...) expansion
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "tokens.css").write_text(":root { --accent: #1d4ed8; }", encoding="utf-8")
            (root / "app.css").write_text("@import url(tokens.css);\n.btn { color: var(--accent); }", encoding="utf-8")
            loaded = load_stylesheet_file("app.css", root)
            rules = parse_stylesheet_rules(loaded)
            self.assertEqual(rules[":root"]["--accent"], "#1d4ed8")
            self.assertEqual(rules[".btn"]["color"], "var(--accent)")

    def test_layered_background_compositing(self) -> None:
        # Translucent dark scrim over white background -> medium-dark composite (~#666666)
        scrim = parse_background_color("linear-gradient(rgba(0, 0, 0, 0.6), rgba(0, 0, 0, 0.6)), #ffffff")
        self.assertIsNotNone(scrim)
        assert scrim is not None
        self.assertAlmostEqual(scrim.r, 102, delta=1)
        self.assertGreaterEqual(contrast_ratio(WHITE, scrim), 4.5)
        self.assertLess(contrast_ratio(RGBA(17, 17, 17, 1.0), scrim), 3.5)

        # High-variance gradient top layer returns None; url() falls back to bottom layer color
        self.assertEqual(parse_background_color("url(hero.jpg), #ffffff"), WHITE)
        self.assertIsNone(parse_background_color("linear-gradient(#ffffff, #000000), #111111"))

    def test_font_shorthand_math_line_height_and_positioned_gradients(self) -> None:
        weight, size = parse_font_shorthand("bold calc(16px + 8px)/1.5 'Inter', sans-serif")
        self.assertEqual(weight, "bold")
        self.assertEqual(size, "calc(16px + 8px)")
        self.assertAlmostEqual(parse_font_size_px(size or "") or 0.0, 24.0, places=2)

        weight_div, size_div = parse_font_shorthand("700 calc(48px / 2)/1.4 sans-serif")
        self.assertEqual(weight_div, "700")
        self.assertEqual(size_div, "calc(48px / 2)")
        self.assertAlmostEqual(parse_font_size_px(size_div or "") or 0.0, 24.0, places=2)

        radial_pos = parse_background_color("radial-gradient(50% 50% at center, #1e293b, #0f172a)")
        self.assertIsNotNone(radial_pos)
        assert radial_pos is not None
        self.assertGreaterEqual(contrast_ratio(WHITE, radial_pos), 12.0)

        zero_deg = parse_background_color("linear-gradient(0, rgba(0, 0, 0, 0.7), rgba(0, 0, 0, 0.7)), #ffffff")
        self.assertIsNotNone(zero_deg)
        assert zero_deg is not None
        self.assertGreaterEqual(contrast_ratio(WHITE, zero_deg), 5.0)


if __name__ == "__main__":
    unittest.main()
