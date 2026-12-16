# OpenA11y

**Zero-dependency, offline-first WCAG accessibility auditor, reporter, and safe auto-fix advisor for communities, nonprofits, educators, and web developers.**

Many community websites, open-source docs, and educational portals miss basic accessibility requirements (missing `alt` text, unlabeled form inputs, skipped headings, disabled zoom, missing `lang` attributes). OpenA11y runs in milliseconds with Python's standard library—no headless browser required—to catch issues early, explain *why* they matter, and help fix them.

## Features (v0.1.0)
- **10 Core WCAG 2.1/2.2 Rules**: `html-lang`, `page-title`, `img-alt`, `form-label`, `heading-order`, `link-name`, `button-name`, `landmark-main`, `meta-viewport-zoom`, `duplicate-id`.
- **Actionable Reports**: Output in `text`, `json`, or `md` (Markdown) with an overall 0–100 accessibility score.
- **Safe Auto-Fix**: Preview (`--dry-run`) or apply (`--apply`) safe fixes such as adding missing `lang="en"` or `alt` attributes.
- **CI-Ready Exit Codes**: Exits non-zero when critical or serious issues are found.

## Quick Start
```bash
# Scan a directory or HTML file
python -m opena11y scan examples/

# Output a Markdown report
python -m opena11y scan examples/ --format md

# Preview safe auto-fixes
python -m opena11y fix examples/bad_page.html --dry-run

# List all supported WCAG rules
python -m opena11y rules
```

## Running Tests
```bash
python -m unittest discover -s tests -v
```
