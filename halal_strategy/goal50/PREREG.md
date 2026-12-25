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
# Round 4, fixed 2026-12-25 before its research starts
New user goal: crypto account 60% a year, US-market account 50% a year, each a strategy with several rules by market state. Tracks: c_playbook, c_experts (crypto); u_playbook, u_broad (US). Frozen on data to 2020-12-31, opened once.
MET (crypto): neighbour-median CAGR >= 60% on the user's coins AND on coins incl. dead ones for 2021-01..2026-11, AND >= 60% on the user's coins from 2022.
MET (US): neighbour-median CAGR >= 50% for 2021-01 to the last date of its data AND from 2022. "Partly met" = only the primary run clears the target.
This test window has been opened three times already for other rules, so a pass would still need forward confirmation.
Fixed before opening c_playbook (2026-12-25): c_playbook is the PRIMARY crypto strategy of round 4 (best design result, clean audit); c_experts is secondary. Whatever 2021-2026 shows, the choice between them is not changed by it. No parameter will be changed after opening.
Opened 2026-12-25: c_playbook (13.8 / neighbours 8.6 user, 12.8 / 7.9 pit, 1.7 from 2022), c_experts (39.5 / 36.4 user, 31.1 / 28.8 pit, 19.9 / 20.4 from 2022): crypto target of 60% NOT MET by either.
Round 4B, fixed before its research: tracks u_lead and u_event on the whole US market (design 2012-07..2020-12, test 2021-01..2026-01-28). Same US criterion: neighbour-median CAGR >= 50% from 2021 AND from 2022, at 0.10% a side. This wider universe has not been opened after 2020 before, except that the data checks printed a few split dates and jumps.
Before opening: the candidate with the higher neighbour median over 2012-07..2020-12 after audit is the primary one.
Fixed before opening u_playbook: it is the only S&P-universe candidate of round 4; no parameter changes after opening.
Opened 2026-12-25: u_playbook 17.5 / neighbours 14.8, DD -53, from 2022 16.2 / 14.0: US target of 50% NOT MET on the S&P universe.
Round 4B, written 2026-12-25 before opening:
- Data corrected after the audits and before any look past 2020: ticker-to-company matching (55 wrong index names became 4-5), big falls that had been booked as stock splits (e.g. DOCU 2021-12), missing splits, 11 copied holiday sessions, names barred for gold, gambling, cannabis, lending. Listed the largest unadjusted one-day jumps up to 2026 while doing so (names and dates, no strategy result).
- The price source holds names delisted before 2018 only rarely, so design results for 2012-2017 are flattered. From 2018 on 31-86 liquid names a year stop trading in it.
- Design on corrected data, neighbour median 2012-07..2020-12: u_event 28.5, u_lead 27.4. (Audited on the old data: 26.3 and 26.4.) PRIMARY = u_event, on the corrected data. Both are opened once; no change afterwards.
Opened 2026-12-25: u_event 8.2 / neighbours 11.2, from 2022 5.4 / 9.8, DD -49; u_lead 7.7 / 4.4, from 2022 7.1 / 3.7, DD -65: US target of 50% NOT MET on the whole market.
