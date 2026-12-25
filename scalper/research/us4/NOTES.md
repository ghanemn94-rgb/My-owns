# Round 4: idle money in single stocks overnight

The fund rule holds nothing on 63 % of nights. Round 4 looked for a second source of profit for that money. Research on 2016-2024, frozen in `../freeze/FREEZE6.md` (commit 8e5ad33) before 2005-2015 and 2025-2026 were opened.

| file | content |
|---|---|
| `xs4.py`, `run_dev.py`, `night_core.py`, `strategy_night.py` | panel of all US stocks (dead ones included), 18 facts known at 15:45, ridge model V1, booking |
| `trees.py`, `trees2.py`, `v2.py` | boosted trees V2 (300 trees, 3 seeds, refit every 126 sessions on 756) |
| `checks.py`, `filters.py`, `approx.py` | future-erasure, plateau, filters, hourly facts. Development data only |
| `open6.py`, `openC.py` | the one-time opening. Output: `results/OPEN_*.txt`, `JOINED.txt` |
| `REVIEWS.md` | four independent reviews after the opening |
| `checkC_base.py`, `checkC.py` | April-December 2026 again with the shipped code. Output: `results/CHECK_C.txt` |
| `review_fair_prices.py`, `review_gap2016.py` | written by reviewers: fair prices and costs; the uncovered months 2016-01..2017-07 with a model fitted on 2013-2015 |
| `final_series.py`, `tables.py`, `make_results.py` | numbers of the report, `../../results/us_daily.csv` and the chart. Output: `results/FINAL.txt`, `TABLES.txt` |
| `refit.py` | the shipped model: same recipe, last 756 sessions to 2026-03-30, exported for numpy |
| `live_equals_research.py` | shipped functions fed with the research panel: 9.76 of 10 names equal, score correlation 0.999 |
| `five_names.py` | account of 5 names with 20 % each against 10 names |

The scripts read data from a scratch folder that is not part of the repository.

## What the frozen rules said
V1 and V2 passed 1a-1c. V2 was better in both sealed sets and was adopted. "Reached 0.3 % a day on average in the recent years" was allowed, "reliable" was not (2010-2015 below 0.30). The report does not use the first sentence without the expected value next to it.

## Corrections made after the opening (none of them raises the result)
1. **April-December 2026: 0.348 -> 0.231 %/day.** `openC.py` ranked by a 20-day mean of dollar volume and had 9 to 13 months of history. The recipe says median of 21 days and a full year. The shipped code follows the recipe. Eight nearby variants (median or mean, long or short history, frozen or refitted model) give 0.231 to 0.273. In this period the stock part added nothing.
2. **Fair prices (review 2):** bought at 15:57, NYSE names sold at the mean of their heaviest minute 9:30-9:32, published spreads. 2010-15 0.217 -> 0.200, 2017-24 0.358 -> 0.348, 2025-01..2026-03 0.454 -> 0.456.
3. Wachovia 2008-09-26 was booked as an 8:1 split (+18 %) and was a crash (-85 %). It lowers the every-night test of 2005-2015 from 0.245 to 0.241 and its drawdown from -25 % to -32 %. The combined system starts in 2010 and is not affected. The live code takes splits only from Yahoo's list.
4. 2016-01..2017-07 was not covered by the walk-forward and is now filled with a model fitted on 2013-2015.

## Why the report expects about 0.2 %
* Estimates of the four reviewers for the combined system: 0.21, 0.25, 0.19-0.20, 0.25-0.28 %/day. They were given before correction 1.
* Extra over random stocks with the same volatility and beta: 0.172 a night (2005-15), 0.118 (2017-24), 0.029 (2025-26, t 0.9).
* Stock part 2025-26: 0.101 %/day, t 1.3. Last 252 sessions: -0.046 (standard error 0.12), -15 % in total. 2026 by quarter: -0.154, +0.153, +0.004, -0.201.
* Sold at 9:35 instead of the opening auction: 0.244 -> 0.209 over the sealed years.
* Only settled money (T+1): 0.231 -> 0.114 (2010-15), 0.365 -> 0.251 (2017-24), before commission.

## Decided after seeing the results
* The stock part is off by default and asks for the commission. It is refused when half of the past gross gain (12 of 24 bp a night) does not pay spread and commission.
* 5 names with 20 % each when that saves more than 2 bp in commissions. Without commission: 0.154 / 0.165 / 0.156 %/day against 0.150 / 0.154 / 0.150 for 10 names (2010-15 / 2017-24 / 2025-26), Sharpe and worst night about equal.

## What is left
All historical data has been opened. Another improvement can only be tested on paper from now on. The model cannot be refitted from Yahoo history (5-minute bars last 60 days), so the live code stores each day's numbers in `night_log/`.
Not tested: Yahoo's delay during a live session, real auction fills, any broker's rules.
