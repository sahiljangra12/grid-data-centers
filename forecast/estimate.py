"""Stage 3 and 4 of the forecast-accuracy study: estimates under the rules fixed in
forecast/addendum.tex (1 December 2026), before which no adjusted-vs-unadjusted comparison
was made.

Model (plan, section Design):
    e_zvt = beta * d_zvt + alpha_z + gamma_{v,h} + u_zvt
e_zvt   log(realized / forecast) annual net energy, zone z, vintage v, target year t, h = t - v
d_zvt   share of the forecast summer peak added by PJM large-load adjustments (Table B-9)
alpha_z zone effects (absorb fixed EIA/PJM boundary offsets)
gamma   vintage-by-horizon effects (absorb weather, COVID and other PJM-wide surprises)

beta < 0: forecasts carrying adjustments over-predict relative to unadjusted zones (H1).
Inference (addendum A1): randomization inference, permuting zone labels of the dose paths.

Run:  python forecast/estimate.py   -> forecast/data/results.json
"""
from __future__ import annotations

import json
from pathlib import Path

import sys

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
DATA = HERE / "data"
SEED = 20261201
N_PERM = 5000
HOT = ("DOM", "AEP")


# ---------------------------------------------------------------- least squares with dummies
def design(df: pd.DataFrame, treat_cols: list[str], fe=("zone", "vh")) -> np.ndarray:
    blocks = [df[treat_cols].to_numpy(float)]
    for f in fe:
        blocks.append(pd.get_dummies(df[f], drop_first=(f != fe[0])).to_numpy(float))
    return np.hstack(blocks)


