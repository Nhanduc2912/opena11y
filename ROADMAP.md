# OpenA11y Roadmap

## Phase 1: Core WCAG HTML Engine (Day 1 - Complete)
- [x] HTML DOM tree parser with line/column tracking
- [x] 10 foundational WCAG 2.1/2.2 rules
- [x] Directory scanner & 0-100 scoring system
- [x] Text, JSON, and Markdown reporters
- [x] Safe auto-fix engine (`--dry-run` / `--apply`)
- [x] CLI (`scan`, `fix`, `rules`) and unit/integration test suite

## Phase 2: Deeper WCAG 2.2 & Media/Table/ARIA Rules (Complete)
- [x] `iframe-title` (WCAG 4.1.2) and `media-captions` (`<video>` caption tracks)
- [x] `table-headers` (`<th>` presence and `scope` validation)
- [x] `aria-valid-attr` and `aria-required-attr` validation
- [x] `skip-link` detection for keyboard navigation & `tabindex-positive` checks
- [x] CSS inline/stylesheet color contrast ratio calculator (WCAG 1.4.3 AA)

## Phase 3: Ecosystem & Community Integrations (Complete)
- [x] SARIF v2.1.0 reporter for GitHub Code Scanning
- [x] Self-contained HTML visual report generator
- [x] `.opena11yignore` and config file (`.opena11y.json`) support
- [x] JSX / TSX / Vue template attribute extraction
- [x] Pre-commit hook & GitHub Action workflow templates

## Phase 4: WCAG 2.2 Heuristics, Multi-File CSS & Interactive Fix Previews (Complete)
- [x] WCAG 2.2 `target-size` & `focus-appearance` CSS heuristics
- [x] Multi-file CSS stylesheet resolution (`<link rel="stylesheet">` and `@import`)
- [x] Interactive terminal (`--interactive`) & HTML diff preview (`--format html`) for auto-fixes

## Phase 5: Design Tokens, Landmark Validation & Watch Mode (Complete)
- [x] CSS custom property (`var(--token)`) resolution across stylesheets
- [x] ARIA landmark nesting & duplicate landmark label validation
- [x] Optional watch mode for local development feedback

## Phase 6: CSS Color 4, Deeper ARIA/WCAG Rules & Interactive HTML Reporting (Complete)
- [x] CSS Color 4 (`oklch()`, `oklab()`, `hwb()`, full 148 CSS named colors) contrast parsing
- [x] `aria-valid-role` and `aria-reference-exists` IDREF validation rules
- [x] `autocomplete-valid` (WCAG 1.3.5), `meta-refresh` (WCAG 2.2.1), `media-autoplay` (WCAG 1.4.2), and `svg-img-alt` rules
- [x] Interactive severity filters & rule breakdown in self-contained HTML reports, plus expanded JSX/Vue bindings and empty `lang=""` auto-fix

## Phase 7: CSS Color 5, Deeper Focus/Name Rules & CI Ergonomics (Complete)
- [x] CSS Color 5 `color-mix()` (`in srgb` / `in srgb-linear`), `currentcolor`, and element `opacity` contrast handling
- [x] New WCAG 2.1/2.2 rules: `html-lang-valid`, `aria-hidden-focus`, `nested-interactive`, `heading-empty`, and `label-content-name-mismatch`
- [x] Numeric `maximum-scale` viewport parsing/fixing and dynamic ARIA/boolean JSX & Vue bindings
- [x] GitHub Actions workflow annotations (`--format github`), `--rule` filtering / `rules --rule` inspection, and interactive HTML rule + search filters

## Phase 8: Selector Specificity, Interaction/Structure Rules & JUnit CI (Complete)
- [x] CSS `background` shorthand extraction, `calc()` length parsing, `@media (prefers-color-scheme: dark)` / `@keyframes` scoping, and descendant/child/multi-class/attribute selector matching
- [x] New WCAG 2.1/2.2 rules: `clickable-non-interactive`, `dialog-name`, `list-structure`, `object-alt`, `no-marquee-blink`, `input-image-alt`, plus `<input type="button">` checks in `button-name`
- [x] JSX/Vue click & keyboard event normalization, static template literals, underscore `lang` tag auto-fix, and `.opena11yignore`/`.opena11y.json` support in `fix`
- [x] JUnit XML reporter (`--format junit`) and `--severity` / `--wcag` filters on `opena11y rules`

