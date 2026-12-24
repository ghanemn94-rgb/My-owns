# Fixed on 2026-12-22 before any research track finished
Goal counts as MET only if one frozen rule set has, on 2021-01..2026-11:
 1. median CAGR over 20 neighbours >= 50% on the user's coins, AND
 2. >= 50% on the survivorship-free coins (stock-only tracks: once), AND
 3. >= 50% from 2022 on (so 2021 alone does not carry it).
"Partly met" = only the primary run or only the user's coin list clears 50%.
Extra check never used before: BTC-only version of the timing rule on 2012-2016 (Bitstamp).
Each frozen strat.py is evaluated on the holdout ONCE, without retuning. Combinations of tracks: at most 3, built only from parts chosen on design, with equal weights.
Combinations fixed before opening the holdout (reset to weights every 6 months):
 C1 = 1/2 timing + 1/2 selection; C2 = 1/3 timing + 1/3 selection + 1/3 stocks; C3 = 1/4 timing + 1/4 selection + 1/2 stocks.
# Round 2, fixed 2026-12-24 before its research starts
Same three pass criteria. Four new tracks, each frozen on data to 2020-12-31, opened once on 2021-01..2026-11. The best design-period track may also be combined 50/50 with V1 (one combination only).
Fixed 2026-12-24 after the audits and before opening the holdout: the best design-period track is nonprice (highest neighbour median on user 2018-06+ and on pit). The single combination is N1 = 1/2 nonprice + 1/2 V1, reset every 6 months.
# Round 3 (stocks only), fixed 2026-12-24 before its research starts
The user asked for one crypto strategy and one stock strategy, each with 50% a year or more. Crypto: the user's own D1 rule, unchanged, no further search on the used years. Stocks: three new tracks (earnings, focus, swing), frozen on data to 2020-12-31, opened once on 2021-01..2026-11.
MET for stocks only if one frozen rule has a neighbour-median CAGR >= 50% on 2021-01..2026-11 AND on 2022-01..2026-11. "Partly met" = only the primary run clears 50%. One combination only: equal thirds of the three tracks, reset every 6 months.
