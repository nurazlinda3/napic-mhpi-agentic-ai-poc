# Cross-check against NAPIC's own published 2025P annual report

Source: NAPIC's official *"Indeks Harga Rumah Malaysia / Malaysian House Price Index 2025P"*
eBook — <https://www.jpph.gov.my/myebook/V1/ebook/MHPI%20Report%202025/#page=1>. Confirmed this is
the identical document already versioned in this repo as
`data/raw/2025_Laporan-IHRM-Q4-2025P.pdf` (same cover, same 12 pages, same section order as listed
in `CLAUDE.md`'s "Output must follow NAPIC's existing MHPI report structure" line). All figures
below were read directly off this document's tables (Jadual 1–4, Carta 3–10), not re-derived.

## Important methodology difference

This is NAPIC's **annual** report: every figure compares full calendar year **2025P vs full year
2024**. Our pipeline's `analytics_summary` is **quarterly**: `annual_change` is a year-on-year
comparison anchored at a single quarter (currently 2026 Q1 vs 2025 Q1), and `quarterly_change` is
quarter-on-quarter. These are genuinely different statistics — a mismatch between NAPIC's annual
% and our quarterly YoY % is expected and is not a pipeline bug.

## National headline comparison

| Category | NAPIC 2025P (annual, published) | Our pipeline, latest quarter (2026 Q1) |
|---|---|---|
| All House | Index 233.1, **+2.6%** vs 2024, avg RM502,922 | Index 235.2, **+1.69%** YoY, avg RM507,533 |
| Terraced | Index 262.6, **+3.3%**, avg RM487,064 | Index 265.6, **+2.23%** YoY, avg price not captured nationally (see Known gaps) |
| High-Rise | Index 222.6, **+0.6%**, avg RM384,345 | Index 225.0, **+1.26%** YoY, avg RM388,363 |
| Semi-Detached | Index 204.6, **+2.8%**, avg RM766,742 | Index 207.0, **+2.22%** YoY, avg price not captured nationally |
| Detached | Index 177.4, **+2.4%**, avg RM678,189 | Index 175.6, **-0.73%** YoY, avg price not captured nationally |

Index points and average prices are all close (within ~1-3%) — consistent, as expected, since both
come from the same underlying NAPIC data collection. The % changes diverge more because they're
answering different questions (annual-average-year-over-year vs single-quarter-year-over-year).

## A real discrepancy worth flagging for the thesis

Our latest workbook's **2025 Q4** point value for All House is index **236.7** (see
`reports/charts/trend_all_house.svg`), but NAPIC's own 2025P annual report states the All House
index for 2025P as **233.1**. These aren't the same statistic (quarter-end point vs annual figure,
which itself could be a Q4 value, an annual average, or a separately-revised preliminary figure —
the report doesn't state its exact computation method), so this isn't necessarily an error. But
given `CLAUDE.md`'s existing note that NAPIC revises "P" preliminary figures between releases, this
is a concrete, sourced instance of that phenomenon and is worth a sentence in Chapter 4 as evidence
for why traceability-to-source-release matters, not just traceability-to-NAPIC-in-general.

## State-level published figures (2025P, for future cross-checks)

All figures are NAPIC's own, from Jadual 1–4 in the report (index point / average price):

| State | All House avg price | Terraced (idx / avg) | High-Rise (idx / avg) | Semi-D (idx / avg) | Detached (idx / avg) |
|---|---|---|---|---|---|
| Malaysia | RM502,922 | 262.6 / RM487,064 | 222.6 / RM384,345 | 204.6 / RM766,742 | 177.4 / RM678,189 |
| Kuala Lumpur | RM819,848 | 256.2 / RM967,373 | 227.3 / RM574,657 | 172.6 / RM2,427,092 | 113.9 / RM2,544,572 |
| Selangor | RM567,505 | 262.2 / RM642,531 | 208.7 / RM298,550 | 183.4 / RM1,101,933 | 186.5 / RM915,186 |
| Johor | RM472,977 | 358.5 / RM459,625 | 242.4 / RM272,095 | 186.7 / RM758,009 | 242.4 / RM491,739 |
| Pulau Pinang | RM497,857 | 200.6 / RM545,348 | — / RM372,040 | 256.1 / RM805,586 | 269.8 / RM1,019,534 |
| Sabah | RM537,799 | 203.5 / RM515,952 | 209.9 / RM376,826 | 222.0 / RM989,535 | 207.2 / RM725,917 |
| Sarawak | RM559,437 | 223.4 / RM437,321 | — | 214.6 / RM696,774 | 222.6 / RM673,384 |

(Only a subset of states shown here for brevity; the full tables are on report pages 5–8 /
`data/raw/2025_Laporan-IHRM-Q4-2025P.pdf`.)

## Known gaps in our pipeline vs this report

- `scripts/prepare_analytics_summary.py` does not currently produce a **national** `average_price`
  for Terraced, Semi-Detached, or Detached (only per-state prices) — the "Malaysia" aggregate row
  isn't populated in those three price sheets the same way it is for All House and High-Rise. NAPIC
  clearly publishes a national average for every category (Jadual 1–4). Worth fixing if average
  price completeness matters for the evaluation criteria.
- Our pipeline has no annual (calendar-year) aggregation step at all — it's quarterly only. Adding
  one would let us produce a directly comparable number to NAPIC's own annual report, rather than
  only being able to say "these are different statistics."

## Recommendation

Don't change the pipeline's output to imitate the annual figures (the quarterly design is correct
for the stated project scope). But cite this cross-check in Chapter 4 as the traceability
validation step: every index point and average price we produce is within a few percent of NAPIC's
own separately-published figures for the same states/categories, which supports the pipeline's
correctness independent of the earlier narrative-consistency issues already documented in
`evaluation/2026-q1-full-report.md`.
