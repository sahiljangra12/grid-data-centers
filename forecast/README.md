# Forecast-accuracy study: did the forecast load arrive?

Follow-up to the grid study. Tests PJM's January zonal load forecasts (2019-2026 vintages)
against EIA-930 metered demand, comparing zones whose forecasts carry large-load
(data center) adjustments with zones whose forecasts do not.

| Stage | Status | Output |
|---|---|---|
| 1. Plan and feasibility | done, 22 Nov 2026 | `plan.pdf` |
| 2. Literature check, extraction, zone reconciliation, sample rules | done, 1 Dec 2026 | `addendum.pdf`, `literature.md`, `data/panel.csv` |
| 3. Main estimates (randomization inference, event study, growth test) | done, 1 Dec 2026 | `data/results.json` |
| 4. Robustness, 2026 preview, capacity-cost illustration, report | done, 1 Dec 2026 | `report.pdf` |
| Re-run with each new January forecast and full year of metered load | next: January 2027 | |

Pipeline (runs in GitHub Actions; `pjm.com` and `eia.gov` are reachable there):

1. `fetch.py`: downloads the eight PJM reports (page text to `pages/`) and EIA-930 zone data, cleaned as in the main study (`data/eia_zone_annual.csv`, `data/eia_zone_monthly.csv`).
2. `parse_tables.py`: tables E-1, B-1 and B-9 for every vintage (`data/pjm_forecasts.csv`).
3. `build_panel.py`: the zone x vintage x target-year panel and its checks (`data/panel.csv`, `data/panel_checks.json`).
4. `estimate.py`: all estimates (`data/results.json`).
5. `build_report.py`: figures and the LaTeX report (`report.pdf`, copied to `docs/forecast-report.pdf`).

Each January, add the new vintage's Excel tables to `raw/` (and its year to `parse_tables.py`) and re-run.
