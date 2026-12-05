# v3 — Candlestick patterns on NEPSE, re-tested without wick bias or look-ahead

Run: `python -m v3.run` from the repo root (pandas, numpy). Takes ~10 s.
Outputs: `v3/output/results.csv`, `v3/output/sample.csv`.

## What changed from v2

| v2 thesis | v3 |
|---|---|
| Success = average of next N days' Low/High beats the signal day's Low/High | Success = tradable return: buy at **next day's open**, sell at the close N sessions later |
| Baseline = random days | Baseline = **long-wick control days**: same prior trend, dominant wick ≥ 50% of range, but not the pattern shape; reweighted to the pattern's wick-size × year mix |
| Hammer vs Hanging Man split by candle colour | Split by **prior trend** (Hammer/Inverted Hammer after a downtrend, Hanging Man/Shooting Star after an uptrend) |
| Bull/bear periods picked by date | Trend from **days before the candle only**: prior close below its 20-day average and below the close 10 sessions earlier |
| 75 hand-picked stocks in 5 sectors | All 287 NEPSE stocks in the download; liquidity groups by **trailing 60-day median turnover** (lagged), quintiles each day |
| Chi-square, only on combinations that already beat random | Month-clustered bootstrap on every combination, **Benjamini-Hochberg** FDR over the whole family |
| No costs | Assumed costs: 0.40% broker + 0.015% SEBON per side, 7.5% CGT on gains (verify current schedule) |
| — | Excess return vs equal-weight NEPSE over the same window; windows with corporate-action jumps (> ±10.5%) or gaps > 10 days dropped |
| — | Time split: discovery (to 2022-12) vs holdout (2023-01 to 2024-08) |

No information after the signal day's close is used to detect a pattern, classify its trend, or assign its liquidity group.

## First results (data 2019-09 → 2024-08, 205,978 stock-days)

Pattern counts: Hammer 4,177 · Hanging Man 3,251 · Inverted Hammer 6,063 · Shooting Star 4,125.

**1. The v2 "accuracy" is mostly wick mechanics.** Using the v2 success rule (1-day horizon):

| Pattern | Pattern | Long-wick control | All days |
|---|---|---|---|
| Hammer, Low rule | 62.1% | 60.2% | 45.4% |
| Shooting Star, Low rule | 77.9% | 76.0% | 54.6% |
| Hammer, High rule | 71.0% | 70.0% | 50.1% |

Non-pattern days with an equally long wick score almost the same. About 90% (89–95%) of the pattern's advantage over random days comes from the wick, not the pattern.

**2. Tradable returns: almost no edge over the control.** Of 48 tests (4 patterns × 4 horizons × all/least liquid/most liquid), one survives BH at 5%: Inverted Hammer, 4-day hold, +0.28 pp excess over control (q = 0.024). In the holdout it's +0.14 pp, not significant.

**3. Nothing beats costs.** Average net return of a long trade on a bullish signal is −0.3% to −1.2% per trade; 33–43% of trades are profitable after costs.

**4. Liquidity: no pattern-specific effect.** Illiquid stocks show larger moves after these candles, but the long-wick controls show the same moves, so it's an illiquid-stock effect, not a candlestick effect.

## Not done yet

- Out-of-sample on Aug 2024 → today: needs a fresh nepsealpha download (not reachable from the cloud workspace).
- Verify NEPSE fee schedule and CGT rate used in `config.py`.
- Regression with stock/date-clustered SE (liquidity as continuous variable).
- Overlapping windows: the month-cluster bootstrap absorbs most of it; a non-overlapping robustness run is still to do.
- Sensitivity to thresholds (wick ratio 1.5/2/3, trend window 10/20/50).
- Price-limit days (entry impossible at limit-up open) not yet excluded.
