# Four independent reviews of the night stocks

Written before the corrections in `NOTES.md`; paths point to a work folder that is not in the repository.

## 1. Independent rebuild and search for future information

### verdict

holds with corrections

### rebuilt or measured

HOW I REBUILT IT
I used the raw 5-minute and daily files for all tickers, with no top-1000 pre-selection. Volume ranks, split detection, facts, ranking, ridge, LightGBM and booking are my own code.
Not fully blind:
- I had seen the LightGBM settings in v2.py and a few helper lines of night_core.py before writing mine.
- I started from their fund list, but put back 37 names that are flagged as funds only because the symbol belongs to a fund or lookalike today (FB, EMC, PCLN, GENZ, SHLD and others).
- I checked split factors by hand.
- Three of my "today" facts are defined differently (move from 10:00/13:00/15:00 to now).

STOCK PART, EVERY NIGHT, NET, %/day (theirs | mine)
- 2005-07..2015 V1: 0.203, Sharpe 2.27 | 0.224, Sharpe 2.48. Correlation of nightly returns 0.96, 7.8 of 10 names the same.
- 2005-07..2015 V2: 0.247, Sharpe 2.64 | 0.267, Sharpe 2.78. Correlation 0.93, 7.1 of 10 names the same.
- 2025-01..2026-03 V1: 0.163, Sharpe 1.23 | 0.186, Sharpe 1.38. Correlation 0.96.
- 2025-01..2026-03 V2: 0.194, Sharpe 1.56 | 0.247, Sharpe 2.07. Correlation 0.93, 6.0 of 10 names the same.

EXTRA RETURN OVER THE SAME 100 STOCKS, MINE
- 2005-2015: V1 0.214 (t 15.4), V2 0.257 (t 16.5; claimed 0.235, t 15.7).
- 2025-01..2026-03: V1 0.150 (t 2.4), V2 0.217 (t 3.6).

STOCK PART ON IDLE NIGHTS, SPREAD OVER ALL DAYS (theirs | mine)
- 2010-04..2015: V1 0.126 | 0.141; V2 0.139 | 0.154.
- 2025-01..2026-03: V1 0.163 | 0.161; V2 0.169 | 0.193.

COMBINED WITH THE FUNDS (theirs | mine)
- 2010-04..2015 V2: 0.216 | 0.231. Funds alone 0.077 on the same days.
- 2025-01..2026-03 V2: 0.459 | 0.482. Funds alone 0.289.

THEIR SAVED ARRAYS
Rebooked from the matrices they reproduce to 1e-9 (V1) and 6e-5 (V2).

SHUFFLE TEST (200 shuffles inside each day, %/day)
- 2005-2015 +0.007 ± 0.008; 2017-2024 +0.015 ± 0.011; 2025-26 +0.020 ± 0.035.
- That equals the gross overnight drift of the pool (0.051 to 0.056) minus cost (0.036 to 0.045). Shuffled scores earn drift minus cost, not minus cost alone, so the booking adds nothing.
- The real V2 values are 0.247 / 0.191 / 0.196. The ten worst-scored names earn -0.151 / -0.137 / -0.138. Gross return rises almost steadily over the score deciles.

FUTURE ERASURE
- I cut the panel after 2007-06-29, 2008-09-26, 2025-01-07 and 2025-09-08, erased everything on the last day after 15:55, and rebuilt split factors from the volume known at 15:45. V2 was fully retrained on the cut panel for the two 2005-2015 dates.
- Scores of the last day are equal to 2e-7 standard deviations or better, for V1 and V2. The same ten names come out every time.

### problems

- **serious**: Split detection hides real crashes. split_factor() treats a price ratio near 1/k as a split when dollar volume is under 3x normal. After a collapse the dollar volume looks normal because the price is tiny. On the night of 2008-09-26 V2 held Wachovia (WB) at 9.1 % weight. It fell from 8.55 to 1.26 (-85 %) but was booked as an 8:1 split with +18 %. Bear Stearns (2008-03-14 to 03-17, 30.00 to 3.18) and QUBT (2025-01-07 to 01-08, 17.53 to 11.70) are misread the same way. They were in the pool but not held. *Size:* V2 2005-2015, every night: 0.2448 -> 0.2413 %/day (-0.0035), Sharpe 2.63 -> 2.56, drawdown -25 % -> -32 %, worst night -10.5 % -> -10.7 %. 2008 alone: 0.358 -> 0.321. Combined system from 2010-04: 0.000, because the night is before the funds existed. V1: 0. 2025-26: 0. *Fix:* Confirm splits with share volume before and after, or with an official split list. Never accept a split when the stock fell hard the day before. Republish the 2005-2015 V2 line with drawdown -32 %. In live use take splits from the data provider only.
- **serious**: Much of the profit sits in the opening print itself. If the same names are sold at 9:35 instead of in the opening auction, with 1.5 bp extra cost, the stock part shrinks clearly. The result depends on really getting the official opening price every day. *Size:* V2 on idle nights, spread over all days: 2010-2015 0.138 -> 0.095, 2017-2024 0.149 -> 0.128, 2025-01..2026-03 0.167 -> 0.103 %/day. Combined: 0.217 -> 0.174, 0.358 -> 0.337, 0.454 -> 0.390. *Fix:* Use market-on-open orders only, sent before the auction cut-off. Track the fill against the official open from the first day. Show the 9:35 number next to the headline as the case where the auction is missed.
- **serious**: The recent sealed evidence is much weaker than the 2005-2015 t values suggest. V2 was also picked over V1 using the sealed sets themselves, so its reported value is the better of two. *Size:* Stock part 2025-01..2026-12: V2 0.144 %/day with t 2.0, V1 0.110 with t 1.3. In April to December 2026 V1 gave 0.025 and V2 0.104, and neither beats the same 100 stocks beyond chance (t -0.4 and 1.0). V1 minus V2 is a fair size for the selection effect: 0.014 (2010-15), 0.022 (2017-24), 0.034 (2025-26) %/day. One night (NBIS +52 %, a real event confirmed by Yahoo) is about 0.012 of V2's and 0.027 of V1's 2025-26 every-night mean. *Fix:* Quote V1 and V2 side by side. Do not use the 2005-2015 t value as proof for today. Say that 2025-26 alone is only just significant.
- **minor**: Noise from the LightGBM seeds and from definitions. The three frozen seeds are average, not lucky, but the 2025-26 number moves a lot with the seed. *Size:* Eight groups of three seeds in 2025-01..2026-03: 0.182 to 0.237 %/day every night, 0.156 to 0.188 on idle nights. Frozen seeds: 0.194 and 0.169. All 24 seeds: 0.201 and 0.167. *Fix:* Use more seeds in live operation (10 to 25) and report the band.
- **minor**: The fund filter uses today's symbol list. Real stocks whose symbol is a fund or lookalike today are missing from the 2005-2015 pool: FB, EMC, PCLN, GENZ, CAM, SPLS, SHLD, GDT and others. This is information from the future, but it is not linked to returns. *Size:* My V1 with their list 0.2267, with a corrected list 0.2239 %/day every night. On idle nights 0.143 against 0.141. About 0.003 in their favour. *Fix:* Correct the list by hand for the old panel. No effect on the conclusion.
- **minor**: Held names without a next opening price are booked as 0 %. The causes are mergers, symbol changes and holes in the data, not failures: LCC, RIMM to BBRY, Sprint, DIS, REGN. *Size:* V2 2005-2015: 5 of 26,060 positions. V1: 1 of 26,150. 2025-01..2026-03: none of 3,080. The largest missed move I found is about -0.5 % of the account once (REGN). Estimated effect below 0.0005 %/day. *Fix:* Book the next available price instead of 0. In live use check for merger closings on the day of purchase.
- **minor**: The full-day filter counts all names that are ever in the pool, and that set depends on the whole file. On one earlier day the cut panel and the full panel disagreed on whether the day is tradable. The likely cause is a half day at the border, 2025-07-03, with a ratio of 0.49 against the limit 0.50. I inferred the day, I did not trace it. *Size:* One day in the four cuts, so close to 0 %/day. *Fix:* Use the exchange calendar for half days instead of counting bars.
- **minor**: The idle flag is known at 15:57, but the stock purchase is booked at the 15:55 price. *Size:* With the flag computed from prices before 15:55, 95 % of days agree. The stock part changes from 0.1347 to 0.1348 (2010-2015) and from 0.1496 to 0.1554 (2017-2024). No gain for them. *Fix:* Decide both at the same minute in live use.
- **minor**: Single-stock overnight risk is large by design, because the top name gets 18 % of the account. Real nights in the sample: DNDN -59 % at 18 % weight, DDD -42 % at 18 %. A Bear Stearns night (-89 %) at full weight would cost about 16 % of the account in one night. *Size:* Measured worst stock night -10.7 % after the correction. The -16 % is an assumption about a case that did not happen to the picks. *Fix:* Tell the user this directly. A cap near 10 % per name would limit it; I did not test its cost.