## Phase 9: CSS Cascade Precision, Structural/Media Rules & JSON Fix Reporting (Complete)
- [x] CSS `!important` cascade precedence, attribute operators (`^=`, `$=`, `*=`, `~=`, `|=`), `:not()`/`:is()`/`:where()` & static pseudo-classes, `rem`/`em` font-size inheritance, and `color-mix(in oklab, ...)`
- [x] New WCAG 2.1/2.2 rules: `definition-list`, `area-alt`, `server-image-map`, `td-headers-attr`, `role-img-alt`, `accesskey-duplicate`, and `meter-progressbar-name`
- [x] JSX boolean attribute whitespace preservation, template-literal `>` handling, Vue `:style` bindings, and hardened auto-fixer boundaries (`scope="column"` -> `scope="col"`, semicolon viewport directives)
- [x] Machine-readable `opena11y fix --format json` output, Markdown severity summaries & pipe escaping, and interactive HTML report filter reset

## Phase 10: CSS Color 4/5 Expansion, WAI-ARIA Context/Widget Rules, Svelte Support & Project Init (Complete)
- [x] CSS Color 4 `lab()`, `lch()`, `color(srgb|srgb-linear|display-p3|a98-rgb|xyz)`, CSS Color 5 `light-dark()`, sibling combinators (`+`, `~`), child pseudo-classes (`:first-child`, `:last-child`, `:only-child`, `:nth-child()`), and selector-aware `focus-appearance` checks
- [x] New WCAG 2.1/2.2 & WAI-ARIA 1.2 rules: `aria-command-name`, `aria-input-field-name`, `aria-prohibited-attr`, `aria-required-parent`, `aria-required-children`, `fieldset-legend`, and `summary-name`
- [x] Svelte (`.svelte`) component template extraction (preserving `<style>` blocks, stripping `<script>`, normalizing directives/shorthand) and safe fixer upgrades (`xml:lang` inference, solo viewport fallback, plural `th` scope, `<video autoplay>` muting)
- [x] RFC 4180 CSV reporter (`--format csv`), `--min-score` / `minScore` CI gate, and `opena11y init` project scaffolding command

## Phase 11: CSS Math/Color Spaces, Level 4 Selectors, Astro Support & 60 WCAG Rules (Complete)
- [x] CSS Color 4 `prophoto-rgb` / `rec2020`, CSS Color 5 `color-mix()` in `hsl`/`hwb`/`lab`/`lch`/`oklch` (with hue interpolation methods), physical length units (`pc`, `in`, `cm`, `mm`, `q`), full `calc()`/`min()`/`max()`/`clamp()` math evaluation, CSS Selectors Level 4 (`:has()`, `:nth-last-child()`, `:first-of-type`, `:last-of-type`, `:only-of-type`, `:nth-of-type()`), and `display: none` / `visibility: hidden` awareness
- [x] 7 new WCAG 2.1/2.2 & WAI-ARIA rules (60 total): `aria-hidden-body`, `presentation-role-conflict`, `empty-table-header`, `aria-treeitem-name`, `aria-tooltip-name`, `image-redundant-alt`, and `scrollable-region-focusable`
- [x] Astro (`.astro`) component template extraction (frontmatter stripping, `class:list`, `set:text`/`set:html`, `<style>` preservation), Svelte `style:*` directive merging, and safe `aria-hidden-body` auto-fix
- [x] `opena11y fix --rule`/`--disable-rule`/`--ignore` flags, `opena11y rules --format md` Markdown catalog, keyboard-scrollable HTML report snippets/diffs (`tabindex="0"`), and `/` search shortcut in HTML reports

## Phase 12: Wide-Gamut Color-Mix, Font Shorthand, 67 WCAG Rules & Contrast CLI (Complete)
- [x] CSS Color 5 `color-mix()` in `display-p3`/`a98-rgb`/`prophoto-rgb`/`rec2020`/`xyz`/`xyz-d65`/`xyz-d50`, CSS `font` shorthand weight/size extraction, percentage & keyword `font-size` scaling, `@media (prefers-color-scheme: light)` support, `:nth-last-of-type()` selector matching, and accessible foreground color suggestion
- [x] 7 new WCAG 2.1/2.2 & WAI-ARIA rules (67 total): `html-xml-lang-mismatch`, `avoid-inline-spacing`, `aria-roledescription`, `aria-numeric-range`, `aria-activedescendant-has-tabindex`, `optgroup-label`, and `link-in-text-block`
- [x] JSX `dangerouslySetInnerHTML`, Vue `v-text`/`v-html`, Svelte `{@html}` content extraction, JSX spacing style properties, and safe `avoid-inline-spacing` auto-fix
- [x] `opena11y contrast` CLI color-pair checker with AA/AAA evaluation & color suggestion, plus `opena11y rules --fixable` filtering and Markdown auto-fix metadata

