# Contributing

Thanks for looking. This repo is small on purpose: a SQLite database, eight saved queries, a dashboard, and a test suite that pins every number.

## Run it

```bash
pip install -r requirements.txt
python db/checks.py       # 16 gates, all must pass
python db/run_queries.py   # all 8 queries must return rows
python -m pytest tests -q  # the workbook rebuild test skips without the source workbook
```

## House rules

- **A number changes only with a source page.** If you want to change a figure in the database, the README or the dashboard, point to the document and page in `docs/sources.md` first, then change the data, then the text. Never edit a number in the dashboard HTML by hand: it comes from the saved queries.
- **Every fact row carries a `source_id`.** The gates fail on a row without one.
- **Bases are labelled, never blended.** Bank-only ratios stay `bank_only_reported`; forecast years stay `is_forecast = 1`.
- **Keep the dashboard self-contained.** No CDN, no external fonts, no external images: it must open offline and print to PDF.
- **Regenerate the sample output, do not hand-edit it:** `python db/run_queries.py --json --out docs/sample-output.json`. CI fails if it drifts from a fresh run.
- **Update the docs with the code.** `CHANGELOG.md` for anything a user would notice; `README.md` when the structure changes.

## Proposing a new company

1. Add the source document to `docs/sources.md` (with its page range and what it is used for).
2. Load its statements into the CSVs under `db/data/`, one row per fact, each traced to a document and page.
3. Add gates for its known audited values in `db/checks.sql`.
4. Add a saved query in `db/queries/` and a test that pins its numbers in `tests/test_db.py`.
5. Regenerate `docs/sample-output.json`.

## Pull requests

Keep one change per pull request, run the four commands above, and say which numbers changed and why in the description. CI runs on Ubuntu and Windows.