### survived

Attacks that did not break it, all measured:
- INDEPENDENT REBUILD: gives the same or slightly higher numbers in both sealed periods.
- LOOK-AHEAD IN SCORES, POOL, FACTS AND REFITS: the erasure test on the sealed panels is clean for V1 and V2. By reading the code: dollar volume and rank are shifted one day, volatility is lagged, and training rows end 6 sessions before the scoring day.
- SAME-DAY VOLUME IN THE SPLIT FACTOR: rebuilding the factors with volume known at 15:45 changed none in the top 300 on the 4 test days. The rule has the crash problem above, but I found no sign that it leaks into the scores.
- repair(): changes nothing within the top 300 in 2005-2015. In 2016-2024 it changes only GE on 2021-08-02, a real reverse split.
- REMOVAL OF RETURNS ABOVE 100 %: never touched a held position in 2005-2015 or 2016-2024. In 2025-01..2026-03 I found none either.
- topk PRE-SELECTION: my version has none and finds the same result.
- 15:45 FACTS AGAINST THE 15:55 PRICE: buying at the first trade at or after 15:55 gives 0.2468 against 0.2471 (2005-2015). Facts frozen at 15:30 give 0.201 against 0.203 for V1 2005-2015, 0.172 against 0.161 for V1 2025-26, and 0.162 against 0.194 for V2 2025-26.
- DAY-OLD SCORES: yesterday's scores still earn 0.168 for V1 in 2005-2015, and 0.090 (V1) and 0.100 (V2) in 2025-26. The effect is slow and persistent, not a leak from the last minutes.
- DEAD COMPANIES: Bear Stearns, Lehman, Washington Mutual, Wachovia and Countrywide are in the data.
- OFFICIAL PRICES: for 2025-03..2026-03 Yahoo opens and closes give 0.204 against 0.209 %/day for V2. The mean difference per position is 0.6 bp, with no large outliers. I did not compare 2005-2015 opens with an official source.
- IDLE FLAG: 63 % idle by theirs and by my own 5-minute calculation. Funds and stocks are never held on the same night.

### realistic net

STOCK PART GOING FORWARD: about 0.10 %/day averaged over all days, plausible range 0.03 to 0.16. This is a judgement built on these measurements:
- V2 on idle nights measured 0.138 (2010-15), 0.149 (2017-24) and 0.144 (2025-26), so about 0.14.
- Minus about 0.02 because the better of two models was chosen on the test sets.
- Minus about 0.02 for missed or worse opening fills. Missing the auction every day would cost 0.02 to 0.06.
- No large deduction for look-ahead, because I found none.
- Weak years are normal. In 2022 the stock part was -0.065 %/day, and in 2026-01..03 it was -0.146.

COMBINED SYSTEM: about 0.25 to 0.28 %/day as a long-run average.
- The funds alone averaged 0.17 over all tested days (0.079 in 2010-15, 0.209 in 2017-24, 0.271 in 2025-26). I took the fund numbers as given and did not audit them.
- The 0.414 for 2025-26 is a good period, not an expectation. Its t is 2.4 and two thirds of it comes from the funds.
- In a single year the uncertainty of the mean is roughly ±0.2 %/day (one standard error), so a flat or losing year is quite possible even if everything is right.

I would not present 0.3 %/day as reliable. The sealed periods joined give 0.267, and 2010-2015 gives 0.217.

### recommendations

1. Correct the Wachovia night and republish the 2005-2015 V2 line: mean 0.241, Sharpe 2.56, drawdown -32 %, worst night -10.7 %. The combined numbers from 2010 on do not change.
2. Replace the split rule with an official split list or a share-volume check, in the backtest and above all in the live code. Also check the 2016-2024 training panel for crashes read as splits. I checked only the held positions there and found none wrong.
3. Tell the user three things plainly:
   - The effect is real in this data and has no look-ahead that I could find.
   - The recent evidence is modest: t 2.0 for the stock part in 2025-26.
   - A realistic combined figure is about 0.25 to 0.28 %/day, not 0.41.
4. Show V1 next to V2, and the sale at 9:35 next to the sale in the auction.
5. Run it on paper or with small money first. Compare every fill with the official opening price. If the average shortfall against the official open is above about 5 bp per night, a large part of the recent edge is gone.
6. Consider a cap near 10 % per stock and more seeds for LightGBM. Test both on 2016-2024 only, because all sealed sets are now used up.
7. Use the exchange calendar for half days, and book the next available price for names without a next open.

Files, all in /tmp/claude-0/s/079399616019/scratchpad/work/r4/att_rebuild:
- Rebuild: mine.py, run_mine.py, mine_H.npz, mine_N.npz, comparison in cmp.py.
- Tests: erase.py and erase.log (future erasure), shuf.py (shuffle), fixwb.py (Wachovia), stale.py and stale.log (older facts, seeds), miss.py (missing opens), yhN.py (Yahoo), idle.py (idle flag), last.py (9:35 exit).
- Split candidates: p3H.txt, p3N.txt.
The large extracts are deleted. ext_day.py, ext_m5.py and shrink.py recreate them in a few minutes.

## 2. Prices, auctions and costs

### verdict

holds with corrections

### rebuilt or measured

All figures are %/day net / Sharpe, V2 unless marked. Saved nightly returns were reproduced from the panels to within 6e-9.

**1. Official Yahoo opens and closes (exact split factors, dividends on the ex-day)**

Coverage by picks: 73 % in 2005-15 (names Yahoo has deleted are missing), 94 % in 2017-24, 99.9 % in 2025-26, 100 % in Apr-Dec 2026.

| Every night | Claimed | Official prices where they exist |
|---|---|---|
| 2005-15 V2 | 0.245 | 0.248; 0.2445 after also fixing Wachovia (problem 1) |
| 2005-15 V1 | 0.201 | 0.204 |
| 2017-24 V2 | 0.189 | 0.193 |
| 2017-24 V1 | 0.187 | 0.189 |
| 2025-01..2026-03 V2 | 0.194 | 0.198 |
| 2025-01..2026-03 V1 | 0.162 | 0.164 |

- Gross bp per $ on the covered 2005-15 picks: first print 28.9, official open 28.7, plus dividends 29.2. Official close to official open plus dividends: 26.6.
- First print minus official open averages between -0.5 and +1.9 bp a year for both exchanges.
- Uncovered (delisted) names in 2005-15 have 28 % of the weight and earn 0.074 of the 0.245 (30 %). On idle nights 2010-15 they earn 0.030 of 0.138. The profit does not sit there.

**2. Own 1-minute rebuild.** I downloaded the raw 1-minute months again: 126 for 2005-15, 90 for 2017-24, 15 for 2025-26. BASE below means bought at the 15:57 price, NYSE names sold at the mean price of their heaviest minute in 9:30-9:32, published spreads, two split errors fixed.

| V2 | Stock part every night: claimed -> BASE | Stock part on idle nights: claimed -> BASE | Combined: claimed -> BASE | Combined, sold 9:31 (3 half spreads in all) | Combined, sold 9:35 | Combined, sold 9:45 |
|---|---|---|---|---|---|---|
| 2010-15 (every night: 2005-15) | 0.245/2.63 -> 0.204/2.14 | 0.138 -> 0.121 | 0.217/1.47 -> 0.200/1.35 | 0.155 | 0.166 | 0.159 |
| 2017-07..2024 | 0.189/1.95 -> 0.177/1.83 | 0.149 -> 0.139 | 0.358/1.94 -> 0.348/1.89 | 0.328 | 0.328 | 0.287 |
| 2025-01..2026-03 | 0.194/1.57 -> 0.212/1.71 | 0.167 -> 0.169 | 0.454/1.97 -> 0.456/1.99 | 0.413 | 0.392 | 0.353 |

- Shipped system alone: 0.079, 0.209 and 0.287 in the three periods.
- V1 BASE combined: 0.184, 0.327 and 0.459.
- 2025-01..2026-12 joined, V2: claimed 0.414, BASE 0.416. The Apr-Dec 2026 stretch is unchanged because it already uses official prices.
- Extra return over the same 100 stocks in 2005-15, gross of cost: t 15.0 at the first print, 13.7 with the NYSE auction minute and 15:57 entry, 9.7 when sold at 9:35.

