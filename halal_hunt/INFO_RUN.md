# The single information run

Written on 2026-12-28, before any sealed price or event outcome was computed.

**No candidate met the selection gates of `PROTOCOL.md`.** The best design figures were 0.072% a day (listing news) and 0.109% a session (Saudi market) against the required 0.30%. The sealed periods are therefore opened once, for information only. Nothing in this run can be called a pass, whatever it shows.

## What is run
| Track | First | Second |
|---|---|---|
| S, 2021-01-01 to 2026-12-24 | `b2_ml_buffer_market` | `a1_wide_range` |
| N, 2025-01-01 to 2026-12-26 | `N2_listing_plus_strong_reaction` | `N1_binance_listing` |

## Settled before the run
- **N fills.** The headline uses the protocol's one-minute fill (`fill_minutes=1`). The library's five-minute fill is shown beside it.
- **S end date.** The panel runs to 2026-12-27; the account stops after the session of 2026-12-24.
- **Best ten trades.** Positions still open on the last day are counted.
- **S costs.** Real costs are probably above 0.20% a side (commission about 0.18% with VAT, plus part of a tick), so 0.30% and 0.40% are shown too.
- **Known small faults left as they are** (each moves the design figure by less than 0.005%): missing early dividends in the training outcomes, a doubled logarithm in the market state, ties in daily ranks. The TASI file has no rows after 2026-10-01, so one of 96 model facts is stale at the end.
- **2210 (Nama Chemicals)** stopped trading before the end of the data and counts as zero, which is cautious.
- `news/candidates.py`: an empty order table no longer stops the run. No rule changed.

## What would make the Saudi rule worth following on paper
All four, on the sealed period: (1) more than the equal-weight basket of halal shares, (2) better than that basket in at least four of the six years, (3) positive at 0.40% a side, (4) better than 95% of 40 placebo runs in which each share receives another share's scores.
