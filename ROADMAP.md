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