**3. NYSE and Nasdaq, gross bp per $, every night (first print / 9:35 / 10:00)**

| Period | NYSE | Nasdaq |
|---|---|---|
| 2005-15 | 30.9 / 22.5 / 17.3 | 27.5 / 20.9 / 18.2 |
| 2017-24 | 19.0 / 15.4 / 10.1 | 26.7 / 26.1 / 18.8 |
| 2025-26 | 16.5 / 12.4 / 7.2 | 29.0 / 26.8 / 20.9 |

**4. Break-even cost, whole round trip in bp of the money traded (the claim charges 3.7 to 5.5)**

| V2 | Break-even |
|---|---|
| 2005-07 | 33 |
| 2008-09 | 42 |
| 2010-12 | 27 |
| 2013-15 | 20.5 |
| 2010-15 idle nights | 28 |
| 2017-24 | 23 |
| 2025-26 | 23 |

### problems

- **serious**: The result depends on really getting the opening auction. Picks fall after the open by more than the pool does. A missed, rejected or late opening order loses a large part of the gain. *Size:* V2 idle-night stock part, BASE vs sold at 9:31 (three half spreads in all) / 9:35 / 9:45: 2010-15 0.121 -> 0.076 / 0.087 / 0.080. 2017-24 0.139 -> 0.119 / 0.119 / 0.078. 2025-26 0.169 -> 0.127 / 0.105 / 0.066 %/day. For Apr-Dec 2026 only hourly bars exist: gross edge on idle nights falls from 20.1 bp at the open to 6.8 bp at 10:30. *Fix:* Send opening-auction orders only, before the exchange cutoffs. Record every real fill against the official open. Show the 9:35 result (combined 0.166 / 0.328 / 0.392) next to the headline as the case where the auction is missed.
- **serious**: The recent evidence for the stock part is thin. The prices are right, but the average is uncertain and the last year is weak. *Size:* V2 stock part on idle nights, 2025-01..2026-12, BASE: 0.145 %/day with a standard error of 0.071 (t 2.0). Last 252 sessions: 0.040 with a standard error of 0.10 (t 0.4). Q1 2026: -0.154. In the last 39 nights with 5-minute data the V2 picks lost 7 to 10 bp a night and V1 lost 46 to 50 bp. In 2025-01..2026-03 the best 40 positions made 54.4 of 71.7 points and the worst 40 lost 49.4. *Fix:* Do not present 0.414 as an expectation. Always print the standard error and the last-12-months figure beside it.
- **minor**: For NYSE names in 2005-2015 the first consolidated print is slightly better than the auction. 27 % of NYSE picks traded at 9:30 but had their heaviest minute at 9:31-9:32, and 16 % had a first print equal to the last premarket trade. The model was trained on this same first print, so it may have learned a little of it. Yahoo's official open cannot test this, because it equals the first print in 69 to 100 % of NYSE cases. *Size:* NYSE picks: -3.7 bp against -1.1 bp for the pool in 2005-15, worst in 2008-09 (-6.5 against -3.0). Every-night stock part 0.246 -> 0.221 in 2005-15 and 0.378 -> 0.323 in 2008-09. Idle nights 2010-15 0.142 -> 0.131. Zero in 2017-24 and 2025-26. The auction minute is a proxy, not the real NYSE auction price. *Fix:* Quote 2005-2015 with the NYSE haircut: 0.22 every night at the claimed cost, 0.20 with fair spreads.
- **minor**: Costs are a little low for 2005-2009. The claim uses a 2 bp half spread on entry. Published figures: median S&P 500 quoted spread about 2 cents in 2005-06, about 2.3 cents in Oct 2008 and 1.25 cents by mid 2009 (Knight chart in Angel/Harris/Spatt). Average effective half spread 2003-2017: 2.15 bp for Dow stocks and 3.05 bp for S&P 500 stocks (Fed paper 2019-051). Largest NYSE quintile in 2002-03: 3.63 bp (Hendershott/Jones/Menkveld). My noisy bounce estimate for the picks is 1.4 to 3.1 bp in 2010-15 and about 3 to 5 bp in 2009. The half spreads I assumed for 2010 onward are my own choice (0.6 cent, at least 2.2 bp). *Size:* V2 every night: 2005-07 0.282 -> 0.268, 2008-09 0.363 -> 0.337, 2010-12 0.216 -> 0.204, 2013-15 0.159 -> 0.151, 2017-24 0.189 -> 0.183, 2025-26 0.192 -> 0.187. With 2 x half spread on both sides, idle nights still give 0.089 (2010-15), 0.106 (2017-24) and 0.126 (2025-26). *Fix:* Use the larger of 1 cent (2005-08) or 0.6 cent (from 2010) and 2.2 bp as the half spread, 3.5 bp in 2008-09, and 1 bp for the opening auction.
- **minor**: One false win. Wachovia (WB) fell from 9.56 to 1.26 over the weekend of 2008-09-26, and the panel read this as a 1-for-8 split. The trade is booked at +18.0 %; the real result was -85.3 %. V2 held it at 9.1 % weight. *Size:* -9.4 points of equity. V2 2008 falls from 0.362 to about 0.325 %/day. V2 2005-15 drawdown goes from -25 to -32 % and the worst night from -10.5 to -10.7 %. No effect on the combined system (before 2010, on a fund night) and V1 did not hold it. Bear Stearns 2008-03-17 has the same error in the panel but was not held. *Fix:* In split_factor, require confirmation from a corporate-action list or the next day's volume. Set f = 1 for WB 2008-09-29 and BSC 2008-03-17, then rerun.
- **minor**: False losses that offset the false win. 3D Systems (DDD) 2013-02-22 missed a 3-for-2 split: booked -41.9 %, real -12.9 %. AIG 2011-01-19 missed its warrant distribution: booked -11.7 %, real about +5.3 %. US Airways to American 2013-12-06 is booked at 0, real +5.9 %. Dividends are left out, which is conservative. *Size:* DDD +5.3 points, AIG +2.8, LCC +1.1 (V2). Net of WB, V2 2005-15 is unchanged at 0.245. Combined 2010-15 rises from 0.217 to 0.222. Dividends add 0.3 to 0.6 bp a night. *Fix:* Repair these dates in the panel. Nothing depends on them.
- **minor**: The label says bought at 15:57 but the code uses the last trade before 15:55. In 2017-24, two dates carry bad data: NYSE's faulty opening of 2023-01-24 (VLO +11.9 % booked, +2.4 % official) and the gap around 2024-11-13. *Size:* Entry at 15:57 instead: 2005-15 0.246 -> 0.243, 2017-24 0.188 -> 0.186, 2025-26 0.193 -> 0.210. The 2023-01-24 trades overstate V2 by 2.8 of 427 points, about 0.0015 %/day. *Fix:* Correct the label. Drop 2023-01-24 for NYSE names in the research years.

### survived

- **Made-up prices:** official opens and closes give the same or a slightly better result in every period, for V1 and V2.
- **Profit hidden in deleted tickers:** no. Delisted names earn in line with their weight. Their edge also survives later exits, for example 31.7 bp at the first print, 26.7 at 9:31 and 22.7 at 9:45 in 2005-15.
- **First print too high:** no. Against the last premarket trade (9:27 or later), first prints of the picks differ by +0.2 bp in 2005-15, -0.1 to +1.1 in 2017-24 and +0.2 to +0.9 in 2025-26, the same as the pool. The first print sits at 0.50 to 0.54 of the range of its own minute.
- **15:55 price at the bid:** no. It sits at 0.505 of its minute's range in 2005-07 (pool 0.497), 0.510 in 2008-09 and 0.501 in 2025-26. Entry at 15:50, 15:56, 15:57, 15:58, 15:59 or the close moves the gross edge by at most 3 bp in most periods and by about 6 bp in 2008-09. In 2005-09, even paying the highest price of the 15:57 minute on every buy leaves 25 bp gross.
- **Only one exchange:** no. NYSE and Nasdaq names both earn in every period.
- **Spreads:** break-even is 20 to 42 bp a round trip, against 4 to 8 bp realistic. Low-priced stocks (under $20) are 18 % of weight and 22 % of profit in 2005-15, and earn nothing in 2025-26.
- **A few lucky trades:** in 2005-15 the top 40 wins (+103 points) and top 40 losses (-103) cancel. I checked each against Yahoo where it exists, otherwise against the later prices of the same day. Only WB was a wrong win. The median position earns 23 bp and 59 % go up.
- **2025-26 list:** I found no wrong position. The largest is NBIS 2025-09-08 at +51.9 %, confirmed by the official open and worth 3.8 of 71.7 points.
- **Ticker reuse and splits:** all other splits among held names in the three panels check out, except the misses listed under problems. No reused ticker created a return.
- **t 15.7:** falls only to 13.7 with fair entry and NYSE auction prices, and to 9.7 at 9:35.

