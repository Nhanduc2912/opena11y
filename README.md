# OpenA11y

**Zero-dependency, offline-first WCAG accessibility auditor, reporter, and safe auto-fix advisor for communities, nonprofits, educators, and web developers.**

Many community websites, open-source docs, and educational portals miss basic accessibility requirements (missing `alt` text, unlabeled form inputs, skipped headings, disabled zoom, low contrast, missing ARIA attributes, or missing `lang` attributes). OpenA11y runs in milliseconds with Python's standard library—no headless browser required—to catch issues early, explain *why* they matter, and help fix them.

## Features
- **46 WCAG 2.1/2.2 Rules**:
  - Document & Navigation: `html-lang`, `html-lang-valid`, `page-title`, `landmark-main`, `landmark-nesting`, `landmark-unique`, `list-structure`, `definition-list`, `heading-order`, `heading-empty`, `skip-link`, `meta-viewport-zoom`, `meta-refresh`, `no-marquee-blink`, `duplicate-id`, `accesskey-duplicate`, `tabindex-positive`.
  - Media, Forms & Interaction: `img-alt`, `input-image-alt`, `area-alt`, `server-image-map`, `object-alt`, `svg-img-alt`, `role-img-alt`, `form-label`, `autocomplete-valid`, `meter-progressbar-name`, `link-name`, `button-name`, `label-content-name-mismatch`, `nested-interactive`, `clickable-non-interactive`, `dialog-name`, `iframe-title`, `media-captions`, `media-autoplay`, `table-headers`, `td-headers-attr`.
  - ARIA, Contrast & WCAG 2.2 CSS: `aria-valid-attr`, `aria-required-attr`, `aria-valid-role`, `aria-reference-exists`, `aria-hidden-focus`, `color-contrast`, `target-size`, `focus-appearance` (supports hex, `rgb()`/`rgba()`, `hsl()`/`hsla()`, `hwb()`, `oklab()`, `oklch()`, `color-mix()` in `srgb`/`srgb-linear`/`oklab`, `currentcolor`, element `opacity`, all 148 CSS named colors, alpha compositing, `background` shorthand, `calc()` lengths with `rem`/`em` inheritance, CSS custom properties `var(--token)` with fallbacks, `!important` cascade precedence, attribute operators, `:not()`/`:is()`/`:where()` pseudo-classes, descendant/child/multi-class selectors, `@media (prefers-color-scheme: dark)` / `@keyframes` scoping, inline styles, `<style>` rules, and local `<link rel="stylesheet">` / `@import` files).
- **Watch Mode**: Re-scan HTML, templates, and CSS files automatically during local development with `--watch`.
- **Actionable Reports**: Output in `text`, `json`, `md` (Markdown), `sarif` (SARIF v2.1.0 for GitHub Code Scanning), `github` (GitHub Actions workflow annotations), `junit` (JUnit XML for GitLab/Jenkins/CircleCI), or self-contained `html` (with severity, rule, search, and reset filters) with `--output`.
- **Framework Template Support**: Scan `.jsx`, `.tsx`, and `.vue` components directly or across directories via `--templates` (including `onClick`/`@click` event normalization, static template literals, and Vue `:style` object bindings).
- **Project Configuration**: Customize rules, thresholds, and exclusions using `.opena11y.json` and `.opena11yignore`.
- **Safe Auto-Fix & Diff Previews**: Preview (`--dry-run`, `--diff`, `--format json`, `--format html -o diff.html`), review step-by-step (`--interactive`), or apply (`--apply`) non-destructive fixes (`html-lang`, `html-lang-valid` underscore normalization, `img-alt`, `meta-viewport-zoom`, `table-headers` `scope="column"`) while honoring `.opena11y.json` and `.opena11yignore`.
- **CI-Ready**: Pre-commit hook (`.pre-commit-hooks.yaml`), GitHub Actions workflow template (`examples/ci/opena11y-workflow.yml`), and configurable `--fail-on` severity gates.

## Quick Start
```bash
# Scan a directory or HTML file
python -m opena11y scan examples/

# Watch a project directory for HTML, template, and CSS changes
python -m opena11y scan src/ --templates --watch

# Include JSX, TSX, and Vue templates and write a visual HTML report
python -m opena11y scan src/ --templates --format html --output a11y-report.html

# Generate SARIF v2.1.0, GitHub Actions annotations, or JUnit XML for CI
python -m opena11y scan . --format sarif --output opena11y.sarif
python -m opena11y scan . --format github
python -m opena11y scan . --format junit --output opena11y-junit.xml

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

# List all supported WCAG rules
python -m opena11y rules
```

## Configuration (`.opena11y.json`)
```json
{
  "rules": {
    "skip-link": "off"
  },
  "ignore": ["dist/**", "vendor/**"],
  "failOn": "serious",
  "defaultLang": "en",
  "includeTemplates": true
}
```

## Running Tests
```bash
python -m unittest discover -s tests -v
```
