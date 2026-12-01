"""Technical report for the forecast-accuracy study, built from forecast/data/results.json.

Writes figures to forecast/figures/, the LaTeX source to forecast/report.tex and compiles
forecast/report.pdf (copied to docs/forecast-report.pdf when docs/ exists).
Run:  python forecast/build_report.py
"""
from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import pandas as pd  # noqa: E402

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
FIG = HERE / "figures"
FIG.mkdir(exist_ok=True)
R = json.loads((HERE / "data" / "results.json").read_text())
CHK = json.loads((HERE / "data" / "panel_checks.json").read_text())
PANEL = pd.read_csv(HERE / "data" / "panel.csv")

HOT, COOL, GREY = "#c8501e", "#2f6fbf", "#8c8c8c"
NAMES = {"AEP": "AEP (Ohio, Appalachia)", "DOM": "Dominion (Virginia)", "PL": "PPL (Pennsylvania)",
         "APS": "Allegheny Power", "PS": "PSEG (New Jersey)", "COMED": "ComEd (Chicago)",
         "ATSI": "FirstEnergy Ohio", "BGE": "Baltimore Gas and Electric"}
plt.rcParams.update({
    "font.family": "serif", "font.serif": ["TeX Gyre Pagella", "Palatino", "DejaVu Serif"],
    "mathtext.fontset": "cm", "font.size": 9, "axes.spines.top": False, "axes.spines.right": False,
    "axes.linewidth": 0.6, "axes.grid": True, "grid.color": "#e6e6e6", "grid.linewidth": 0.5,
    "axes.axisbelow": True, "legend.frameon": False, "pdf.fonttype": 3, "savefig.bbox": "tight",
    "savefig.pad_inches": 0.03})


def pv(p):
    return "$p<0.001$" if p < 0.001 else f"$p={p:.3f}$"


def sg(x, d=1):
    return ("+" if x > 0 else "$-$" if x < 0 else "") + f"{abs(x):.{d}f}"


# ----------------------------------------------------------------------------- figures
def rebased_paths(zone: str) -> tuple[pd.Series, dict]:
    z = PANEL[PANEL["zone"] == zone]
    real = z.drop_duplicates("target_year").set_index("target_year")["real_energy_gwh"].sort_index()
    paths = {}
    for v, g in z.groupby("vintage"):
        g = g.sort_values("target_year").set_index("target_year")
        scale = real[v] / g["fc_energy_gwh"][v]
        paths[v] = (g["fc_energy_gwh"] * scale, float(g["adj_share"].get(v + 1, g["adj_share"].get(v, 0.0))))
    return real, paths


def fig_paths():
    fig, axes = plt.subplots(1, 2, figsize=(6.6, 2.6))
    for ax, zone in zip(axes, ("DOM", "AEP")):
        real, paths = rebased_paths(zone)
        for v, (p, adj) in paths.items():
            ax.plot(p.index, p / 1000, color=HOT if adj >= 0.05 else GREY, lw=0.9,
                    alpha=0.95 if adj >= 0.05 else 0.7)
        ax.plot(real.index, real / 1000, color="black", lw=1.8, marker="o", ms=2.5)
        ax.set_title(NAMES[zone], fontsize=9)
        ax.set_ylabel("TWh per year" if zone == "DOM" else "")
        ax.set_xticks(range(2019, 2026))
        ax.tick_params(axis="x", labelsize=7)
    axes[0].plot([], [], color="black", lw=1.8, label="Metered (EIA-930)")
    axes[0].plot([], [], color=GREY, lw=0.9, label="Smaller adjustment")
    axes[0].plot([], [], color=HOT, lw=0.9, label="Next-year adjustment $\\geq$5% of peak")
    axes[0].legend(fontsize=7, loc="upper left")
    fig.savefig(FIG / "f1_paths.pdf")
    plt.close(fig)


