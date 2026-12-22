# S1-Monitor Hamburg

![tests](https://github.com/finngrz/s1-monitor/actions/workflows/tests.yml/badge.svg)

**How punctual is Hamburg's S1 commuter rail really – and what would it cost to insure a commuter against its delays?**

A private, non-commercial project that measures every S1 departure in real time, forecasts delays better
than the official app, and prices a parametric delay insurance on the measured data. Everything runs
automatically on free infrastructure (GitHub Actions + Pages); no servers, no costs.

| | |
| --- | --- |
| 📊 **Statistics dashboard** | [finngrz.github.io/s1-monitor](https://finngrz.github.io/s1-monitor/) |
| 🔮 **Live forecast** (public) | [finngrz.github.io/s1-monitor/prognose.html](https://finngrz.github.io/s1-monitor/prognose.html) |
| 🛡️ **Insurance pricing** | [finngrz.github.io/s1-monitor/versicherung.html](https://finngrz.github.io/s1-monitor/versicherung.html) |
| 📐 **Methodology** (German, versioned) | [docs/METHODIK.md](docs/METHODIK.md) |

The pages are in German; the insurance page has an English summary.

## Key findings (as of December 2026)

**1. A machine-learning forecast beats the official app by about a quarter.**
A gradient-boosting model (LightGBM) predicts each train's delay 0–30 minutes ahead, with a median, an
80 % range and calibrated probabilities for ≥ 1 … 15 minutes. In a walk-forward backtest (627,000 cases,
retrained every two days on past data only) its mean absolute error was **1.7 min vs 2.3 min for the app**
(Brier score for "≥ 5 min late": 0.100 vs 0.159). On its first live day: 0.84 vs 1.06 min.
Probabilities are well calibrated (predicted 59 % → observed 56 %; 90 % → 87 %); a standard isotonic
recalibration was tested and **rejected** because it made week-to-week drift worse.

**2. Parametric delay cover: correlation, not frequency, drives the capital.**
A cover paying €5 whenever a peak-hour trip departs ≥ 10 min late triggers on 13.9 % of trips
(90 % CI 11.3–16.7 %): expected loss €28 per commuter and month, premium €38 (cost of capital on
1-in-200 capital, expense ratio). Resampling whole observed weeks shows that disruptions hit all
policyholders at once: the required **risk capital is ~15× higher** than under the textbook assumption of
independent trips – while the premium barely moves, because expected loss dominates a high-frequency cover.

**3. Basis risk is real.** Since 13 Dec 2026 commuters change trains at Ohlsdorf. **43 %** of commuters who
actually lost ≥ 10 minutes would get no payout from a train-delay index – they missed the connection
although their train was less than 10 minutes late.

**4. Data quality matters more than models.** On 5 Nov 2026 the share of Deutsche Bahn trains reported as
exactly on time dropped overnight from 62 % to 27 % (S1) while the operator's own underground lines stayed at
93 %. The monitor detects such breaks, excludes unreliable hours, and reports figures relative to them.

More: transfer times at Ohlsdorf, delay hot-spots by station and hour, tail behaviour of bad days
(peaks-over-threshold), cross-line correlation (S1, S3, S7, U1, U3).

## How it works

```mermaid
flowchart LR
  A[hvv real-time API<br/>≤ 0.8 requests/s] -->|every 2 min| B[Collector<br/>GitHub Actions, 5.5-h chained runs]
  B --> C[(Private data repo<br/>raw parquet, monthly archives)]
  C --> D[Daily cleaning<br/>end-state tables, quality flags]
  D --> E[Nightly model training<br/>LightGBM quantiles + probabilities]
  D --> F[Aggregation<br/>DuckDB / pandas]
  E --> B
  B -->|encrypted| G[Private live page]
  B -->|forecasts only| H[Public forecast page]
  F --> I[Dashboard + insurance page<br/>GitHub Pages]
  D --> J[Health check<br/>alerts on gaps, drift, stale model]
```

- **Collection:** chained GitHub Actions runs query every S1 station (and connecting lines) around the
  clock, rotate the query order so no station is systematically under-sampled, and restart themselves after
  runner losses.
- **Quality first:** stale or flapping API values are discarded by rule; hours with gaps and announced
  engineering works are flagged and excluded by default; a daily health check raises alerts.
- **Forecast:** retrained nightly on the last 8 weeks (recent days weighted higher) and evaluated every
  morning against the app on the previous day – only on data the model had not seen.
- **Insurance:** frequency with day-block bootstrap, portfolio simulation by resampling whole weeks,
  Solvency-II-style cost-of-capital loading, peaks-over-threshold for extreme days, basis-risk matrix.
- **Tests:** 47 automated tests (`pytest`) run on every push.

## Data governance

- Real-time data: Geofox API of Hamburger Hochbahn AG, used with the operator's **written consent**
  (storage, publication of aggregated results, query volume). Raw API data is stored privately and never
  published; public pages show aggregates and the project's own forecasts only.
- Timetable: hvv, Transparenzportal Hamburg, licence
  [dl-de/by-2-0](https://www.govdata.de/dl-de/by-2-0).
- No personal data, no tracking, no cookies. Not affiliated with hvv, Hochbahn or S-Bahn Hamburg.

## Limitations

- Only a few months of data: tail estimates and capital figures are preliminary and stated with ranges.
- The API reports whole minutes and no arrivals; arrival times are derived from timetable running times.
- The 5 Nov 2026 data break affects small delays (0–2 min) of DB trains; headline punctuality is therefore
  compared within consistent periods. An independent second source (DB Timetables API) is planned.

## Repository layout

```
sammler/      real-time collector, live snapshots, cleaning rules
auswertung/   aggregation, forecast model, evaluation, insurance pricing
dashboard/    static pages (GitHub Pages)
analysen/     one-off analyses and backtests
tests/        automated tests
docs/         methodology and change log (German)
```

## Copyright

© 2026 finngrz. All rights reserved. The source code is public for review only; copying, modification or
reuse requires prior written permission. Data and results: see data governance above.
