# OpenA11y

**Zero-dependency, offline-first WCAG accessibility auditor, reporter, and safe auto-fix advisor for communities, nonprofits, educators, and web developers.**

Many community websites, open-source docs, and educational portals miss basic accessibility requirements (missing `alt` text, unlabeled form inputs, skipped headings, disabled zoom, low contrast, missing ARIA attributes, or missing `lang` attributes). OpenA11y runs in milliseconds with Python's standard library—no headless browser required—to catch issues early, explain *why* they matter, and help fix them.

## Features
- **100 WCAG 2.1/2.2 Rules**:
  - Document & Navigation: `html-lang`, `html-lang-valid`, `html-xml-lang-mismatch`, `html-dir-valid`, `page-title`, `landmark-main`, `landmark-nesting`, `landmark-unique`, `region-name`, `list-structure`, `definition-list`, `heading-order`, `heading-empty`, `skip-link`, `meta-viewport-zoom`, `meta-refresh`, `no-marquee-blink`, `duplicate-id`, `accesskey-duplicate`, `tabindex-positive`, `tabindex-valid`, `no-autofocus`, `scrollable-region-focusable`, `bdo-dir`.
  - Media, Forms & Interaction: `img-alt`, `img-alt-placeholder`, `input-image-alt`, `area-alt`, `server-image-map`, `object-alt`, `svg-img-alt`, `role-img-alt`, `canvas-alt`, `image-redundant-alt`, `form-label`, `form-field-multiple-labels`, `label-empty`, `label-title-only`, `label-for-exists`, `fieldset-legend`, `optgroup-label`, `select-option-empty`, `autocomplete-valid`, `accessible-auth-paste`, `meter-progressbar-name`, `link-name`, `link-in-text-block`, `identical-links-same-purpose`, `anchor-is-valid`, `button-name`, `summary-name`, `details-summary`, `label-content-name-mismatch`, `nested-interactive`, `clickable-non-interactive`, `focusable-disabled`, `dialog-name`, `iframe-title`, `iframe-unique-name`, `media-captions`, `media-autoplay`, `track-srclang`, `table-headers`, `table-scope-attr`, `table-caption-empty`, `table-duplicate-name`, `empty-table-header`, `td-headers-attr`, `presentation-table-semantics`.
  - ARIA, Contrast & WCAG 2.2 CSS: `aria-valid-attr`, `aria-allowed-attr`, `aria-required-attr`, `aria-valid-role`, `aria-deprecated-role`, `no-redundant-role`, `aria-unsupported-elements`, `aria-reference-exists`, `aria-owns-cycle`, `aria-hidden-focus`, `aria-hidden-body`, `aria-command-name`, `aria-input-field-name`, `aria-prohibited-attr`, `aria-required-parent`, `aria-required-children`, `aria-treeitem-name`, `aria-tooltip-name`, `aria-roledescription`, `aria-braille-equivalent`, `aria-numeric-range`, `aria-activedescendant-has-tabindex`, `aria-modal-dialog`, `aria-level-valid`, `aria-errormessage-invalid`, `native-aria-conflict`, `presentation-role-conflict`, `avoid-inline-spacing`, `color-contrast`, `target-size`, `focus-appearance` (supports hex, `rgb()`/`rgba()`, `hsl()`/`hsla()`, `hwb()`, `lab()`, `lch()`, `oklab()`, `oklch()`, `color(srgb|srgb-linear|display-p3|a98-rgb|prophoto-rgb|rec2020|xyz)`, `light-dark()`, `color-mix()` across sRGB/polar/Lab/wide-gamut/XYZ spaces, CSS Color 5 relative color syntax `from <color>`, `currentcolor`, `inherit`/`transparent`, element `opacity`, all 148 CSS named colors, alpha compositing, `background` & `font` shorthands, low-variance gradient backgrounds, `calc()`/`min()`/`max()`/`clamp()` lengths with physical units and `%`/`rem`/`em` inheritance, CSS math inside color channels, border-inclusive `target-size`, logical sizing/padding (`inline-size`, `block-size`, `padding-inline`, `padding-block`), CSS custom properties `var(--token)` with fallbacks, `!important` cascade precedence, CSS Nesting (`&`, `@container`, `@scope`, nested `@media`), attribute operators, `:not()`/`:is()`/`:where()`/`:has()` & child/type pseudo-classes including `:nth-last-of-type()`, descendant/child/sibling (`+`, `~`)/multi-class selectors, `@media (prefers-color-scheme: light|dark)` / `@keyframes` scoping, `display: none` / `visibility: hidden` awareness, inline styles, `<style>` `@import` expansion, and local `<link rel="stylesheet">` / `@import` files including unquoted `url(...)`).
