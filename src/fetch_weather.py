"""Daily temperature for each PJM zone, for weather controls.

Source: Open-Meteo historical weather API (ERA5 / ERA5-Land reanalysis), free, no key.
Each zone is represented by one to four of its main load centres, weighted equally.
The result is cached in data/weather/zone_weather_daily.csv (committed, about 2 MB);
later runs only download the days that are new. Run:  python src/fetch_weather.py
"""
from __future__ import annotations

import sys
import time
from datetime import date, timedelta
from pathlib import Path

import pandas as pd
import requests

sys.path.insert(0, str(Path(__file__).resolve().parent))
import config as C  # noqa: E402

URL = "https://archive-api.open-meteo.com/v1/archive"
HEADERS = {"User-Agent": "grid-data-centers research pipeline"}
WEATHER_FILE = C.WEATHER_FILE

# Main load centres of each PJM zone (EIA-930 sub-region codes), latitude and longitude.
ZONE_POINTS: dict[str, list[tuple[str, float, float]]] = {
    "AE": [("Atlantic City", 39.36, -74.42), ("Vineland", 39.49, -75.03)],
    "AEP": [("Columbus", 39.96, -83.00), ("Charleston WV", 38.35, -81.63),
            ("Roanoke", 37.27, -79.94), ("Fort Wayne", 41.08, -85.14)],
    "AP": [("Hagerstown", 39.64, -77.72), ("Morgantown", 39.63, -79.96)],
    "ATSI": [("Cleveland", 41.50, -81.69), ("Akron", 41.08, -81.52), ("Toledo", 41.66, -83.56)],
    "BC": [("Baltimore", 39.29, -76.61)],
    "CE": [("Chicago", 41.88, -87.63), ("Rockford", 42.27, -89.09)],
    "DAY": [("Dayton", 39.76, -84.19)],
    "DEOK": [("Cincinnati", 39.10, -84.51)],
    "DOM": [("Ashburn", 39.04, -77.49), ("Richmond", 37.54, -77.44), ("Norfolk", 36.85, -76.29)],
    "DPL": [("Wilmington DE", 39.74, -75.55), ("Salisbury MD", 38.37, -75.60)],
    "DUQ": [("Pittsburgh", 40.44, -80.00)],
    "EKPC": [("Lexington KY", 38.04, -84.50)],
    "JC": [("Morristown", 40.80, -74.48), ("Toms River", 39.95, -74.20)],
    "ME": [("Reading", 40.34, -75.93), ("York", 39.96, -76.73)],
    "PE": [("Philadelphia", 39.95, -75.17)],
    "PEP": [("Washington DC", 38.91, -77.04)],
    "PL": [("Allentown", 40.60, -75.49), ("Harrisburg", 40.27, -76.88)],
    "PN": [("Erie", 42.13, -80.09), ("Johnstown", 40.33, -78.92)],
    "PS": [("Newark", 40.74, -74.17)],
    "RECO": [("Mahwah", 41.09, -74.14)],
}

BASE_F = 65.0  # degree-day base, the U.S. convention


def fetch_point(lat: float, lon: float, start: str, end: str) -> pd.DataFrame:
    params = {"latitude": lat, "longitude": lon, "start_date": start, "end_date": end,
              "daily": "temperature_2m_mean,temperature_2m_max",
              "temperature_unit": "fahrenheit", "timezone": "America/New_York"}
    for attempt in range(5):
        try:
            r = requests.get(URL, params=params, headers=HEADERS, timeout=120)
            if r.status_code == 429:
                # Daily limit reached: keep the cached file and try again next run.
                raise RuntimeError("Open-Meteo rate limit reached")
            r.raise_for_status()
            d = r.json()["daily"]
            return pd.DataFrame({"date": pd.to_datetime(d["time"]),
                                 "tmean": d["temperature_2m_mean"],
                                 "tmax": d["temperature_2m_max"]})
        except (requests.RequestException, KeyError, ValueError) as exc:
            print(f"  retry {attempt + 1} ({lat},{lon}): {exc}", flush=True)
            time.sleep(10 * (attempt + 1))
    raise RuntimeError(f"Open-Meteo unreachable for {lat},{lon}")


def main() -> int:
    end = (date.today() - timedelta(days=6)).isoformat()   # reanalysis lags about five days
    old = None
    start = f"{C.START_YEAR}-01-01"
    if WEATHER_FILE.exists():
        old = pd.read_csv(WEATHER_FILE, parse_dates=["date"])
        start = (old["date"].max() - pd.Timedelta(days=10)).date().isoformat()
    if start >= end:
        print("Weather is up to date.")
        return 0
    rows = []
    for zone, points in ZONE_POINTS.items():
        try:
            frames = [fetch_point(lat, lon, start, end) for _, lat, lon in points]
        except RuntimeError as exc:
            print(f"Stopping early, cached weather kept: {exc}")
            return 0
        z = pd.concat(frames).groupby("date", as_index=False).mean()
        z.insert(0, "zone", zone)
        rows.append(z)
        print(f"  {zone}: {len(points)} points, {len(z)} days", flush=True)
        time.sleep(1)
    new = pd.concat(rows, ignore_index=True)
    if old is not None:
        new = pd.concat([old, new]).drop_duplicates(["zone", "date"], keep="last")
    new = new.dropna(subset=["tmean"]).sort_values(["zone", "date"])
    new["cdd"] = (new["tmean"] - BASE_F).clip(lower=0)
    new["hdd"] = (BASE_F - new["tmean"]).clip(lower=0)
    WEATHER_FILE.parent.mkdir(parents=True, exist_ok=True)
    new.round(2).to_csv(WEATHER_FILE, index=False, date_format="%Y-%m-%d")
    print(f"Saved {len(new):,} zone-days, {new['date'].min().date()} to {new['date'].max().date()}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
