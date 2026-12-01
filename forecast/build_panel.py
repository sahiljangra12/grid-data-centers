"""Build the forecast-error panel for the forecast-accuracy study (stage 2).

One row per (zone z, forecast vintage v, target year t), with h = t - v, for complete
calendar years t <= LAST_YEAR. Sample rules and the treatment definition are fixed in
forecast/addendum.tex before any estimation. This script builds the panel and data-quality
checks only; it does not compare adjusted with unadjusted zones.

Run after fetch.py and parse_tables.py:  python forecast/build_panel.py
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
DATA = HERE / "data"
LAST_YEAR = 2025            # last complete calendar year of EIA data

# PJM forecast zone -> EIA-930 PJM sub-region code.
CROSSWALK = {"AE": "AE", "AEP": "AEP", "APS": "AP", "ATSI": "ATSI", "BGE": "BC", "COMED": "CE",
             "DAYTON": "DAY", "DEOK": "DEOK", "DLCO": "DUQ", "DOM": "DOM", "DPL": "DPL",
             "EKPC": "EKPC", "JCPL": "JC", "METED": "ME", "PECO": "PE", "PENLC": "PN",
             "PEPCO": "PEP", "PL": "PL", "PS": "PS", "RECO": "RECO"}
# Rule 1: zones without a separate EIA-930 series (UGI, OVEC) are not in the crosswalk.
MIN_COVERAGE = 0.95          # Rule 2: every year of the zone's EIA series must reach this
DOSE_CUTOFF = 0.05           # secondary binary treatment: adjustment >= 5% of forecast peak
SUMMER = (6, 7, 8, 9)        # PJM summer season, June-September


def load() -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    f = pd.read_csv(DATA / "pjm_forecasts.csv")
    ea = pd.read_csv(DATA / "eia_zone_annual.csv")
    em = pd.read_csv(DATA / "eia_zone_monthly.csv")
    return f, ea, em


def realized(ea: pd.DataFrame, em: pd.DataFrame) -> tuple[pd.DataFrame, dict]:
    ea = ea[ea["year"].astype(int) <= LAST_YEAR].copy()
    ea["year"] = ea["year"].astype(int)
    cov = ea.groupby("zone")["coverage"].min()
    dropped = {z: f"EIA coverage {c:.1%} in its worst year (< {MIN_COVERAGE:.0%})"
               for z, c in cov.items() if c < MIN_COVERAGE}
    em = em.assign(year=em["month"].str[:4].astype(int), mon=em["month"].str[5:7].astype(int))
    summer = (em[em["mon"].isin(SUMMER) & (em["year"] <= LAST_YEAR)]
              .groupby(["zone", "year"])["peak_mw"].max().rename("real_summer_peak_mw"))
    out = (ea.set_index(["zone", "year"])[["energy_gwh", "coverage"]]
           .rename(columns={"energy_gwh": "real_energy_gwh", "coverage": "eia_coverage"})
           .join(summer).reset_index())
    return out, dropped


def build() -> tuple[pd.DataFrame, dict]:
    f, ea, em = load()
    real, dropped = realized(ea, em)
    wide = (f[f["zone"].isin(CROSSWALK)]
            .pivot_table(index=["zone", "vintage", "target_year"], columns="table", values="value")
            .rename(columns={"E-1": "fc_energy_gwh", "B-1": "fc_summer_peak_mw", "B-9": "adj_mw"})
            .reset_index())
    wide["adj_mw"] = wide["adj_mw"].fillna(0.0)
    wide = wide[wide["target_year"] <= LAST_YEAR]
    wide["eia_zone"] = wide["zone"].map(CROSSWALK)
    panel = wide.merge(real, left_on=["eia_zone", "target_year"], right_on=["zone", "year"],
                       how="left", suffixes=("", "_eia")).drop(columns=["zone_eia", "year"])
    panel["h"] = panel["target_year"] - panel["vintage"]
    # Outcome: log error, realized minus forecast (negative = forecast too high).
    panel["e_energy"] = np.log(panel["real_energy_gwh"] / panel["fc_energy_gwh"])
    panel["e_peak"] = np.log(panel["real_summer_peak_mw"] / panel["fc_summer_peak_mw"])
    # Treatment, from PJM's own Table B-9 for the same vintage and target year.
    panel["adj_share"] = panel["adj_mw"].clip(lower=0) / panel["fc_summer_peak_mw"]
    panel["adjusted"] = (panel["adj_share"] >= DOSE_CUTOFF).astype(int)
    panel["in_sample"] = ~panel["zone"].isin(
        [p for p, e in CROSSWALK.items() if e in dropped])
    cols = ["zone", "eia_zone", "vintage", "target_year", "h", "fc_energy_gwh", "real_energy_gwh",
            "e_energy", "fc_summer_peak_mw", "real_summer_peak_mw", "e_peak", "adj_mw",
            "adj_share", "adjusted", "eia_coverage", "in_sample"]
    panel = panel[cols].sort_values(["zone", "vintage", "target_year"]).reset_index(drop=True)
    return panel, {CROSSWALK_inv(e): why for e, why in dropped.items()}


def CROSSWALK_inv(eia: str) -> str:  # noqa: N802
    return next(p for p, e in CROSSWALK.items() if e == eia)


def checks(panel: pd.DataFrame, dropped: dict) -> dict:
    s = panel[panel["in_sample"]]
    pre = s[(s["vintage"] <= 2021) & (s["h"] == 0)]
    offset = pre.pivot(index="zone", columns="vintage", values="e_energy") * 100
    return {
        "last_complete_year": LAST_YEAR,
        "excluded_zones": {"UGI": "no separate EIA-930 series", "OVEC": "no separate EIA-930 series",
                           **dropped},
        "zones_in_sample": sorted(s["zone"].unique().tolist()),
        "rows": int(len(s)),
        "rows_by_horizon": s.groupby("h").size().to_dict(),
        "adjusted_cells_by_horizon": s.groupby("h")["adjusted"].sum().astype(int).to_dict(),
        "adjusted_zone_vintages_h1": sorted(
            f"{z} {v}" for z, v in s[(s["h"] == 1) & (s["adjusted"] == 1)][["zone", "vintage"]]
            .itertuples(index=False)),
        "missing_outcomes": int(s["e_energy"].isna().sum() + s["e_peak"].isna().sum()),
        # Level offsets between EIA and PJM zone definitions, before any data-center adjustment
        # (vintages 2019-2021, same-year forecast). A constant offset is absorbed by zone effects;
        # what matters is its stability.
        "pre2022_level_offset_pct": {z: {"mean": round(float(r.mean()), 2),
                                         "sd": round(float(r.std(ddof=1)), 2)}
                                     for z, r in offset.iterrows()},
    }


def main() -> None:
    panel, dropped = build()
    panel.round(6).to_csv(DATA / "panel.csv", index=False)
    c = checks(panel, dropped)
    (DATA / "panel_checks.json").write_text(json.dumps(c, indent=1))
    print(json.dumps({k: v for k, v in c.items() if k != "pre2022_level_offset_pct"}, indent=1))


if __name__ == "__main__":
    main()
