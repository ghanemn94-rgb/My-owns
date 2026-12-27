
### verdict
1) Freeze 7 is confirmed. My own code gives -.0940 %/day against holding (t -2.8) central and -.1099 (t -3.1) harsh over 501 days, the same as the coordinator.

2) The failure is real, not a test artefact.
- Gold file: clock right in all 72 weeks, no stale stretch.
- PAXG file: identical to all trades.
- One flaw makes the minute test too harsh. core.py fills orders at prices that did not exist in that minute. Fixing it gives -.076 and -.092, still a FAIL.
- Trade-by-trade replay on every PAXGUSDT trade, orders 1 / 30 / 120 s after the gold minute closes: -.040 / -.055 / -.102 %/day central (t -2.2 / -2.4 / -3.0) and -.059 / -.075 / -.127 harsh.
- With OKX gold: -.021 / -.023 / -.058 central.
- The same engine gives +.095 (t 6.9) on 2023-01..2025-06, so it is sound. The edge stopped abruptly in July 2025. Speed cuts the loss but does not bring the profit back.

3) The numbers for B and J are right. I found no look-ahead, date shift or annualisation error. But B is oversold.
- Against a constant 44 % of PAXG (same average share) the deepest fall is -12.7 % against -13.8 %, so nearly all of the smaller fall comes from holding less.
- B's Sharpe of 1.09 against .56 comes from one stretch: 76 % invested from 26 Aug to 17 Oct 2025, while PAXG rose 32 %. That stretch gives 9.1 of the 9.4 points gained over the constant share. Outside it the gain is .003-.004 %/day.
- Long run on gold 2010-2026: Sharpe .64 against .54, about +.7 %/yr over a constant 72 %, with a slightly deeper fall (-35 % against -34 %).
- Honest expectation for B: about +.02 %/day, 6-8 % a year, calendar years from -20 % to +42 %, a loss in about 3 years of 10, deepest fall about -35 %. At today's share of .34 it is nearer +.01 %/day.
- J has no proven gain on PAXG in 2025-26 (alpha +.002, t .1).

4) The only bug that matters in core.py and backtest.py is the impossible fill price. None of this comes near .3 % a day.

### candidates
- No rule here deserves money as a profit source. 60/0 is dead at every delay from 1 to 120 s.
- B as a size dial only (paper or a bearable size, not an edge): each weekday at 17:00 New York, share of PAXG = min(1, 10 % / (st.dev. of the last 60 daily log returns of gold x sqrt(252))). Change only when the new share differs by .10 or more, or reaches 1. Fill at the first PAXG price at least one minute later, 9-15 bp a side. About 7 changes and .8 turnovers a year. State on 2026-11-13: held share .34, raw value .43. Expect 6-8 % a year in the long run with falls to about -35 %. A plain constant 50-70 % of PAXG does almost the same job (gold 2010-26: constant .72 gives 5.8 %/yr and fall -34 %, B gives 6.5 %/yr and fall -35 %).

