# Interactive Demo Redesign — Developer Handoff & Change Log

**Date:** 2026-12-22  
**Branch / Target:** `main` (GitHub Pages deploys `index.html` + `dashboard/AMRT_BBRI_dashboard.html` + `dashboard/AMRT_BBRI_dashboard.pdf`)  
**Database / CI Impact:** Zero changes to `db/`, `data/`, `docs/sample-output.json`, `tests/`, or `.github/workflows/ci.yml`. All 16 database gates, 8 SQL queries, sample-output drift check, and pytest checks remain intact.

---

## 1. Files Modified & Added

| File | Action | Summary |
|---|---|---|
| `dashboard/AMRT_BBRI_dashboard.html` | Modified (Full UI + Print Redesign) | Replaced the static 3-page fixed-1280px beige layout with a full-screen, responsive, animated 8-slide interactive blueprint demo plus a matching 5-page `@media print` cobalt blueprint deck — 100% self-contained HTML/CSS/SVG/JS (zero CDN, zero external fonts or images). |
| `dashboard/AMRT_BBRI_dashboard.pdf` | Modified (Re-exported) | Re-exported directly from `dashboard/AMRT_BBRI_dashboard.html` via headless Edge `--print-to-pdf` as a clean 5-page 16:9 widescreen cobalt-blue blueprint summary covering all 8 SQL queries with plain-English **"What Does It Mean?"** callouts on every page. |
| `index.html` | Modified | Updated the fallback redirect card styling from warm beige (`#f6f1e8` / `#b0651d`) to the cobalt-blue architectural theme (`#EEF2F9` / `#2248F5`) so there is no visual flash on GitHub Pages load. |
| `CHANGELOG.md` | Modified | Documented all additions and changes under `[Unreleased]` following Keep a Changelog 1.1.0. |
| `docs/DEMO_CHANGELOG.md` | Added | This developer-facing change log for GitHub PR review and deployment notes. |

**Unchanged by design:**
- `dashboard/AMRT_BBRI_institutional.html` — untouched.
- `dashboard/preview/*` — refreshed on 2026-12-22: new screenshots of the demo charts (slides 01, 02, 04, 06, 07, 08 and the slide 01 Information tab), and the old warm-beige `page1-3.png` removed.
- `.github/workflows/ci.yml` — already copies `index.html`, `.nojekyll`, `dashboard/AMRT_BBRI_dashboard.html`, and `dashboard/AMRT_BBRI_dashboard.pdf` into `_site/`; no workflow change required.

---

## 2. Visual & UX Architecture Changes

### Visual System (Blueprint Cobalt Theme)
- **Palette:** Cool architectural canvas (`#EEF2F9` with subtle 32px blueprint grid), crisp white cards (`#FFFFFF`), cobalt-blue primary accents (`#2248F5`), soft periwinkle secondary fills (`#C7D5FD`), and reusable inline SVG `<pattern>` diagonal hatches (`#hatch-blue`, `#hatch-light`, `#hatch-dense`).
- **Typography & Anti-Clutter:** Eliminated dense paragraphs and tiny 10px–11px footers. Minimum UI label size is `14px`, body explanations are `16px–18px`, and SVG chart axis/value labels are rendered at `13px–15px` inside full-viewport scaled canvases.
- **Reduced Motion & Accessibility:** Respects `prefers-reduced-motion: reduce`, provides `role="tablist"` / `aria-selected` / `aria-live` semantics, keyboard navigation (`←`/`→` for slides, `1`/`2`/`3` for tabs), and `:focus-visible` focus rings on every interactive bar, cell, dot, and button.

### Full-Screen Stage & Navigation
- **Full-Screen Carousel:** Displays one focused chart at a time framed by prominent Left (`‹`) and Right (`›`) arrow buttons, bottom quick-jump slide pills (`01`–`08`), top slide counter (`01 / 08`), keyboard arrow support, and mobile touch swipe.
- **3 Clean Mode Tabs per Slide:**
  1. **Chart:** Full-screen animated interactive visualization with hover animations (bar lift, point halo expansion, synced cross-chart views, smart viewport-clamped floating tooltip cards).
  2. **Information:** Dedicated **"What does it mean?"** plain-English explanation written for any audience (1 concise headline, 1 short accessible paragraph, 3 numbered plain-language takeaways, and 3 large stat tiles).
  3. **Sources:** Displays the exact source documents behind that specific slide, SQL query path, accounting basis/honest limits, automated gate badge (`16 / 16 Pass`), educational disclaimer, and direct link to `AMRT_BBRI_dashboard.pdf`.

