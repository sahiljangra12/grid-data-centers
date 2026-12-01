"""Stage 2 inputs for the forecast-accuracy study.

1. Downloads every PJM Load Forecast Report (January 2019-2026) plus the 2026 accuracy
   report, and writes the text of every page to forecast/pages/<file>/p###.txt so the
   tables can be parsed and checked offline.
2. Downloads EIA-930 PJM sub-region (zone) hourly demand and writes realized energy and
   peaks by zone-year and zone-month to forecast/data/.

Runs in GitHub Actions (pjm.com and eia.gov are reachable there):  python forecast/fetch.py
"""
from __future__ import annotations

import json
import sys
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd
import pdfplumber
import requests

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(ROOT / "src"))
import config as C  # noqa: E402
from fetch_data import download, load_subregion  # noqa: E402

RAW, PAGES, DATA = HERE / "raw", HERE / "pages", HERE / "data"
for d in (RAW, PAGES, DATA):
    d.mkdir(exist_ok=True)

H = {"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) "
                   "Chrome/126 Safari/537.36", "Accept": "*/*"}
B = "https://www.pjm.com/-/media/"
PDFS = {f"{y}-load-report.pdf": B + f"DotCom/library/reports-notices/load-forecast/{y}-load-report.pdf"
        for y in range(2019, 2027)}
PDFS["2026-load-forecast-accuracy-report.pdf"] = (
    B + "DotCom/planning/res-adeq/load-forecast/2026-load-forecast-accuracy-report.pdf")


def pjm_reports(log: dict) -> None:
    for name, url in PDFS.items():
        dest = RAW / name
        try:
            if not dest.exists():
                r = requests.get(url, headers=H, timeout=120)
                if r.status_code != 200 or not r.content.startswith(b"%PDF"):
                    log["pdfs"][name] = {"ok": False, "status": r.status_code}
                    continue
                dest.write_bytes(r.content)
            out = PAGES / dest.stem
            out.mkdir(exist_ok=True)
            with pdfplumber.open(dest) as pdf:
                for i, page in enumerate(pdf.pages, start=1):
                    (out / f"p{i:03d}.txt").write_text(page.extract_text() or "")
                log["pdfs"][name] = {"ok": True, "url": url, "pages": len(pdf.pages),
                                     "bytes": dest.stat().st_size}
            print(f"  {name}: {log['pdfs'][name]['pages']} pages", flush=True)
        except Exception as exc:  # noqa: BLE001
            log["pdfs"][name] = {"ok": False, "error": str(exc)[:200]}


def eia_zones(log: dict) -> None:
    """Zone energy and peaks by calendar year and month (Eastern time), after the same
    cleaning as the main study: impossible values and spikes outside 0.4-2.5x the 7-day
    rolling median are removed, gaps of up to 6 hours interpolated. Energy is the mean
    hourly load times the hours in the period, so a few missing hours do not bias it."""
    from analysis import clean_hourly
    this_year = datetime.now(timezone.utc).year
    parts = []
    for year in range(C.START_YEAR, this_year + 1):
        for half in C.HALVES:
            path = download("SUBREGION", year, half)
            if path is None:
                continue
            parts.append(load_subregion(path))
            log["eia_files"].append(path.name)
    sub = pd.concat(parts, ignore_index=True)
    wide = sub.pivot_table(index="utc", columns="zone", values="demand", aggfunc="last")
    clean, report = clean_hourly(wide)
    log["eia_cleaning"] = report
    # EIA stamps the end of each hour (UTC); assign each hour to the Eastern-time period it starts in.
    et = (clean.index - pd.Timedelta(hours=1)).tz_localize("UTC").tz_convert("America/New_York")
    long = clean.set_axis(et).rename_axis("et").reset_index().melt(
        id_vars="et", var_name="zone", value_name="mw")
    for key, per, name in (("year", "Y", "eia_zone_annual.csv"), ("month", "M", "eia_zone_monthly.csv")):
        long[key] = long["et"].dt.tz_localize(None).dt.to_period(per).astype(str)
        g = long.groupby(["zone", key])["mw"]
        out = pd.DataFrame({"mean_mw": g.mean(), "peak_mw": g.max(), "hours": g.count()}).reset_index()
        p = pd.PeriodIndex(out[key], freq=per)
        hrs = (p.end_time - p.start_time).total_seconds().round() / 3600
        out["hours_in_period"] = hrs.astype(int)
        out["coverage"] = out["hours"] / out["hours_in_period"]
        out["energy_gwh"] = out["mean_mw"] * out["hours_in_period"] / 1000
        out.round(4).to_csv(DATA / name, index=False)
    log["eia_last_hour_et"] = str(et.max())


def main() -> None:
    log = {"run_utc": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M"), "pdfs": {},
           "eia_files": []}
    pjm_reports(log)
    eia_zones(log)
    (DATA / "fetch_log.json").write_text(json.dumps(log, indent=1))


if __name__ == "__main__":
    main()