### numbers
- Rebuild of Freeze 7, minute data, 2025-07-01..2026-11-13, 501 days: central -.0940 (t -2.81), harsh -.1099 (t -3.05), total -27.0 % and -32.6 % against +16.8 % for holding, 602 and 920 fills. Lag 1: -.0441. Lag 5: -.1674.
- Same with possible prices (an order already through the market takes at the opening price of the minute, taker fee): central lag 1 / 2 / 5 = -.040 / -.076 / -.127, harsh -.049 / -.092 / -.154. Post-only version: central -.033 / -.075 / -.090.
- Minute test by quarter (central, as frozen): 25Q3 +.013, 25Q4 +.014, 26Q1 -.453, 26Q2 -.053, 26Q3 -.046, 26Q4 (to 13 Nov) +.007.
- Trade replay, plain limit order, XAUUSD file, CENTRAL (60 % of volume, 7.5 bp maker, 9 bp when it takes), by quarter 25Q3, 25Q4, 26Q1, 26Q2, 26Q3, 26Q4: 1 s -.040 (t -2.2): +.009, +.025, -.200, -.020, -.032, -.014. 30 s -.055 (t -2.4): .000, +.026, -.271, -.029, -.034, +.008. 60 s -.075 (t -2.6). 120 s -.102 (t -3.0): +.006, +.001, -.480, -.052, -.043, -.001.
- Same, HARSH (15 % of volume, 10 and 15 bp): 1 s -.059 (t -3.0): -.009, +.011, -.258, -.024, -.040, -.019. 30 s -.075 (t -2.9): -.014, +.012, -.344, -.030, -.037, -.008. 120 s -.127 (t -3.2): +.003, -.014, -.583, -.053, -.057, -.001.
- Same with the OKX gold perpetual frozen in closed hours, central: 1 s -.021 (t -1.5): +.013, +.031, -.106, -.023, -.032, +.003. 30 s -.023 (t -1.6). 120 s -.058 (t -2.4). Harsh: -.032 / -.037 / -.083.
- Fast and calm months, central, 1 s / 30 s / 120 s, XAUUSD file: 2026-01 -.320 / -.302 / -.538; 2026-02 -.071 / -.172 / -.343; 2026-03 -.197 / -.328 / -.545; calm 2026-08 +.001 / -.002 / +.004; calm 2026-10 -.020 / +.011 / -.002.
- Without January-March 2026 (minute test): -.015 %/day, t -1.3; trade replay at 1 s -.005, t -.5. There is no gain outside the crash either.
- Engine check on development data 2023-01..2025-06: 1 s +.095 central (t 6.9), +.060 harsh (t 4.9); 120 s +.093 and +.058. The freeze said +.090 and +.052. All 20 quarters from 2020-09 to 2025-06 were positive (+.010 to +.308); 2025Q2 was still +.133, 2025Q3 +.009.
- Other levels at 1 s, central, XAU file / OKX: 45/0 -.094 / -.055; 80/0 -.005 / -.001; 120/0 -.007 / +.010 (t 1.2); 200/0 +.011 (t 1.4) / +.012 (t 1.6), only 4 trips a year. None is significant, and they were looked at after the fact.
- Impossible upper bound: knowing the gold minute close 60 s early gives +.101, 30 s early gives -.003 (OKX +.008). What is left lives inside less than about a minute.
- B on PAXG 2025-07..2026-11, 9 bp: +.0369 %/day, Sharpe 1.09 (hold .56), fall -12.7 (hold -30.0), total +19 % (hold +17 %), alpha +.0189, t 2.3, mean share .44. 15 bp: +.0368. On minute marks the fall is -13.7 (hold -31.6).
- J on PAXG 2025-07..2026-11, 9 bp: +.0258, Sharpe .56 (hold .56), fall -19.4, alpha +.0022, t .1, mean share .57. Constant .57 has fall -17.7, which is better than J. At 15 bp J's Sharpe is .55, below holding.
- PAXG 2020-09..2025-06, 9 bp: B +.0263 (hold +.0329), Sharpe .85 (.77), fall -16.6 (hold -21.1, constant .72 -15.7), alpha +.0028, t 1.1. J +.0283, Sharpe .88, fall -17.2, alpha +.0039, t 1.4.
- Spot gold 2010-04..2026-11, fills at the first price after 18:00 New York: B 9 bp +.0191 %/calendar day (hold +.0246), 6.6 %/yr (hold 7.9, constant .72 5.9), Sharpe .64 (.54), fall -35.1 (hold -44.7, constant -33.7), alpha +.0037, t 1.7. At 15 bp +.0190, 6.5 %/yr, t 1.6. J 9 bp +.0203, 6.9 %/yr, Sharpe .62, fall -34.4, t 1.4.
- Spot gold 2010-04..2025-06, without the last rally and crash: B alpha +.0021 (t 1.1), Sharpe .59 against .53. 2010-2014: B alpha +.0001, fall -31 % against -27 % for the constant share.
- COMEX gold futures 2001-10..2026-12, own daily series, fill at the next open: B 7.7 %/yr (hold 10.5, constant .66 7.2), Sharpe .74 (.64), fall -32.8 (hold -44.4, constant -30.9), alpha +.0039, t 2.1. 2001-2010 alone: Sharpe 1.10 against .90, fall -12.7 (constant -18.9), t 2.2.
- Constant shares on PAXG 2025-26, yearly return / fall: .35 = 4.9 / -11.0; .44 = 6.1 / -13.8; .50 = 6.8 / -15.6; .60 = 8.0 / -18.6; .70 = 9.1 / -21.5; 1.0 = 12.0 / -30.0; B = 13.6 / -12.7.
- Where B's gain over a constant 44 % came from (sum 9.4 points): 26 Aug-17 Oct 2025, share .76 and PAXG +32.0 %: +9.1. January 2026: +.4 net. The 288 days at .34 from 31 Jan 2026: +1.2. The other changes: -1.2.
- Timing test (B's own share path shifted in time): 2025-26 3.4 % of shifts do as well in Sharpe; PAXG 2020-25 13 %; gold 2010-2025 23 %; gold 2010-2026 6 %. For the deepest fall, 31-65 % of the shifts are better: B's timing does not lower the fall.
- 60-day block bootstrap of the Sharpe gain of B over holding, 95 % range: PAXG 2025-26 +.03 to +1.11; PAXG 2020-25 -.07 to +.22; gold 2010-26 -.04 to +.25; futures 2001-26 -.01 to +.22.
- Decision hour (3, 8, 10, 12, 15 New York instead of 17): B Sharpe in 2025-26 is .88 to 1.18 (alpha +.011 to +.021), gold 2010-25 .55 to .60 (hold .53). J in 2025-26 ranges from .57 to .81 with the hour, so J is mostly noise.
- Window 20 / 40 / 90 / 120 days: B Sharpe 2025-26 1.11 / 1.15 / 1.01 / .89; gold 2010-25 .53 / .58 / .55 / .56 against .53 for holding.
- Target 8 / 12 / 15 %: 2025-26 Sharpe 1.17 / 1.12 / .99, fall -10.1 / -14.9 / -18.5; gold 2010-26 yearly 5.4 / 7.4 / 8.2 %, fall -27 / -39 / -40 %. The target only sets the size.
- Band 0 / .05 / .15 / .20 / .30: 2025-26 Sharpe 1.09 / 1.08 / 1.06 / 1.23 / 1.13; gold 2010-25 .58 / .57 / .58 / .63 / .58. The .10 band was not a lucky choice.
- Long-run range of B (gold 2010-26): calendar years -20.0 % (2013) to +42.2 % (2025); 12-month windows 5 % to 95 %: -13.5 % to +31.1 %, worst -21.5 %. One-year bootstrap: mean +7.3 %, median +6.5 %, loss in 29 % of years, 5 % worst fall inside a year -18 %. Holding: mean +9.3 %, loss in 32 %.

### dead
- Fair-value rule 60/0 on PAXGUSDT with orders refreshed 1, 30, 60 or 120 s after the gold minute closes, with XAUUSD or OKX gold, plain limit or post-only, central or harsh: all negative over 2025-07..2026-11.
- 45/0: worse than 60/0 (-.094 %/day at 1 s, t -3.1).
- 80/0, 120/0 and 200/0: between -.007 and +.012 %/day, t below 1.7. Not usable.
- J as a better rule than B on PAXG in 2025-26: alpha +.002, t .1; a constant share of the same size has a smaller fall.
- The claim that B lowers the deepest fall by timing: over 16 years it falls -35 % against -34 % for a constant share of the same mean.

### facts
- Gold minute file 2025-07..2026-11-13: 488,546 rows. Best clock shift is 0 in all 72 weeks against OKX and against PAXG, and in all 49 weeks with Binance perpetual data. In 2026 the same-minute correlation with the Binance perpetual is .82-.99.
- 1.36 % of open minutes are missing, mostly 25 December, 1 January, Good Friday and early US holiday closes. The one real hole is 6 hours from 2025-12-05 16:00 UTC. No stale run of 5 minutes or more.
- The gold bid file is more than 20 bp away from both perpetuals in only 79 minutes; 57 of them fall on 28 December, 29-30 January, 1-2 February and 23 March. On 30 January 18:22-18:34 UTC the bid was 20-80 bp below both. That makes the XAUUSD result a little worse than OKX (-.094 against -.061 in the minute test) but does not change its sign.
- PAXG minute file: open, high, low, close and volume equal the 24.7 million trades in all 699,445 traded minutes, no id gaps. The tick is 1 cent in the whole period; the switch from 1 USD was on 2025-05-16, as in the code. The edge was still strong after the switch (+.200 %/day from 16 May to 30 June 2025), so the tick change did not kill it.
- Why it loses: after a sale PAXG is on average about 0 bp lower 5 minutes later, but 18 bp HIGHER after 1 h and 39 bp higher after 4 h (OKX gold: 24 and 58 bp higher). About 15 bp lower is needed to pay two fees. The rule now sells into rising gold. In 2025H2 the price was still 11 bp lower after 5 minutes, in 2026 it is not.
- Sales while world gold is closed (nights and weekends) do not pay either: about 0 bp after 1 h, PAXG 20 bp higher after 4 h.
- On these data the edge broke off between June and July 2025 (June +.282, July .000 %/day at 1 s); it did not fade slowly.
- B was invested .34 without a single change from 30 January to 13 November 2026.
- Keeping the share constant every day for free (as open8 does) or holding real units between changes makes no difference: +.0369 against +.0374 %/day.

### errors_found
- core.py Account.minute fills at the limit price even when the refreshed order is already through the market. Proof: a buy limit of 4100 in a minute that traded 3990-4000 is filled at 4100; a sell limit of 3923.40 is filled there although the lowest trade was 3990. In Freeze 7, 16 % of the fills (10.5 % of volume) are at prices outside the minute's range, and 29 % of fills (22 % of volume) had an order through the market when the minute opened. Effect: about .018 %/day too pessimistic. A becomes -.076 instead of -.094 (central) and -.092 instead of -.110 (harsh); lag 5 becomes -.127 instead of -.167. On 2023-25 the effect is only +.005. The FAIL stands.
- Wording: 'orders 2 minutes old' is not exact. LAG = 2 means the order is refreshed 60 s after the gold minute closes and is 60-120 s old when hit. The trade replay with 60 s gives -.0975 with the same fill rule, close to the -.0940 of the minute test.
- Wording in the brief: 'ten days of the January to March 2026 crash made most of the loss'. The ten worst days carry 87 % of the loss, but only 7 of them are in January-March 2026 (78 % of the loss); the others are 2025-09-01, 2025-10-16 and 2026-06-14.
- Freeze 8 rule 1 is a weak test: any constant share below about .8 passes the 'fall one fifth smaller' part and ties the Sharpe ratio. The right comparison is a constant share of the same mean. There B gains +.0189 %/day, of which all but .003-.004 comes from one 53-day rally.
- J passes Freeze 8 rule 1 only by .559 against .556 at 9 bp with alpha t .1, and fails at 15 bp (.55 against .56). It should not be reported as passed.
- '+19 % against +17 %, Sharpe 1.09 against .56' must not be given to the owner as what to expect. Over 16 years B earns less than holding (6.6 against 7.9 % a year), with Sharpe .64 against .54.
- Checked without finding an error: start-up correction of the average, fair value timing, Good Friday formula 2000-2099, tick dates, day marks, trips and t formulas in stats(), decision and fill times in open8.py, the 252 and 365 annualisation, and a truncation test of the B weights (difference 0).

### trials
150

### doubts
- The replay judges whether an order would take by the last trade, not by the order book, because no book data exist. The error should be a few tenths of a bp and cannot turn -.04 to -.10 into a gain.
- Queue position is not modelled: a fill needs a trade one cent through the limit and takes 60 % or 15 % of that volume. With a 1-cent tick this is generous, so real results would be nearer the harsh line.
- Gold is known only per minute. A bot that follows gold second by second was not tested here. The bound with gold known 30 s early is about 0, which speaks against it, but it is not a proof.
- January-March 2026 is one crash. Outside it the rule is about zero to slightly negative (t -.5 to -1.3), so 'dead' is certain in the sense of no gain; the size of the loss depends on such crashes.
- B's small long-run gain (alpha about .004 %/day) has t 1.7 on spot gold 2010-26 and 2.1 on futures 2001-26. It is much weaker without 2025-26 (t 1.1) and was zero in 2010-14. It may be real but it is small.
- Every long-run number for B rests on gold rising 8-10 % a year as in 2001-2026. If gold goes sideways, B earns about zero and still falls.
- My 20:00 New York variant uses only 4 closes a week (no Friday session at that hour), so its share is somewhat too low; I left it out of the hour range. The five valid other hours are 3, 8, 10, 12 and 15.
- Fills in the early years of the futures series use the next open of Yahoo data, which can be rough before about 2006.

### code
/tmp/claude-0/s/079399616019/scratchpad/work/g3/review/a1.py (own rebuild of Freeze 7, three fill versions), /tmp/claude-0/s/079399616019/scratchpad/work/g3/review/a2.py (worst days, other gold sources), /tmp/claude-0/s/079399616019/scratchpad/work/g3/review/d1.py, /tmp/claude-0/s/079399616019/scratchpad/work/g3/review/d2.py and /tmp/claude-0/s/079399616019/scratchpad/work/g3/review/d3.py (clock, gaps, wrong prices, klines against trades), /tmp/claude-0/s/079399616019/scratchpad/work/g3/review/dl.sh and /tmp/claude-0/s/079399616019/scratchpad/work/g3/review/conv.py (aggTrades 2025-07..2026-11; raw files and arrays deleted after use, run both again to rebuild), /tmp/claude-0/s/079399616019/scratchpad/work/g3/review/c1.py (own trade engine, all delays), /tmp/claude-0/s/079399616019/scratchpad/work/g3/review/c2.py (levels, impossible bound, price after a sale), /tmp/claude-0/s/079399616019/scratchpad/work/g3/review/c3.py and /tmp/claude-0/s/079399616019/scratchpad/work/g3/review/c5.py (engine check on 2020-2025), /tmp/claude-0/s/079399616019/scratchpad/work/g3/review/c4.py (months, bug proof), /tmp/claude-0/s/079399616019/scratchpad/work/g3/review/b1.py (own rebuild of B and J), /tmp/claude-0/s/079399616019/scratchpad/work/g3/review/b2.py (hour, window, target, band), /tmp/claude-0/s/079399616019/scratchpad/work/g3/review/b3.py (futures 2001-2026, constant shares, truncation test; its section 2 shift test and section 3 stretches use the new share on the whole change day, so take those two from b4.py), /tmp/claude-0/s/079399616019/scratchpad/work/g3/review/b4.py (correct shift test, stretches, one-year bootstrap), /tmp/claude-0/s/079399616019/scratchpad/work/g3/review/b5.py (bootstrap on futures, rally share by hour)