### realistic net

**Measured, prices and costs made fair (V2, idle nights only)**
- 2010-15: 0.121 %/day (t 5.0)
- 2017-24: 0.139 (used for the design, so flattering)
- 2025-26: 0.145 (standard error 0.071)
- Last 252 sessions: 0.040 (standard error 0.10)
- If the opening auction is missed and sold at 9:35: 0.087 / 0.119 / 0.105 (2025-01..2026-03)

**My estimate going forward (judgement, not measured)**
- **Stock part:** about 0.08 to 0.10 %/day of total equity, with a plausible range of 0.02 to 0.14. I start from the sealed 0.12 to 0.145 and take off for a weak last year, for fills that will sometimes miss the auction, and for shrinkage of a chosen model.
- **Shipped system:** it averages 0.168 over 2010-15, 2017-07..2024 and 2025-26 together, by number of days.
- **Combined:** about 0.25 %/day, range 0.12 to 0.35, with a drawdown of 35 to 45 %. Not 0.36 to 0.41.

**About 0.30 %/day.** Over all tested days since 2010 the combined system with fair prices averages 0.30. That average includes the research years, and 2010-15 gives only 0.20.

The price side costs little: -0.017 %/day in 2010-15, -0.010 in 2017-24, about zero in 2025-26. The uncertainty is about whether the effect lasts and about real auction fills, not about false prices.

### recommendations

1. Restate the headline with fair prices:
   - 2010-15: 0.079 -> 0.200
   - 2017-07..2024: 0.209 -> 0.348
   - 2025-26: 0.271 -> 0.416
   - Stock part every night 2005-15: 0.204, Sharpe 2.1
   - Drawdown of the 2005-15 stock part: about -32 % after the Wachovia fix at claimed cost, not -25 %
2. Next to it, show the auction-missed case (sold 9:35: 0.166 / 0.328 / 0.392 for 2025-01..2026-03) and the last 12 months of the stock part (0.040, t 0.4).
3. Fix split_factor so that a crash cannot pass as a split (WB, BSC). Repair DDD, AIG and LCC, then rerun.
4. Trade it only with real opening-auction orders. If the order cannot be placed before the cutoff, sell at 9:31-9:35 and expect 14 to 38 % less from the stock part, depending on the period.
5. Paper trade at least 3 months first and log, for each name: the 15:57 fill against the last trade, and the auction fill against the official open, NYSE and Nasdaq separately. The real NYSE auction price is the one thing this data cannot show. My heaviest-minute proxy says it does not matter since 2017.
6. Do not switch to Nasdaq-only. Nasdaq was stronger after 2016 but not before.

**Not verified:** the exchange listing of delisted names (from general knowledge and ticker length), real NYSE auction prints, market impact, and any independent price source for the 27 % of 2005-15 picks that Yahoo has deleted. For those I only have consistency with later prices of the same day.

**Limits:** my folder was briefly at about 600 MB because of one temporary raw file, above the 500 MB limit. It is now 102 MB and the big caches are deleted. The 1-minute extracts can be rebuilt with ext.py and m1build.py.

**Files** in /tmp/claude-0/s/079399616019/scratchpad/work/r4/att_prices:
- picks.py, off.py, a1.py, fix.py: official prices and corrections
- ext.py, m1build.py, a3.py, a4.py, a5.py, comb.py: 1-minute tests and combined system
- a2.py: later exits by exchange
- cost.py, roll.py: spreads
- top.py: biggest wins and losses
- c1.py, c2.py, c3.py: Apr-Dec 2026

**Published spread sources:**
- https://www.federalreserve.gov/econres/feds/files/2019051pap.pdf
- https://faculty.haas.berkeley.edu/hender/Algo.pdf
- https://www.hsgac.senate.gov/wp-content/uploads/imo/media/doc/STMTANGELJamesGeorgetownwithattachments.pdf

## 3. Statistics

### verdict

holds with corrections

### rebuilt or measured

All numbers are % per day, simple averages, net of the authors' cost unless stated. "Idle part" means the stock profit spread over all calendar days. I recomputed the stock part from W and prices: my nightly series matches the saved ones to 1e-8. joined.py reproduces exactly.

HEADLINE, claimed vs mine: identical
| period | shipped | with V2 | growth per day | Sharpe | drawdown | 90 % block-bootstrap range | without best 1 % of days | holding TQQQ/SOXL half and half |
|---|---|---|---|---|---|---|---|---|
| 2010-15 | 0.079 | 0.217 | 0.189 | 1.47 | -34 | 0.130..0.313 | 0.112 | 0.176, Sharpe 0.75, DD -59 |
| 2017-07..2024 | 0.209 | 0.358 | 0.315 | 1.94 | -35 | 0.261..0.453 | 0.243 | 0.249, Sharpe 0.76, DD -86 |
| 2025-26 | 0.271 | 0.414 | 0.344 | 1.74 | -42 | 0.235..0.616 | 0.263 | 0.320, Sharpe 0.76, DD -76 |
| 2022-24 | 0.145 | 0.251 | 0.202 | 1.27 | -31 | 0.105..0.413 | - | 0.108 |
| both sealed periods joined | 0.128 | 0.267 | 0.229 | 1.52 | -42 | 0.186..0.348 | - | 0.213 |
| 2017-07..2026 | 0.222 | 0.370 | 0.321 | 1.88 | -42 | 0.286..0.456 | 0.240 | 0.264 |
| same, without 2020 | 0.191 | 0.321 | 0.274 | 1.65 | -42 | 0.235..0.407 | - | 0.230 |
| everything | 0.168 | 0.312 | 0.271 | 1.73 | -42 | 0.250..0.375 | 0.188 | 0.231 |

Year means with V2, 2010-15: .525 .124 .213 .229 .187 .104. From 2017: .269 .245 .261 .777 .503 .101 .411 .243 .402 .427. That is 6 of 16 years at or above 0.30, and 5 of 10 since 2017.

1. ALPHA OR EXPOSURE (V2, every night). Random picks have the same volatility and beta, from the same 100 stocks, same nights and weights, same cost, 1000 draws.
| period | picks | matched random | extra (t) | best of 1000 draws |
|---|---|---|---|---|
| 2005-15 | 0.247 | 0.075 | 0.172 (12.9) | 0.100 |
| 2017-24 | 0.191 | 0.073 | 0.118 (6.2) | 0.111 |
| 2025-01..2026-03 | 0.196 | 0.154 | 0.042 (0.9) | 0.279 |
| 2026-04..12 | 0.195 | 0.188 | 0.007 (0.1) | 0.327 |
| last two rows joined | 0.194 | 0.166 | 0.029 (0.9) | - |
- Eight other ways of matching give 0.025 to 0.112 (t 0.7 to 2.5) for 2025-26, 0.16 to 0.22 for 2005-15 and 0.10 to 0.17 for 2017-24.
- Beta-adjusted against the pool of 100, as the authors do: 0.237, 0.173, and 0.147 (t 2.3) in 2025-26.
- Regression on SPY, pool, strongest today, 21- and 126-day momentum, high volatility and past-year overnight return: alpha 0.114 (t 9.0), 0.126 (t 6.3), 0.126 in 2025-01..2026-03 (t 2.4), 0.038 in test C (t 0.3).

What the idle nights earn in other holdings (idle part):
| holding | 2010-15 | 2017-24 | 2025-26 |
|---|---|---|---|
| V2 | 0.138 | 0.149 | 0.144 |
| matched random stocks | 0.048 | 0.060 | 0.113 |
| 10 strongest today | 0.055 | 0.106 | 0.071 |
| 10 best past-year overnight | 0.093 | 0.109 | 0.072 |
| 10 highest volatility | 0.071 | 0.081 | 0.059 |
| TQQQ/SOXL overnight, 6 bp cost | 0.100 | 0.066 | 0.004 |
| SPY overnight | 0.003 | 0.002 | 0.002 |
V2 is first in every period.

