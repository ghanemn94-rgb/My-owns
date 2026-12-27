# Freeze 8: the other PAXG rules of round 1, on 2025-07-01..2026-11-13

Freeze 7 FAILED (../../results/paxg_open7.txt): the fair-value rule lost .094 %/day against holding (t -2.8). This second look uses only rules that were written down in round 1, before anyone had opened the period, and rebuilt in `open8.py`. The rebuild gives the round 1 numbers on 2020-09..2025-06.

**What is no longer unseen:** the monthly returns of holding PAXG in the period (total +17 %, deepest fall -30 %, a crash in January to March 2026) and that PAXG now follows gold within the minute. The results of the rules below on this period have not been seen. For J and B this is therefore a weak test: everybody can guess that a size rule helps in a crash.

* J: share in PAXG = min(1, 10 % / 60-day volatility), full size while RSI14 < 40 above the 200-day mean until RSI14 > 50. Decided 17:00 New York.
* B: the volatility part of J alone.
* W: out from Sunday 17:55 to Monday 03:00 New York when PAXG is more than 30 bp dear against Friday's gold.
* F: out from 1 h to 24 h after a Fed statement when gold is lower one hour after it.
* P: the 15-minute premium rule with market orders (expected to have died with Freeze 7).

Rules:
1. J (or B if only B passes) is adopted as the size rule if at 9 bp its deepest fall is at least one fifth smaller than that of holding, its Sharpe ratio is not lower, and its alpha is positive.
2. W and F are adopted, each on its own, only if the extra over holding is positive at 9 bp and at 15 bp a side.
3. P is adopted only with an extra of t > 2 at 15 bp.
4. Nothing here can support "0.3 % a day". If nothing passes, the honest product for PAXG alone is holding it, with a size the owner can bear.