---

## 3. Data-to-Slide Mapping (100% Verified Against `db/amrt_bbri.sqlite`)

Every metric in the embedded `DATA` object matches `docs/sample-output.json` and `db/amrt_bbri.sqlite`:

| Slide | Title | Chart Pattern & Hover Interaction | Verified SQL Source |
|---|---|---|---|
| **01** | Research Overview: AMRT vs. BBRI | Animated blueprint pipeline diagram + 4 clickable KPI sparkline cards (`AMRT Sales`, `AMRT DCF Base`, `BBRI Coverage`, `BBRI Target`). | All 8 queries (`01`–`08`) |
| **02** | AMRT Revenue & Profit Margin (2021A–2030E) | Combo solid/hatched revenue columns + actual/dashed EBIT margin line; hover column sweeps highlight band and shows Revenue, YoY %, EBIT, and Margin. | `01_amrt_margin_trend.sql` |
| **03** | AMRT Cash Flow vs. Profit (2021A–2030E) | Paired OCF vs. Net Income columns with floating `OCF/NI` ratio pills (`2.16×` FY25); hover reveals CapEx % and D&A % of revenue. | `02_amrt_fcf_vs_ni.sql` |
| **04** | AMRT Valuation & Terminal Dependency | Horizontal valuation bar chart vs. `Rp1,315` anchor paired with an interactive Terminal Value Donut (`76.8%` Base); hovering DCF Bull/Base/Bear bars dynamically updates the donut split (`77.3%` / `76.8%` / `71.0%`). | `03_amrt_valuation_upside.sql` |
| **05** | AMRT DCF Sensitivity Matrix | 6×3 interactive heatmap (WACC `8.00%–10.13%` × Terminal Growth `3.5%–4.5%`) highlighting row/column headers on hover and marking the Base Case (`Rp2,107`). | `04_amrt_sensitivity.sql` |
| **06** | BBRI Credit Quality & Risk Pressure | Dual-stacked panels (Gross NPL + Derived Cost of Credit top; hatched NPL Coverage bottom hitting `165.1%` 5-yr low) with synchronized vertical scan-line hover. | `05_bbri_credit_risk.sql` |
| **07** | BBRI Earnings & Bank Health Profile | Grouped NII/Net Income columns + ROE line synced to a 6-axis Bank-Only Health Radar (`NIM`, `ROE`, `ROA`, `CASA`, `CAR`, `Efficiency`) with year selector (`2021–2025`) and 2023 peak reference outline. | `06_bbri_profitability_liquidity.sql` + `bbri_financials.csv` |
| **08** | Side-by-Side Snapshot & Analyst Targets | 4 FY2025 basis-labelled comparison cards + dual-mode interactive strip plot (`% Upside vs. Price` / `Rp / Share Scale`) displaying all 5 AMRT methods and all 10 BBRI calls (8 included 12m fundamental + 2 dashed excluded calls). | `07_bbri_targets.sql`, `08_cross_company_snapshot.sql`, `bbri_analyst_targets.csv` |

**Minor rounding fixes applied during SQLite audit:**
- BBRI FY2022 NII displays exact rounded `Rp124.6T` (`124,597,073 mn`), fixing `124.5` from the older draft.
- BBRI FY2024 Attributable Net Income displays exact rounded `Rp59.9T` (`59,944,649 mn`), fixing `60.0` from the older draft.

---

## 4. Verification Checklist for GitHub Push

Run these commands from the repository root before pushing to `main`:

```bash
python db/checks.py       # Expect: 16 / 16 PASS
python db/run_queries.py  # Expect: 8 / 8 queries return rows
python db/run_queries.py --json --out /tmp/sample-check.json
python -m pytest tests -q # Expect: all non-workbook tests pass
```

After pushing to `main`, `.github/workflows/ci.yml` will automatically run CI checks and deploy the updated interactive demo to GitHub Pages (`https://forlorn0x.github.io/amrt-bbri-research/`).
