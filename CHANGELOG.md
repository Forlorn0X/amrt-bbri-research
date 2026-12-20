# Changelog

All notable changes to this project are documented here. The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and versions follow [Semantic Versioning](https://semver.org/).

## [Unreleased]

## [1.1.0] - 2026-12-20

### Added

- `index.html` and `.nojekyll`: a GitHub Pages entry page that opens the dashboard (and links the PDF).
- `docs/sample-output.json`: the output of all 8 saved queries, committed so the numbers can be read without cloning.
- `CONTRIBUTING.md`, this `CHANGELOG.md`, issue templates, and a `LICENSE` file (MIT).
- A GitHub Actions Pages workflow that publishes only `index.html` and `dashboard/`.
- A `PDF` link in the dashboard footer.
- CI: a drift check that `docs/sample-output.json` matches a fresh run.
- README: a "What the data shows" section with the three findings and the query behind each number, and a quickstart.

### Changed

- `db/run_queries.py --json` now prints only the JSON document on stdout (the summary goes to stderr), and `--out PATH` writes it to a file as UTF-8, so the output is valid JSON on every platform.

## [1.0.0]

The initial database, gates, queries, dashboard and tests.
