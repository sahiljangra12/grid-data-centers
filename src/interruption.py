"""How often would a non-firm data center actually be interrupted?

Under non-firm ("interruptible", "connect and manage") service, a new data center may draw
power except when the grid is stressed. The cost and the attraction of that deal turn on how
often, how long and when the interruptions come. This module measures that on metered load.

Design (a pilot, deliberately simple and transparent)
  * Grid stress is proxied by load: an hour is stressed when load exceeds a fixed level L.
    The existing grid has already served its 2019-2025 peak, so L = 100% of that peak is the
    loosest rule (the "headroom" idea used by Norris et al., Duke, 2025). Because reserve
    margins are tightening, stricter rules at 97.5% and 95% of the peak are reported as well.
  * New non-firm load of D MW runs flat, 24 hours a day, as AI data centers largely do.
  * Each historical year (2019-2025) is replayed as a "weather year" on today's load: the year's
    hourly load is shifted up or down so its average matches the latest full year, keeping
    that year's weather-driven ups and downs. The new load is added on top, and the non-firm
    load is cut back in every hour where the total would exceed L, by just enough to bring
    the total back to L.
  * Isolated one-hour spikes (more than 8% above both neighbouring hours) are treated as
    metering errors and left out before the peak is taken.
  * Measured for each D: hours with any cut, separate events (runs of consecutive cut hours),
    the longest event, the share of the non-firm energy that is lost, and when cuts happen.
  * Done for PJM as a whole (system stress) and for the AEP and Dominion zones (local stress).

What this leaves out: prices, transmission limits inside a zone, new generation, battery and
backup power on site, and growth in other load. The result is a "today's grid, today's
weather" baseline, not a forecast.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

LEVELS = (100.0, 97.5, 95.0)   # % of the 2019-2025 peak
YEARS = (2019, 2025)
LOCAL_TZ = "America/New_York"


def _events(cut: np.ndarray) -> np.ndarray:
    """Lengths of runs of consecutive True values."""
    if not cut.any():
        return np.array([], dtype=int)
    d = np.diff(np.concatenate([[0], cut.astype(int), [0]]))
    return np.flatnonzero(d == -1) - np.flatnonzero(d == 1)


def replay(load: pd.Series, level: float, added_mw: float) -> dict:
    """One weather year: interruptions for added_mw of flat non-firm load."""
    x = load.dropna().values
    excess = np.clip(x + added_mw - level, 0, None)
    curtailed = np.minimum(excess, added_mw)
    cut = curtailed > 0
    ev = _events(cut)
    total = added_mw * len(x)
    return {"hours": int(cut.sum()), "events": int(len(ev)),
            "longest_h": int(ev.max()) if len(ev) else 0,
            "energy_lost_pct": float(100 * curtailed.sum() / total) if total > 0 else 0.0,
            "max_cut_mw": float(curtailed.max()) if len(x) else 0.0,
            "mask": cut, "index": load.dropna().index}


def _despike(load: pd.Series) -> pd.Series:
    prev, nxt = load.shift(1), load.shift(-1)
    spike = (load > 1.08 * prev) & (load > 1.08 * nxt)
    return load.mask(spike).dropna()


def weather_years(load: pd.Series) -> tuple[dict[int, pd.Series], float, int]:
    """Each full year 2019-2025 shifted to the latest full year's average; and the peak level."""
    load = _despike(load.dropna())
    window = load[(load.index.year >= YEARS[0]) & (load.index.year <= YEARS[1])]
    years = [y for y in range(YEARS[0], YEARS[1] + 1) if (window.index.year == y).sum() >= 24 * 330]
    ref = years[-1]
    ref_mean = float(window[window.index.year == ref].mean())
    shifted = {}
    for y in years:
        s = window[window.index.year == y]
        shifted[y] = s + (ref_mean - float(s.mean()))
    return shifted, float(window.max()), ref


def _pool(shifted: dict[int, pd.Series], level: float, added: float) -> list[dict]:
    return [replay(shifted[y], level, added) for y in shifted]


def profile(load: pd.Series, added: list[float], label: str) -> dict:
    """Interruptions for each added load level and each threshold, over 2019-2025 weather years."""
    shifted, peak, ref = weather_years(load)
    years = list(shifted)
    out = {"label": label, "added_mw": [int(a) for a in added], "years": years,
           "reference_year": ref, "peak_mw": round(peak, 0),
           "reference_mean_mw": round(float(shifted[ref].mean()), 0), "thresholds": {}}
    for p in LEVELS:
        level = peak * p / 100
        base = _pool(shifted, level, 1.0)
        rows = []
        for a in added:
            per = _pool(shifted, level, a)
            hours = np.array([d["hours"] for d in per])
            rows.append({
                "added_mw": int(a),
                "hours_mean": round(float(hours.mean()), 1), "hours_max": int(hours.max()),
                "events_mean": round(float(np.mean([d["events"] for d in per])), 1),
                "longest_h_max": int(max(d["longest_h"] for d in per)),
                "energy_lost_pct_mean": round(float(np.mean([d["energy_lost_pct"] for d in per])), 3),
                "energy_lost_pct_max": round(float(max(d["energy_lost_pct"] for d in per)), 3),
                "by_year_hours": {int(y): int(d["hours"]) for y, d in zip(years, per)},
            })
        out["thresholds"][str(p)] = {"level_mw": round(level, 0), "rows": rows,
                                    "hours_already_above_mean": round(float(np.mean([d["hours"] for d in base])), 1)}
    return out


