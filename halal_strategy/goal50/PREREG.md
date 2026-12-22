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