2. CONCENTRATION, V2 every night
| period | mean | without best 1 % / 5 % of nights | without best and worst 5 % | without best 10 / 20 names | without best and worst 10 names | months up |
|---|---|---|---|---|---|---|
| 2005-09 | 0.330 | 0.249 / 0.088 | 0.289 | 0.181 / 0.106 | 0.204 | 85 % |
| 2010-15 | 0.186 | 0.144 / 0.050 | 0.186 | 0.103 / 0.059 | 0.118 | 85 % |
| 2017-20 | 0.192 | 0.134 / 0.019 | 0.188 | 0.065 / 0.023 | 0.091 | 81 % |
| 2021-24 | 0.190 | 0.124 / -0.020 | 0.148 | 0.062 / 0.015 | 0.090 | 62 % |
| 2025-26 | 0.197 | 0.132 / -0.062 | 0.164 | 0.067 / 0.018 | 0.115 | 58 % |
- The best 3 months are 67 % of the 2025-26 profit; 2020 is 58 % of the 2017-20 profit.
- Sectors, from my own labels: energy and mining gave 0.158 of 0.330 in 2005-09. Meme, crypto, quantum, space, nuclear and EV/solar names gave 0.129 of 0.190 in 2021-24 (22 % of weight) and 0.095 of 0.197 in 2025-26 (26 % of weight).

3. DECAY. Extra over matched random by year 2005-2015: .146 .060 .208 .326 .284 .181 .186 .118 .103 .170 .095. By year 2017-2026: .062 .073 .049 .206 .270 .027 .073 .152 .057 -.001. Slope -0.0066 a year (t -3.2 from 2005). Against the pool: slope -0.0064 (t -2.3), end-2026 level 0.13.

4. V2 minus V1, paired, every night: 2005-15 0.044 (t 4.2), 2017-24 0.003 (t 0.2), 2025-26 0.072 (t 1.0). On idle nights in test N, the test that decided: 0.009 (t 0.1).

5. THE GAP 2016-04..2017-07, which was not covered. I fitted both models on the 2004-2015 panel only (V2 on 2013-15) and ran them forward. V2 every night 0.124 (Sharpe 2.1), idle part 0.065, shipped 0.255, together 0.320. The same old model on 2017-07..2024 gives 0.210 every night (t 5.2) against 0.191 for the authors' walk-forward, and 0.238 on 2025-01..2026-03 against 0.196.

### problems

- **serious**: In the last 24 months most of the stock profit is not stock picking. It is the pay for owning very volatile, high-beta stocks overnight. Random picks of the same volatility and beta earned almost as much. The reported 'extra return' uses only beta to the pool of 100, which hides this. *Size:* 2025-26 every night: picks 0.194, matched random 0.166, extra 0.029 (t 0.9). Idle nights: 0.226, 0.177, 0.049 (t 1.2). In the combined system matched random stocks give 0.113 of the 0.144 stock part. Across eight ways of matching, exposure explains about 35 % to 80 % of the recent profit. In 2010-15 and 2017-24 it was 0.048 of 0.138 and 0.060 of 0.149. *Fix:* Show the extra over volatility- and beta-matched picks next to the headline. Do not call the recent profit 'the same alpha as in the research years'. Use the matched extra as the live monitor.
- **serious**: The selection edge has shrunk. The recent matched extra is hard to square with the earlier strength. *Size:* Matched extra: 0.212 (2005-09), 0.142 (2010-15), 0.103 (2017-20), 0.131 (2021-24), 0.029 (2025-26). Slope -0.0066 %/day per year, t -3.2. If the 2017-24 strength still held, a result this low has probability 0.010. If only half held, it is unremarkable (z -0.9). Against the pool the drop is not significant (0.173 to 0.150, p 0.37). *Fix:* Plan with half or less of the earlier selection edge: 0.03 to 0.055 %/day in the combined system.
- **serious**: The 0.3 % sentence is a statement about 2017-2026 backtests and depends on the mix of years. 2017-07..2024 is the period on which both parts were chosen. The clean periods joined miss 0.30. *Size:* Sealed 2010-15 plus 2025-26 joined: 0.267 (90 % range 0.186..0.348, 75 % chance the true mean is below 0.30). 2022-24: 0.251. 2010-15: 0.217 (92 % below). 2017-26 without 2020: 0.321. For 2025-26 alone, 0.414 has a range of 0.235..0.616. Half of the years since 2017 are below 0.30. *Fix:* Use the wording in the recommendations. Always print 2010-15 = 0.217 and sealed joined = 0.267 beside it.
- **serious**: The second half of 2026 is weak, and the good 2025-26 average hides it. *Size:* 2026-07-01..12-24: system +1.1 % in total (mean 0.10 %/day). 2026-09-01..12-24: -12.4 %, stock part -1.0 %. Last 126 days: system 0.153 %/day, stock part 0.080. Last 252 days: stock part 0.043. *Fix:* Say this on the first page. The person would be starting after four losing months.
- **serious**: The night book is one bet, not ten. The names move together, are held without any possible stop, and lose hard when the market gaps down. *Size:* Effective number of independent names: 2.4 (2005-15), 2.7 (2017-24), 2.0 and 1.6 (2025-26). Average result when SPY falls more than 1 % overnight: about -2.5 % (149 nights in 2005-15). Worst stock nights: -10.5 % (2007-05-08), -10.4 % (2020-03-16), -7.6 % (2026-11-25). In 2022 the stock part lost 16.4 %. *Fix:* Describe the risk as one concentrated position with beta of about 1.5 to 2. Consider capping single weights at 10 %. That cap is my suggestion and is not tested here.
- **serious**: A stock with 18 % weight halving overnight is not hypothetical. It has already happened once in this record. *Size:* DNDN 2007-05-08, weight 18 %, -58.7 %: -10.7 % of the account from one name. UPST 2022-05-09 fell 56 % at 2 % weight. In about 49,500 picks, 2 fell more than 50 % and 63+60 fell more than 10 % through 2024. At about 1,560 picks a year, that is one halving every 16 years at any weight and rarely at 18 %. If it happens: -9 % of the account, plus whatever the other nine names lose. *Fix:* State the number plainly. The largest one-day loss still comes from the funds: -21.6 % on 2026-11-05.
- **minor**: Choosing V2 was allowed by the frozen rule, but the evidence from the recent test is nil. All the statistical support comes from 2005-15. *Size:* V2 minus V1 on idle nights: 0.009 in 2025-01..2026-03 (t 0.1) and 0.022 in 2010-15 (t 1.6). If both were equally good, the rule would still pick V2 about 9 % of the time. V2 was also the best of about 13 tree and ridge variants on 2021-24: 0.167 against an average near 0.14. The advantage is real but small. *Fix:* Expect V2 to beat V1 by 0.01 to 0.02 %/day in the combined system, not by the 0.079 seen in test C (0.104 against 0.025).
- **minor**: Test C proves little in either direction. *Size:* V1 extra -0.05 (t -0.4). If the earlier strength held, a result this low or lower has probability 0.05. V2: 0.194 every night with t 1.2, matched extra 0.007 (t 0.1). For V2, p is 0.36 under the earlier strength. *Fix:* Report C as inconclusive. Do not use V2's 0.194 as confirmation.
- **minor**: Many variants were tried in the research years. I counted roughly 250 to 300 night-type configurations by reading the scripts, without the ml folder. No log of the count exists, so this is an estimate. *Size:* Deflated Sharpe of the research-year stock part (1.92): 0.99 with 300 trials and 0.98 with 1,000 if trials differ only by noise. It is 0.69 if their Sharpe spread was 0.6. For 2025-26 (Sharpe 1.43) it is 0.70 with 300 trials. *Fix:* Rely on 2005-15 and on the old-model test, not on the research-year Sharpe.
- **minor**: The 2005-15 panel was sealed, but the idea was not new to those years. Research on overnight persistence and next-day reversal used samples covering roughly 1993-2013. This is from my memory, not looked up. *Size:* It fits the pattern of a stronger 2005-09 (0.212) than 2010-15 (0.142). I cannot give the bias in %/day. *Fix:* Treat 2005-15 as proof that the method is not overfitted, not as a forecast of today's size.
- **minor**: The stocks are priced at the last trade before 15:55, while the idle decision is made at 15:57. Buying in the closing auction instead removes the head start. *Size:* Idle part 0.138 to 0.132 (2010-15), 0.149 to 0.134 (2017-24), 0.167 to 0.170 (2025-01..2026-03). *Fix:* Quote the auction numbers, or price at 15:57 to 15:59.
- **minor**: Much of the profit sits in the opening print. This belongs to the execution review, but it also says what the edge is: an overnight mark-up that starts to fade within minutes. *Size:* Idle nights, same cost, exit at 9:35 instead of the open: 22.0 to 16.8 bp (2010-15), 23.9 to 21.9 bp (2017-24), 25.9 to 17.4 bp (2025-26). At 9:45: 15.6, 15.2 and 11.3 bp. That is 0.01 to 0.09 %/day in the combined system. *Fix:* Use only market-on-open orders and compare real fills with the first print.
- **minor**: One data error among the picks works against the claim. DDD had a 3-for-2 split on 2013-02-25 (known from memory) that the panel does not adjust, so it is booked as -41.9 % at 18 % weight. *Size:* Understates 2010-15 by about 0.004 %/day. *Fix:* Correct the split. The -6.7 % night becomes about -1.5 %.

