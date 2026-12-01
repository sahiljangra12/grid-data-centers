# Literature notes: forecast-accuracy study (stage 2, December 2026)

Searched: academic (Energy Policy, arXiv, SSRN), PJM stakeholder documents, market monitor
reports, trade press. Search terms: PJM load forecast accuracy, large load adjustments,
data center forecast overstatement, utility long-term load forecast accuracy.

## Closest prior work

| Source | What it does | How this study differs |
|---|---|---|
| Carvallo, Larsen, Sanstad & Goldman (2018), *Energy Policy* 119:410-422, doi:10.1016/j.enpol.2018.04.060 | Retrospective accuracy of long-term load forecasts at 12 Western U.S. utilities. Most overestimated energy and peak growth, largely from optimistic economic assumptions. | Pre-data-center era. No comparison group; no tie to a capacity market. Gives the prior: utility long-term forecasts tend to run high. |
| PJM, *Load Forecast Accuracy Report* (May 2026) and *Data Center Accuracy Report* (Load Analysis Subcommittee, 5 June 2026) | PJM compares its prior forecasts with 2025 actuals, including data-center load from EDC/LSE large-load submissions. | Uses PJM's own internal large-load data. One year, no comparison zones, no cost translation. |
| Maryland Office of People's Counsel letters (15 Oct 2025; 3 June 2026) | Argue large-load adjustments are overstated; question how the accuracy report was built. | Advocacy, not an estimate. |
| Monitoring Analytics (IMM), state-of-the-market and auction reports, 2025-2026 | Counterfactual auction revenues without forecast data-center load (e.g. +$5.73B in 2028/29 BRA; $29.4B across four auctions). | Prices the *inclusion* of forecast load, not the *error* in it. Our cost step should reuse the IMM framing: MW of forecast error × demand curve. |
| Xie, Giacomoni, Deng & Wu, SSRN 5208260 | Bias calibration for PJM's ML *hourly* forecasts amid Virginia's data-center surge. | Short-term operational forecasts, not the long-term forecast used by capacity auctions. |
| arXiv 2610.14264 (2026), "Large-Scale Data Center Integration in Power Systems" | Argues forecasts can systematically overstate realized demand when mutually exclusive requests are not identified. | Conceptual; no zone-level test. |
| Trade press (Utility Dive 2025-2026; RMI citing JP Morgan May 2026) | Interconnection requests run several times what gets built; >60% of 2027 planned capacity not under construction. | Motivation only. |

## Verdict

No published study found that tests PJM's January long-term zonal forecast vintages against
independently metered demand with a comparison group of non-adjusted zones. The gap stated
in the research plan holds after this search. Two things to borrow:

1. From Carvallo et al.: report bias separately for energy and peak, and check whether errors
   come from the baseline (economic) forecast or the adjustments. B-9 lets us split these.
2. From the IMM: express the cost of error as MW × the auction demand curve, not as total
   auction revenue.

Still to check later: FERC docket EL26-67 (large-load show-cause order) filings, and the
Pennsylvania PUC Act 45 report (June 2026), which tabulates PJM large-load adjustments by zone.