def fig_event():
    fig, axes = plt.subplots(1, 2, figsize=(6.6, 2.4), sharey=True)
    for ax, zone in zip(axes, ("DOM", "AEP")):
        es = R["event_study"][zone]
        ks = sorted(int(k) for k in es["coef"]) + [-1]
        ks = sorted(ks)
        b = [0.0 if k == -1 else 100 * es["coef"][str(k)] for k in ks]
        lo = [0.0 if k == -1 else 100 * es["placebo_90"][str(k)][0] for k in ks]
        hi = [0.0 if k == -1 else 100 * es["placebo_90"][str(k)][1] for k in ks]
        ax.fill_between(ks, lo, hi, color=GREY, alpha=0.25, lw=0, label="90% of placebo zones")
        ax.plot(ks, b, color=HOT, marker="o", ms=3, lw=1.2, label=NAMES[zone])
        ax.axvline(-0.5, color="black", lw=0.6, ls=":")
        ax.axhline(0, color="black", lw=0.5)
        ax.set_xlabel(f"Forecast vintage minus {es['first_vintage']}")
        ax.set_title(NAMES[zone], fontsize=9)
        ax.set_xticks(ks)
    axes[0].set_ylabel("Error vs. other zones, % points")
    axes[0].legend(fontsize=7, loc="upper right")
    fig.savefig(FIG / "f2_event.pdf")
    plt.close(fig)


def fig_preview():
    t = pd.DataFrame(R["preview_2026"]["rows"])
    fig, ax = plt.subplots(figsize=(4.6, 2.8))
    hot = t["adj_share_2026_pct"] >= 5
    ax.scatter(t.loc[~hot, "adj_share_2026_pct"], t.loc[~hot, "gap_pct"], s=14, color=GREY)
    ax.scatter(t.loc[hot, "adj_share_2026_pct"], t.loc[hot, "gap_pct"], s=22, color=HOT)
    for _, r in t[(t["adj_share_2026_pct"] >= 1.5) | (t["gap_pct"].abs() >= 1.8)].iterrows():
        off = {"PS": (4, 4), "COMED": (4, -9), "APS": (-4, 5)}.get(r["zone"], (4, 2))
        ax.annotate(r["zone"], (r["adj_share_2026_pct"], r["gap_pct"]), fontsize=7,
                    xytext=off, textcoords="offset points")
    ax.axhline(0, color="black", lw=0.5)
    ax.set_xlabel("Large-load adjustment for 2026, % of forecast peak (2025 forecast)")
    ax.set_ylabel("Metered minus forecast growth, % pts")
    fig.savefig(FIG / "f3_preview.pdf")
    plt.close(fig)