### survived

These attacks did not break it:
- Overfitting to the research years. Models fitted only on 2004-2015 data earn 0.210 %/day every night in 2017-07..2024 (t 5.2) and 0.238 in 2025-01..2026-03. That is as good as or better than the authors' own walk-forward (0.191 and 0.196). This is the strongest evidence in favour, and it also explains why 2005-15 looks as good as the research years: the relation is stable, not tuned.
- Pure luck in stock choice, 2005-2024. In both periods the picks beat all 1,000 volatility- and beta-matched random books, and the extra has t 12.9 and 6.2.
- "It is only momentum or high volatility." V2 beats every simple book on idle nights in every period. Alpha after seven factors is 0.114 (t 9.0) in 2005-15 and 0.126 (t 6.3) in 2017-24. In 2025-26 this is weaker: 0.126 (t 2.4) in test N and 0.038 (t 0.3) in test C.
- "It is only QQQ or TQQQ overnight." SPY and QQQ overnight on idle nights earn almost nothing. TQQQ/SOXL overnight earned 0.100, 0.066 and 0.004. After taking that out, V2 keeps 0.092, 0.125 and 0.142 (t 6.0, 5.8 and 3.1).
- A few freak jumps. Capping every stock's overnight move at 5 % leaves 0.240 of 0.247 (2005-15), 0.159 of 0.191 (2017-24) and 0.166 of 0.196 (test N). In test C it falls from 0.195 to 0.136.
- A few names. Dropping the best 10 names always hurts, but dropping the best and worst 10 together leaves 0.09 to 0.20. 55 to 64 % of all names are positive.
- The uncovered gap is not hiding a bad period. The shipped system alone made 0.239 there, and with my out-of-sample stock part 0.320.
- Arithmetic. The joined numbers, series and dates are correct, and live.npz equals the published daily file.
- Losing months: 28 % with V2 against 35 % for the shipped system alone. Worst month -27 %. Longest time under water 156 days against 446. Correlation of the two parts -0.01.

### realistic net

My best estimate going forward is 0.08 %/day for the stock part (plausible range 0.00 to 0.14) and 0.21 %/day for the combined system (plausible range 0.10 to 0.30). It is not 0.30, and it is not 0.41.

HOW I GET THERE
Measured inputs:
- Pay for simply holding such volatile stocks on idle nights: 0.048 (2010-15), 0.060 (2017-24), 0.037 (2022-24), 0.113 (2025-26). I use 0.04 to 0.05.
- Selection on top: 0.086 per idle night in 2022-26 and 0.049 in 2025-26. That is 0.03 to 0.055 per calendar day.
- Shipped system on its two sealed periods: 0.128, 90 % range 0.049 to 0.209. The 0.209 of 2017-24 was chosen on those years, so I do not use it.
Assumed, not measured: 0.01 to 0.02 %/day lost to imperfect fills in the opening auction and to the 15:55 versus 15:57 timing.
Sum: about 0.08 for stocks plus 0.13 for the funds = 0.21.

WHAT THAT MEANS FOR ONE YEAR
This resamples the 2017-26 days with the mean lowered to 0.21:
- Sharpe about 1.1, median year +50 %, 5-95 % range -24 % to +194 %.
- Chance of a losing year 16 %. Chance that the year averages 0.30 or more: 29 %.
- Drawdown worse than -40 %: 17 % within one year, 50 % within three years.
Poor case (0.12 %/day): losing year 32 %, drawdown worse than -40 % within three years 72 %.
If the measured 2017-26 mean of 0.370 simply continued: losing year 3 %, chance of a year at 0.30 or more 66 %. I do not recommend showing that as the expectation.

### recommendations

WHICH SENTENCE ABOUT 0.3 % IS TRUE
- True: "In the backtest the combined system averaged 0.37 % a day from July 2017 to December 2026, and 0.41 % a day in 2025-2026, which was not used for design. These are simple averages, before tax, at modelled prices." The frozen rule for the words "reached 0.3 % a day on average in the recent years" is met.
- True only with this next to it: 2010-2015 gave 0.217, the two unseen periods together 0.267, and 2022-2024 0.251. Half of the ten years since 2017 were below 0.30.
- Not true: "it makes 0.3 % a day", "0.3 % a day is reliable", "0.3 % is what to expect from here", or "the unseen data confirm 0.3 %". The last fails because 2025-26 alone is too short (range 0.235 to 0.616) and the unseen periods joined are below 0.30.

WHAT TO TELL THE PERSON
- Expect about 0.2 % a day on average, roughly one losing month in three, and about one losing year in six. Plan for a fall of 40 to 50 % at some point.
- Single days of -15 to -22 % come from the funds and happened four times in 2025-26. Single nights of about -10 % come from the stocks.
- The last four months lost 12 %.
- TQQQ/SOXL held half and half averaged 0.264 a day in 2017-26. It grew about 31 % a year with an 86 % fall, against about 124 % a year and -42 % in the backtest here. The advantage over holding is smoother growth, not a much higher daily average.

WHAT TO CHANGE
1. Replace "the edge is as strong as in the research years" with: strong until 2024; in 2025-26 mostly pay for owning volatile stocks overnight, with stock-picking worth 0.03 to 0.11 % a night and not clearly proven.
2. Keep V2, as the frozen rule says, but do not advertise an advantage over V1 beyond 0.01 to 0.02.
3. Quote the closing-auction version of the stock part (0.132, 0.134, 0.170).
4. Start small or on paper. Monitor monthly the extra over random picks with equal volatility and beta. If it is still around zero after about 12 more months, the stock part is only a volatile overnight bet and should be cut.
5. Test a cap of 10 % per name on the research years before using it.

NOTES
- One of my jobs reached 3.8 GB for about two minutes, above the 3 GB limit. I stopped it and reran the rest in slices below 0.8 GB.
- Large intermediate files are deleted. Scripts and small outputs are in /tmp/claude-0/s/079399616019/scratchpad/work/r4/att_stats.
- a1, a2, a3, a4, a6, a7, a8, a9 and a11 need prep.py and then prepC.py to be run first. My compaction step and the filling of SPY data in test C were inline commands and are not saved as scripts.
- In test C the QQQ overnight series is missing and counted as zero, so the QQQ figure for 2025-26 is incomplete.

## 4. Practice: account size, commission, settlement, data source

### verdict

holds with corrections

### rebuilt or measured

All numbers are %/day, net. Scripts and logs are in /tmp/claude-0/s/079399616019/scratchpad/work/r4/att_practice. Account size is held constant and the stock part trades idle nights only. Periods are always 2010-15 | 2017-07..2024 | 2025-01..2026-12, unless marked "to 2026-03".

REBUILD
- The night returns rebuilt from prices match the saved arrays to 0.006 %/night or better.
- Stock part without the 0.35 cent a share fee: mine 0.151 | 0.156 | 0.149. Theirs, with that fee: 0.138 | 0.149 | 0.143.
- Combined: mine 0.230 | 0.365 | 0.419, claimed 0.217 | 0.358 | 0.414.

1. ACCOUNT SIZE AND COMMISSION
Stock part with 10 names and whole shares, at 2k / 5k / 10k / 25k / 100k USD:
| Scheme | 2010-15 | 2017-24 | 2025-26 |
|---|---|---|---|
| Free | .147 .151 .150 .151 .151 | .149 .150 .154 .155 .156 | .132 .140 .150 .147 .149 |
| 0.35 c a share, min 0.35 | -.052 .065 .105 .129 .137 | -.019 .070 .111 .136 .147 | -.029 .060 .107 .128 .142 |
| 1 USD an order | -.420 -.094 .026 .101 .139 | -.330 -.077 .034 .106 .143 | -.329 -.088 .027 .096 .136 |
| 1.5 c, min 1 | -.420 -.099 .012 .073 .092 | -.330 -.077 .030 .095 .121 | -.329 -.088 .026 .092 .124 |
| 1.5 c, min 2 | -.987 -.340 -.104 .034 .088 | -.810 -.303 -.086 .052 .114 | -.790 -.317 -.096 .043 .115 |