def timing(load: pd.Series, level: float, added_mw: float) -> dict:
    """When the cuts fall: by month and by local hour of day, averaged over the weather years."""
    shifted, _, _ = weather_years(load)
    hits = []
    for y, s in shifted.items():
        res = replay(s, level, added_mw)
        idx = pd.DatetimeIndex(res["index"]).tz_localize("UTC").tz_convert(LOCAL_TZ)
        hits.append(idx[res["mask"]])
    hits = hits[0].append(hits[1:]) if len(hits) > 1 else hits[0]
    n = len(shifted)
    return {"added_mw": int(added_mw), "level_mw": round(level, 0),
            "by_month": [round(float((hits.month == m).sum() / n), 1) for m in range(1, 13)],
            "by_hour": [round(float((hits.hour == h).sum() / n), 1) for h in range(24)],
            "summer_share_pct": round(float(100 * hits.month.isin([6, 7, 8]).mean()), 1) if len(hits) else None,
            "winter_share_pct": round(float(100 * hits.month.isin([12, 1, 2]).mean()), 1) if len(hits) else None}


def headroom_at(load: pd.Series, level: float, target_lost_pct: float, step: float) -> float:
    """Largest flat non-firm load whose average yearly energy loss stays at or under the target."""
    shifted, _, _ = weather_years(load)
    best, a = 0.0, step
    limit = 0.6 * float(np.mean([s.mean() for s in shifted.values()]))
    while a < limit:
        lost = np.mean([d["energy_lost_pct"] for d in _pool(shifted, level, a)])
        if lost > target_lost_pct:
            break
        best, a = a, a + step
    return best


def run(zone_clean: pd.DataFrame, core: list[str], zones: dict[str, str]) -> dict:
    pjm = zone_clean[core].sum(axis=1, min_count=len(core))
    systems = {"PJM": (pjm, "All of PJM (system stress)", [2000, 5000, 10000, 15000, 20000, 30000], 500)}
    for z, label in zones.items():
        if z in zone_clean:
            systems[z] = (zone_clean[z], f"{label} (local stress)", [500, 1000, 2000, 3000, 5000, 8000], 100)
    out = {"method": "flat non-firm load added to metered 2019-2025 load; cut when total exceeds a fixed share of the 2019-2025 peak",
           "levels_pct_of_peak": list(LEVELS), "years": list(YEARS), "systems": {}}
    for key, (load, label, added, step) in systems.items():
        prof = profile(load, added, label)
        prof["timing"] = timing(load, prof["thresholds"]["100.0"]["level_mw"], added[2])
        prof["headroom_mw"] = {
            lvl: {f"{t}": round(headroom_at(load, prof["thresholds"][lvl]["level_mw"], t, step), 0)
                  for t in (0.25, 0.5, 1.0)}
            for lvl in prof["thresholds"]}
        out["systems"][key] = prof
    return out


SLIDER_MAX = {"PJM": 30000, "zone": 6000}


def export_series(zone_clean: pd.DataFrame, core: list[str], zones: dict[str, str]) -> dict:
    """The hours the website's what-if simulator needs, so it can recompute cuts in the browser.

    For each area and weather year (shifted to today's load level), only hours whose load is
    within the largest slider value of the strictest stress level are kept: no other hour can
    ever be cut. Hours are stored as offsets from the year's first hour (UTC), delta-encoded.
    """
    pjm = zone_clean[core].sum(axis=1, min_count=len(core))
    systems = {"PJM": (pjm, SLIDER_MAX["PJM"])}
    for z in zones:
        if z in zone_clean:
            systems[z] = (zone_clean[z], SLIDER_MAX["zone"])
    out = {"levels_pct_of_peak": list(LEVELS), "systems": {}}
    for key, (load, dmax) in systems.items():
        shifted, peak, ref = weather_years(load)
        floor = peak * min(LEVELS) / 100 - dmax
        years = {}
        for y, s in shifted.items():
            start = pd.Timestamp(f"{y}-01-01")
            keep = s[s > floor]
            offs = ((keep.index - start) / pd.Timedelta(hours=1)).astype(int).to_numpy()
            years[str(y)] = {"hours_in_year": int(len(s)),
                             "h": np.diff(offs, prepend=0).astype(int).tolist(),
                             "mw": np.round(keep.to_numpy()).astype(int).tolist()}
        out["systems"][key] = {"peak_mw": round(peak), "reference_year": ref, "max_added_mw": dmax,
                               "years": years}
    return out
