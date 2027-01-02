"""Tests for JSX, TSX, and Vue template accessibility scanning."""

from __future__ import annotations

import io
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

from opena11y.cli import main
from opena11y.scanner import scan_file, scan_path


class TemplateAdapterTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp_dir = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp_dir.name)

    def tearDown(self) -> None:
        self.tmp_dir.cleanup()

    def test_tsx_component_catches_issues_with_exact_lines(self) -> None:
        tsx = self.root / "Card.tsx"
        tsx.write_text(
            "import React, { useState } from 'react';\n"
            "\n"
            "export function Card() {\n"
            "  const [name, setName] = useState<string>('');\n"
            "  return (\n"
            "    <div className=\"card\">\n"
            "      <img src=\"/pic.png\" />\n"
            "      <button onClick={() => setName('hi')} />\n"
            "      <p style={{ color: '#aaaaaa', backgroundColor: '#ffffff' }}>Muted</p>\n"
            "    </div>\n"
            "  );\n"
            "}\n",
            encoding="utf-8",
        )
        report = scan_file(tsx)
        rule_lines = [(i.rule_id, i.line) for i in report.issues]
        self.assertEqual(
            rule_lines,
            [
                ("img-alt", 7),
                ("button-name", 8),
                ("color-contrast", 9),
            ],
        )

    def test_accessible_jsx_component_passes(self) -> None:
        jsx = self.root / "AccessibleForm.jsx"
        jsx.write_text(
            "export function AccessibleForm({ title, label, imgAlt }) {\n"
            "  return (\n"
            "    <form className=\"form\">\n"
            "      <img src=\"/logo.png\" alt={imgAlt} />\n"
            "      <label htmlFor=\"email\">Email</label>\n"
            "      <input id=\"email\" type=\"email\" />\n"
            "      <button type=\"submit\">{label}</button>\n"
            "      <a href=\"/docs\">{title}</a>\n"
            "    </form>\n"
            "  );\n"
            "}\n",
            encoding="utf-8",
        )
        report = scan_file(jsx)
        self.assertEqual(report.issues, [])
        self.assertEqual(report.score, 100)

    def test_vue_sfc_template_extraction_and_bindings(self) -> None:
        vue_bad = self.root / "Widget.vue"
        vue_bad.write_text(
            "<script setup lang=\"ts\">\n"
            "const msg = 'Hello';\n"
            "</script>\n"
            "\n"
            "<template>\n"
            "  <section>\n"
            "    <img src=\"/a.png\" :alt=\"msg\" />\n"
            "    <button>{{ msg }}</button>\n"
            "    <iframe src=\"https://example.com\"></iframe>\n"
            "  </section>\n"
            "</template>\n",
            encoding="utf-8",
        )
        report = scan_file(vue_bad)
        self.assertEqual([(i.rule_id, i.line) for i in report.issues], [("iframe-title", 9)])

    def test_directory_scan_with_templates_flag(self) -> None:
        (self.root / "page.html").write_text(
            "<html lang='en'><head><title>Home</title></head><body><main>Ok</main></body></html>",
            encoding="utf-8",
        )
        (self.root / "Hero.tsx").write_text(
            "export const Hero = () => <img src='/hero.png' />;\n",
            encoding="utf-8",
        )

        # Without --templates, only .html is scanned
        html_only = scan_path(self.root)
        self.assertEqual(len(html_only.files), 1)

        # With --templates, both .html and .tsx are scanned
        buf = io.StringIO()
        with redirect_stdout(buf):
            code = main(["scan", str(self.root), "--templates", "--fail-on", "none"])
        self.assertEqual(code, 0)
        out = buf.getvalue()
        self.assertIn("2 file(s) scanned", out)
        self.assertIn("img-alt", out)

    def test_tsx_inline_style_target_size_and_focus(self) -> None:
        tsx = self.root / "IconBtn.tsx"
        tsx.write_text(
            "export function IconBtn() {\n"
            "  return <button style={{ width: 16, height: 16, outline: 0 }}>x</button>;\n"
            "}\n",
            encoding="utf-8",
        )
        report = scan_file(tsx)
        self.assertEqual(
            [i.rule_id for i in report.issues],
            ["focus-appearance", "target-size"],
        )

    def test_jsx_autocomplete_and_vue_role_bindings(self) -> None:
        tsx = self.root / "Signup.tsx"
        tsx.write_text(
            "export function Signup() {\n"
            "  return (\n"
            "    <form>\n"
            "      <label htmlFor=\"phone\">Phone</label>\n"
            "      <input id=\"phone\" type=\"tel\" autoComplete=\"phone\" />\n"
            "      <video autoPlay muted><track kind=\"captions\" src=\"/c.vtt\" srcLang=\"en\" /></video>\n"
            "    </form>\n"
            "  );\n"
            "}\n",
            encoding="utf-8",
        )
        tsx_report = scan_file(tsx)
        self.assertEqual([i.rule_id for i in tsx_report.issues], ["autocomplete-valid"])

        vue = self.root / "Badge.vue"
        vue.write_text(
            "<template>\n"
            "  <div :role=\"'widget'\">Bad role</div>\n"
            "</template>\n",
            encoding="utf-8",
        )
        vue_report = scan_file(vue)
        self.assertEqual([i.rule_id for i in vue_report.issues], ["aria-valid-role"])

    def test_jsx_and_vue_dynamic_aria_and_boolean_bindings(self) -> None:
        tsx = self.root / "Accordion.tsx"
        tsx.write_text(
            "export function Accordion({ isOpen, panelId, isMuted }) {\n"
            "  return (\n"
            "    <div>\n"
            "      <button type=\"button\" aria-expanded={isOpen} aria-controls={panelId}>Details</button>\n"
            "      <video autoPlay muted={false}></video>\n"
            "      <video autoPlay muted={true}><track kind=\"captions\" src=\"/c.vtt\" srcLang=\"en\" /></video>\n"
            "    </div>\n"
            "  );\n"
            "}\n",
            encoding="utf-8",
        )
        tsx_report = scan_file(tsx)
        self.assertEqual([(i.rule_id, i.line) for i in tsx_report.issues], [("media-autoplay", 5), ("media-captions", 5)])

        vue = self.root / "Switch.vue"
        vue.write_text(
            "<template>\n"
            "  <div>\n"
            "    <div role=\"switch\" :aria-checked=\"enabled\" aria-label=\"Alerts\">Alerts</div>\n"
            "    <button type=\"button\" :aria-expanded=\"open\">Toggle</button>\n"
            "    <video :autoplay=\"true\" :muted=\"false\"></video>\n"
            "  </div>\n"
            "</template>\n",
            encoding="utf-8",
        )
        vue_report = scan_file(vue)
        self.assertEqual([(i.rule_id, i.line) for i in vue_report.issues], [("media-autoplay", 5), ("media-captions", 5)])

    def test_jsx_and_vue_click_events_and_template_literals(self) -> None:
        tsx = self.root / "Events.tsx"
        tsx.write_text(
            "export function Events({ go }) {\n"
            "  return (\n"
            "    <div>\n"
            "      <div onClick={go}>Clickable div</div>\n"
            "      <div role=\"button\" tabIndex={0} onClick={go}>Accessible div</div>\n"
            "      <img src=\"/hero.png\" alt={`Hero image`} />\n"
            "      <button type=\"button\" disabled={true}>Disabled</button>\n"
            "    </div>\n"
            "  );\n"
            "}\n",
            encoding="utf-8",
        )
        tsx_report = scan_file(tsx)
        self.assertEqual([(i.rule_id, i.line) for i in tsx_report.issues], [("clickable-non-interactive", 4)])

        vue = self.root / "ClickCard.vue"
        vue.write_text(
            "<template>\n"
            "  <div>\n"
            "    <span @click.stop=\"openModal\">Open</span>\n"
            "    <button type=\"button\" :disabled=\"true\">Disabled</button>\n"
            "  </div>\n"
            "</template>\n",
            encoding="utf-8",
        )
        vue_report = scan_file(vue)
        self.assertEqual([(i.rule_id, i.line) for i in vue_report.issues], [("clickable-non-interactive", 3)])

    def test_jsx_template_literal_gt_opacity_and_vue_style_binding(self) -> None:
        tsx = self.root / "TemplateProps.tsx"
        tsx.write_text(
            "export function TemplateProps({ ok }) {\n"
            "  return (\n"
            "    <div>\n"
            "      <button type=\"button\" title={`1 > 0 ? ${ok}`}>\n"
            "        <span style={{ opacity: 0.25, color: '#000000', backgroundColor: '#ffffff' }}>Faded</span>\n"
            "      </button>\n"
            "      <img src=\"/a.png\" isMap alt=\"Map\" />\n"
            "    </div>\n"
            "  );\n"
            "}\n",
            encoding="utf-8",
        )
        tsx_report = scan_file(tsx)
        self.assertEqual(
            [(i.rule_id, i.line) for i in tsx_report.issues],
            [("color-contrast", 5), ("server-image-map", 7)],
        )

        vue = self.root / "StyledCard.vue"
        vue.write_text(
            "<template>\n"
            "  <div>\n"
            "    <p :style=\"{ color: '#aaaaaa', backgroundColor: '#ffffff' }\">Low contrast</p>\n"
            "    <button type=\"button\" :style=\"{ width: '16px', height: '16px' }\">x</button>\n"
            "  </div>\n"
            "</template>\n",
            encoding="utf-8",
        )
        vue_report = scan_file(vue)
        self.assertEqual(
            [(i.rule_id, i.line) for i in vue_report.issues],
            [("color-contrast", 3), ("target-size", 4)],
        )

    def test_svelte_component_extraction_styles_and_directives(self) -> None:
        svelte_bad = self.root / "Widget.svelte"
        svelte_bad.write_text(
            "<script lang=\"ts\">\n"
            "  export let alt: string = 'Banner';\n"
            "  const items: Array<string> = ['a', 'b'];\n"
            "  function open() {}\n"
            "</script>\n"
            "\n"
            "<div on:click|preventDefault={open}>Open modal</div>\n"
            "{#if items.length > 0}\n"
            "  <img src=\"/banner.png\" {alt} />\n"
            "  <p class=\"dim\">Low contrast text</p>\n"
            "{/if}\n"
            "<button type=\"button\" role=\"tab\" aria-selected={true}>Tab</button>\n"
            "\n"
            "<style>\n"
            "  .dim { color: #bbbbbb; background-color: #ffffff; }\n"
            "</style>\n",
            encoding="utf-8",
        )
        bad_report = scan_file(svelte_bad)
        self.assertEqual(
            [(i.rule_id, i.line) for i in bad_report.issues],
            [
                ("clickable-non-interactive", 7),
                ("color-contrast", 10),
            ],
        )

        svelte_good = self.root / "GoodCard.svelte"
        svelte_good.write_text(
            "<script>\n"
            "  let label = 'Save';\n"
            "</script>\n"
            "<button type=\"button\" on:click={() => {}}>{label}</button>\n"
            "<style>\n"
            "  button { color: #ffffff; background-color: #0f172a; }\n"
            "</style>\n",
            encoding="utf-8",
        )
        good_report = scan_file(svelte_good)
        self.assertEqual(good_report.issues, [])

    def test_svelte_style_directives_and_astro_components(self) -> None:
        svelte_styled = self.root / "StyleDirectives.svelte"
        svelte_styled.write_text(
            "<p style:color=\"#aaaaaa\" style:background-color=\"#ffffff\">Low contrast</p>\n"
            "<button type=\"button\" style=\"width: 16px\" style:height=\"16px\">x</button>\n"
            "<p style:color=\"#111111\" style:background-color=\"#ffffff\">Readable</p>\n",
            encoding="utf-8",
        )
        svelte_report = scan_file(svelte_styled)
        self.assertEqual(
            [(i.rule_id, i.line) for i in svelte_report.issues],
            [("color-contrast", 1), ("target-size", 2)],
        )

        astro_bad = self.root / "Layout.astro"
        astro_bad.write_text(
            "---\n"
            "const { title = 'Community', bodyHtml } = Astro.props;\n"
            "---\n"
            "<html lang=\"en\">\n"
            "<head><title>{title}</title></head>\n"
            "<body>\n"
            "  <main>\n"
            "    <img src=\"/hero.png\" />\n"
            "    <p class:list={['lead', { active: true }]} class=\"muted\">Muted text</p>\n"
            "    <button type=\"button\" set:text={title}></button>\n"
            "  </main>\n"
            "</body>\n"
            "</html>\n"
            "<style is:global>\n"
            "  .muted { color: #bbbbbb; background-color: #ffffff; }\n"
            "</style>\n",
            encoding="utf-8",
        )
        astro_report = scan_file(astro_bad)
        self.assertEqual(
            [(i.rule_id, i.line) for i in astro_report.issues],
            [("img-alt", 8), ("color-contrast", 9)],
        )

        astro_good = self.root / "Card.astro"
        astro_good.write_text(
            "---\n"
            "const altText = 'Workshop';\n"
            "---\n"
            "<article>\n"
            "  <img src=\"/w.png\" alt={altText} />\n"
            "  <button type=\"button\" client:load>Register</button>\n"
            "</article>\n",
            encoding="utf-8",
        )
        self.assertEqual(scan_file(astro_good).issues, [])

    def test_html_injection_directives_and_jsx_spacing_styles(self) -> None:
        tsx = self.root / "HtmlContent.tsx"
        tsx.write_text(
            "export function HtmlContent({ markup }: { markup: string }) {\n"
            "  return (\n"
            "    <div>\n"
            "      <h1 dangerouslySetInnerHTML={{ __html: markup }}></h1>\n"
            "      <p style={{ lineHeight: '1.2 !important' }}>Locked</p>\n"
            "    </div>\n"
            "  );\n"
            "}\n",
            encoding="utf-8",
        )
        tsx_report = scan_file(tsx)
        self.assertEqual([(i.rule_id, i.line) for i in tsx_report.issues], [("avoid-inline-spacing", 5)])

        vue = self.root / "HtmlContent.vue"
        vue.write_text(
            "<template>\n"
            "  <div>\n"
            "    <h1 v-text=\"title\"></h1>\n"
            "    <button type=\"button\" v-html=\"icon\"></button>\n"
            "  </div>\n"
            "</template>\n",
            encoding="utf-8",
        )
        self.assertEqual(scan_file(vue).issues, [])

        svelte = self.root / "HtmlContent.svelte"
        svelte.write_text(
            "<script>export let headingHtml = '';</script>\n"
            "<h1>{@html headingHtml}</h1>\n",
            encoding="utf-8",
        )
        self.assertEqual(scan_file(svelte).issues, [])

    def test_jsx_fragments_and_display_visibility_padding_styles(self) -> None:
        tsx = self.root / "FragmentAndStyles.tsx"
        tsx.write_text(
            "export function Card() {\n"
            "  return (\n"
            "    <>\n"
            "      Plain fragment text\n"
            "      <button type=\"button\" style={{ width: 16, height: 16, paddingTop: 6, paddingBottom: 6, paddingLeft: 6, paddingRight: 6 }}>+</button>\n"
            "      <p style={{ display: 'none', color: '#cccccc', backgroundColor: '#ffffff' }}>Hidden via display</p>\n"
            "      <p style={{ visibility: 'hidden', color: '#cccccc', backgroundColor: '#ffffff' }}>Hidden via visibility</p>\n"
            "      <button type=\"button\" style={{ width: 16, height: 16, paddingTop: 2 }}></button>\n"
            "    </>\n"
            "  );\n"
            "}\n",
            encoding="utf-8",
        )
        report = scan_file(tsx)
        self.assertEqual(
            [(i.rule_id, i.line) for i in report.issues],
            [("button-name", 8), ("target-size", 8)],
        )

    def test_vue_style_blocks_and_jsx_logical_styles(self) -> None:
        vue = self.root / "StyledCard.vue"
        vue.write_text(
            "<template>\n"
            "  <div class=\"card\">\n"
            "    <p class=\"muted\">Low contrast in Vue SFC style</p>\n"
            "    <button type=\"button\" class=\"tiny\">X</button>\n"
            "  </div>\n"
            "</template>\n"
            "<script setup lang=\"ts\">\n"
            "const note = 'ok';\n"
            "</script>\n"
            "<style scoped>\n"
            "  .card { background-color: #ffffff; }\n"
            "  .muted { color: #aaaaaa; }\n"
            "  .tiny { inline-size: 16px; block-size: 16px; }\n"
            "</style>\n",
            encoding="utf-8",
        )
        vue_report = scan_file(vue)
        self.assertEqual(
            [(i.rule_id, i.line) for i in vue_report.issues],
            [("color-contrast", 3), ("target-size", 4)],
        )

        tsx = self.root / "LogicalBox.tsx"
        tsx.write_text(
            "export function LogicalBox() {\n"
            "  return (\n"
            "    <div>\n"
            "      <button type=\"button\" style={{ inlineSize: 16, blockSize: 16, paddingInline: 6, paddingBlock: 6 }}>OK</button>\n"
            "      <button type=\"button\" style={{ inlineSize: 16, blockSize: 16 }}>Tiny</button>\n"
            "    </div>\n"
            "  );\n"
            "}\n",
            encoding="utf-8",
        )
        tsx_report = scan_file(tsx)
        self.assertEqual([(i.rule_id, i.line) for i in tsx_report.issues], [("target-size", 5)])

    def test_template_autofocus_boolean_backtick_styles_and_non_css_styles(self) -> None:
        tsx = self.root / "AutoFocusAndTemplateStyle.tsx"
        tsx.write_text(
            "export function FormPanel() {\n"
            "  return (\n"
            "    <div>\n"
            "      <label htmlFor=\"name\">Name</label>\n"
            "      <input id=\"name\" type=\"text\" autoFocus={false} />\n"
            "      <input aria-label=\"Quick filter\" type=\"search\" autoFocus={true} />\n"
            "      <p style={{ color: `#aaaaaa`, backgroundColor: `#ffffff` }}>Low contrast literal</p>\n"
            "    </div>\n"
            "  );\n"
            "}\n",
            encoding="utf-8",
        )
        tsx_report = scan_file(tsx)
        self.assertEqual(
            [(i.rule_id, i.line) for i in tsx_report.issues],
            [("no-autofocus", 6), ("color-contrast", 7)],
        )

        svelte = self.root / "ScssComponent.svelte"
        svelte.write_text(
            "<style lang=\"scss\">\n"
            "  $muted: #aaaaaa;\n"
            "  .note { color: $muted; }\n"
            "</style>\n"
            "<button type=\"button\" autofocus={false}>Save</button>\n"
            "<button type=\"button\" autofocus={true}>Confirm</button>\n",
            encoding="utf-8",
        )
        svelte_report = scan_file(svelte)
        self.assertEqual([(i.rule_id, i.line) for i in svelte_report.issues], [("no-autofocus", 6)])

    def test_template_paste_handlers_and_jsx_font_shorthand(self) -> None:
        tsx = self.root / "LoginForm.tsx"
        tsx.write_text(
            "export function LoginForm() {\n"
            "  return (\n"
            "    <form>\n"
            "      <label htmlFor=\"pw\">Password</label>\n"
            "      <input id=\"pw\" type=\"password\" onPaste={(e) => e.preventDefault()} />\n"
            "      <p style={{ font: '700 18.67px sans-serif', color: '#767676', backgroundColor: '#ffffff' }}>Large bold gray text</p>\n"
            "    </form>\n"
            "  );\n"
            "}\n",
            encoding="utf-8",
        )
        tsx_report = scan_file(tsx)
        self.assertEqual([(i.rule_id, i.line) for i in tsx_report.issues], [("accessible-auth-paste", 5)])

        vue = self.root / "OtpInput.vue"
        vue.write_text(
            "<template>\n"
            "  <div>\n"
            "    <label for=\"otp\">Code</label>\n"
            "    <input id=\"otp\" type=\"text\" @paste.prevent=\"blockPaste\" />\n"
            "  </div>\n"
            "</template>\n",
            encoding="utf-8",
        )
        vue_report = scan_file(vue)
        self.assertEqual([(i.rule_id, i.line) for i in vue_report.issues], [("accessible-auth-paste", 4)])

        svelte = self.root / "PinInput.svelte"
        svelte.write_text(
            "<label for=\"pin\">PIN</label>\n"
            "<input id=\"pin\" type=\"password\" on:paste|preventDefault={stopPaste} />\n",
            encoding="utf-8",
        )
        svelte_report = scan_file(svelte)
        self.assertEqual([(i.rule_id, i.line) for i in svelte_report.issues], [("accessible-auth-paste", 2)])

    def test_vue_and_svelte_value_and_dir_bindings(self) -> None:
        vue = self.root / "DirAndValue.vue"
        vue.write_text(
            "<template>\n"
            "  <div :dir=\"textDir\">\n"
            "    <bdo :dir=\"overrideDir\">12345</bdo>\n"
            "    <input type=\"button\" :value=\"submitLabel\" />\n"
            "  </div>\n"
            "</template>\n",
            encoding="utf-8",
        )
        self.assertEqual(scan_file(vue).issues, [])

        svelte = self.root / "DirAndValue.svelte"
        svelte.write_text(
            "<script>export let dir = 'rtl'; export let value = 'Go';</script>\n"
            "<bdo {dir}>12345</bdo>\n"
            "<input type=\"button\" {value} />\n",
            encoding="utf-8",
        )
        self.assertEqual(scan_file(svelte).issues, [])

    def test_inert_boolean_bindings_across_templates(self) -> None:
        tsx = self.root / "InertModal.tsx"
        tsx.write_text(
            "export function InertModal() {\n"
            "  return (\n"
            "    <div>\n"
            "      <section inert={true}><button type=\"button\"></button></section>\n"
            "      <section inert={false}><button type=\"button\"></button></section>\n"
            "    </div>\n"
            "  );\n"
            "}\n",
            encoding="utf-8",
        )
        tsx_report = scan_file(tsx)
        self.assertEqual([(i.rule_id, i.line) for i in tsx_report.issues], [("button-name", 5)])

        vue = self.root / "InertModal.vue"
        vue.write_text(
            "<template>\n"
            "  <div>\n"
            "    <div :inert=\"true\"><a href=\"/x\"></a></div>\n"
            "    <div :inert=\"false\"><a href=\"/y\"></a></div>\n"
            "  </div>\n"
            "</template>\n",
            encoding="utf-8",
        )
        vue_report = scan_file(vue)
        self.assertEqual([(i.rule_id, i.line) for i in vue_report.issues], [("link-name", 4)])

        svelte = self.root / "InertModal.svelte"
        svelte.write_text(
            "<div inert={true}><input type=\"text\" /></div>\n"
            "<div inert={false}><input type=\"text\" /></div>\n",
            encoding="utf-8",
        )
        svelte_report = scan_file(svelte)
        self.assertEqual([(i.rule_id, i.line) for i in svelte_report.issues], [("form-label", 2)])

    def test_numeric_aria_bindings_and_jsx_background_image_gradient(self) -> None:
        tsx = self.root / "NumericAriaAndGrad.tsx"
        tsx.write_text(
            "export function SliderAndBanner() {\n"
            "  return (\n"
            "    <main>\n"
            "      <h1>Title</h1>\n"
            "      <div role=\"heading\" aria-level={3}>Skipped</div>\n"
            "      <div role=\"slider\" aria-label=\"Vol\" aria-valuenow={150} aria-valuemin={0} aria-valuemax={100} />\n"
            "      <p style={{ color: '#9ca3af', backgroundImage: 'linear-gradient(#e5e7eb, #f3f4f6)' }}>Low</p>\n"
            "    </main>\n"
            "  );\n"
            "}\n",
            encoding="utf-8",
        )
        tsx_report = scan_file(tsx)
        self.assertEqual(
            [(i.rule_id, i.line) for i in tsx_report.issues],
            [("heading-order", 5), ("aria-numeric-range", 6), ("color-contrast", 7)],
        )

        vue = self.root / "NumericAria.vue"
        vue.write_text(
            "<template>\n"
            "  <main>\n"
            "    <div role=\"heading\" :aria-level=\"0\">Bad level</div>\n"
            "    <div role=\"slider\" aria-label=\"Gain\" :aria-valuenow=\"50\" :aria-valuemin=\"0\" :aria-valuemax=\"100\"></div>\n"
            "  </main>\n"
            "</template>\n",
            encoding="utf-8",
        )
        vue_report = scan_file(vue)
        self.assertEqual([(i.rule_id, i.line) for i in vue_report.issues], [("aria-level-valid", 3)])

        svelte = self.root / "NumericAria.svelte"
        svelte.write_text(
            "<main>\n"
            "  <div role=\"progressbar\" aria-label=\"Load\" aria-valuenow={120} aria-valuemin={0} aria-valuemax={100}></div>\n"
            "</main>\n",
            encoding="utf-8",
        )
        svelte_report = scan_file(svelte)
        self.assertEqual([(i.rule_id, i.line) for i in svelte_report.issues], [("aria-numeric-range", 2)])


if __name__ == "__main__":
    unittest.main()
