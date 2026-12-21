# Changelog

All notable changes to this project are documented here. The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and versions follow [Semantic Versioning](https://semver.org/).

## [Unreleased]

### Added

- Full-screen interactive 8-slide research presentation deck in `dashboard/AMRT_BBRI_dashboard.html`, covering all 8 saved SQL queries (`01` through `08`), including previously uncharted AMRT Cash Flow vs. Net Income (`02`), AMRT WACC x Terminal Growth Sensitivity Matrix (`04`), and BBRI's 6-axis Bank Health Radar (`06`).
- Left/right arrow navigation, keyboard arrow shortcuts (`←`/`→`, plus `1`/`2`/`3` for view tabs), touch swipe support, and bottom quick-jump slide pills.
- Three top-level tabs per slide: **Chart** (animated SVG + interactive hover readouts), **Information** (plain-English **"What does it mean?"** explanation + 3 key takeaway stat tiles), and **Sources** (per-chart document lineage, SQL query trace, accounting basis rules, and link to `AMRT_BBRI_dashboard.pdf`).
- Built-in `@media print` 5-page cobalt-blue blueprint print deck inside `dashboard/AMRT_BBRI_dashboard.html` so printing or exporting via headless Edge/Chrome (`--print-to-pdf`) reproduces the matching PDF directly from the same verified data layer.
- Developer handoff change log at `docs/DEMO_CHANGELOG.md` summarizing every UI, PDF, data-mapping, and deployment change for GitHub updates.

### Changed

- Redesigned `dashboard/AMRT_BBRI_dashboard.html` from a static fixed-1280px beige print layout into a responsive, uncluttered cobalt-blue architectural blueprint aesthetic (`#EEF2F9` grid canvas, `#FFFFFF` cards, `#2248F5` primary cobalt, `#C7D5FD` periwinkle, and SVG diagonal hatch patterns) with larger readable typography (minimum 14px UI labels, 16–18px body text) and smooth entry/hover animations while remaining 100% self-contained (zero CDN or external dependencies).
- Re-exported `dashboard/AMRT_BBRI_dashboard.pdf` as an uncluttered 5-page 16:9 widescreen cobalt-blue blueprint summary covering all 8 SQL queries, plain-English "What Does It Mean?" boxes on every page, and verified sources/honesty rules.
- Updated `index.html` redirect screen palette to match the cobalt-blue blueprint theme.
- Corrected two minor display rounding discrepancies from the prior editorial draft against `db/amrt_bbri.sqlite` (BBRI FY2022 NII `124.6T` and FY2024 attributable net income `59.9T`).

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
