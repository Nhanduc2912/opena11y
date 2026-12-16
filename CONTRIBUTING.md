# Contributing to OpenA11y

Thank you for helping make the web more accessible for everyone!

## How to Contribute
1. Check `ROADMAP.md` for upcoming WCAG rules, reporters, and framework adapters.
2. Each new rule should include:
   - Clear WCAG 2.1/2.2 criterion reference
   - Severity (`critical`, `serious`, `moderate`, `minor`)
   - Actionable remediation advice
   - Unit tests covering both passing and failing HTML cases
3. Run the full test suite before committing:
   ```bash
   python -m unittest discover -s tests -v
   ```
