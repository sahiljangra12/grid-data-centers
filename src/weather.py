"""Weather controls: does the zone result survive once each zone's own temperature is accounted for?

Each zone gets its own temperature response, estimated only on 2019-2022 months:

    log(load_m) = month effects + trend + b_c * CDD_m + b_h * HDD_m + e

CDD and HDD are monthly sums of cooling and heating degree days (base 65 F) at the zone's
main load centres (src/fetch_weather.py). Each month's load is then put back on a normal-weather
footing by removing b_c * (CDD_m - normal CDD for that calendar month) and the same for HDD,
where "normal" is the 2019-2022 average. The synthetic control and growth trends are then
re-run on the weather-normalised series and compared with the unadjusted results.
"""
from __future__ import annotations

import numpy as np
import pandas as pd
import statsmodels.api as sm

WEATHER_COLUMNS = ("cdd", "hdd")


def monthly_degree_days(weather: pd.DataFrame) -> dict[str, pd.DataFrame]:
    """Zone-by-month sums of CDD and HDD (wide tables, month-start index)."""
    w = weather.copy()
    w["month"] = w["date"].dt.to_period("M").dt.to_timestamp()
    g = w.groupby(["month", "zone"])
    days = g.size().unstack()
    full = days.index.days_in_month.values[:, None]
    ok = days.values >= full - 2          # allow two missing days, then scale up
    out = {}
    for col in WEATHER_COLUMNS:
        s = g[col].sum().unstack()
        s = s * (full / days.values)
        out[col] = s.where(ok)
    return out


def fit_zone(load: pd.Series, cdd: pd.Series, hdd: pd.Series, t0: pd.Timestamp) -> dict | None:
    """Estimate the zone's temperature response on pre-period months only."""
    df = pd.concat({"y": np.log(load), "cdd": cdd, "hdd": hdd}, axis=1).dropna()
    pre = df[df.index < t0]
    if len(pre) < 30:
        return None
    t = (pre.index - t0).days / 365.25
    months = pd.get_dummies(pre.index.month, prefix="m", drop_first=True, dtype=float)
    months.index = pre.index
    X = sm.add_constant(pd.concat([pd.Series(t, index=pre.index, name="t"),
                                   pre[["cdd", "hdd"]] / 100, months], axis=1))
    fit = sm.OLS(pre["y"], X).fit(cov_type="HAC", cov_kwds={"maxlags": 6})
    X0 = X.drop(columns=["cdd", "hdd"])
    r2_without = sm.OLS(pre["y"], X0).fit().rsquared
    return {"b_cdd": float(fit.params["cdd"]), "b_hdd": float(fit.params["hdd"]),
            "se_cdd": float(fit.bse["cdd"]), "se_hdd": float(fit.bse["hdd"]),
            "r2": float(fit.rsquared), "r2_without_weather": float(r2_without),
            "n_months": int(len(pre))}


def normalise(monthly_mean: pd.DataFrame, dd: dict[str, pd.DataFrame], t0: pd.Timestamp
              ) -> tuple[pd.DataFrame, dict]:
    """Weather-normalised monthly mean load for every zone with weather data."""
    out, coefs = {}, {}
    for z in monthly_mean.columns:
        if z not in dd["cdd"].columns:
            continue
        load = monthly_mean[z]
        cdd = dd["cdd"][z].reindex(load.index)
        hdd = dd["hdd"][z].reindex(load.index)
        fit = fit_zone(load, cdd, hdd, t0)
        if fit is None:
            continue
        base = (load.index >= pd.Timestamp("2019-01-01")) & (load.index < t0)
        norm_c = cdd[base].groupby(cdd[base].index.month).mean()
        norm_h = hdd[base].groupby(hdd[base].index.month).mean()
        dev_c = (cdd - load.index.month.map(norm_c).values) / 100
        dev_h = (hdd - load.index.month.map(norm_h).values) / 100
        adj = np.log(load) - fit["b_cdd"] * dev_c - fit["b_hdd"] * dev_h
        out[z] = np.exp(adj)
        coefs[z] = fit
    return pd.DataFrame(out), coefs
