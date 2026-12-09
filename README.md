# Grid / Data Centers

**Are data centers changing the U.S. power grid, and what does the extra demand cost in carbon?**

A statistical study of every hour of public grid data from January 2019 to today.

**Website:** https://sahiljangra12.github.io/grid-data-centers/

Pages: [overview](https://sahiljangra12.github.io/grid-data-centers/) ·
[zones](https://sahiljangra12.github.io/grid-data-centers/zones.html) ·
[twin test](https://sahiljangra12.github.io/grid-data-centers/twin.html) ·
[timing](https://sahiljangra12.github.io/grid-data-centers/timing.html) ·
[regions](https://sahiljangra12.github.io/grid-data-centers/regions.html) ·
[carbon](https://sahiljangra12.github.io/grid-data-centers/carbon.html) ·
[interruptions](https://sahiljangra12.github.io/grid-data-centers/flex.html) ·
[live grid](https://sahiljangra12.github.io/grid-data-centers/live.html) ·
[technical report](https://sahiljangra12.github.io/grid-data-centers/report.html) ·
[what comes next](https://sahiljangra12.github.io/grid-data-centers/next.html)
([PDF](https://sahiljangra12.github.io/grid-data-centers/report.pdf))

## What it finds

The numbers below are from the run of 9 December 2026. The pipeline reruns every Monday, and the
website always shows the latest.

- **Two PJM zones broke away from the other 17.** Demand in the AEP zone (Ohio and Appalachia) went
  from shrinking 0.8% a year to growing 5.5% a year. Dominion (Virginia) went from 3.6% to 7.2%.
  No other zone sped up by more than 2.3 points.
- **AEP sits 15% (about 2.3 GW) above its synthetic control**, after tracking it within 1% for four
  years. It ranks 1 of 18 zones in the placebo test (p = 0.056, the smallest value possible).
- **Dominion sits 31% above its synthetic control, but that started before 2023.** Measured only as
  speed-up beyond its own earlier trend, the gap is 5.4% (about 860 MW), rank 2 of 18. Suggestive,
  not conclusive.
- **Weather does not explain AEP.** With each zone's own temperature response taken out, AEP is still
  15% above its control (rank 1 of 18). Dominion's speed-up shrinks to 3.9% (rank 3 of 18): part of
  it was weather.
- **Both zones' share of PJM load changed slope in mid-2024** (sup-F test, p = 0.001 and p = 0.002).
- **In PJM, one extra MWh of demand adds 0.42 t of CO2; the average MWh carries 0.37.**
- **Supplying the roughly 3.1 GW that is new since 2023 emits about 11.7 Mt of CO2 a year**
  (range 10.8 to 13.6) at PJM's marginal rate.
- **Non-firm data centers: plenty of room system-wide, little where they cluster.** About 23 GW of flat,
  interruptible load fits across PJM while losing at most 0.5% of its energy to cuts, but only
  3.6 GW inside Dominion and 1.8 GW inside AEP (pilot; see the Interruptions page).
- Baseload growth sped up significantly in 3 of 10 large grid regions (PJM, MISO and SPP).

Demand data is by zone, not by customer. The pattern fits data centers in timing, place and load
shape, but the study does not observe them directly.

## Data

U.S. Energy Information Administration, Form EIA-930 (Hourly Electric Grid Monitor): hourly demand
and generation by fuel for 10 balancing authorities, and hourly demand for PJM's zones. Public
domain, no API key needed. About 2.1 million hourly records.

CO2 is estimated from generation with EIA's 2023 national factors (coal 1.050, gas 0.437,
petroleum 1.109 t/MWh).

Temperature: daily mean temperature from the ERA5 reanalysis (Open-Meteo historical weather API, free,
no key) at one to four main load centres per PJM zone, turned into cooling and heating degree days
(base 65 F). Cached in `data/weather/zone_weather_daily.csv` and topped up each run.

## Methods

| Question | Method |
|---|---|
| Did growth change after 2022? | Log demand on month effects and a trend allowed to bend in January 2023; Newey-West errors |
| How far is a zone from where it would have been? | Synthetic control from other PJM zones; placebo zones, leave-one-out refits and a placebo start date |
| When did the trend bend? | Sup-F test for a slope change at an unknown date; moving-block bootstrap, 999 draws |
| How dirty is the next MWh? | Hourly first differences of CO2 on demand with wind and solar controls; HAC errors, 24 lags |
| Is it weather? | Each zone's demand fitted on 2019-22 with degree days, put on normal weather, synthetic control and trends re-run |
| How often would non-firm load be cut? | 2019-2025 weather years replayed at today's load level; flat new load cut above 100%, 97.5% or 95% of peak (Norris et al. 2025 headroom idea, also by zone) |

Dominion was chosen as the zone of interest in advance. AEP was not: it surfaced from the
zone-by-zone comparison, and is reported as such. Each is kept out of the other's comparison pool.

## Limits

- With 17 comparison zones the smallest possible placebo p-value is 0.056.
- One emission factor per fuel misses differences between efficient and inefficient plants.
- Emissions are counted inside each region; imported power is not traced to its source.
- Weather enters through monthly degree days at a few cities per zone, not hourly temperature everywhere.
- The interruption pilot uses load as the stress signal; prices, transmission limits, imports, new
  generation and on-site batteries are left out, and a zone's past peak is only a proxy for its limit.

## Run it

```bash
pip install -r requirements.txt
python -m pytest -q          # tests on synthetic data with known answers
python src/fetch_data.py     # downloads about 1 GB from EIA, keeps two parquet files (not committed)
python src/fetch_weather.py  # daily temperature per zone (Open-Meteo), cached in data/weather/
python src/analysis.py       # writes docs/data/results.json
python report/build_report.py  # figures + LaTeX report -> docs/report.pdf (needs pdflatex)
python -m http.server -d docs 8000
```

## Layout

```
src/fetch_data.py    download and reduce the EIA-930 bulk files
src/fetch_weather.py daily temperature for each PJM zone
src/analysis.py      cleaning, models, results.json
src/weather.py       weather normalisation (degree-day response per zone)
src/interruption.py  non-firm load interruption pilot
src/config.py        regions, dates, emission factors
report/              LaTeX technical report: template, figures and the script that fills it from results.json
tests/               synthetic grid with planted effects; checks the models recover them
docs/                the website (eleven pages, shared assets/site.css and assets/site.js) and its results file
.github/workflows/   weekly refresh
```

Sahil, MSE Data Science, Johns Hopkins University.
