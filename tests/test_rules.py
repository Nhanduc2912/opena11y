"""Unit tests for OpenA11y WCAG rules."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from opena11y.parser import parse_html
from opena11y.rules import run_rules


class RuleEngineTests(unittest.TestCase):
    def _rule_ids(self, html: str) -> list[str]:
        root = parse_html(html)
        return [issue.rule_id for issue in run_rules(root, "test.html", html)]

    def test_valid_accessible_document_has_no_issues(self) -> None:
        html = """<!DOCTYPE html>
        <html lang="en">
        <head>
          <meta name="viewport" content="width=device-width, initial-scale=1">
          <title>Accessible Page</title>
        </head>
        <body>
          <main>
            <h1 id="top">Welcome</h1>
            <h2 id="sub">Section</h2>
            <img src="a.png" alt="Diagram">
            <label for="name">Name</label>
            <input id="name" type="text">
            <button type="submit">Send</button>
            <a href="/next">Next page</a>
          </main>
        </body>
        </html>"""
        self.assertEqual(self._rule_ids(html), [])

    def test_catches_all_ten_rules(self) -> None:
        html = """<!DOCTYPE html>
        <html>
        <head>
          <meta name="viewport" content="width=device-width, user-scalable=no">
          <title></title>
        </head>
        <body>
          <h1 id="dup">Title</h1>
          <h3 id="dup">Skipped</h3>
          <img src="x.png">
          <input type="text">
          <button></button>
          <a href="/go"></a>
        </body>
        </html>"""
        found = set(self._rule_ids(html))
        expected = {
            "html-lang",
            "page-title",
            "img-alt",
            "form-label",
            "heading-order",
            "link-name",
            "button-name",
            "landmark-main",
            "meta-viewport-zoom",
            "duplicate-id",
        }
        self.assertEqual(found, expected)

    def test_iframe_media_and_table_rules(self) -> None:
        bad_html = """<!DOCTYPE html>
        <html lang="en">
        <head><title>Media & Tables</title></head>
        <body>
          <main>
            <iframe src="https://example.com"></iframe>
            <video src="clip.mp4" controls></video>
            <table><tr><td>Cell 1</td><td>Cell 2</td></tr></table>
          </main>
        </body>
        </html>"""
        self.assertEqual(set(self._rule_ids(bad_html)), {"iframe-title", "media-captions", "table-headers"})

        good_html = """<!DOCTYPE html>
        <html lang="en">
        <head><title>Accessible Media & Tables</title></head>
        <body>
          <main>
            <iframe src="https://example.com" title="Map widget"></iframe>
            <video src="clip.mp4" controls>
              <track kind="captions" src="clip.vtt" srclang="en">
            </video>
            <table>
              <caption>Schedule</caption>
              <tr><th scope="col">Day</th><th scope="col">Event</th></tr>
              <tr><td>Mon</td><td>Workshop</td></tr>
            </table>
          </main>
        </body>
        </html>"""
        self.assertEqual(self._rule_ids(good_html), [])

    def test_table_invalid_scope(self) -> None:
        html = """<html lang="en"><head><title>T</title></head><body><main>
        <table><tr><th scope="column">Name</th></tr><tr><td>A</td></tr></table>
        </main></body></html>"""
        self.assertEqual(self._rule_ids(html), ["table-headers"])

    def test_aria_valid_and_required_attr_rules(self) -> None:
        bad_html = """<html lang="en"><head><title>ARIA</title></head><body><main>
          <div role="switch" aria-labelled="Toggle" aria-hidden="yes">Toggle</div>
          <div role="slider" aria-label="Volume"></div>
        </main></body></html>"""
        issues = run_rules(parse_html(bad_html), "test.html", bad_html)
        rule_ids = [i.rule_id for i in issues]
        self.assertEqual(rule_ids.count("aria-valid-attr"), 2)
        self.assertEqual(rule_ids.count("aria-required-attr"), 2)

        good_html = """<html lang="en"><head><title>ARIA</title></head><body><main>
          <div role="switch" aria-label="Dark mode" aria-checked="false">Dark mode</div>
          <div role="slider" aria-label="Volume" aria-valuenow="50" aria-valuemin="0" aria-valuemax="100"></div>
        </main></body></html>"""
        self.assertEqual(self._rule_ids(good_html), [])

    def test_aria_valid_role_and_reference_exists(self) -> None:
        bad_html = """<html lang="en"><head><title>ARIA Refs</title></head><body><main>
          <div role="widget">Abstract role</div>
          <div role="btn">Typo role</div>
          <div role="">Empty role</div>
          <input type="text" aria-labelledby="missing-lbl" aria-describedby="help-1 missing-help">
          <span id="help-1">Helpful hint</span>
          <button aria-controls="">Empty controls</button>
        </main></body></html>"""
        issues = run_rules(parse_html(bad_html), "test.html", bad_html)
        rule_ids = [i.rule_id for i in issues]
        self.assertEqual(rule_ids.count("aria-valid-role"), 3)
        self.assertEqual(rule_ids.count("aria-reference-exists"), 3)

        good_html = """<html lang="en"><head><title>ARIA Refs</title></head><body><main>
          <h2 id="dlg-title">Confirm</h2>
          <p id="dlg-desc">Are you sure?</p>
          <div role="dialog" aria-labelledby="dlg-title" aria-describedby="dlg-desc">
            <button type="button" aria-controls="panel-1">Toggle</button>
            <div id="panel-1">Details</div>
          </div>
          <span aria-labelledby="dynamic">Template placeholder</span>
        </main></body></html>"""
        self.assertEqual(self._rule_ids(good_html), [])

    def test_skip_link_and_tabindex_positive(self) -> None:
        bad_html = """<html lang="en"><head><title>Nav</title></head><body>
          <nav><a href="/home">Home</a></nav>
          <main id="content"><button tabindex="3">Jump</button></main>
        </body></html>"""
        self.assertEqual(set(self._rule_ids(bad_html)), {"skip-link", "tabindex-positive"})

        good_html = """<html lang="en"><head><title>Nav</title></head><body>
          <a href="#content">Skip to main content</a>
          <nav><a href="/home">Home</a></nav>
          <main id="content"><button tabindex="0">Jump</button></main>
        </body></html>"""
        self.assertEqual(self._rule_ids(good_html), [])

    def test_color_contrast_inline_and_stylesheet(self) -> None:
        bad_html = """<html lang="en"><head><title>Contrast</title>
          <style>.low { color: #aaaaaa; background-color: #ffffff; }</style>
        </head><body><main>
          <p class="low">Hard to read</p>
          <p style="color: #777; background-color: #888;">Very low contrast</p>
        </main></body></html>"""
        issues = run_rules(parse_html(bad_html), "test.html", bad_html)
        self.assertEqual([i.rule_id for i in issues], ["color-contrast", "color-contrast"])

        good_html = """<html lang="en"><head><title>Contrast</title>
          <style>.high { color: #111111; background-color: #ffffff; }</style>
        </head><body><main>
          <p class="high">Easy to read</p>
          <h1 style="color: #767676; background-color: #ffffff;">Large heading passes AA</h1>
        </main></body></html>"""
        self.assertEqual(self._rule_ids(good_html), [])

    def test_external_stylesheet_link_resolution(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            css_dir = root / "styles"
            css_dir.mkdir()
            (css_dir / "site.css").write_text(
                ".subtle { color: #aaaaaa; background-color: #ffffff; }",
                encoding="utf-8",
            )
            html_file = root / "index.html"
            html_text = """<!DOCTYPE html>
            <html lang="en">
            <head>
              <title>External CSS</title>
              <link rel="stylesheet" href="styles/site.css">
            </head>
            <body><main><p class="subtle">Low contrast from external CSS</p></main></body>
            </html>"""
            html_file.write_text(html_text, encoding="utf-8")
            issues = run_rules(parse_html(html_text), str(html_file), html_text)
            self.assertEqual([i.rule_id for i in issues], ["color-contrast"])

    def test_wcag22_target_size_heuristics(self) -> None:
        bad_html = """<html lang="en"><head><title>Targets</title>
          <style>
            .tiny { width: 18px; height: 18px; }
            .border-box-tiny { width: 20px; height: 20px; padding: 6px; box-sizing: border-box; }
          </style>
        </head><body><main>
          <button class="tiny">x</button>
          <a href="/edit" class="border-box-tiny">Edit</a>
        </main></body></html>"""
        self.assertEqual(self._rule_ids(bad_html), ["target-size", "target-size"])

        good_html = """<html lang="en"><head><title>Targets</title>
          <style>
            .padded-ok { width: 16px; height: 16px; padding: 6px; }
            .sr-only { width: 1px; height: 1px; overflow: hidden; }
            .min-ok { width: 16px; min-width: 24px; height: 24px; }
          </style>
        </head><body><main>
          <a href="#main" class="sr-only">Skip</a>
          <button class="padded-ok">+</button>
          <button class="min-ok">OK</button>
        </main></body></html>"""
        self.assertEqual(self._rule_ids(good_html), [])

    def test_wcag22_focus_appearance_heuristics(self) -> None:
        bad_html = """<html lang="en"><head><title>Focus</title>
          <style>
            button:focus { outline: none; }
            a:focus-visible { outline: 2px solid #eeeeee; }
          </style>
        </head><body><main>
          <button>Save</button>
          <a href="/next" style="outline: 0;">Next</a>
        </main></body></html>"""
        self.assertEqual(self._rule_ids(bad_html), ["focus-appearance", "focus-appearance", "focus-appearance"])

        good_html = """<html lang="en"><head><title>Focus</title>
          <style>
            button:focus:not(:focus-visible) { outline: none; }
            button:focus-visible { outline: 2px solid #1d4ed8; }
            .ring:focus { outline: none; box-shadow: 0 0 0 3px #1d4ed8; }
          </style>
        </head><body><main>
          <button class="ring">Save</button>
        </main></body></html>"""
        self.assertEqual(self._rule_ids(good_html), [])

    def test_disabled_rules_filtering(self) -> None:
        html = "<html><head><title>Hi</title></head><body><main></main></body></html>"
        issues = run_rules(parse_html(html), "test.html", html, disabled_rules={"html-lang"})
        self.assertEqual(issues, [])

    def test_css_custom_properties_across_stylesheets_and_rules(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "tokens.css").write_text(
                ":root { --surface: #ffffff; --ink-low: #aaaaaa; --ink-ok: #111111; --btn-size: 16px; --ring-low: #eeeeee; }",
                encoding="utf-8",
            )
            (root / "app.css").write_text(
                "@import 'tokens.css';\n"
                "body { background-color: var(--surface); color: var(--ink-ok); }\n"
                ".muted { color: var(--ink-low); }\n"
                ".icon-btn { width: var(--btn-size); height: var(--btn-size); }\n"
                ".icon-btn:focus-visible { outline: 2px solid var(--ring-low); }\n",
                encoding="utf-8",
            )
            html_file = root / "index.html"
            html_text = """<!DOCTYPE html>
            <html lang="en">
            <head>
              <title>CSS Tokens</title>
              <link rel="stylesheet" href="app.css">
            </head>
            <body>
              <main>
                <p class="muted">Low contrast via var()</p>
                <div style="--ink-ok: #bbbbbb;">
                  <p style="color: var(--ink-ok); background-color: var(--surface);">Inherited override low contrast</p>
                </div>
                <p style="color: var(--undefined-token, #111111); background-color: var(--surface);">Fallback ok</p>
                <button class="icon-btn">x</button>
              </main>
            </body>
            </html>"""
            html_file.write_text(html_text, encoding="utf-8")
            issues = run_rules(parse_html(html_text), str(html_file), html_text)
            rule_ids = [i.rule_id for i in issues]
            self.assertEqual(rule_ids.count("color-contrast"), 2)
            self.assertEqual(rule_ids.count("target-size"), 1)
            self.assertEqual(rule_ids.count("focus-appearance"), 1)

    def test_landmark_nesting_and_section_header_footer_exceptions(self) -> None:
        bad_html = """<!DOCTYPE html>
        <html lang="en"><head><title>Landmarks</title></head>
        <body>
          <main>
            <div role="banner">Nested banner</div>
            <aside>Nested complementary</aside>
            <nav aria-label="Outer">
              <nav aria-label="Inner">Nested nav</nav>
            </nav>
          </main>
        </body></html>"""
        self.assertEqual(self._rule_ids(bad_html), ["landmark-nesting", "landmark-nesting", "landmark-nesting"])

        good_html = """<!DOCTYPE html>
        <html lang="en"><head><title>Landmarks</title></head>
        <body>
          <header>Site Header</header>
          <a href="#main">Skip</a>
          <nav aria-label="Primary"><a href="/home">Home</a></nav>
          <main id="main">
            <article>
              <header><h1>Article Title</h1></header>
              <p>Body</p>
              <footer>Author info</footer>
            </article>
          </main>
          <aside aria-label="Related">Related links</aside>
          <footer>Site Footer</footer>
        </body></html>"""
        self.assertEqual(self._rule_ids(good_html), [])

    def test_landmark_unique_labels_and_multiple_main(self) -> None:
        bad_html = """<!DOCTYPE html>
        <html lang="en"><head><title>Unique Landmarks</title></head>
        <body>
          <a href="#m1">Skip</a>
          <nav><a href="/a">A</a></nav>
          <nav aria-label="Menu"><a href="/b">B</a></nav>
          <nav aria-labelledby="nav-title"><h2 id="nav-title">menu</h2><a href="/c">C</a></nav>
          <main id="m1">First</main>
          <main id="m2">Second</main>
        </body></html>"""
        issues = run_rules(parse_html(bad_html), "test.html", bad_html)
        self.assertEqual([i.rule_id for i in issues], ["landmark-unique", "landmark-unique", "landmark-unique"])

        good_html = """<!DOCTYPE html>
        <html lang="en"><head><title>Unique Landmarks</title></head>
        <body>
          <a href="#m1">Skip</a>
          <nav aria-label="Primary"><a href="/a">A</a></nav>
          <nav aria-labelledby="footer-nav-h"><h2 id="footer-nav-h">Footer links</h2><a href="/b">B</a></nav>
          <main id="m1">Primary content</main>
          <main hidden>Hidden template main</main>
        </body></html>"""
        self.assertEqual(self._rule_ids(good_html), [])

    def test_autocomplete_meta_refresh_autoplay_and_svg_img_alt(self) -> None:
        bad_html = """<!DOCTYPE html>
        <html lang="en">
        <head>
          <title>WCAG Rules</title>
          <meta http-equiv="refresh" content="10;url=/next">
        </head>
        <body>
          <main>
            <input type="text" aria-label="Phone" autocomplete="phone">
            <input type="text" aria-label="Name" autocomplete="home name">
            <audio autoplay src="bg.mp3"></audio>
            <video autoplay muted><track kind="captions" src="c.vtt" srclang="en"></video>
            <svg role="img" viewBox="0 0 10 10"></svg>
          </main>
        </body>
        </html>"""
        self.assertEqual(
            self._rule_ids(bad_html),
            ["meta-refresh", "autocomplete-valid", "autocomplete-valid", "media-autoplay", "svg-img-alt"],
        )

        good_html = """<!DOCTYPE html>
        <html lang="en">
        <head>
          <title>WCAG Rules Pass</title>
          <meta http-equiv="refresh" content="0;url=/next">
        </head>
        <body>
          <main>
            <input type="email" aria-label="Work email" autocomplete="section-primary shipping work email">
            <input type="text" aria-label="Passkey" autocomplete="username webauthn">
            <video autoplay muted><track kind="captions" src="c.vtt" srclang="en"></video>
            <svg role="img" viewBox="0 0 10 10"><title>Community Star</title></svg>
            <svg aria-hidden="true" viewBox="0 0 10 10"></svg>
          </main>
        </body>
        </html>"""
        self.assertEqual(self._rule_ids(good_html), [])

        svg_only_title = '<html lang="en"><head></head><body><main><svg role="img"><title>Icon</title></svg></main></body></html>'
        self.assertEqual(self._rule_ids(svg_only_title), ["page-title"])

    def test_viewport_numeric_maximum_scale(self) -> None:
        restricted = '<html lang="en"><head><title>VP</title><meta name="viewport" content="width=device-width, maximum-scale=1.5"></head><body><main>Ok</main></body></html>'
        self.assertEqual(self._rule_ids(restricted), ["meta-viewport-zoom"])

        allowed_high = '<html lang="en"><head><title>VP</title><meta name="viewport" content="width=device-width, maximum-scale=10"></head><body><main>Ok</main></body></html>'
        self.assertEqual(self._rule_ids(allowed_high), [])

        allowed_two = '<html lang="en"><head><title>VP</title><meta name="viewport" content="width=device-width, maximum-scale=2.0"></head><body><main>Ok</main></body></html>'
        self.assertEqual(self._rule_ids(allowed_two), [])

    def test_opacity_color_mix_and_currentcolor_rules(self) -> None:
        html = """<!DOCTYPE html>
        <html lang="en">
        <head>
          <title>Color Mix and Opacity</title>
          <style>
            .muted-opacity { color: #000000; opacity: 0.35; }
            .mixed-low { color: color-mix(in srgb, #111111 20%, #ffffff); background-color: #ffffff; }
            .mixed-ok { color: color-mix(in srgb, #111111 85%, #ffffff); background-color: #ffffff; }
            .hidden-fade { color: #cccccc; opacity: 0; }
            .ring-low:focus-visible { color: #e5e5e5; outline: 2px solid currentcolor; }
            .ring-ok:focus-visible { color: #1d4ed8; outline: 2px solid currentcolor; }
          </style>
        </head>
        <body>
          <main>
            <p class="muted-opacity">Faded text fails contrast</p>
            <p class="mixed-low">Too light mix</p>
            <p class="mixed-ok">Readable mix</p>
            <p class="hidden-fade">Invisible text skipped</p>
            <button class="ring-low">Low focus ring</button>
            <button class="ring-ok">Strong focus ring</button>
          </main>
        </body>
        </html>"""
        issues = run_rules(parse_html(html), "test.html", html)
        self.assertEqual(
            [(i.rule_id, i.line) for i in issues],
            [
                ("focus-appearance", 5),
                ("color-contrast", 16),
                ("color-contrast", 17),
            ],
        )

    def test_phase7_wcag_rules(self) -> None:
        bad_html = """<!DOCTYPE html>
        <html lang="en_US">
        <head><title>Phase 7 Rules</title></head>
        <body>
          <main>
            <h1></h1>
            <a href="/card">Card <button type="button">Details</button></a>
            <div aria-hidden="true"><a href="/trap">Hidden focus trap</a></div>
            <button type="button" aria-label="Submit form">Send</button>
          </main>
        </body>
        </html>"""
        self.assertEqual(
            set(self._rule_ids(bad_html)),
            {
                "html-lang-valid",
                "heading-empty",
                "nested-interactive",
                "aria-hidden-focus",
                "label-content-name-mismatch",
            },
        )

        # Also test non-alphanumeric icon button and disabled/tabindex=-1 inside aria-hidden
        good_html = """<!DOCTYPE html>
        <html lang="zh-Hant-TW">
        <head><title>Phase 7 Pass</title></head>
        <body>
          <main>
            <h1><img src="logo.png" alt="Community"></h1>
            <button type="button" aria-label="Close modal">×</button>
            <button type="button" aria-label="Send message now">Send</button>
            <div aria-hidden="true">
              <button type="button" tabindex="-1">Ignored</button>
              <button type="button" disabled>Disabled</button>
            </div>
          </main>
        </body>
        </html>"""
        self.assertEqual(self._rule_ids(good_html), [])

        bad_english = '<html lang="english"><head><title>T</title></head><body><main>Hi</main></body></html>'
        self.assertEqual(self._rule_ids(bad_english), ["html-lang-valid"])

    def test_css_descendant_multiclass_attr_selectors_and_bg_shorthand(self) -> None:
        html = """<!DOCTYPE html>
        <html lang="en">
        <head>
          <title>Selectors</title>
          <style>
            @media (prefers-color-scheme: dark) {
              .card > p.lead { color: #ffffff; background: #000000; }
            }
            .card > p.lead { color: #999999; background: #ffffff url("dot.png") no-repeat; }
            .btn.primary { color: #ffffff; background: #0f172a; }
            .btn { color: #cccccc; background: #ffffff; }
            button[data-size="sm"] { width: calc(12px + 8px); height: 20px; }
          </style>
        </head>
        <body>
          <main>
            <div class="card">
              <p class="lead">Low contrast via child + class selector and background shorthand</p>
            </div>
            <button type="button" class="btn primary">High specificity overrides .btn</button>
            <button type="button" data-size="sm">Small</button>
          </main>
        </body>
        </html>"""
        issues = run_rules(parse_html(html), "test.html", html)
        self.assertEqual(
            [(i.rule_id, i.line) for i in issues],
            [("color-contrast", 18), ("target-size", 21)],
        )

    def test_phase8_wcag_rules(self) -> None:
        from opena11y.rules import ALL_RULE_CHECKS, RULES_REGISTRY

        self.assertEqual(set(RULES_REGISTRY.keys()), set(ALL_RULE_CHECKS.keys()))

        bad_html = """<!DOCTYPE html>
        <html lang="en">
        <head><title>Phase 8 Rules</title></head>
        <body>
          <main>
            <div onclick="openMenu()">Open menu</div>
            <dialog id="d1"><p>Are you sure?</p></dialog>
            <div role="alertdialog"><p>Alert</p></div>
            <ul>
              <div>Not a list item</div>
              <li>Item 1</li>
            </ul>
            <li>Orphan item</li>
            <object data="chart.svg"></object>
            <marquee>Breaking news</marquee>
            <input type="image" src="go.png">
            <input type="button">
          </main>
        </body>
        </html>"""
        found = self._rule_ids(bad_html)
        self.assertEqual(found.count("clickable-non-interactive"), 1)
        self.assertEqual(found.count("dialog-name"), 2)
        self.assertEqual(found.count("list-structure"), 2)
        self.assertEqual(found.count("object-alt"), 1)
        self.assertEqual(found.count("no-marquee-blink"), 1)
        self.assertEqual(found.count("input-image-alt"), 1)
        self.assertEqual(found.count("button-name"), 1)

        good_html = """<!DOCTYPE html>
        <html lang="en">
        <head><title>Phase 8 Pass</title></head>
        <body>
          <main>
            <div role="button" tabindex="0" onclick="openMenu()">Open menu</div>
            <dialog aria-label="Confirmation"><p>Confirmed</p></dialog>
            <h2 id="alert-h">Notice</h2>
            <div role="alertdialog" aria-labelledby="alert-h"><p>Saved</p></div>
            <ul>
              <li>First</li>
              <li>Second</li>
            </ul>
            <object data="chart.svg" aria-label="Monthly attendance chart"></object>
            <input type="image" src="go.png" alt="Submit search">
            <input type="button" value="Reset filters">
            <input type="submit">
          </main>
        </body>
        </html>"""
        self.assertEqual(self._rule_ids(good_html), [])

    def test_css_important_cascade_attr_operators_pseudo_and_rem_em(self) -> None:
        html = """<!DOCTYPE html>
        <html lang="en">
        <head>
          <title>CSS Cascade &amp; Units</title>
          <style>
            :root { font-size: 10px; }
            .forced { color: #111111 !important; background-color: #ffffff; }
            #box .forced { color: #bbbbbb; }
            a[href^="https://"] { color: #cccccc; background-color: #ffffff; }
            .card:not(.safe) > p { color: #aaaaaa; background-color: #ffffff; }
            .card:where(.safe) > p { color: #111111; background-color: #ffffff; }
            .em-parent { font-size: 20px; }
            .em-btn { width: 1em; height: 1em; }
            .rem-btn { width: 2rem; height: 2rem; }
            .large-rem { font-size: 2.5rem; color: #767676; background-color: #ffffff; }
          </style>
        </head>
        <body>
          <main id="box">
            <p class="forced" style="color: #cccccc;">!important overrides higher specificity and inline</p>
            <a href="https://example.org/docs">External low contrast link</a>
            <div class="card"><p>Matches :not(.safe)</p></div>
            <div class="card safe"><p>Matches :where(.safe)</p></div>
            <div class="em-parent">
              <button type="button" class="em-btn">x</button>
              <button type="button" class="rem-btn">x</button>
            </div>
            <p class="large-rem">2.5rem at 10px root = 25px large text passes AA</p>
          </main>
        </body>
        </html>"""
        issues = run_rules(parse_html(html), "test.html", html)
        self.assertEqual(
            [(i.rule_id, i.line) for i in issues],
            [
                ("color-contrast", 21),
                ("color-contrast", 22),
                ("target-size", 25),
                ("target-size", 26),
            ],
        )

    def test_phase9_wcag_rules(self) -> None:
        from opena11y.rules import ALL_RULE_CHECKS, RULES_REGISTRY

        self.assertEqual(set(RULES_REGISTRY.keys()), set(ALL_RULE_CHECKS.keys()))
        self.assertGreaterEqual(len(RULES_REGISTRY), 46)

        bad_html = """<!DOCTYPE html>
        <html lang="en">
        <head><title>Phase 9 Rules</title></head>
        <body>
          <main>
            <dl>
              <span>Invalid child</span>
              <div><p>Invalid div child</p></div>
            </dl>
            <dt>Orphan term</dt>
            <map name="campus"><area shape="rect" coords="0,0,10,10" href="/map"></map>
            <img src="map.png" alt="Campus" ismap>
            <table>
              <tr><th id="th-name">Name</th></tr>
              <tr><td headers="missing-th">Alice</td></tr>
            </table>
            <span role="img" class="icon-star"></span>
            <button type="button" accesskey="s">Save</button>
            <a href="/search" accesskey="S">Search</a>
            <meter value="0.6"></meter>
            <div role="progressbar" aria-valuenow="40"></div>
          </main>
        </body>
        </html>"""
        found = self._rule_ids(bad_html)
        self.assertEqual(found.count("definition-list"), 3)
        self.assertEqual(found.count("area-alt"), 1)
        self.assertEqual(found.count("server-image-map"), 1)
        self.assertEqual(found.count("td-headers-attr"), 1)
        self.assertEqual(found.count("role-img-alt"), 1)
        self.assertEqual(found.count("accesskey-duplicate"), 1)
        self.assertEqual(found.count("meter-progressbar-name"), 2)

        good_html = """<!DOCTYPE html>
        <html lang="en">
        <head><title>Phase 9 Pass</title></head>
        <body>
          <main>
            <dl>
              <div>
                <dt>WCAG</dt>
                <dd>Web Content Accessibility Guidelines</dd>
              </div>
            </dl>
            <map name="campus">
              <area shape="rect" coords="0,0,10,10" href="/library" alt="Library entrance">
            </map>
            <img src="map.png" alt="Campus map" usemap="#campus">
            <table>
              <tr><th id="th-name" scope="col">Name</th></tr>
              <tr><td headers="th-name">Alice</td></tr>
            </table>
            <span role="img" aria-label="Five stars"></span>
            <button type="button" accesskey="s">Save</button>
            <a href="/search" accesskey="k">Search</a>
            <label for="disk">Disk usage</label>
            <meter id="disk" value="0.6"></meter>
            <progress aria-label="Upload progress" value="50" max="100"></progress>
            <div role="meter" aria-label="Battery" aria-valuenow="80"></div>
          </main>
        </body>
        </html>"""
        self.assertEqual(self._rule_ids(good_html), [])

    def test_css_sibling_combinators_child_pseudos_and_descendant_focus(self) -> None:
        html = """<!DOCTYPE html>
        <html lang="en">
        <head>
          <title>Combinators &amp; CSS4</title>
          <style>
            .nav a { outline: none; }
            .nav a:focus-visible { outline: 2px solid #1d4ed8; }
            h2 + p { color: #bbbbbb; background-color: #ffffff; }
            .item:first-child { color: light-dark(#999999, #f8fafc); background-color: #ffffff; }
            .item:nth-child(2n) { color: color(srgb 0.05 0.05 0.05); background-color: #ffffff; }
            .lead ~ span.note { color: lab(75% 0 0); background-color: #ffffff; }
          </style>
        </head>
        <body>
          <main>
            <nav class="nav" aria-label="Main">
              <a href="#main-content">Skip</a>
            </nav>
            <div id="main-content">
              <h2>Section</h2>
              <p>Adjacent sibling low contrast</p>
              <ul>
                <li class="item">First child low contrast</li>
                <li class="item">Second child passes</li>
              </ul>
              <p class="lead">Lead</p>
              <div>Spacer</div>
              <span class="note">General sibling low contrast</span>
            </div>
          </main>
        </body>
        </html>"""
        issues = run_rules(parse_html(html), "test.html", html)
        self.assertEqual(
            [(i.rule_id, i.line) for i in issues],
            [
                ("color-contrast", 21),
                ("color-contrast", 23),
                ("color-contrast", 28),
            ],
        )

    def test_phase10_wcag_rules(self) -> None:
        from opena11y.rules import ALL_RULE_CHECKS, RULES_REGISTRY

        self.assertEqual(set(RULES_REGISTRY.keys()), set(ALL_RULE_CHECKS.keys()))
        self.assertGreaterEqual(len(RULES_REGISTRY), 53)

        bad_html = """<!DOCTYPE html>
        <html lang="en">
        <head><title>Phase 10 Rules</title></head>
        <body>
          <main>
            <div role="button" tabindex="0"></div>
            <span role="textbox">Typed text is not a label</span>
            <p aria-label="Ignored on paragraph">Paragraph text</p>
            <div role="presentation" aria-label="Presentational label">Icon</div>
            <div role="tab">Orphan tab</div>
            <div role="tablist"><button type="button">Missing role=tab</button></div>
            <fieldset>
              <label for="opt1">Option 1</label>
              <input id="opt1" type="checkbox">
            </fieldset>
            <details>
              <summary></summary>
              <p>Hidden details</p>
            </details>
          </main>
        </body>
        </html>"""
        found = self._rule_ids(bad_html)
        self.assertEqual(found.count("aria-command-name"), 1)
        self.assertEqual(found.count("aria-input-field-name"), 1)
        self.assertEqual(found.count("aria-prohibited-attr"), 2)
        self.assertEqual(found.count("aria-required-parent"), 1)
        self.assertEqual(found.count("aria-required-children"), 1)
        self.assertEqual(found.count("fieldset-legend"), 1)
        self.assertEqual(found.count("summary-name"), 1)

        good_html = """<!DOCTYPE html>
        <html lang="en">
        <head><title>Phase 10 Pass</title></head>
        <body>
          <main>
            <div role="button" tabindex="0" aria-label="Refresh feed"></div>
            <div role="textbox" contenteditable="true" aria-label="Bio">Hello</div>
            <div role="switch" aria-checked="true">Notifications</div>
            <div role="tablist">
              <button type="button" role="tab" aria-selected="true">Overview</button>
            </div>
            <div role="menu" aria-owns="owned-item"></div>
            <div id="owned-item" role="menuitem">Settings</div>
            <fieldset>
              <legend>Notification preferences</legend>
              <label for="opt2">Email</label>
              <input id="opt2" type="checkbox">
            </fieldset>
            <details>
              <summary>Show release notes</summary>
              <p>Notes</p>
            </details>
          </main>
        </body>
        </html>"""
        self.assertEqual(self._rule_ids(good_html), [])

    def test_css_level4_has_type_pseudos_and_css_hidden_skip(self) -> None:
        html = """<!DOCTYPE html>
        <html lang="en">
        <head>
          <title>Level 4 Selectors &amp; Hidden</title>
          <style>
            .card:has(> .warn) p:first-of-type { color: #aaaaaa; background-color: #ffffff; }
            .card:has(> .warn) p:nth-last-child(1) { color: #111111; background-color: #ffffff; }
            .hidden-box { display: none; color: #cccccc; background-color: #ffffff; }
            .hidden-btn { display: none; width: 10px; height: 10px; }
            .vis-hidden { visibility: hidden; color: #cccccc; background-color: #ffffff; }
            .vis-show { visibility: visible; color: #bbbbbb; background-color: #ffffff; }
          </style>
        </head>
        <body>
          <main>
            <div class="card">
              <span class="warn">Warning</span>
              <p>First p in card fails contrast</p>
              <p>Last p in card passes contrast</p>
            </div>
            <div class="hidden-box">
              <p>Not rendered so skipped</p>
              <button type="button" class="hidden-btn">x</button>
            </div>
            <div class="vis-hidden">
              Hidden text skipped
              <span class="vis-show">Overridden visible text fails contrast</span>
            </div>
          </main>
        </body>
        </html>"""
        issues = run_rules(parse_html(html), "test.html", html)
        self.assertEqual(
            [(i.rule_id, i.line) for i in issues],
            [
                ("color-contrast", 18),
                ("color-contrast", 27),
            ],
        )

    def test_phase11_wcag_rules(self) -> None:
        from opena11y.rules import ALL_RULE_CHECKS, RULES_REGISTRY

        self.assertEqual(set(RULES_REGISTRY.keys()), set(ALL_RULE_CHECKS.keys()))
        self.assertGreaterEqual(len(RULES_REGISTRY), 60)

        bad_html = """<!DOCTYPE html>
        <html lang="en">
        <head>
          <title>Phase 11 Rules</title>
          <style>
            .scroll-pane { overflow-y: auto; max-height: 120px; }
          </style>
        </head>
        <body>
          <main>
            <button type="button" role="presentation">Conflict button</button>
            <div role="none" aria-describedby="tip-1">Conflict aria-describedby</div>
            <table>
              <tr><th></th><th scope="col">Value</th></tr>
              <tr><td>Row 1</td><td>10</td></tr>
            </table>
            <ul role="tree">
              <li role="treeitem"></li>
            </ul>
            <div id="tip-1" role="tooltip"></div>
            <a href="/home"><img src="home.png" alt="Home"> Home</a>
            <div class="scroll-pane">
              <p>Long scrollable content with no focusable controls.</p>
            </div>
          </main>
        </body>
        </html>"""
        found = self._rule_ids(bad_html)
        self.assertEqual(found.count("presentation-role-conflict"), 2)
        self.assertEqual(found.count("empty-table-header"), 1)
        self.assertEqual(found.count("aria-treeitem-name"), 1)
        self.assertEqual(found.count("aria-tooltip-name"), 1)
        self.assertEqual(found.count("image-redundant-alt"), 1)
        self.assertEqual(found.count("scrollable-region-focusable"), 1)

        hidden_body_html = '<html lang="en"><head><title>Hidden</title></head><body aria-hidden="true"><main>Hi</main></body></html>'
        self.assertIn("aria-hidden-body", self._rule_ids(hidden_body_html))

        good_html = """<!DOCTYPE html>
        <html lang="en">
        <head>
          <title>Phase 11 Pass</title>
          <style>
            .scroll-pane { overflow-y: auto; max-height: 120px; }
          </style>
        </head>
        <body>
          <main>
            <img src="divider.png" alt="" role="presentation">
            <table>
              <tr><th scope="col">Metric</th><th scope="col">Value</th></tr>
              <tr><td>Coverage</td><td>100%</td></tr>
            </table>
            <ul role="tree" aria-label="Files">
              <li role="treeitem">src/index.html</li>
            </ul>
            <div role="tooltip">Press Enter to submit</div>
            <a href="/home"><img src="home.png" alt=""> Home</a>
            <a href="/profile"><img src="avatar.png" alt="Ada Lovelace portrait"> Profile</a>
            <div class="scroll-pane" tabindex="0" role="region" aria-label="Release log">
              <p>Keyboard-scrollable region.</p>
            </div>
          </main>
        </body>
        </html>"""
        self.assertEqual(self._rule_ids(good_html), [])

    def test_css_font_shorthand_percentage_root_light_media_and_nth_last_of_type(self) -> None:
        html = """<!DOCTYPE html>
        <html lang="en">
        <head>
          <title>Font Shorthand &amp; nth-last-of-type</title>
          <style>
            html { font-size: 62.5%; }
            @media (prefers-color-scheme: light) {
              .lead { font: bold 2rem/1.4 sans-serif; color: #767676; background-color: #ffffff; }
            }
            .list p:nth-last-of-type(1) { color: #aaaaaa; background-color: #ffffff; }
            .list p:nth-last-of-type(2) { color: #111111; background-color: #ffffff; }
            .tiny-rem { width: 2rem; height: 2rem; }
          </style>
        </head>
        <body>
          <main>
            <p class="lead">2rem at 62.5% root (10px) is 20px bold -> large text passes AA at 4.54:1</p>
            <div class="list">
              <p>Second to last p passes</p>
              <span>Non-p trailing sibling</span>
              <p>Last p fails contrast via nth-last-of-type(1)</p>
            </div>
            <button type="button" class="tiny-rem">x</button>
          </main>
        </body>
        </html>"""
        issues = run_rules(parse_html(html), "test.html", html)
        self.assertEqual(
            [(i.rule_id, i.line) for i in issues],
            [
                ("color-contrast", 21),
                ("target-size", 23),
            ],
        )

    def test_phase12_wcag_rules(self) -> None:
        from opena11y.rules import ALL_RULE_CHECKS, RULES_REGISTRY

        self.assertEqual(set(RULES_REGISTRY.keys()), set(ALL_RULE_CHECKS.keys()))
        self.assertGreaterEqual(len(RULES_REGISTRY), 67)

        bad_html = """<!DOCTYPE html>
        <html lang="en-US" xml:lang="fr">
        <head>
          <title>Phase 12 Rules</title>
          <style>
            .plain-link { color: #1e3a8a; text-decoration: none; }
            .nav-link { color: #1e3a8a; text-decoration: none; }
          </style>
        </head>
        <body>
          <main>
            <p style="line-height: 1.2 !important; letter-spacing: 0 !important;">Locked spacing</p>
            <div aria-roledescription="carousel slide">Generic roledescription</div>
            <div role="presentation" aria-roledescription="card">Presentational roledescription</div>
            <div role="slider" aria-label="Zoom" aria-valuemin="10" aria-valuemax="5" aria-valuenow="8"></div>
            <div role="progressbar" aria-label="Upload" aria-valuemin="0" aria-valuemax="100" aria-valuenow="120"></div>
            <div role="listbox" aria-label="Fruits" aria-activedescendant="opt-1">
              <div id="opt-1" role="option" aria-selected="true">Apple</div>
            </div>
            <label for="fruit-sel">Fruit</label>
            <select id="fruit-sel">
              <optgroup>
                <option>Apple</option>
              </optgroup>
            </select>
            <p>Read our <a href="/terms" class="plain-link">terms of service</a> carefully.</p>
            <ul>
              <li><a href="/home" class="nav-link">Home</a></li>
            </ul>
          </main>
        </body>
        </html>"""
        found = self._rule_ids(bad_html)
        self.assertEqual(found.count("html-xml-lang-mismatch"), 1)
        self.assertEqual(found.count("avoid-inline-spacing"), 1)
        self.assertEqual(found.count("aria-roledescription"), 2)
        self.assertEqual(found.count("aria-numeric-range"), 2)
        self.assertEqual(found.count("aria-activedescendant-has-tabindex"), 1)
        self.assertEqual(found.count("optgroup-label"), 1)
        self.assertEqual(found.count("link-in-text-block"), 1)

        good_html = """<!DOCTYPE html>
        <html lang="en-US" xml:lang="en">
        <head>
          <title>Phase 12 Pass</title>
          <style>
            .bordered-link { color: #1e3a8a; text-decoration: none; border-bottom: 2px solid currentcolor; }
            .contrast-link { color: #0369a1; text-decoration: none; }
            .bold-link { color: #1e40af; text-decoration: none; font-weight: 700; }
          </style>
        </head>
        <body>
          <main>
            <p style="line-height: 1.5; letter-spacing: 0.02em;">Flexible text spacing</p>
            <section aria-label="Featured" aria-roledescription="carousel">
              <div role="button" tabindex="0" aria-roledescription="slide trigger">Next</div>
            </section>
            <div role="slider" aria-label="Volume" aria-valuemin="0" aria-valuemax="100" aria-valuenow="50"></div>
            <div role="listbox" tabindex="0" aria-label="Colors" aria-activedescendant="c1">
              <div id="c1" role="option" aria-selected="true">Blue</div>
            </div>
            <label for="color-sel">Color</label>
            <select id="color-sel">
              <optgroup label="Primary">
                <option>Red</option>
              </optgroup>
            </select>
            <p>Read <a href="/a" class="bordered-link">guide A</a>, <a href="/b" class="bold-link">guide B</a>, or <a href="/c" class="contrast-link">guide C</a>.</p>
          </main>
        </body>
        </html>"""
        self.assertEqual(self._rule_ids(good_html), [])

    def test_relative_colors_gradient_bg_style_import_and_focus_replacement_contrast(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "tokens.css").write_text(
                ":root { --brand: #1d4ed8; --surface: #ffffff; }",
                encoding="utf-8",
            )
            html_file = root / "index.html"
            html_text = """<!DOCTYPE html>
            <html lang="en">
            <head>
              <title>Phase 13 CSS</title>
              <style>
                @import "tokens.css";
                .btn-grad { color: #ffffff; background: linear-gradient(135deg, #1e293b, #0f172a); }
                .rel-low { color: oklch(from var(--brand) calc(l + 0.35) c h); background-color: var(--surface); }
                .low-ring:focus-visible { outline: none; box-shadow: 0 0 0 3px #e2e8f0; }
                .good-ring:focus-visible { outline: none; box-shadow: 0 0 0 3px #1d4ed8; }
              </style>
            </head>
            <body>
              <main>
                <button type="button" class="btn-grad">Dark gradient button</button>
                <p class="rel-low">Too light relative oklch</p>
                <button type="button" class="low-ring">Low focus ring</button>
                <button type="button" class="good-ring">Strong focus ring</button>
              </main>
            </body>
            </html>"""
            html_file.write_text(html_text, encoding="utf-8")
            issues = run_rules(parse_html(html_text), str(html_file), html_text)
            self.assertEqual(
                [(i.rule_id, i.line) for i in issues],
                [("focus-appearance", 5), ("color-contrast", 16)],
            )

    def test_phase13_wcag_rules(self) -> None:
        from opena11y.rules import ALL_RULE_CHECKS, RULES_REGISTRY

        self.assertEqual(set(RULES_REGISTRY.keys()), set(ALL_RULE_CHECKS.keys()))
        self.assertGreaterEqual(len(RULES_REGISTRY), 80)

        bad_html = """<!DOCTYPE html>
        <html lang="en">
        <head><title>Phase 13 Rules</title></head>
        <body>
          <main>
            <table>
              <tr><th scope="col">Name</th><td scope="col">Bad td scope</td></tr>
            </table>
            <label for="email">Email</label>
            <label for="email">Secondary email label</label>
            <input id="email" type="email">
            <label for="empty-lbl"></label>
            <input id="empty-lbl" type="text">
            <iframe src="https://example.org/a" title="Widget"></iframe>
            <iframe src="https://example.org/b" aria-label=" widget "></iframe>
            <section aria-modal="true" aria-label="Promo">Not a dialog</section>
            <img src="hero.png" alt="hero.png">
            <img src="photo.jpg" alt="Photo">
            <div role="heading" aria-level="0">Invalid heading level</div>
            <div role="cell">Orphan cell</div>
          </main>
        </body>
        </html>"""
        found = self._rule_ids(bad_html)
        self.assertEqual(found.count("table-scope-attr"), 1)
        self.assertEqual(found.count("form-field-multiple-labels"), 1)
        self.assertEqual(found.count("label-empty"), 1)
        self.assertEqual(found.count("iframe-unique-name"), 1)
        self.assertEqual(found.count("aria-modal-dialog"), 1)
        self.assertEqual(found.count("img-alt-placeholder"), 2)
        self.assertEqual(found.count("aria-level-valid"), 1)
        self.assertEqual(found.count("aria-required-parent"), 1)

        good_html = """<!DOCTYPE html>
        <html lang="en">
        <head><title>Phase 13 Pass</title></head>
        <body>
          <main>
            <table>
              <tr><th scope="col">Name</th><th scope="col">Role</th></tr>
              <tr><td>Ada</td><td>Maintainer</td></tr>
            </table>
            <label for="email-ok">Email</label>
            <input id="email-ok" type="email" aria-describedby="email-hint">
            <span id="email-hint">We never share your email.</span>
            <iframe src="https://example.org/a" title="Community calendar"></iframe>
            <iframe src="https://example.org/b" title="Live donation feed"></iframe>
            <div role="dialog" aria-modal="true" aria-label="Confirm action"><p>Confirm</p></div>
            <dialog aria-modal="true" aria-label="Settings"><p>Options</p></dialog>
            <img src="hero.png" alt="Volunteers organizing community pantry shelves">
            <img src="divider.png" alt="">
            <div role="heading" aria-level="2">Section heading</div>
            <div role="table"><div role="row"><div role="cell">Valid cell</div></div></div>
          </main>
        </body>
        </html>"""
        self.assertEqual(self._rule_ids(good_html), [])

    def test_css_nesting_and_logical_sizing_in_rules(self) -> None:
        html_doc = """<!DOCTYPE html>
        <html lang="en">
        <head>
          <title>Nested CSS and Logical Sizing</title>
          <style>
            .card {
              background-color: #ffffff;
              & .muted { color: #aaaaaa; }
              & .bad-btn { inline-size: 16px; block-size: 16px; }
              & .padded-btn {
                inline-size: 16px;
                block-size: 16px;
                padding-inline: 6px;
                padding-block: 6px;
              }
              & .bad-btn:focus-visible { outline: none; }
            }
          </style>
        </head>
        <body>
          <main class="card">
            <p class="muted">Low contrast nested text</p>
            <button type="button" class="bad-btn">X</button>
            <button type="button" class="padded-btn">OK</button>
          </main>
        </body>
        </html>"""
        issues = run_rules(parse_html(html_doc), "test.html", html_doc)
        self.assertEqual(
            [(i.rule_id, i.line) for i in issues],
            [
                ("focus-appearance", 5),
                ("color-contrast", 22),
                ("target-size", 23),
            ],
        )

    def test_phase14_wcag_rules(self) -> None:
        bad_html = """<!DOCTYPE html>
        <html lang="en">
        <head><title>Phase 14 Rules</title></head>
        <body>
          <main>
            <div role="region"><p>Unnamed region</p></div>
            <details><p>Details without summary</p></details>
            <video muted><track src="subs.vtt"></video>
            <button type="button" aria-braillelabel="Save"></button>
            <div role="button" tabindex="0" aria-brailleroledescription="toggle">Go</div>
            <a href="/post-1">Read more</a>
            <a href="/post-2">Read more</a>
            <label for="search-q">Search</label>
            <input id="search-q" type="search" autofocus>
          </main>
        </body>
        </html>"""
        found = self._rule_ids(bad_html)
        self.assertEqual(found.count("region-name"), 1)
        self.assertEqual(found.count("details-summary"), 1)
        self.assertEqual(found.count("track-srclang"), 1)
        self.assertEqual(found.count("aria-braille-equivalent"), 2)
        self.assertEqual(found.count("identical-links-same-purpose"), 1)
        self.assertEqual(found.count("no-autofocus"), 1)

        good_html = """<!DOCTYPE html>
        <html lang="en">
        <head><title>Phase 14 Pass</title></head>
        <body>
          <main>
            <div role="region" aria-label="Filters"><p>Named region</p></div>
            <details><summary>Release notes</summary><p>Details</p></details>
            <video muted>
              <track kind="subtitles" src="subs.vtt" srclang="en" label="English">
              <track kind="chapters" src="chapters.vtt">
            </video>
            <button type="button" aria-braillelabel="Save">Save document</button>
            <div role="button" tabindex="0" aria-roledescription="switch" aria-brailleroledescription="sw">Wi-Fi</div>
            <a href="/post-1">Read more</a>
            <a href="/post-1">Read more</a>
            <a href="/post-2" aria-describedby="post2-desc">Read more</a>
            <span id="post2-desc">about community workshops</span>
            <dialog open aria-label="Confirm">
              <button type="button" autofocus>Confirm</button>
            </dialog>
          </main>
        </body>
        </html>"""
        self.assertEqual(self._rule_ids(good_html), [])

    def test_target_size_with_borders_and_scope_container(self) -> None:
        bad_html = """<!DOCTYPE html>
        <html lang="en">
        <head>
          <title>Scoped CSS</title>
          <style>
            @container (min-width: 300px) {
              .small-btn { width: 16px; height: 16px; border: 1px solid #000; }
            }
            @scope (.card) {
              .muted { color: #bbbbbb; background-color: #ffffff; }
            }
          </style>
        </head>
        <body>
          <main>
            <div class="card">
              <p class="muted">Low contrast inside @scope</p>
              <button type="button" class="small-btn">+</button>
            </div>
          </main>
        </body>
        </html>"""
        self.assertEqual(self._rule_ids(bad_html), ["color-contrast", "target-size"])

        good_html = """<!DOCTYPE html>
        <html lang="en">
        <head>
          <title>Border Target Size</title>
          <style>
            .bordered-ok { width: 20px; height: 20px; border: 2px solid #000000; }
            .border-box-fail-avoided { width: 24px; height: 24px; border: 2px solid #000000; box-sizing: border-box; }
          </style>
        </head>
        <body>
          <main>
            <button type="button" class="bordered-ok">OK</button>
            <button type="button" class="border-box-fail-avoided">OK</button>
          </main>
        </body>
        </html>"""
        self.assertEqual(self._rule_ids(good_html), [])

    def test_phase15_wcag_rules(self) -> None:
        from opena11y.rules import ALL_RULE_CHECKS, RULES_REGISTRY

        self.assertEqual(set(ALL_RULE_CHECKS), set(RULES_REGISTRY))
        self.assertGreaterEqual(len(RULES_REGISTRY), 92)

        bad_html = """<!DOCTYPE html>
        <html lang="en">
        <head><title>Phase 15 Rules</title></head>
        <body>
          <main>
            <input type="text" title="Full name">
            <table aria-label="Quarterly sales">
              <caption>Quarterly sales</caption>
              <tr><th scope="col">Quarter</th><th scope="col">Total</th></tr>
              <tr><td>Q1</td><td>100</td></tr>
            </table>
            <table role="presentation" summary="Layout grid">
              <tr><th>Header in layout table</th><td headers="h1">Cell</td></tr>
            </table>
            <div role="directory"><div role="listitem">Docs</div></div>
            <label for="email">Email</label>
            <input id="email" type="email" aria-errormessage="email-err" aria-invalid="false">
            <span id="email-err">Invalid email</span>
            <button type="button" disabled tabindex="0">Submit</button>
            <div role="columnheader" aria-sort="up" aria-relevant="bogus">Col</div>
          </main>
        </body>
        </html>"""
        found = self._rule_ids(bad_html)
        self.assertEqual(found.count("label-title-only"), 1)
        self.assertEqual(found.count("table-duplicate-name"), 1)
        self.assertEqual(found.count("presentation-table-semantics"), 3)
        self.assertEqual(found.count("aria-deprecated-role"), 1)
        self.assertEqual(found.count("aria-errormessage-invalid"), 1)
        self.assertEqual(found.count("focusable-disabled"), 1)
        self.assertEqual(found.count("aria-valid-attr"), 2)

        good_html = """<!DOCTYPE html>
        <html lang="en">
        <head><title>Phase 15 Pass</title></head>
        <body>
          <main>
            <label for="full-name">Full name</label>
            <input id="full-name" type="text" title="Enter your legal name">
            <table aria-label="Sales summary">
              <caption>Quarterly sales breakdown</caption>
              <tr><th scope="col">Quarter</th><th scope="col">Total</th></tr>
              <tr><td>Q1</td><td>100</td></tr>
            </table>
            <table role="presentation">
              <tr><td>Left column</td><td>Right column</td></tr>
            </table>
            <div role="list"><div role="listitem">Docs</div></div>
            <label for="email">Email</label>
            <input id="email" type="email" aria-errormessage="email-err" aria-invalid="true">
            <span id="email-err">Invalid email</span>
            <button type="button" disabled>Submit</button>
            <button type="button" aria-disabled="true" tabindex="0">Save draft</button>
            <div role="table"><div role="row"><div role="columnheader" aria-sort="ascending" aria-relevant="additions text">Col</div></div></div>
          </main>
        </body>
        </html>"""
        self.assertEqual(self._rule_ids(good_html), [])

    def test_css_cascade_order_shorthand_override_and_transparent_inherit(self) -> None:
        html_doc = """<!DOCTYPE html>
        <html lang="en">
        <head>
          <title>Cascade Order</title>
          <style>
            .card { background-color: #111111; color: #ffffff; }
            .card.ghost { background-color: transparent; color: #bbbbbb; }
            .panel { background-color: #0f172a; color: #f8fafc; }
            .panel.light { background: #ffffff; color: inherit; }
            .btn { padding: 12px; padding-top: 10px; }
            .btn.compact { padding: 2px; width: 16px; height: 16px; }
            .flat-link { color: #1e293b; text-decoration: none; }
            .flat-link.restored { text-decoration-line: underline; }
          </style>
        </head>
        <body>
          <main style="color: #111111; background-color: #ffffff;">
            <div class="card ghost"><p>Transparent resets to parent white bg, #bbbbbb fails</p></div>
            <div class="panel light"><p>Background shorthand overrides background-color and inherits dark fg</p></div>
            <button type="button" class="btn compact">OK</button>
            <p>Read our <a href="/docs" class="flat-link restored">documentation</a> for details.</p>
          </main>
        </body>
        </html>"""
        issues = run_rules(parse_html(html_doc), "test.html", html_doc)
        self.assertEqual(
            [(i.rule_id, i.line) for i in issues],
            [
                ("color-contrast", 18),
                ("target-size", 20),
            ],
        )

    def test_phase15_part2_wcag_and_aria_rules(self) -> None:
        bad_html = """<!DOCTYPE html>
        <html lang="en">
        <head><title>Phase 15 Part 2</title></head>
        <body>
          <main>
            <button type="button" disabled aria-disabled="false">Save</button>
            <input type="checkbox" aria-label="Agree" checked aria-checked="false">
            <div hidden aria-hidden="false">Secret</div>
            <div role="tab" aria-checked="true">Tab 1</div>
            <span aria-pressed="true">Not a button</span>
            <canvas width="100" height="40"></canvas>
            <label for="country">Country</label>
            <select id="country">
              <option value="vn">Vietnam</option>
              <option value="empty"></option>
            </select>
            <table>
              <caption></caption>
              <tr><th scope="col">Col</th></tr>
              <tr><td>Val</td></tr>
            </table>
            <bdo dir="auto">12345</bdo>
          </main>
        </body>
        </html>"""
        found = self._rule_ids(bad_html)
        self.assertEqual(found.count("native-aria-conflict"), 3)
        self.assertEqual(found.count("aria-allowed-attr"), 2)
        self.assertEqual(found.count("canvas-alt"), 1)
        self.assertEqual(found.count("select-option-empty"), 1)
        self.assertEqual(found.count("table-caption-empty"), 1)
        self.assertEqual(found.count("bdo-dir"), 1)

        good_html = """<!DOCTYPE html>
        <html lang="en">
        <head><title>Phase 15 Part 2 Pass</title></head>
        <body>
          <main>
            <button type="button" disabled aria-disabled="true" aria-pressed="false">Save</button>
            <input type="checkbox" aria-label="Agree" checked aria-checked="true">
            <canvas width="100" height="40"><p>Sales chart for Q4</p></canvas>
            <canvas width="20" height="20" aria-hidden="true"></canvas>
            <label for="city">City</label>
            <select id="city">
              <option value="hcm">Ho Chi Minh City</option>
              <option value="hn" label="Hanoi"></option>
            </select>
            <input type="text" aria-label="Browser" list="browsers">
            <datalist id="browsers"><option value="Firefox"></option></datalist>
            <table>
              <caption>Monthly Revenue</caption>
              <tr><th scope="col">Month</th></tr>
              <tr><td>Jan</td></tr>
            </table>
            <bdo dir="rtl">12345</bdo>
          </main>
        </body>
        </html>"""
        self.assertEqual(self._rule_ids(good_html), [])

    def test_phase16_part1_wcag_and_aria_rules(self) -> None:
        from opena11y.rules import ALL_RULE_CHECKS, RULES_REGISTRY

        self.assertEqual(set(ALL_RULE_CHECKS), set(RULES_REGISTRY))
        self.assertGreaterEqual(len(RULES_REGISTRY), 96)

        bad_html = """<!DOCTYPE html>
        <html lang="en">
        <head>
          <title>Phase 16 Part 1</title>
          <meta name="description" content="Docs" aria-label="Ignored">
          <script role="application"></script>
        </head>
        <body>
          <main role="main">
            <label for="pw">Password</label>
            <input id="pw" type="password" onpaste="return false">
            <a href="#">Read more</a>
            <a href="javascript:void(0)">Trigger</a>
            <a onclick="openModal()">No href</a>
            <nav role="navigation"><a href="/home">Home</a></nav>
            <button type="button" aria-posinset="1">Save</button>
            <span aria-expanded="true">Not expandable</span>
          </main>
        </body>
        </html>"""
        found = self._rule_ids(bad_html)
        self.assertEqual(found.count("accessible-auth-paste"), 1)
        self.assertEqual(found.count("anchor-is-valid"), 3)
        self.assertEqual(found.count("no-redundant-role"), 2)
        self.assertEqual(found.count("aria-unsupported-elements"), 2)
        self.assertEqual(found.count("aria-allowed-attr"), 2)

        good_html = """<!DOCTYPE html>
        <html lang="en">
        <head>
          <title>Phase 16 Part 1 Pass</title>
          <meta name="description" content="Docs">
        </head>
        <body>
          <main>
            <label for="pw-ok">Password</label>
            <input id="pw-ok" type="password" autocomplete="current-password">
            <a href="#details">Jump to details</a>
            <a href="#" role="button">Custom trigger</a>
            <nav aria-label="Primary"><a href="/home">Home</a></nav>
            <button type="button" aria-expanded="false">Menu</button>
            <div role="list"><div role="listitem" aria-posinset="1" aria-setsize="2">Item</div></div>
            <section id="details"><p>Details</p></section>
          </main>
        </body>
        </html>"""
        self.assertEqual(self._rule_ids(good_html), [])

    def test_phase16_part2_wcag_and_aria_rules(self) -> None:
        from opena11y.rules import ALL_RULE_CHECKS, RULES_REGISTRY

        self.assertEqual(set(ALL_RULE_CHECKS), set(RULES_REGISTRY))
        self.assertGreaterEqual(len(RULES_REGISTRY), 100)

        bad_html = """<!DOCTYPE html>
        <html lang="en" dir="left">
        <head><title>Phase 16 Part 2</title></head>
        <body>
          <main>
            <p dir="">Empty dir</p>
            <button type="button" tabindex="abc">Bad tabindex</button>
            <div tabindex="">Empty tabindex</div>
            <label for="missing-id">Missing target</label>
            <label for="not-input">Non-labelable target</label>
            <div id="not-input">Panel</div>
            <div id="tree-wrap" role="tree" aria-label="Files">
              <div id="self-node" role="treeitem" aria-owns="tree-wrap self-node">Root</div>
            </div>
          </main>
        </body>
        </html>"""
        found = self._rule_ids(bad_html)
        self.assertEqual(found.count("html-dir-valid"), 2)
        self.assertEqual(found.count("tabindex-valid"), 2)
        self.assertEqual(found.count("label-for-exists"), 2)
        self.assertEqual(found.count("aria-owns-cycle"), 1)

        good_html = """<!DOCTYPE html>
        <html lang="en" dir="ltr">
        <head><title>Phase 16 Part 2 Pass</title></head>
        <body>
          <main>
            <p dir="auto">Mixed direction text</p>
            <button type="button" tabindex="0">Valid tabindex</button>
            <label for="user-name">Username</label>
            <input id="user-name" type="text">
            <div role="menu" aria-owns="menu-child-1"></div>
            <div id="menu-child-1" role="menuitem">Settings</div>
          </main>
        </body>
        </html>"""
        self.assertEqual(self._rule_ids(good_html), [])

    def test_phase17_wcag_and_aria_rules(self) -> None:
        from opena11y.rules import ALL_RULE_CHECKS, RULES_REGISTRY

        self.assertEqual(set(ALL_RULE_CHECKS), set(RULES_REGISTRY))
        self.assertGreaterEqual(len(RULES_REGISTRY), 104)

        bad_html = """<!DOCTYPE html>
        <html lang="en">
        <head><title>Phase 17 Rules</title></head>
        <body>
          <main>
            <div role="text">Read <a href="/docs">docs</a> now</div>
            <embed src="chart.swf" width="200" height="100">
            <div tabindex="0"></div>
            <span tabindex="0" role="group"></span>
            <label>Full Name
              <input type="text" name="first">
              <input type="text" name="last">
            </label>
            <div role="list">
              <div role="listitem" aria-posinset="0" aria-setsize="-2">Item</div>
            </div>
            <div role="grid" aria-colcount="abc">
              <div role="row"><div role="gridcell" aria-colindex="0">Cell</div></div>
            </div>
            <input type="hidden" name="csrf" aria-label="Token">
          </main>
        </body>
        </html>"""
        found = self._rule_ids(bad_html)
        self.assertEqual(found.count("aria-text"), 1)
        self.assertEqual(found.count("embed-alt"), 1)
        self.assertEqual(found.count("focusable-no-name"), 2)
        self.assertEqual(found.count("label-multiple-controls"), 1)
        self.assertEqual(found.count("aria-valid-attr"), 4)
        self.assertEqual(found.count("aria-unsupported-elements"), 1)

        good_html = """<!DOCTYPE html>
        <html lang="en">
        <head><title>Phase 17 Pass</title></head>
        <body>
          <main>
            <embed src="chart.swf" title="Quarterly sales chart">
            <embed src="spacer.swf" aria-hidden="true">
            <div tabindex="0" aria-label="Interactive canvas"></div>
            <div tabindex="0">Keyboard scrollable notes</div>
            <label>First Name <input type="text" name="first"></label>
            <label>Notes <input type="hidden" name="h"><textarea></textarea></label>
            <input type="checkbox" role="switch" aria-label="Dark mode">
            <input type="range" aria-label="Volume">
            <div role="list">
              <div role="listitem" aria-posinset="1" aria-setsize="-1">Dynamic total item</div>
            </div>
            <input type="hidden" name="csrf" value="abc">
          </main>
        </body>
        </html>"""
        self.assertEqual(self._rule_ids(good_html), [])

    def test_contrast_font_cascade_layered_bg_and_disabled_exemption(self) -> None:
        html_doc = """<!DOCTYPE html>
        <html lang="en">
        <head>
          <title>Contrast Cascade &amp; Disabled</title>
          <style>
            .hero { color: #ffffff; background: linear-gradient(rgba(0, 0, 0, 0.65), rgba(0, 0, 0, 0.65)), #ffffff; }
            .big { font-size: 24px; font-weight: 700; color: #888888; background: #ffffff; }
            .big.reset { font: 14px/1.4 sans-serif; }
          </style>
        </head>
        <body>
          <main>
            <div class="hero"><p>White text over dark scrim passes</p></div>
            <p class="big">Large bold #888888 passes AA (3.54 &gt;= 3.0)</p>
            <p class="big reset">Reset by font shorthand to 14px normal fails AA (3.54 &lt; 4.5)</p>
            <button type="button" disabled style="color: #cccccc; background-color: #ffffff;">Disabled button</button>
            <div role="button" tabindex="0" aria-disabled="true" style="color: #cccccc; background-color: #ffffff;">Aria disabled</div>
          </main>
        </body>
        </html>"""
        issues = run_rules(parse_html(html_doc), "test.html", html_doc)
        self.assertEqual([(i.rule_id, i.line) for i in issues], [("color-contrast", 15)])

    def test_phase18_wcag_rules_and_inert_semantic_precision(self) -> None:
        from opena11y.rules import ALL_RULE_CHECKS, RULES_REGISTRY

        self.assertEqual(set(ALL_RULE_CHECKS), set(RULES_REGISTRY))
        self.assertGreaterEqual(len(RULES_REGISTRY), 108)

        bad_html = """<!DOCTYPE html>
        <html lang="en">
        <head><title>Phase 18 Rules</title></head>
        <body>
          <main>
            <h1>Main Heading</h1>
            <div role="heading" aria-level="3">Skipped ARIA heading</div>
            <div role="heading" aria-level="3"></div>
            <p lang="en_US">Underscore part lang</p>
            <span lang="french">Invalid word lang</span>
            <fieldset>
              <label for="opt-a">Option A</label>
              <input id="opt-a" type="radio" name="opt">
              <legend>Options after input</legend>
            </fieldset>
            <figure>
              <img src="chart.png" alt="Quarterly growth">
              <figcaption></figcaption>
            </figure>
            <img src="map.png" alt="World regions" usemap="#missing-map">
            <img src="map2.png" alt="Solar system" usemap="planets">
            <img src="spacer.png" alt="   ">
            <section aria-label="Promo" role="region"><p>Redundant section role</p></section>
            <table>
              <tr><th scope="row" role="rowheader">Row</th><td>Value</td></tr>
            </table>
          </main>
        </body>
        </html>"""
        found = self._rule_ids(bad_html)
        self.assertEqual(found.count("heading-order"), 1)
        self.assertEqual(found.count("heading-empty"), 1)
        self.assertEqual(found.count("valid-lang"), 2)
        self.assertEqual(found.count("fieldset-legend-first"), 1)
        self.assertEqual(found.count("figcaption-empty"), 1)
        self.assertEqual(found.count("usemap-exists"), 2)
        self.assertEqual(found.count("img-alt-placeholder"), 1)
        self.assertEqual(found.count("no-redundant-role"), 2)

        good_html = """<!DOCTYPE html>
        <html lang="en">
        <head><title>Phase 18 Pass</title></head>
        <body>
          <main>
            <h1>Main Heading</h1>
            <div role="heading" aria-level="2">Sequential ARIA heading</div>
            <p lang="fr-CA">Bonjour</p>
            <span lang="">Unknown part language</span>
            <fieldset>
              <legend>Options first</legend>
              <label for="opt-b">Option B</label>
              <input id="opt-b" type="radio" name="opt">
            </fieldset>
            <figure>
              <img src="chart.png" alt="Quarterly growth">
              <figcaption>Q1-Q4 growth trend</figcaption>
            </figure>
            <img src="planets.png" alt="Solar system" usemap="#planets">
            <map name="planets">
              <area shape="circle" coords="10,10,5" href="/mars" alt="Mars">
            </map>
            <table>
              <tr><th scope="row" role="columnheader">Overridden row header</th><td>Value</td></tr>
            </table>
            <div inert>
              <a href="/hidden"></a>
              <input type="text">
              <div tabindex="0"></div>
            </div>
          </main>
        </body>
        </html>"""
        self.assertEqual(self._rule_ids(good_html), [])

    def test_accessible_text_skips_aria_hidden_and_aria12_validation(self) -> None:
        bad_html = """<!DOCTYPE html>
        <html lang="en">
        <head><title>ARIA 1.2 &amp; Hidden Name</title></head>
        <body>
          <main>
            <button type="button"><span aria-hidden="true">×</span></button>
            <a href="/next"><svg aria-hidden="true"><title>Arrow</title></svg></a>
            <h2><span hidden>Invisible</span></h2>
            <div role="separator" tabindex="0"></div>
            <div role="button" aria-readonly="true">Readonly button</div>
            <p aria-activedescendant="opt1">Paragraph</p>
            <div id="opt1">Option 1</div>
            <div role="grid"><div role="row"><span>Not a cell</span></div></div>
            <div role="rowgroup"><div>Not a row</div></div>
            <div role="feed"><div>Not an article</div></div>
          </main>
        </body>
        </html>"""
        found = self._rule_ids(bad_html)
        self.assertEqual(found.count("button-name"), 1)
        self.assertEqual(found.count("link-name"), 1)
        self.assertEqual(found.count("heading-empty"), 1)
        self.assertEqual(found.count("aria-required-attr"), 1)
        self.assertEqual(found.count("aria-allowed-attr"), 2)
        self.assertEqual(found.count("aria-required-parent"), 1)
        self.assertEqual(found.count("aria-required-children"), 3)

        good_html = """<!DOCTYPE html>
        <html lang="en">
        <head><title>ARIA 1.2 Pass</title></head>
        <body>
          <main>
            <button type="button" aria-label="Close"><span aria-hidden="true">×</span> Close</button>
            <div role="separator" tabindex="0" aria-valuenow="50" aria-label="Pane divider"></div>
            <div role="separator"></div>
            <input type="text" aria-label="Code" aria-readonly="true">
            <div role="listbox" aria-label="Choices" aria-activedescendant="c1" tabindex="0">
              <div id="c1" role="option" aria-selected="true">Choice 1</div>
            </div>
            <div role="grid">
              <div role="rowgroup">
                <div role="row"><div role="gridcell" aria-colindextext="Column A">Value</div></div>
              </div>
            </div>
            <div role="feed"><article>Story 1</article></div>
          </main>
        </body>
        </html>"""
        self.assertEqual(self._rule_ids(good_html), [])

    def test_phase19_wcag_rules(self) -> None:
        from opena11y.rules import ALL_RULE_CHECKS, RULES_REGISTRY

        self.assertEqual(set(ALL_RULE_CHECKS), set(RULES_REGISTRY))
        self.assertGreaterEqual(len(RULES_REGISTRY), 112)

        bad_html = """<!DOCTYPE html>
        <html lang="en">
        <head>
          <title>Phase 19 Rules</title>
          <style>
            @media screen and (orientation: portrait) {
              body { display: none; }
            }
            @media (orientation: landscape) {
              #app { transform: rotate(90deg); }
            }
          </style>
        </head>
        <body>
          <main id="app">
            <frame src="nav.html">
            <div role="img" aria-label="Sales chart"><a href="/csv">Download CSV</a></div>
            <div role="progressbar" aria-valuenow="40" aria-label="Upload"><button type="button">Cancel</button></div>
            <div role="grid" aria-label="Files">
              <div role="row" aria-expanded="true"><div role="gridcell">Folder</div></div>
            </div>
            <div role="listbox" aria-label="Tags">
              <div role="option" aria-checked="true" aria-selected="true">Alpha</div>
            </div>
          </main>
        </body>
        </html>"""
        found = self._rule_ids(bad_html)
        self.assertEqual(found.count("frame-title"), 1)
        self.assertEqual(found.count("css-orientation-lock"), 2)
        self.assertEqual(found.count("role-img-focusable"), 2)
        self.assertEqual(found.count("aria-conditional-attr"), 2)

        good_html = """<!DOCTYPE html>
        <html lang="en">
        <head>
          <title>Phase 19 Pass</title>
          <style>
            @media (orientation: landscape) {
              .grid { color: #111111; }
            }
          </style>
        </head>
        <body>
          <main>
            <frame src="nav.html" title="Navigation frame">
            <div role="img" aria-label="Sales chart"><span>Q1: $10k</span></div>
            <div role="treegrid" aria-label="Tree">
              <div role="row" aria-expanded="true"><div role="gridcell">Folder</div></div>
            </div>
            <div role="listbox" aria-label="Tags">
              <div role="option" aria-selected="true">Alpha</div>
            </div>
          </main>
        </body>
        </html>"""
        self.assertEqual(self._rule_ids(good_html), [])

    def test_background_image_gradient_compositing_in_rules(self) -> None:
        html_doc = """<!DOCTYPE html>
        <html lang="en">
        <head>
          <title>Background Image Gradients</title>
          <style>
            .scrim-ok {
              color: #ffffff;
              background-color: #ffffff;
              background-image: linear-gradient(rgba(0, 0, 0, 0.7), rgba(0, 0, 0, 0.7));
            }
            .scrim-reversed-ok {
              color: #ffffff;
              background-image: linear-gradient(rgba(0, 0, 0, 0.7), rgba(0, 0, 0, 0.7));
              background-color: #ffffff;
            }
            .grad-bad {
              color: #9ca3af;
              background-image: linear-gradient(#e5e7eb, #f3f4f6);
            }
            .shorthand-reset-bad {
              color: #ffffff;
              background-image: linear-gradient(#111827, #1f2937);
              background: #ffffff;
            }
            .btn-grad {
              background-image: linear-gradient(#0f172a, #1e293b);
              color: #ffffff;
            }
            .btn-grad:focus-visible {
              outline: 2px solid #38bdf8;
            }
          </style>
        </head>
        <body>
          <main>
            <p class="scrim-ok">White over dark scrim passes</p>
            <p class="scrim-reversed-ok">Reversed declaration order also passes</p>
            <p class="grad-bad">Light gray on light gradient fails</p>
            <p class="shorthand-reset-bad">Shorthand background resets gradient to white</p>
            <button type="button" class="btn-grad">Action</button>
          </main>
        </body>
        </html>"""
        issues = run_rules(parse_html(html_doc), "test.html", html_doc)
        self.assertEqual([(i.rule_id, i.line) for i in issues], [("color-contrast", 38), ("color-contrast", 39)])


if __name__ == "__main__":
    unittest.main()