Percentage fees, about the same at every account size (stock part, then combined system):
- 0.10 %: stock .026 | .032 | .021; combined .062 | .196 | .250.
- 0.15 %: stock -.036 | -.029 | -.042; combined -.022 | .111 | .166.
- 0.25 %: stock -.162 | -.153 | -.170; combined -.191 | -.057 | -.001.
- Break-even for 10 names is about 0.12 % per side in every period.

Combined system at 10,000 USD:
- free: .229 | .361 | .416
- 0.35 c scheme: .179 | .314 | .369
- 1 USD an order: .095 | .231 | .283
- 1.5 c min 2: -.045 | .097 | .149, worse than the funds alone at .059 | .184 | .245

Smallest account at which the stock part is above zero in all three periods (in brackets: if only half of the past gross edge survives):
| Scheme | 3 names | 5 names | 10 names |
|---|---|---|---|
| Free | 1,000 (1,000) | 1,000 (1,000) | 1,000 (1,000) |
| 0.35 c min 0.35 | 1,000 (3,000) | 1,500 (4,000) | 3,000 (7,500) |
| 1 USD an order | 3,000 (6,000) | 5,000 (10,000) | 10,000 (20,000) |
| 1.5 c min 1 | 3,000 (7,500) | 5,000 (15,000) | 10,000 (50,000) |
| 1.5 c min 2 | 6,000 (12,500) | 10,000 (35,000) | 20,000 (100,000) |
| 0.10 % | any (never) | any (never) | any (never) |
| 0.15 % and 0.25 % | never | never | never |

Fewer names, no commission: 5 names earn .176 | .189 | .158 (Sharpe 2.5 | 2.0 | 1.4), 3 names .198 | .207 | .153. The worst night grows from -7/-10/-8 % with 10 names to -13/-11/-8 % with 5 and -20/-14/-8 % with 3.

2. SETTLEMENT
| Combined system | 2010-15 | 2017-24 | 2025-26 |
|---|---|---|---|
| Sale money may be reused at once | .231 | .365 | .423 |
| Only settled money, T+1 | .114 | .251 | .327 |
| Funds alone | .079 | .209 | .272 |
| Only settled money, T+2 | .077 | .148 | .175 |

3. TIMING
- Facts at 15:30, bought 15:55: .131 | .142 | .172 (to 2026-03). Facts at 15:45: .139 | .155 | .167.
- Facts at 15:55, bought at the close: 2017-24 .133 against .141, to 2026-03 .191 against .170. 2010-15 was not run. The 2010-15 and 2017-24 timing runs use one seed, not three.
- Buying in the closing auction: .146 | .141 | .176 (to 2026-03).
- Selling at 9:35 instead of the open: .105 | .130 | .104 (to 2026-03).
- Selling at 9:45: .101 | .091 | .068 (to 2026-03).
- Everything decided at 15:50 (combined): .228 | .340 | .458 (to 2026-03), against .230 | .365 | .460 at 15:57.

4. YAHOO AGAINST THE PANEL, January-March 2026 (61 days)
- Yahoo daily bars plus panel snapshots give 92 % of the same 10 names.
- Everything from Yahoo hourly bars gives 67 %.

RECENT STOCK PART
- 2025: 0.250.
- 2026: 0.046, standard error 0.105, t 0.4.
- By quarter in 2026: -0.142, +0.170, +0.226, -0.084.

### problems