## Phase 13: Relative Colors, Gradient Contrast, 74 WCAG Rules & Baseline CI (Complete)
- [x] CSS Color 5 relative color syntax (`from <color> ...` with `calc()`/`min()`/`max()`/`clamp()`), uniform/low-variance CSS gradient background extraction, local `@import` expansion inside `<style>` tags, and focus replacement (`box-shadow`/`border`) contrast checks
- [x] 7 new WCAG 2.1/2.2 & WAI-ARIA rules (74 total): `table-scope-attr`, `form-field-multiple-labels`, `iframe-unique-name`, `aria-modal-dialog`, `label-empty`, `img-alt-placeholder`, and `aria-level-valid` (plus `role="cell"` parent validation)
- [x] JSX fragment (`<>...</>`) traversal, `display`/`visibility`/per-side padding style extraction in JSX/Vue, and extra JSX attribute normalization
- [x] `opena11y scan --baseline` regression filtering for incremental CI adoption and `opena11y contrast --aaa` threshold/suggestion support

## Phase 14: CSS Nesting, Logical Properties, 80 WCAG Rules & Triage Ergonomics (Complete)
- [x] Native CSS Nesting (`&`, descendant/combinator nesting, nested `@media`/`@supports`/`@layer`), `!important` cascade preservation across duplicate selectors/declarations, and CSS logical sizing & padding properties (`inline-size`, `block-size`, `min-inline-size`, `min-block-size`, `padding-inline`, `padding-block`, and start/end longhands)
- [x] 6 new WCAG 2.1/2.2 & WAI-ARIA rules (80 total): `region-name`, `details-summary`, `track-srclang`, `aria-braille-equivalent`, `identical-links-same-purpose`, and `no-autofocus`
- [x] Vue SFC `<style>` block preservation with exact line offsets, JSX logical sizing/padding style props, and safe `tabindex-positive` auto-fix (`tabindex="0"`)
- [x] `opena11y scan --min-severity` triage filtering across scan and watch modes

## Phase 15: CSS Cascade Fidelity, 92 WCAG/ARIA Rules, Safe Fixes & Config/Reporter Ergonomics (Complete)
- [x] CSS `@container`/`@scope` rule parsing, quote-safe CSS declaration splitting, border-inclusive `target-size`, true cascade ordering across overrides, and `transparent`/`inherit` color resolution
- [x] 12 new WCAG 2.1/2.2 & WAI-ARIA rules (92 total): `label-title-only`, `table-duplicate-name`, `presentation-table-semantics`, `aria-deprecated-role`, `aria-errormessage-invalid`, `focusable-disabled`, `native-aria-conflict`, `aria-allowed-attr`, `canvas-alt`, `select-option-empty`, `table-caption-empty`, and `bdo-dir`
- [x] Safe auto-fixes for `aria-deprecated-role` and `focusable-disabled`, plus template `autofocus` boolean normalization, backtick JSX style literals, and non-CSS `<style>` block skipping in Svelte/Astro
- [x] Strict `.opena11y.json` validation (`failOn`, `minScore`, `minSeverity`), `minSeverity` config support across scan/watch, SARIF `helpUri` & `fixable` metadata, and HTML report "Hide passing" toggle

## Phase 16: 100 WCAG/ARIA Rules, Color Math Expressions, Template Paste/Font Support & Reporter Triage (Complete)
- [x] CSS math (`calc()`, `min()`, `max()`, `clamp()`) inside color function channels, `%` units inside font-size math expressions, and unquoted `@import url(...)` expansion
- [x] 8 new WCAG 2.1/2.2 & WAI-ARIA rules (100 total): `accessible-auth-paste` (WCAG 3.3.8), `anchor-is-valid`, `no-redundant-role`, `aria-unsupported-elements`, `html-dir-valid`, `tabindex-valid`, `label-for-exists`, and `aria-owns-cycle` (plus expanded `aria-allowed-attr` support for `aria-expanded`, `aria-level`, `aria-posinset`, `aria-setsize`, and grid/table attributes)
- [x] Safe auto-fix for `no-redundant-role`, plus paste-blocking handler normalization (`onPaste`, `@paste.prevent`, `on:paste|preventDefault`) and JSX `font` shorthand support across React, Vue, and Svelte templates
- [x] Criterion-specific W3C WCAG 2.2 `helpUri` anchors in SARIF v2.1.0 output and `[AUTO-FIX]` badges + "Fixable only" filter toggle in self-contained HTML reports