def ols(y: np.ndarray, X: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    b, *_ = np.linalg.lstsq(X, y, rcond=None)
    return b, y - X @ b


def cluster_se(X: np.ndarray, u: np.ndarray, groups: np.ndarray, k: int) -> np.ndarray:
    """CR1 cluster-robust standard errors for the first k coefficients (reference only)."""
    XtX_inv = np.linalg.pinv(X.T @ X)
    meat = np.zeros((X.shape[1], X.shape[1]))
    G = np.unique(groups)
    for g in G:
        s = X[groups == g].T @ u[groups == g]
        meat += np.outer(s, s)
    n, p = X.shape
    c = len(G) / (len(G) - 1) * (n - 1) / (n - p)
    V = c * XtX_inv @ meat @ XtX_inv
    return np.sqrt(np.diag(V)[:k])


def fit(df: pd.DataFrame, y: str, treat: list[str]) -> dict:
    X = design(df, treat)
    b, u = ols(df[y].to_numpy(float), X)
    se = cluster_se(X, u, df["zone"].to_numpy(), len(treat))
    return {"coef": b[: len(treat)], "se_cluster": se, "resid": u, "n": int(len(df))}


# ---------------------------------------------------------------- randomization inference
def permute_dose(df: pd.DataFrame, col: str, mapping: dict) -> pd.Series:
    """Give zone z the dose path (by vintage and target year) of zone mapping[z]."""
    key = df.set_index(["zone", "vintage", "target_year"])[col]
    return pd.Series([key.get((mapping[z], v, t), 0.0)
                      for z, v, t in df[["zone", "vintage", "target_year"]].itertuples(index=False)],
                     index=df.index)


def ri_global(df: pd.DataFrame, y: str, col: str, rng: np.random.Generator) -> dict:
    """Two-sided p-value: share of random zone relabellings with |beta| >= |beta_hat|."""
    zones = sorted(df["zone"].unique())
    beta = fit(df, y, [col])["coef"][0]
    fe = design(df, [], ())  # placeholder to keep shapes clear
    del fe
    # Pre-compute the fixed-effect projection once: beta = (d'M y)/(d'M d), M annihilates FE.
    F = np.hstack([pd.get_dummies(df["zone"]).to_numpy(float),
                   pd.get_dummies(df["vh"], drop_first=True).to_numpy(float)])
    Q, _ = np.linalg.qr(F)
    def resid(a):
        return a - Q @ (Q.T @ a)
    ry = resid(df[y].to_numpy(float))
    key = df.set_index(["zone", "vintage", "target_year"])[col].to_dict()
    cells = list(df[["zone", "vintage", "target_year"]].itertuples(index=False, name=None))
    draws = np.empty(N_PERM)
    for i in range(N_PERM):
        perm = dict(zip(zones, rng.permutation(zones)))
        d = np.array([key.get((perm[z], v, t), 0.0) for z, v, t in cells])
        rd = resid(d)
        draws[i] = (rd @ ry) / (rd @ rd) if rd @ rd > 0 else 0.0
    return {"beta": float(beta), "p_ri": float((np.abs(draws) >= abs(beta) - 1e-12).mean()),
            "placebo_q025": float(np.quantile(draws, 0.025)),
            "placebo_q975": float(np.quantile(draws, 0.975))}


def case_study(df: pd.DataFrame, y: str, zone: str) -> dict:
    """Only `zone` keeps its dose; then the same path is moved to each other zone (placebos).
    Rank 1 = most negative beta (forecast most over-predicted)."""
    zones = sorted(df["zone"].unique())
    key = df.set_index(["zone", "vintage", "target_year"])["adj_share"].to_dict()
    out = {}
    for target in zones:
        d = np.array([key.get((zone, v, t), 0.0) if z == target else 0.0
                      for z, v, t in df[["zone", "vintage", "target_year"]].itertuples(index=False)])
        tmp = df.assign(_d=d)
        out[target] = float(fit(tmp, y, ["_d"])["coef"][0])
    b = out[zone]
    ranked = sorted(out.values())
    rank_neg = ranked.index(b) + 1
    rank_abs = sorted(out.values(), key=lambda x: -abs(x)).index(b) + 1
    return {"beta": b, "rank_most_negative": rank_neg, "rank_abs": rank_abs, "n_zones": len(zones),
            "p_ri_abs": rank_abs / len(zones), "placebos": {k: round(v, 4) for k, v in out.items()}}


# ---------------------------------------------------------------- pieces of the study
def zone_vintage_errors(df: pd.DataFrame) -> pd.DataFrame:
    """Each zone's error net of its fixed offset and of PJM-wide surprises:
    e - alpha_z - gamma_vh from the model without treatment (descriptive, for charts)."""
    X = design(df, [], ("zone", "vh"))
    _, u = ols(df["e_energy"].to_numpy(float), X)
    return df.assign(e_net=u)


def event_study(df: pd.DataFrame) -> dict:
    """Leads and lags for DOM (first vintage with a >=5% one-year-ahead adjustment: 2022) and
    AEP (2024), relative to the vintage before (k = -1). Placebo spread from giving the same
    event dates to every other zone."""
    first = {"DOM": 2022, "AEP": 2024}
    out = {}
    zones = sorted(df["zone"].unique())
    for z, v0 in first.items():
        others = [o for o in zones if o not in HOT]
        res = {}
        for target in [z] + others:
            tmp = df[(~df["zone"].isin(HOT)) | (df["zone"] == target)].copy()
            k = (tmp["vintage"] - v0).where(tmp["zone"] == target)
            ks = sorted(int(x) for x in k.dropna().unique() if x != -1)
            for kk in ks:
                tmp[f"k{kk}"] = (k == kk).astype(float)
            fitd = fit(tmp, "e_energy", [f"k{kk}" for kk in ks])
            res[target] = dict(zip(ks, fitd["coef"]))
        actual = res[z]
        band = {kk: [float(np.quantile([res[o][kk] for o in others], q)) for q in (0.05, 0.95)]
                for kk in actual}
        out[z] = {"first_vintage": v0,
                  "coef": {str(kk): round(float(b), 4) for kk, b in actual.items()},
                  "placebo_90": {str(kk): [round(a, 4), round(b, 4)] for kk, (a, b) in band.items()}}
    return out


def by_horizon(df: pd.DataFrame) -> dict:
    """H2 (descriptive): dose effect allowed to differ by horizon bin."""
    tmp = df.copy()
    bins = {"h0": tmp["h"] == 0, "h1": tmp["h"] == 1, "h2plus": tmp["h"] >= 2}
    cols = []
    for name, m in bins.items():
        tmp[f"d_{name}"] = tmp["adj_share"] * m
        cols.append(f"d_{name}")
    f = fit(tmp, "e_energy", cols)
    treated = {name: int(((tmp["adj_share"] >= 0.05) & m).sum()) for name, m in bins.items()}
    return {name: {"beta": round(float(b), 4), "se_cluster": round(float(s), 4),
                   "cells_5pct": treated[name]}
            for name, b, s in zip(bins, f["coef"], f["se_cluster"])}


def mincer_zarnowitz(df: pd.DataFrame) -> dict:
    """H3 (descriptive): realized growth from the vintage's first year on forecast growth over
    the same span, h >= 1. Using growth from year v cancels fixed boundary offsets."""
    base = df[df["h"] == 0].set_index(["zone", "vintage"])[["fc_energy_gwh", "real_energy_gwh"]]
    g = df[df["h"] >= 1].join(base, on=["zone", "vintage"], rsuffix="_base")
    g["g_fc"] = np.log(g["fc_energy_gwh"] / g["fc_energy_gwh_base"])
    g["g_real"] = np.log(g["real_energy_gwh"] / g["real_energy_gwh_base"])
    out = {}
    for name, m in (("all", g.index == g.index), ("adjusted_5pct", g["adjusted"] == 1),
                    ("unadjusted", g["adj_share"] == 0)):
        s = g[m]
        X = np.column_stack([np.ones(len(s)), s["g_fc"]])
        b, u = ols(s["g_real"].to_numpy(float), X)
        se = cluster_se(X, u, s["zone"].to_numpy(), 2)
        out[name] = {"n": int(len(s)), "intercept": round(float(b[0]), 4),
                     "slope": round(float(b[1]), 3), "se_slope": round(float(se[1]), 3),
                     "mean_fc_growth_pct": round(100 * float(s["g_fc"].mean()), 2),
                     "mean_real_growth_pct": round(100 * float(s["g_real"].mean()), 2)}
    pts = g[["zone", "vintage", "target_year", "h", "g_fc", "g_real", "adjusted"]].copy()
    pts[["g_fc", "g_real"]] = (100 * pts[["g_fc", "g_real"]]).round(2)
    return {"fits": out, "points": pts.to_dict("records")}


def growth_test(df: pd.DataFrame, rng: np.random.Generator) -> dict:
    """Follow-up added after the pre-specified event-study check failed for Dominion (its
    errors were trending before adjustments began, so a zone effect is not a valid baseline).
    Outcome: growth error from the vintage's own first year, h >= 1,
        eg_zvt = log(real_t/real_v) - log(fc_t/fc_v),
    which cancels any fixed EIA/PJM boundary offset without using the zone's history.
    Dose: the adjustment added between year v and year t, as a share of the forecast peak.
    Vintage-by-horizon effects only; randomization inference over zones. Labelled post hoc."""
    base = df[df["h"] == 0].set_index(["zone", "vintage"])[["fc_energy_gwh", "real_energy_gwh",
                                                             "adj_mw", "fc_summer_peak_mw"]]
    g = df[df["h"] >= 1].join(base, on=["zone", "vintage"], rsuffix="_base").copy()
    g["eg"] = (np.log(g["real_energy_gwh"] / g["real_energy_gwh_base"])
               - np.log(g["fc_energy_gwh"] / g["fc_energy_gwh_base"]))
    g["d_growth"] = (g["adj_mw"].clip(lower=0) - g["adj_mw_base"].clip(lower=0)) / g["fc_summer_peak_mw"]
    X = np.column_stack([g["d_growth"], pd.get_dummies(g["vh"]).to_numpy(float)])
    b, u = ols(g["eg"].to_numpy(float), X)
    se = cluster_se(X, u, g["zone"].to_numpy(), 1)
    Q, _ = np.linalg.qr(pd.get_dummies(g["vh"]).to_numpy(float))
    def resid(a):
        return a - Q @ (Q.T @ a)
    ry = resid(g["eg"].to_numpy(float))
    zones = sorted(g["zone"].unique())
    key = g.set_index(["zone", "vintage", "target_year"])["d_growth"].to_dict()
    cells = list(g[["zone", "vintage", "target_year"]].itertuples(index=False, name=None))
    draws = np.empty(N_PERM)
    for i in range(N_PERM):
        perm = dict(zip(zones, rng.permutation(zones)))
        rd = resid(np.array([key.get((perm[z], v, t), 0.0) for z, v, t in cells]))
        draws[i] = (rd @ ry) / (rd @ rd) if rd @ rd > 0 else 0.0
    by_zone = (g.groupby("zone").agg(n=("eg", "size"), mean_growth_error_pct=("eg", "mean"),
                                     mean_dose_pct=("d_growth", "mean"))
               .assign(mean_growth_error_pct=lambda x: (100 * x["mean_growth_error_pct"]).round(2),
                       mean_dose_pct=lambda x: (100 * x["mean_dose_pct"]).round(2)))
    hot = g[g["zone"].isin(HOT)][["zone", "vintage", "target_year", "h", "eg", "d_growth"]].copy()
    hot[["eg", "d_growth"]] = (100 * hot[["eg", "d_growth"]]).round(2)
    return {"n": int(len(g)), "beta": round(float(b[0]), 4), "se_cluster": round(float(se[0]), 4),
            "p_ri": round(float((np.abs(draws) >= abs(b[0]) - 1e-12).mean()), 4),
            "placebo_95": [round(float(np.quantile(draws, q)), 4) for q in (0.025, 0.975)],
            "by_zone": by_zone.reset_index().to_dict("records"),
            "hot_cells": hot.to_dict("records")}


def preview_2026(panel_zones: list[str]) -> dict:
    """Preliminary look at 2026, before the year is complete: metered growth January-October
    2026 over January-October 2025 against PJM's forecast growth 2025->2026 (2025 vintage, h=1,
    and 2026 vintage's 2026 value over 2025 metered energy). Not part of the pre-specified test;
    the full-year figure replaces it in the January 2027 run."""
    m = pd.read_csv(DATA / "eia_zone_monthly.csv")
    m = m[m["month"].str[5:7].astype(int) <= 10]
    m["year"] = m["month"].str[:4].astype(int)
    ytd = m[m["year"].isin([2025, 2026])].groupby(["zone", "year"])["energy_gwh"].sum().unstack()
    f = pd.read_csv(DATA / "pjm_forecasts.csv")
    e1 = f[f["table"] == "E-1"].set_index(["vintage", "zone", "target_year"])["value"]
    b9 = f[f["table"] == "B-9"].set_index(["vintage", "zone", "target_year"])["value"]
    b1 = f[f["table"] == "B-1"].set_index(["vintage", "zone", "target_year"])["value"]
    import build_panel as BP  # crosswalk
    rows = []
    for z in panel_zones:
        ez = BP.CROSSWALK[z]
        real = float(np.log(ytd.loc[ez, 2026] / ytd.loc[ez, 2025]))
        fc25 = float(np.log(e1[(2025, z, 2026)] / e1[(2025, z, 2025)]))
        adj = float(max(b9.get((2025, z, 2026), 0), 0) / b1[(2025, z, 2026)])
        rows.append({"zone": z, "metered_growth_pct": round(100 * real, 2),
                     "forecast_growth_pct": round(100 * fc25, 2),
                     "gap_pct": round(100 * (real - fc25), 2),
                     "adj_share_2026_pct": round(100 * adj, 2)})
    t = pd.DataFrame(rows)
    x, y = t["adj_share_2026_pct"].to_numpy(), t["gap_pct"].to_numpy()
    slope = float(np.polyfit(x, y, 1)[0])
    rng = np.random.default_rng(SEED + 26)
    draws = np.array([np.polyfit(rng.permutation(x), y, 1)[0] for _ in range(N_PERM)])
    hi = t[t["adj_share_2026_pct"] >= 5]
    lo = t[t["adj_share_2026_pct"] == 0]
    return {"months": "January-October", "vintage": 2025, "rows": rows,
            "slope_gap_per_pp_adjustment": round(slope, 3),
            "p_ri": round(float((np.abs(draws) >= abs(slope) - 1e-12).mean()), 4),
            "mean_gap_adjusted_5pct": round(float(hi["gap_pct"].mean()), 2),
            "zones_adjusted_5pct": hi["zone"].tolist(),
            "mean_gap_unadjusted": round(float(lo["gap_pct"].mean()), 2),
            "sd_gap_unadjusted": round(float(lo["gap_pct"].std(ddof=1)), 2)}


PRICE_2026_27 = 329.17   # $/MW-day UCAP, RTO clearing price of the 2026/27 BRA (PJM, 22 July 2025)


def capacity_cost(preview: dict, panel: pd.DataFrame) -> dict:
    """Illustrative only. Converts the 2026 year-to-date shortfall in the zones with a >=5%
    adjustment into average MW, assuming the missing load is flat (as data center load is),
    and prices it at the 2026/27 capacity price for a full delivery year. Ignores the reserve
    margin and the much larger effect of extra forecast load on the clearing price itself."""
    e25 = panel[(panel["target_year"] == 2025) & (panel["h"] == 0)].set_index("zone")["real_energy_gwh"]
    # Count a zone only if its gap lies outside the unadjusted zones' noise (mean - 2 SD).
    cut = preview["mean_gap_unadjusted"] - 2 * preview["sd_gap_unadjusted"]
    rows = []
    for r in preview["rows"]:
        if r["adj_share_2026_pct"] >= 5 and r["gap_pct"] < cut:
            mw = -r["gap_pct"] / 100 * e25[r["zone"]] * 1000 / 8760
            rows.append({"zone": r["zone"], "shortfall_mw": round(mw),
                         "cost_musd": round(mw * PRICE_2026_27 * 365 / 1e6, 1)})
    return {"price_usd_mw_day": PRICE_2026_27, "noise_cut_pct": round(cut, 2), "rows": rows,
            "total_mw": int(sum(r["shortfall_mw"] for r in rows)),
            "total_musd": round(sum(r["cost_musd"] for r in rows), 1)}


def run() -> dict:
    rng = np.random.default_rng(SEED)
    panel = pd.read_csv(DATA / "panel.csv")
    df = panel[panel["in_sample"]].copy()
    df["vh"] = df["vintage"].astype(str) + "_" + df["h"].astype(str)
    checks = json.loads((DATA / "panel_checks.json").read_text())

    res: dict = {"spec": {"n": int(len(df)), "zones": int(df["zone"].nunique()),
                          "vintages": sorted(df["vintage"].unique().tolist()),
                          "max_target_year": int(df["target_year"].max()),
                          "n_perm": N_PERM, "seed": SEED}}

    # --- Stage 3: primary
    main = fit(df, "e_energy", ["adj_share"])
    ri = ri_global(df, "e_energy", "adj_share", rng)
    res["primary"] = {"outcome": "log energy error", "beta": round(ri["beta"], 4),
                      "beta_per_10pp_pct": round(100 * ri["beta"] * 0.10, 2),
                      "p_ri": round(ri["p_ri"], 4),
                      "placebo_95": [round(ri["placebo_q025"], 4), round(ri["placebo_q975"], 4)],
                      "se_cluster_reference": round(float(main["se_cluster"][0]), 4)}
    res["case_studies"] = {z: case_study(df, "e_energy", z) for z in HOT}
    res["event_study"] = event_study(df)
    res["by_horizon"] = by_horizon(df)
    res["mincer_zarnowitz"] = mincer_zarnowitz(df)
    res["growth_test"] = growth_test(df, rng)
    res["preview_2026"] = preview_2026(sorted(df["zone"].unique()))
    res["capacity_cost"] = capacity_cost(res["preview_2026"], df)

    # --- Stage 4: robustness (each with its own randomization p-value)
    rob = {}
    df["adjusted_f"] = df["adjusted"].astype(float)
    rob["binary_5pct"] = ri_global(df, "e_energy", "adjusted_f", rng)
    rob["peak_outcome"] = ri_global(df, "e_peak", "adj_share", rng)
    unstable = [z for z, v in checks["pre2022_level_offset_pct"].items() if v["sd"] > 3]
    keep = df[~df["zone"].isin([z for z in unstable if z not in HOT])]
    rob["drop_unstable_offsets_except_hot"] = {**ri_global(keep, "e_energy", "adj_share", rng),
                                               "dropped": [z for z in unstable if z not in HOT]}
    rob["horizon_0_to_3"] = ri_global(df[df["h"] <= 3], "e_energy", "adj_share", rng)
    rob["exclude_2020_target"] = ri_global(df[df["target_year"] != 2020], "e_energy",
                                           "adj_share", rng)
    loo = {}
    for z in sorted(df["zone"].unique()):
        loo[z] = round(float(fit(df[df["zone"] != z], "e_energy", ["adj_share"])["coef"][0]), 4)
    rob["leave_one_zone_out"] = loo
    res["robustness"] = {k: ({kk: (round(vv, 4) if isinstance(vv, float) else vv)
                              for kk, vv in v.items()} if isinstance(v, dict) else v)
                         for k, v in rob.items()}

    # --- descriptive series for the website and report
    net = zone_vintage_errors(df)
    res["net_errors"] = (net[["zone", "vintage", "target_year", "h", "e_energy", "e_net",
                              "adj_share", "adj_mw", "fc_summer_peak_mw", "fc_energy_gwh",
                              "real_energy_gwh"]]
                         .assign(e_energy=lambda x: (100 * x["e_energy"]).round(2),
                                 e_net=lambda x: (100 * x["e_net"]).round(2),
                                 adj_share=lambda x: (100 * x["adj_share"]).round(2))
                         .to_dict("records"))
    return res


def site_json(res: dict) -> dict:
    """Compact numbers and series for the website (docs/data/forecast.json)."""
    panel = pd.read_csv(DATA / "panel.csv")
    paths = {}
    for zone in HOT:
        z = panel[panel["zone"] == zone]
        real = z.drop_duplicates("target_year").set_index("target_year")["real_energy_gwh"].sort_index()
        vint = []
        for v, g in z.groupby("vintage"):
            g = g.sort_values("target_year").set_index("target_year")
            scale = real[v] / g["fc_energy_gwh"][v]
            first = g["adj_share"].get(v + 1, g["adj_share"].get(v, 0.0))
            vint.append({"vintage": int(v), "adjusted": bool(first >= 0.05),
                         "adj_next_year_pct": round(100 * float(first), 1),
                         "years": [int(t) for t in g.index],
                         "twh": [round(float(x) * scale / 1000, 2) for x in g["fc_energy_gwh"]]})
        paths[zone] = {"years": [int(t) for t in real.index],
                       "metered_twh": [round(float(x) / 1000, 2) for x in real], "forecasts": vint}
    rto = (pd.read_csv(DATA / "pjm_forecasts.csv").query("table == 'B-9' and zone == 'PJM RTO'"))
    adj = {int(v): {int(t): float(x) for t, x in g.set_index("target_year")["value"].items()
                    if t <= 2035} for v, g in rto.groupby("vintage")}
    keep = ("primary", "case_studies", "event_study", "by_horizon", "robustness", "preview_2026",
            "capacity_cost", "spec")
    out = {k: res[k] for k in keep}
    out["growth_test"] = {k: v for k, v in res["growth_test"].items()}
    out["mz"] = res["mincer_zarnowitz"]["fits"]
    out["paths"] = paths
    out["rto_adjustments_mw"] = adj
    out["checks"] = json.loads((DATA / "panel_checks.json").read_text())
    hot = pd.DataFrame(res["growth_test"]["hot_cells"])
    pre = hot[(hot["zone"] == "DOM") & (hot["vintage"] <= 2021) & (hot["h"] >= 3)]["eg"]
    post = hot[(hot["zone"] == "DOM") & (hot["vintage"] >= 2022)]["eg"]
    prev = {r["zone"]: r for r in res["preview_2026"]["rows"]}
    out["headline"] = {
        "dom_pre_max_gap": float(pre.max()), "dom_post_min": float(post.min()),
        "dom_post_max": float(post.max()),
        "aep_2024_gap": float(hot[(hot["zone"] == "AEP") & (hot["vintage"] == 2024)]["eg"].iloc[0]),
        "aep_gap_2026": prev["AEP"]["gap_pct"], "pl_gap_2026": prev["PL"]["gap_pct"],
        "dom_gap_2026": prev["DOM"]["gap_pct"], "aep_fc_2026": prev["AEP"]["forecast_growth_pct"],
        "aep_real_2026": prev["AEP"]["metered_growth_pct"], "pl_fc_2026": prev["PL"]["forecast_growth_pct"],
        "pl_real_2026": prev["PL"]["metered_growth_pct"],
        "adj_fc_growth": res["mincer_zarnowitz"]["fits"]["adjusted_5pct"]["mean_fc_growth_pct"],
        "adj_real_growth": res["mincer_zarnowitz"]["fits"]["adjusted_5pct"]["mean_real_growth_pct"],
        "rto_adj_2030_v2026": out["rto_adjustments_mw"][2026].get(2030),
        "rto_adj_2030_v2022": out["rto_adjustments_mw"][2022].get(2030),
        "n_pairs": int(out["checks"]["rows"]), "n_zones": len(out["checks"]["zones_in_sample"])}
    return out


if __name__ == "__main__":
    out = run()
    (DATA / "results.json").write_text(json.dumps(out, indent=1, default=float))
    docs = HERE.parent / "docs" / "data"
    if docs.exists():
        (docs / "forecast.json").write_text(json.dumps(site_json(out), default=float))
    show = {k: v for k, v in out.items() if k not in ("net_errors", "mincer_zarnowitz")}
    show["mz"] = out["mincer_zarnowitz"]["fits"]
    for c in show["case_studies"].values():
        c.pop("placebos")
    print(json.dumps(show, indent=1, default=float))