- **fatal**: A broker that charges a percentage of trade value destroys the stock part. It turns over the whole account twice every idle night for a gross gain of only about 23-25 bp. *Size:* Break-even is about 0.12 % per side. At 0.15 % the stock part is -0.036 | -0.029 | -0.042 %/day (2010-15 | 2017-24 | 2025-26). At 0.25 % it is -0.162 | -0.153 | -0.170, and the combined system earns -0.191 | -0.057 | -0.001. At 0.10 % it keeps only 0.02-0.03, and nothing if half of the edge is gone. *Fix:* Say in the first lines: do not use the stock part at 0.10 % or more per side. The script should ask for the commission and refuse to print stock picks when they cannot pay.
- **fatal**: Saudi per-share plans have a minimum of about 2 USD an order, and 20 orders a night make that fatal for small accounts. Published prices I found: Sahm 1.5 c a share, min 1.99 (https://www.sahmcapital.com/pricing). Derayah Global 1.99 c, min 1.99, plus VAT (https://web.derayah.com/en/platforms/derayah-global/). Raseed 0.5 %, min 0.50, cap 3 USD. Riyad Capital 1 c, min 1.99 (search snippet only). *Size:* Sahm with 10 names: -0.34 | -0.30 | -0.31 %/day at 5,000 USD, -0.10 | -0.09 | -0.10 at 10,000, +0.04 | +0.05 | +0.04 at 25,000. It needs 20,000 USD, or 100,000 if half of the edge is left. With 5 names it needs 10,000 or 35,000. The claim's 0.35 c a share without a minimum is an IBKR-type price, not a typical Saudi one. *Fix:* Publish the table of smallest accounts. Use 5 names below about 25,000 USD. Derayah also advertises 0 commission on US stocks (its 'Lite' plan, 'limitations apply'), but its fee page lists 1.99 USD next to that. The person must get the exact plan and any limits in writing.
- **serious**: The system needs sale proceeds to be reusable the same minute, before settlement. Stocks sold at the open pay for the funds at 15:57, and funds sold at 15:57 pay for stocks a minute later. I found no published policy of a Saudi broker on this. Derayah's fee page speaks of T+2 cash settlement, unclear for which market. *Size:* With settled money only and T+1, combined 0.231 | 0.365 | 0.423 falls to 0.114 | 0.251 | 0.327. About half of the fund purchases are cut short and only 63-68 % of their amount is bought. With T+2 it is 0.077 | 0.148 | 0.175, below the funds alone with free use of money (0.079 | 0.209 | 0.272). *Fix:* Before anything else, sell and rebuy a small amount on the same day at the real broker. If unsettled money is refused, the stock part adds only about 0.03-0.05 %/day. The repository's sentence that T+1 hardly matters is true only for the funds alone.
- **serious**: The profit sits in the opening print. A normal market order after 9:30 loses part of it. I could not find a Saudi app that documents market-on-open orders. *Size:* Sold at 9:35 instead of the open: stock part 0.151 -> 0.105 (2010-15), 0.156 -> 0.130 (2017-24), 0.173 -> 0.104 (2025-01..2026-03). At 9:45: 0.101 | 0.091 | 0.068. For 9:31 I only have 1-minute bars for a minority of mostly large names: +1.0 bp in 2017-24, -6.7 bp (standard error 3.6) in 2025-26. Treat 9:31 like 9:35. *Fix:* Send all sell orders before 9:28 New York time (16:28 or 17:28 in Riyadh) as market-on-open, or as queued market orders if the broker only has those. Compare the first 20 fills with the official open. Quote 0.10-0.13 as the stock part for people who sell after the bell.
- **serious**: The last year is weak, and the headline 2025-26 mean hides it. V2 was fitted on data to 2024-12 and never refitted. *Size:* Stock part 2025: +0.250 %/day. 2026: +0.046 (standard error 0.105, t 0.4), with Q1 -0.142 and Q4 -0.084. Combined 2026 is 0.430, of which 0.384 comes from the funds. *Fix:* Show the calendar years separately. Do not plan on 0.14-0.15.
- **serious**: The live tool cannot retrain V2 from Yahoo. 5-minute bars exist for 60 days only, hourly bars for about 730 days. *Size:* Not measurable in %/day. The model is already two years old. *Fix:* Save the facts of all 300 stocks every day from day one, or train a version on hourly times and test it before use.
- **minor**: By hand, a decision at 15:57 leaves 3 minutes for 10 purchases plus fund sales. The backtest also buys at the 15:55 price, although the idle night is known only at 15:57. *Size:* The earlier price is harmless: 15:55 to 15:58 moves the picks by +1.3 bp in 2017-24 and -3.0 bp in 2025-26 (1-minute sample of 3,873 and 393 picks). Moving all decisions to 15:50 costs 0.002 | 0.025 | 0.002 %/day in the combined system. On 4-5 % of the days the 15:50 decision is idle while 15:57 would have bought a fund. *Fix:* Offer a 15:50 version for manual use, with 5 names. Keep 15:57 only where orders are sent by software.
- **minor**: The closing auction is not reachable for NYSE stocks with a 15:57 decision. NYSE closes entry of market-on-close orders at 15:50 (https://www.nyse.com/trade/auctions). *Size:* The auction variant earns the same within 0.015 %/day, so nothing is lost. It simply cannot be done as described. *Fix:* Use market orders between 15:57 and 15:59, or decide at 15:50.
- **minor**: Bug in openC.py: on half days the last hourly SPY bar is missing. The SPY facts of the following days are then wrong (2026-11-27 and later). The live tool would inherit it. *Size:* Test C stock part 0.105 becomes 0.082 %/day after the repair. Picks change on 16 of 185 days. *Fix:* Take the last available bar of the day as the close and publish the repaired figure.
- **minor**: Test C does not test exactly the frozen rule. It uses facts at 10:30, 13:30, 14:30 and 15:30 instead of 10:00, 13:00, 15:00 and 15:45. *Size:* For October-December 2026 I built both versions. Only 67 % of the names agree. Over 58 nights the hourly version made -31 bp a night (standard error 30) and the exact version -44 (34). On the 37 idle nights it was -14 (40) against -38 (48). *Fix:* State it in the report. It is noise in both directions, not a proof of failure.
- **minor**: The historical years could not have been traded in a cash account. With T+2 or T+3, stocks bought with unsettled money were sold before that money settled. *Size:* About 160 good-faith violations a year before 2024-05-28. Three in 12 months already restrict the account for 90 days at Fidelity. *Fix:* Say that the years before May 2024 are a test of the prices, not of a cash account.

### survived

DATA SOURCE
- Yahoo is good enough. 320 tickers with today's 5-minute bars took 9 s with 4 threads. 60 days of 5-minute bars took 17 s and 2 years of daily bars 12 s. There were no errors and no rate limit in well over 1,000 calls.
- The multi-symbol "spark" endpoint takes at most 20 symbols a call (50 gives error 400). It took 0.6 s for 300 names but returns only closes, so high, low and volume still need the chart endpoint.
- All facts can be built. Hourly and 5-minute prices at the same time agree to 0.0 bp. The first 5-minute open equals the official open in 74 % of cases and is more than 10 bp off in 15 %. Using it changes only 2 % of the picks.
- 5-minute volumes add up to about 80 % of the daily volume. The rank order of the volume fact is hardly affected.
- When I rebuilt test C from raw files, I got exactly the same picks.
- NOT tested: the delay of prices and volume during a live session, because the market is closed today. Yahoo's metadata carries a day-volume field.

FREE MONTHLY LIST OF 300 STOCKS
- Yahoo's screener `largest_market_cap`, read in 10 pages, took 3 s. It contains 99 of the 100 and 293 of the 300 most traded names. Ranked by price times average volume, it matches 91-95 of the first 100.
- Exact way: the symbol file at nasdaqtrader.com plus daily bars for about 4,100 names, about 3 minutes (extrapolated).
- `most_actives` finds only 35 of the top 100. Do not use it.

TIMING OF THE FACTS
- Reading them at 15:30 instead of 15:45 costs at most 0.013 %/day. Buying at the first trade after 15:55 instead of the last one before it costs at most 0.005.

WHOLE SHARES
- They cost under 0.02 %/day even at 2,000 USD, if leftover cash is spread over the names furthest below target. 89-95 % of the money is invested at 2,000 USD, 95-98 % at 5,000. Commission is the problem, not share prices.

SETTLEMENT LAW TODAY
- Regulation T 12 CFR 220.8 (https://www.law.cornell.edu/cfr/text/12/220.8) lets a cash account buy only with sufficient funds, or if the customer will pay in full before selling. Selling before paying freezes the account for 90 days.
- T+1 has applied since 2024-05-28 (https://www.sec.gov/exams/educationhelpguidesfaqs/t1-faq).
- Fidelity's page (https://www.fidelity.com/learning-center/trading-investing/trading/avoiding-cash-trading-violations) counts a violation only if the new stock is sold before the settlement date of the earlier sale. Under T+1 the opening sale falls on that date, so the daily chain funds -> stocks -> funds breaks no rule.
- Exception, from my own reasoning and not an official notice: Columbus Day and Veterans Day, when exchanges are open but banks are shut. That gives about 0.9 violations a year, against a limit of 3. Skip the stock night before these two days.
- No day trades arise.

SHARIAH SIDE
- By my own list, banks, insurers, brokers, lenders, asset managers, crypto exchanges, tobacco, alcohol and gambling are 12 % of the V2 picks in 2025-01..2026-03 and 9 % after that (10 % of the money).
- Replacing them with the next names gives 0.136 | 0.152 | 0.136 instead of 0.151 | 0.156 | 0.149.
- A wider list also removes payment companies, entertainment, hotels, supermarkets that sell alcohol, arms makers and bitcoin-treasury companies. It is 18 % of the money in 2025-26 and gives 0.131 | 0.132 | 0.130.
- The filter costs 0.01-0.02 %/day and does not break the stock part.
- My list looks only at the business, not at debt or interest ratios. Several frequent picks (NBIS, OKLO, IREN, CRWV) need a proper screen.
- The filter does not solve the main point: TQQQ and SOXL are labelled not halal by a screening service, and those funds carry most of the return. Buying and selling before settlement is a separate question for a scholar.

### realistic net

MEASURED INPUTS
- The stock part earned 0.15 %/day in all three periods with no commission and a sale at the opening print.
- It earned 0.10-0.13 when sold at 9:35, and 0.046 in 2026 (standard error 0.105).
- The shipped funds earned 0.128 in the years they were not designed on.

ASSUMPTION
- About half of the gross edge survives. That was also the expectation written in the freeze file, and 2026 is in line with it.

STOCK PART GOING FORWARD
- Free or IBKR-type commission, 10,000 USD or more, orders sent before the opening bell: about 0.06-0.07 %/day. Plausible range -0.05 to +0.15. With the 0.35 USD minimum at 10,000 USD this needs 5 names; 10 names leave about 0.02.
- Same, but sold by market order after the bell: about 0.03.
- About 2 USD minimum per order: about zero at 35,000 USD with 5 names, negative below that.
- 0.10 % commission or more: negative.

COMBINED SYSTEM GOING FORWARD
- About 0.19-0.20 %/day (0.13 funds + 0.065 stocks) for a person with free or very cheap orders and immediate reuse of sale money.
- About 0.13-0.16 if only settled money can be used, or if the stocks are sold after the bell.
- About 0.13, the funds alone, for everybody else, who should leave the stock part out.
- The stock part does not remove the drawdown risk: the combined system still fell 34-42 % in the past.
- 0.3 %/day should not be promised.

### recommendations

BEFORE SHOWING ANY RETURN, the person should answer three questions with their broker, in writing:
1. What is the exact commission per order, including the minimum and VAT?
2. Can money from a sale be used again within the same minute?
3. Are market-on-open orders, or orders queued before 9:28 New York time, accepted and filled at the opening price?

One bad answer to question 1 (0.10 % or more, or about 2 USD an order below about 35,000 USD) means: do not use the stock part.

HOW TO SHIP IT
- Make the stock part an optional add-on that is off by default. The script takes account size and commission as inputs, computes expected cost against half of the past edge, and prints "no stocks tonight" when it does not pay.
- Default to 5 names below 25,000 USD. This is my suggestion after seeing all the data, not a frozen test. It earned a little more than 10 names, with a worse worst night.
- Offer a 15:50 mode for manual orders: funds and stocks decided together. The cost was 0.002-0.025 %/day.
- Skip the stock nights before Columbus Day and Veterans Day.

LIVE CODE
- Compute past-day facts against the pool of each past day. I made this error myself, and it silently changed about a third of the picks.
- Take the last available bar as the close on half days.
- Require 252 days of daily history.
- Stop if more than a few names are missing or older than 8 minutes.
- Save all facts and scores every day, because Yahoo keeps 5-minute bars for only 60 days.

REPORT TEXT
- Show 2026 separately: stock part 0.046 %/day.
- Correct test C for the half-day bug (0.105 -> 0.082).
- Add the tables for commission, settlement and late sale from this review.
- Do not write "reached 0.3 %" without saying that this assumes nearly free orders, instant reuse of unsettled money and a sale at the opening print.

PAPER PHASE
- Trade at least 60 idle nights with one share per name at the real broker. Compare the real opening fills with the official open before using real size.

NOT CHECKED
- Yahoo's delay during a live session.
- Order types and unsettled-money policy of any Saudi broker (nothing published that I could find).
- Terms of Derayah's zero-commission plan.