## Phase 17: 104 WCAG/ARIA Rules, Layered Background Contrast, Template Bindings & HTML QuickRef Links (Complete)
- [x] 4 new WCAG 2.1/2.2 & WAI-ARIA rules (104 total): `aria-text`, `embed-alt`, `focusable-no-name`, and `label-multiple-controls`, plus WAI-ARIA integer attribute validation (`aria-posinset`, `aria-setsize`, `aria-colcount`, `aria-rowcount`, `aria-colindex`, `aria-rowindex`, `aria-colspan`, `aria-rowspan`), native `<input>` switch/slider/spinbutton exemptions in `aria-required-attr`, and `<input type="hidden">` checks in `aria-unsupported-elements`
- [x] Bottom-to-top alpha compositing across multi-layer CSS `background` stacks (scrim gradients over solid/gradient bases), cascade-ordered `font` shorthand/longhand resolution, and WCAG 1.4.3 disabled control contrast exemption
- [x] Vue `:value`/`:dir` and Svelte `{value}`/`{dir}` binding preservation, plus safe `aria-unsupported-elements` auto-fix
- [x] Criterion-specific W3C WCAG 2.2 QuickRef links directly inside self-contained HTML reports

## Phase 18: 108 WCAG/ARIA Rules, Inert & Semantic Precision, Gradient/Font Fixes & Safe Auto-Fixes (Complete)
- [x] 4 new WCAG 2.1/2.2 rules (108 total): `valid-lang` (WCAG 3.1.2), `fieldset-legend-first`, `figcaption-empty`, and `usemap-exists`, plus `inert` subtree awareness, `<th scope="row">` / `<section>` / `<form>` implicit ARIA role fidelity, `role="heading"` checks in `heading-order`/`heading-empty`, and whitespace-only `alt` detection
- [x] Top-level `/` font shorthand splitting for `calc()`/`min()`/`max()`/`clamp()` sizes with line-heights, plus positioned `radial-gradient()` and unitless `0` angle gradient contrast support
- [x] Boolean `inert` attribute normalization across JSX/TSX, Vue, and Svelte templates, plus safe auto-fixes for `valid-lang` and expanded `no-redundant-role` (`<a>`, `<img>`, `<th>`)
- [x] WCAG 3.1.2 QuickRef anchor (`#language-of-parts`) coverage across SARIF/HTML reports and `svelte`/`astro` support in `.pre-commit-hooks.yaml`

## Phase 19: 112 WCAG/ARIA Rules, Accessible-Tree Name Fidelity, Background-Image Contrast & Numeric ARIA Bindings (Complete)
- [x] 4 new WCAG 2.1/2.2 & WAI-ARIA rules (112 total): `frame-title`, `css-orientation-lock` (WCAG 1.3.4), `role-img-focusable`, and `aria-conditional-attr`, plus WCAG 1.3.4 QuickRef anchor (`#orientation`) across SARIF/HTML reports
- [x] Accessible name & visible text precision (`aria-hidden="true"`, `hidden`, `inert` subtree exclusion in `_has_accessible_name` / `_accessible_name_text`), focusable `role="separator"` `aria-valuenow` checks, and expanded WAI-ARIA 1.2 parent/child/allowed attribute coverage (`rowgroup`, `table`/`grid`/`treegrid`, `row`, `feed`, `aria-readonly`, `aria-activedescendant`, `aria-colindextext`, `aria-rowindextext`)
- [x] CSS `background-image` gradient evaluation and alpha compositing over `background-color` in cascade order across `color-contrast` and `focus-appearance`
- [x] Numeric `aria-*` binding preservation across JSX/TSX, Vue, and Svelte templates, JSX/Vue `backgroundImage` style extraction, and `aria-hidden-body` detection/auto-fix coverage for `<html>`