# ----------------------------------------------------------------------------- text
def tex() -> str:
    P, G, PV, CC = R["primary"], R["growth_test"], R["preview_2026"], R["capacity_cost"]
    MZ, RB, ES = R["mincer_zarnowitz"]["fits"], R["robustness"], R["event_study"]
    rows = {r["zone"]: r for r in PV["rows"]}
    gz = {r["zone"]: r for r in G["by_zone"]}
    hot = pd.DataFrame(G["hot_cells"])
    dom_pre = hot[(hot["zone"] == "DOM") & (hot["vintage"] <= 2021) & (hot["h"] >= 3)]["eg"]
    dom_post = hot[(hot["zone"] == "DOM") & (hot["vintage"] >= 2022)]["eg"]
    aep_post = hot[(hot["zone"] == "AEP") & (hot["vintage"] == 2024)]["eg"].iloc[0]
    loo_dom = RB["leave_one_zone_out"]["DOM"]
    pre_cells = "\n".join(
        f"{v} & {sg(100*ES['DOM']['coef'][str(v-2022)])} & [{sg(100*ES['DOM']['placebo_90'][str(v-2022)][0])}, {sg(100*ES['DOM']['placebo_90'][str(v-2022)][1])}] \\\\"
        for v in (2019, 2020) )
    prev_tab = "\n".join(
        f"{NAMES.get(z, z)} & {rows[z]['adj_share_2026_pct']:.1f} & {sg(rows[z]['forecast_growth_pct'])} & {sg(rows[z]['metered_growth_pct'])} & {sg(rows[z]['gap_pct'])} \\\\"
        for z in sorted(rows, key=lambda z: -rows[z]["adj_share_2026_pct"])[:7])
    rob_tab = "\n".join([
        f"Primary: dose, energy error & {P['beta']:.3f} & {pv(P['p_ri'])} \\\\",
        f"Binary treatment ($\\geq$5\\%) & {RB['binary_5pct']['beta']:.3f} & {pv(RB['binary_5pct']['p_ri'])} \\\\",
        f"Summer peak error & {RB['peak_outcome']['beta']:.3f} & {pv(RB['peak_outcome']['p_ri'])} \\\\",
        f"Drop unstable-offset zones ({', '.join(RB['drop_unstable_offsets_except_hot']['dropped'])}) & {RB['drop_unstable_offsets_except_hot']['beta']:.3f} & {pv(RB['drop_unstable_offsets_except_hot']['p_ri'])} \\\\",
        f"Horizons 0--3 only & {RB['horizon_0_to_3']['beta']:.3f} & {pv(RB['horizon_0_to_3']['p_ri'])} \\\\",
        f"Exclude target year 2020 & {RB['exclude_2020_target']['beta']:.3f} & {pv(RB['exclude_2020_target']['p_ri'])} \\\\",
        f"Leave Dominion out & {loo_dom:.3f} & -- \\\\",
        "\\midrule",
        f"Growth error (offset-free, post hoc) & {G['beta']:.3f} & {pv(G['p_ri'])} \\\\"])
    return rf"""\documentclass[11pt,a4paper]{{article}}
\usepackage[T1]{{fontenc}}\usepackage[utf8]{{inputenc}}\usepackage[sc]{{mathpazo}}\linespread{{1.05}}
\usepackage[a4paper,margin=2.5cm]{{geometry}}
\usepackage{{amsmath,amssymb,graphicx,booktabs,float,enumitem,microtype,xcolor}}
\usepackage[font=small,labelfont=bf,labelsep=period]{{caption}}
\definecolor{{linkblue}}{{HTML}}{{1F4E9A}}
\usepackage[colorlinks=true,linkcolor=linkblue,citecolor=linkblue,urlcolor=linkblue]{{hyperref}}
\hypersetup{{pdftitle={{Did the forecast load arrive?}},pdfauthor={{Sahil}}}}
\setlist{{itemsep=2pt,topsep=4pt}}
\graphicspath{{{{figures/}}}}
\begin{{document}}
\begin{{center}}
{{\LARGE\bfseries Did the forecast load arrive? PJM's zonal load forecasts against metered demand, 2019--2026\par}}
\vspace{{1.1em}}{{\large Sahil\par}}\vspace{{0.3em}}
{{\small Whiting School of Engineering, Johns Hopkins University, Baltimore, MD, USA \quad \texttt{{sfnu1@jh.edu}}\par}}
\vspace{{0.8em}}{{\small December 2026 \quad$\cdot$\quad Follow-up to \emph{{Data center load on the U.S.\ grid}}\par}}
\end{{center}}

\begin{{center}}\textbf{{Abstract}}\end{{center}}
\begin{{quote}}\small
PJM's capacity auctions clear against its own long-term load forecast, which since 2022 has carried large upward adjustments for data centers. Critics argue those adjustments are inflated by speculative requests. I match all {CHK['rows']} zone-by-vintage-by-year pairs from PJM's January forecasts (2019--2025 vintages) to metered energy from EIA Form 930 across {len(CHK['zones_in_sample'])} zones. Through 2025 the evidence runs the other way: while PJM's adjustments for Dominion were still small, Dominion's metered growth beat the forecast by up to {dom_pre.max():.0f} percentage points; once large adjustments were added, its errors fell to between {dom_post.min():.1f} and {sg(dom_post.max())} points. A test with randomization inference over zones finds no sign that adjusted forecasts over-predict growth ({pv(G['p_ri'])}). The pre-specified level regression gives a large negative coefficient, but its own event-study check shows that this reflects the removal of an earlier under-forecast, not inflation. The picture changes in 2026, the first year of large adjustments outside Virginia: from January to October, metered growth trails PJM's forecast by {abs(rows['AEP']['gap_pct']):.1f} points in AEP and {abs(rows['PL']['gap_pct']):.1f} points in PPL, against a spread of {PV['sd_gap_unadjusted']:.1f} points in unadjusted zones ({pv(PV['p_ri'])}). That shortfall, about {CC['total_mw']:,} MW, would correspond to roughly \${CC['total_musd']:.0f} million of capacity procured at the 2026/27 price. The 2026 result is preliminary.
\end{{quote}}
\noindent{{\small\textbf{{Keywords:}} load forecasting; forecast evaluation; data centers; capacity markets; randomization inference; PJM; EIA-930}}

\section{{Why the forecast matters}}
PJM buys capacity three years ahead in its Base Residual Auction, and the quantity it buys follows its January load forecast. Since 2022 that forecast has included \emph{{large load adjustments}}: megawatts that utilities report for specific new customers, mostly data centers, added on top of PJM's econometric model (Table B-9 of each report). In the January 2023 forecast they already made up {PANEL[(PANEL.vintage==2023)&(PANEL.zone=='DOM')]['adj_share'].max()*100:.0f}\% of Dominion's forecast summer peak for 2025, and in the 2026 forecast they grow to tens of gigawatts across PJM by 2030. PJM's market monitor estimates that forecast data center load added \$5.7 billion to the 2028/29 auction alone \cite{{imm2026}}. Consumer advocates argue that much of the requested load is speculative \cite{{opc2025}}. If adjustments overstate load that never arrives, customers pay for capacity that was not needed.

The question has a long history. Carvallo et al.\ found that most long-term utility forecasts in the 2000s overestimated growth \cite{{carvallo2018}}. PJM now publishes its own accuracy reports \cite{{pjmacc2026}}, built from internal large-load data for a single year. This study adds an independent source of metered load, every forecast vintage since 2019, and a comparison group of zones without adjustments.

\section{{Data}}
\textbf{{Forecasts.}} All eight January Load Forecast Reports (2019--2026): annual net energy (Table E-1), summer peak (B-1) and adjustments to summer peak (B-9). The parsed energy tables sum exactly to PJM's printed regional and RTO totals in every vintage. \textbf{{Metered load.}} EIA-930 hourly demand for PJM's sub-regions, cleaned with the same filter as the main study and summed by calendar year in Eastern time. \textbf{{Panel.}} {CHK['rows']} rows: {len(CHK['zones_in_sample'])} zones, vintages 2019--2025, target years up to 2025, horizons 0 to 6 years. UGI and OVEC have no separate EIA series and RECO's EIA data cover only half of some years; all three are excluded. EIA and PJM draw some zone boundaries differently, so levels can differ by a fixed amount (East Kentucky runs 16\% apart). Rules, the crosswalk and the treatment definition were fixed in a written addendum before any comparison was run.

\section{{Pre-specified test}}
For zone $z$, vintage $v$ and target year $t$, the error is $e_{{zvt}}=\log(\text{{metered}}_{{zt}})-\log(\text{{forecast}}_{{zvt}})$ and
\[ e_{{zvt}} = \beta\, d_{{zvt}} + \alpha_z + \gamma_{{v,t-v}} + u_{{zvt}}, \]
where $d_{{zvt}}$ is the B-9 adjustment as a share of the forecast peak. Zone effects absorb fixed boundary offsets and vintage-by-horizon effects absorb weather and PJM-wide shocks such as 2020. Because the dose is concentrated in two zones, a cluster bootstrap would be unreliable \cite{{mw2017}}, so inference is by randomization: zone labels of the dose paths are permuted {R['spec']['n_perm']:,} times.

The estimate is $\hat\beta={P['beta']:.2f}$ ({pv(P['p_ri'])}): ten points of adjustment go with metered energy {abs(P['beta_per_10pp_pct']):.0f}\% further below the forecast than the zone's usual gap. Read alone, that supports the inflation hypothesis. The pre-specified event study says not to read it alone (Figure~\ref{{fig:event}}). Relative to its 2021 forecast, Dominion's error in the 2019 and 2020 forecasts already sat {abs(100*ES['DOM']['coef']['-3']):.1f} and {abs(100*ES['DOM']['coef']['-2']):.1f} points lower, the latter outside the placebo band. Dominion's errors were moving before any adjustment, so its average error is not a stable baseline.

\begin{{figure}}[H]\centering\includegraphics[width=\linewidth]{{f2_event.pdf}}
\caption{{Event study. Error of each forecast vintage relative to the vintage before the first large adjustment, compared with the same calculation for every unadjusted zone (grey: middle 90\%). Dominion's errors fall when adjustments begin, but its 2020 vintage was already outside the placebo band.}}\label{{fig:event}}\end{{figure}}

\section{{What the forecasts got right and wrong}}
Figure~\ref{{fig:paths}} shows why. Each forecast is rebased to the metered value of its own first year, which removes any boundary offset without leaning on the zone's history. Dominion's forecasts from 2019 to 2021, which carried only small adjustments (under 5\% of the next year's peak), sat well below what was metered: by 2025, metered growth since 2019 exceeded the 2019 forecast's by about {dom_pre.max():.0f} percentage points. From the 2022 vintage on, with adjustments, the forecast paths track the metered line, with growth errors between {dom_post.min():.1f} and {sg(dom_post.max())} points. AEP shows the same pattern a year later: forecasts without large adjustments missed its 2025 jump by 6 to 10 points, and the 2024 forecast, the first with a large adjustment, came in {abs(aep_post):.1f} points \emph{{below}} metered growth.

\begin{{figure}}[H]\centering\includegraphics[width=\linewidth]{{f1_paths.pdf}}
\caption{{Metered annual energy (black) and every January forecast (lines), each rebased to the metered value of its first year. Orange: forecasts whose large-load adjustment for the following year was at least 5\% of the peak.}}\label{{fig:paths}}\end{{figure}}

The offset-free version of the test uses growth errors, $\log(\text{{metered}}_t/\text{{metered}}_v)-\log(\text{{forecast}}_t/\text{{forecast}}_v)$ for $h\ge1$, regressed on the adjustment added over the same span, with vintage-by-horizon effects. This was added after the event-study check failed and is labelled post hoc. It finds no over-prediction: $\hat\beta={G['beta']:.2f}$, {pv(G['p_ri'])}, placebo range [{G['placebo_95'][0]:.2f}, {G['placebo_95'][1]:.2f}]. Over the same spans, cells with a 5\% adjustment forecast average growth of {MZ['adjusted_5pct']['mean_fc_growth_pct']:.1f}\% and metered {MZ['adjusted_5pct']['mean_real_growth_pct']:.1f}\%. Unadjusted cells forecast {MZ['unadjusted']['mean_fc_growth_pct']:.1f}\% and metered {MZ['unadjusted']['mean_real_growth_pct']:.1f}\%, a mild over-forecast in line with the earlier literature.

\begin{{table}}[H]\centering\small
\caption{{Coefficient on the adjustment, with randomization-inference $p$-values.}}
\begin{{tabular}}{{lrr}}\toprule Specification & $\hat\beta$ & $p$ \\ \midrule
{rob_tab}
\bottomrule\end{{tabular}}\end{{table}}
All level specifications give the same negative sign, and all inherit the problem in Figure~\ref{{fig:event}}. Dropping Dominion moves the level estimate to {loo_dom:.2f}, driven by AEP and Allegheny Power, whose pre-adjustment years were also under-forecast.

\section{{An early look at 2026}}
2026 is the first year in which large adjustments reach zones beyond Dominion. Comparing metered energy from January to October 2026 with the same months of 2025, against the growth PJM forecast for 2026 in January 2025 (the forecast behind the 2026/27 auction), gives the first sign of load not arriving (Table~\ref{{tab:prev}}, Figure~\ref{{fig:prev}}).

\begin{{table}}[H]\centering\small
\caption{{Growth from 2025 to 2026: PJM's January 2025 forecast against metered January--October growth (\%).}}\label{{tab:prev}}
\begin{{tabular}}{{lrrrr}}\toprule Zone & Adjustment, \% of peak & Forecast & Metered & Gap \\ \midrule
{prev_tab}
\bottomrule\end{{tabular}}\end{{table}}

Zones without adjustments land within {PV['mean_gap_unadjusted']:.1f} $\pm$ {PV['sd_gap_unadjusted']:.1f} points of their forecast. AEP and PPL, whose forecasts added {rows['AEP']['adj_share_2026_pct']:.0f}\% and {rows['PL']['adj_share_2026_pct']:.0f}\% of peak for 2026, trail by {abs(rows['AEP']['gap_pct']):.1f} and {abs(rows['PL']['gap_pct']):.1f} points. Dominion is on track. Across all zones, each point of adjustment goes with a {abs(PV['slope_gap_per_pp_adjustment']):.2f}-point shortfall ({pv(PV['p_ri'])}, randomization over zones). PJM itself revised PPL's 2026 energy down by 9\% in its January 2026 forecast.

\begin{{figure}}[H]\centering\includegraphics[width=0.72\linewidth]{{f3_preview.pdf}}
\caption{{2026 preview. Each dot is a zone; orange marks an adjustment of at least 5\% of peak.}}\label{{fig:prev}}\end{{figure}}

\textbf{{What it would cost.}} Treating the AEP and PPL shortfalls as flat load (as data center load is), they amount to about {CC['total_mw']:,} MW ({', '.join(f"{r['zone']} {r['shortfall_mw']:,}" for r in CC['rows'])}). At the 2026/27 capacity price of \${CC['price_usd_mw_day']}/MW-day \cite{{pjmbra2627}}, a year of capacity for that load costs about \${CC['total_musd']:.0f} million. This is a lower bound on the stakes: it ignores the reserve margin and, more importantly, the effect of the extra forecast load on the clearing price paid on all capacity, which the market monitor puts in the billions.

\section{{Limitations}}
\begin{{itemize}}
\item Through 2025 only two zones carry large adjustments in metered years, so the tests have little power; the study is built to re-run each January.
\item The 2026 result uses ten months and one weather year. Weather differences between zones are not removed.
\item EIA's zones are not PJM's billing zones; the growth comparison removes fixed differences but not boundary changes.
\item B-9 does not label the cause of an adjustment, so ``large load'' is a proxy for data centers.
\item The capacity-cost figure prices quantity only. It is an illustration, not an estimate of customer bills.
\end{{itemize}}

\section{{Conclusion}}
Through 2025, the load PJM added to its forecasts for data centers arrived. The bigger error was the opposite one: while adjustments were small, PJM missed Dominion's growth by up to {dom_pre.max():.0f} points. In 2026, the first year that tests adjustments in AEP and PPL, metered growth is falling short. The January 2027 run, with the full year, will show whether that holds.

\begin{{thebibliography}}{{9}}\small
\bibitem{{carvallo2018}} Carvallo, J.\,P., Larsen, P.\,H., Sanstad, A.\,H., \& Goldman, C.\,A. (2018). Long term load forecasting accuracy in electric utility integrated resource planning. \emph{{Energy Policy}}, 119, 410--422.
\bibitem{{pjmacc2026}} PJM Interconnection (2026). \emph{{2026 Load Forecast Accuracy Report}}, May 29, 2026; and \emph{{Data Center Accuracy Report}}, Load Analysis Subcommittee, June 5, 2026.
\bibitem{{imm2026}} Monitoring Analytics (2026). Analysis of the 2028/2029 RPM Base Residual Auction, October 30, 2026.
\bibitem{{opc2025}} Maryland Office of People's Counsel (2025). Letter to PJM re: Large Load Adjustments for the 2026 Load Forecast, October 15, 2025.
\bibitem{{pjmbra2627}} PJM Interconnection (2025). \emph{{2026/2027 Base Residual Auction Report}}, July 22, 2025.
\bibitem{{mw2017}} MacKinnon, J.\,G., \& Webb, M.\,D. (2017). Wild bootstrap inference for wildly different cluster sizes. \emph{{Journal of Applied Econometrics}}, 32(2), 233--254.
\end{{thebibliography}}

\vspace{{4pt}}{{\footnotesize Code and data: \href{{https://github.com/sahiljangra12/grid-data-centers/tree/forecast-study/forecast}}{{github.com/sahiljangra12/grid-data-centers}}, folder \texttt{{forecast}}. Research plan and stage 2 addendum on the project website.}}
\end{{document}}
"""


def main():
    fig_paths(), fig_event(), fig_preview()
    (HERE / "report.tex").write_text(tex())
    subprocess.run(["latexmk", "-pdf", "-quiet", "-interaction=nonstopmode", "report.tex"],
                   cwd=HERE, check=False, capture_output=True)
    subprocess.run(["latexmk", "-c", "-quiet"], cwd=HERE, check=False, capture_output=True)
    if (ROOT / "docs").exists() and (HERE / "report.pdf").exists():
        shutil.copy(HERE / "report.pdf", ROOT / "docs" / "forecast-report.pdf")


if __name__ == "__main__":
    main()