- **Watch Mode**: Re-scan HTML, templates, and CSS files automatically during local development with `--watch`.
- **Actionable Reports**: Output in `text`, `json`, `md` (Markdown), `csv` (RFC 4180 CSV), `sarif` (SARIF v2.1.0 with criterion-specific WCAG `helpUri` and `fixable` metadata for GitHub Code Scanning), `github` (GitHub Actions workflow annotations), `junit` (JUnit XML for GitLab/Jenkins/CircleCI), or self-contained `html` (with severity, rule, "Fixable only" and "Hide passing" toggles, `[AUTO-FIX]` badges, `/` search shortcut, empty-filter status, keyboard-scrollable snippets, and reset filters) with `--output`.
- **Framework Template Support**: Scan `.jsx`, `.tsx`, `.vue`, `.svelte`, and `.astro` components directly or across directories via `--templates` (including JSX fragments `<>...</>`, `onClick`/`@click`/`on:click` and paste-blocking `onPaste`/`@paste.prevent`/`on:paste|preventDefault` normalization, `dangerouslySetInnerHTML`/`v-text`/`v-html`/`{@html}` content detection, Vue/Svelte/Astro `<style>` block preservation with preprocessor skipping, Svelte `style:*` directives, Astro frontmatter/`class:list`/`set:text` handling, static/backtick template literals, and JSX/Vue `style` object bindings including `font`, `display`, `visibility`, and physical/logical sizing & padding).
- **Project Configuration & Baselines**: Scaffold starter `.opena11y.json` and `.opena11yignore` with `opena11y init`, customize rules, `--min-score`, `--min-severity` (`minSeverity` in config), thresholds, and exclusions, or adopt incrementally via `--baseline baseline.json` to gate only on newly introduced issues.
- **Safe Auto-Fix & Diff Previews**: Preview (`--dry-run`, `--diff`, `--format json`, `--format html -o diff.html`), filter by `--rule`/`--disable-rule`/`--ignore`, review step-by-step (`--interactive`), or apply (`--apply`) non-destructive fixes (`html-lang` with `xml:lang` inference, `html-lang-valid` underscore normalization, `img-alt`, `meta-viewport-zoom`, `table-headers` `scope="column"`/`"columns"`/`"rows"`, `media-autoplay` `<video autoplay>` muting, `aria-hidden-body` removal, `avoid-inline-spacing` `!important` removal, `tabindex-positive` normalization to `tabindex="0"`, `aria-deprecated-role` `directory` -> `list`, `focusable-disabled` `tabindex` removal, and `no-redundant-role` removal) while honoring `.opena11y.json` and `.opena11yignore`.
- **CI-Ready**: Pre-commit hook (`.pre-commit-hooks.yaml`), GitHub Actions workflow template (`examples/ci/opena11y-workflow.yml`), and configurable `--fail-on` / `--min-score` / `--baseline` gates.

## Quick Start
```bash
# Scan a directory or HTML file
python -m opena11y scan examples/

# Initialize .opena11y.json and .opena11yignore in a project
python -m opena11y init --templates

# Watch a project directory for HTML, template, and CSS changes
python -m opena11y scan src/ --templates --watch

# Include JSX, TSX, Vue, Svelte, and Astro templates and write a visual HTML report
python -m opena11y scan src/ --templates --format html --output a11y-report.html

# Generate SARIF v2.1.0, GitHub Actions annotations, JUnit XML, or CSV for CI/spreadsheets
python -m opena11y scan . --format sarif --output opena11y.sarif
python -m opena11y scan . --format github
python -m opena11y scan . --format junit --output opena11y-junit.xml
python -m opena11y scan . --format csv --output opena11y.csv --min-score 80

# Focus on specific rule(s) or filter the rule catalog
python -m opena11y scan examples/ --rule color-contrast --rule target-size
python -m opena11y rules --rule color-contrast
python -m opena11y rules --severity critical --wcag 1.1.1

# Preview safe auto-fixes (text, unified diff, or accessible HTML diff)
python -m opena11y fix examples/bad_page.html --dry-run
python -m opena11y fix examples/bad_page.html --diff
python -m opena11y fix examples/bad_page.html --format json
python -m opena11y fix examples/bad_page.html --format html --output fix-preview.html
python -m opena11y fix examples/bad_page.html --interactive

# List all supported WCAG rules (text, JSON, or Markdown table)
python -m opena11y rules
python -m opena11y rules --fixable --format md

# Check WCAG contrast ratio between any CSS colors (AA or AAA)
python -m opena11y contrast "oklch(0.65 0.15 250)" "#ffffff" --check
python -m opena11y contrast "oklch(from #1d4ed8 calc(l * 0.7) c h)" "#ffffff" --aaa --check

# Compare against a baseline JSON report or triage by minimum severity
python -m opena11y scan src/ --format json -o .opena11y-baseline.json
python -m opena11y scan src/ --baseline .opena11y-baseline.json --fail-on serious
python -m opena11y scan src/ --min-severity serious
```

## Configuration (`.opena11y.json`)
```json
{
  "rules": {
    "skip-link": "off"
  },
  "ignore": ["dist/**", "vendor/**"],
  "failOn": "serious",
  "minScore": 80,
  "defaultLang": "en",
  "includeTemplates": true
}
```

## Running Tests
```bash
python -m unittest discover -s tests -v
```
