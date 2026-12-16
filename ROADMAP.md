# OpenA11y Roadmap

## Phase 1: Core WCAG HTML Engine (Day 1 - Complete)
- [x] HTML DOM tree parser with line/column tracking
- [x] 10 foundational WCAG 2.1/2.2 rules
- [x] Directory scanner & 0-100 scoring system
- [x] Text, JSON, and Markdown reporters
- [x] Safe auto-fix engine (`--dry-run` / `--apply`)
- [x] CLI (`scan`, `fix`, `rules`) and unit/integration test suite

## Phase 2: Deeper WCAG 2.2 & Media/Table/ARIA Rules
- [ ] `iframe-title` (WCAG 4.1.2) and `media-captions` (`<video>`/`<audio>` tracks)
- [ ] `table-headers` (`<th>` scope and `<caption>` checks)
- [ ] `aria-valid-attr` and `aria-required-attr` validation
- [ ] `skip-link` detection for keyboard navigation
- [ ] CSS inline/hex color contrast ratio calculator (WCAG 1.4.3 AA/AAA)

## Phase 3: Ecosystem & Community Integrations
- [ ] SARIF v2.1.0 reporter for GitHub Code Scanning
- [ ] Self-contained HTML visual report generator
- [ ] `.opena11yignore` and config file (`.opena11y.json`) support
- [ ] JSX / TSX / Vue template attribute extraction
- [ ] Pre-commit hook & GitHub Action workflow templates
