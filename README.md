# Alpha Clinical Cohort Workbench

Clinical data managers often wait on BI tickets to check who meets a trial cohort definition. This Python workbench executes a practical Codd Alpha subset (RANGE, GET W, colon qualification, AND/OR/NOT, cross-column comparisons) directly over CSV tables and exports CSV or JSON with set semantics.

**Stack:** Alpha (Codd's relational language)  
**Edition:** Public  
**Maintainer:** Alpha Insiders

## Features
- Codd Alpha syntax with RANGE declarations, GET W target lists and colon qualification
- Recursive-descent boolean precedence and NULL-safe, type-checked comparisons
- Relational set semantics with stable duplicate elimination
- CSV/JSON CLI with stdin queries, output files and sample cohort, safety and site audits

## Quick start
```bash
Run python cohort.py --data data --query queries/eligible_cohort.alpha. Add --format json for JSON, use --query - to read Alpha from stdin, or add --output report.csv. Run python -m unittest discover -s tests -v for tests.
```

## Project layout
- `CHANGELOG.md`
- `LICENSE`
- `README.md`
- `VERSION`
- `alpha_engine.py`
- `alpha_runtime.py`
- `cohort.py`
- `data/adverse_events.csv`
- `data/labs.csv`
- `data/patients.csv`
- `data/screen_flags.csv`
- `data/sites.csv`
- `docs/DEVLOG.md`
- `queries/active_site_audit.alpha`
- `queries/eligible_cohort.alpha`
- `queries/grade3_safety.alpha`
- `tests/test_engine.py`

## Versioning
This repository follows a versioned commit timeline: each commit in the history records a concrete milestone, starting from 0.1.0 up to v1.0.0. See `CHANGELOG.md` for the full release timeline.

## License
MIT © 2026 Alpha Insiders
