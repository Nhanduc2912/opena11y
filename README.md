# OpenA11y

Zero-dependency, offline-first WCAG 2.1/2.2 accessibility auditor, reporter, and safe auto-fix advisor written in Python 3.11+ standard library.

No headless browser, no third-party packages (`dependencies = []`), **112 WCAG rules**, **128 unit tests**.

## Requirements
- Python `>= 3.11`

## One-Command Install & Verify
Pick whichever source you have:

```bash
# 1. Anywhere via GitHub (recommended — no manual clone needed)
pip install git+https://github.com/Nhanduc2912/opena11y.git

# 2. Local working copy (editable install)
pip install -e .

# 3. Google Drive snapshot (download opena11y-cloud-snapshot.zip first)
#    https://drive.google.com/drive/folders/14Q_ny9m8392MBiTLiR35D8QtgwqOFgOn
unzip opena11y-cloud-snapshot.zip && pip install ./opena11y
```

Verify it works (3-line smoke test):
```bash
opena11y --version
opena11y scan examples/good_page.html
python -m unittest discover -s tests -q   # expected: 128 tests, OK
```

Prefer running without installing? Replace `opena11y` with `python -m opena11y`.

## Quick Start
```bash
# Scan an HTML file or directory
python -m opena11y scan examples/good_page.html
python -m opena11y scan examples/bad_page.html --fail-on none

# Initialize starter .opena11y.json and .opena11yignore
python -m opena11y init --templates

# Watch HTML, template, and CSS files during development
python -m opena11y scan src/ --templates --watch

# Export reports (text, json, md, csv, sarif, github, junit, html)
python -m opena11y scan src/ --templates --format html --output a11y-report.html
python -m opena11y scan . --format sarif --output opena11y.sarif
python -m opena11y scan . --format csv --output opena11y.csv --min-score 80

# Preview or apply safe auto-fixes
python -m opena11y fix examples/bad_page.html --dry-run
python -m opena11y fix examples/bad_page.html --diff
python -m opena11y fix examples/bad_page.html --interactive

# Browse or filter the 112 built-in rules
python -m opena11y rules
python -m opena11y rules --fixable --format md
python -m opena11y rules --severity critical --wcag 1.1.1

# Check WCAG contrast ratio (exits non-zero when --check fails)
python -m opena11y contrast "oklch(0.65 0.15 250)" "#ffffff" --check
python -m opena11y contrast "oklch(from #1d4ed8 calc(l * 0.7) c h)" "#ffffff" --aaa --check
```

## CLI Commands
| Command | Purpose |
| --- | --- |
| `opena11y scan <path>` | Scan HTML, CSS, and optional framework templates (`.jsx`, `.tsx`, `.vue`, `.svelte`, `.astro` via `--templates`). Supports `--baseline`, `--min-score`, `--min-severity`, `--fail-on`, `--rule`, `--watch`. |
| `opena11y fix <path>` | Preview (`--dry-run`, `--diff`, `--format json\|html`), review (`--interactive`), or apply (`--apply`) non-destructive auto-fixes while respecting `.opena11y.json` and `.opena11yignore`. |
| `opena11y rules` | List all 112 WCAG 2.1/2.2 rules with severity, WCAG criterion, and fixable status. |
| `opena11y contrast <fg> <bg>` | Compute contrast ratio across modern CSS colors (`hex`, `rgb`, `hsl`, `hwb`, `lab`, `lch`, `oklab`, `oklch`, `color()`, `light-dark()`, `color-mix()`, relative colors) for AA/AAA. |
| `opena11y init` | Scaffold starter `.opena11y.json` and `.opena11yignore`. |

## Capabilities Summary
- **112 WCAG 2.1/2.2 rules** covering document structure & navigation, media/forms/interactive controls, ARIA semantics, contrast (CSS Color 4/5, custom properties, nesting, `@media`, local stylesheets), target size, and focus appearance.
- **8 report formats**: `text`, `json`, `md`, `csv`, `sarif` (v2.1.0 with WCAG `helpUri` and `fixable` metadata), `github` annotations, `junit` XML, and self-contained interactive `html`.
- **Safe auto-fixes**: `html-lang`, `html-lang-valid`, `valid-lang`, `img-alt`, `meta-viewport-zoom`, `table-headers`, `media-autoplay`, `aria-hidden-body`, `avoid-inline-spacing`, `tabindex-positive`, `aria-deprecated-role`, `focusable-disabled`, `no-redundant-role`, `aria-unsupported-elements`.
- **CI integration**: Pre-commit hook ([`.pre-commit-hooks.yaml`](.pre-commit-hooks.yaml)) and GitHub Actions workflow template ([`examples/ci/opena11y-workflow.yml`](examples/ci/opena11y-workflow.yml)).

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

## Working Rules (Constrained by Ponytail + Superpowers)
All changes to this repository must follow both skills:

### Ponytail (minimal, zero-bloat engineering)
1. **Smallest complete change**: Do not add abstractions, wrappers, options, or dependencies (`dependencies = []` must remain empty) unless a concrete requirement demands it.
2. **Reuse first**: Prefer existing helpers in `opena11y/` and Python's standard library.
3. **Never cut essentials**: Keep input validation, error handling, accessibility, and tests intact.
4. **Honest close-out**: Any PR or task summary must note what was skipped/not checked and any remaining risk.

### Superpowers (disciplined workflow)
1. **Design before code**: For non-trivial features or behavior changes, clarify scope/design first (`brainstorming` → short or full design doc) before editing code.
2. **Small plan**: Break approved work into verifiable steps (`writing-plans`).
3. **Test-first**: Add or update a failing test before implementing a rule, fixer, or bug fix (`test-driven-development`).
4. **Verify before completion**: Run the real command and test suite and confirm passing output before claiming work is done (`verification-before-completion`):
   ```bash
   python -m unittest discover -s tests -v
   ```

## Remote & Cloud Storage
- **Git remote (`origin`)**: `https://github.com/Nhanduc2912/opena11y.git` (`main` branch).
- **Google Drive snapshot**: [opena11y folder](https://drive.google.com/drive/folders/14Q_ny9m8392MBiTLiR35D8QtgwqOFgOn) — holds `opena11y-cloud-snapshot.zip` and `README.md`.
- **Clean archive rule**: Always package only tracked files (`git ls-files`), excluding local untracked files and caches (`__pycache__/`, personal documents, generated artifacts).
- **Safety rule**: Never delete the local working copy without explicit confirmation.

## Project Layout
```text
opena11y/     # Core package (cli, config, contrast, fixer, models, parser, reporters, rules, scanner, templates)
tests/        # 128 unittest cases covering CLI, config, contrast, reporters, rules, scanner/fixer, templates
examples/     # Sample good/bad HTML pages and CI workflow template
ROADMAP.md    # Planned rules and enhancements
```

## License
MIT — see [`LICENSE`](LICENSE).
