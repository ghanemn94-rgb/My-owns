### verdict
The verdict stays FAIL. The measured income of 2019-2024 is a correct count, and most of it is real money on the tape, but it is an upper picture of what a newcomer would have kept. My own engine reproduces every fill: 818 of 818 with fee tiers, 438 of 438 at the dearest fee.

Stale prices did not create the income. Valued at independent Binance PAXG prices, the fills since August 2020 are worth the same. No fill or loss is missing because of the ETH/USD windows.

Two things weaken it. About half of the income with tiers (49 %; 35 % at the dearest fee) came when the best offer in the book already stood above our order, so a bot could simply have stepped in front. And 82 % of the income (79 % at the dearest fee) fell in 2021-01..2022-03, mostly on wild ETH days.

After removing the wide-book fills, my range is about +.08 %/day with tiers and +.06 at the dearest fee. With all further handicaps together it is +.04 and +.03. From April 2022 to June 2024 it was close to nothing: +.013 and +.009 %/day, almost all of it in November 2022.

The losing day of 2020-03-19 is not a pure model artefact. The frozen rule taken literally (market order after 10 minutes) loses 7.0-7.5 % on that fill, a day of -5.6 to -6.0 %, so it fails as well.
### numbers
- Unless marked otherwise: 1,000 USD, careful, all in PAXG/ETH, 1,704 days, %/day of the account.
- (1) RECOUNT, tiers: +.1639 %/day, 818 fills, 2,793 USD in total, worst day -5.43, t by week 5.0. By year (%/day, fills): 2019 (Nov-Dec) +.024 (13); 2020 +.102 (266); 2021 +.535 (472); 2022 +.115 (59); 2023 +.007 (5); 2024 (to June) +.001 (3).
- (1) RECOUNT, dearest fee: +.0888 %/day, 438 fills, 1,514 USD, worst day -5.45, t by week 5.8. By year: +.023 (13); +.062 (157); +.266 (221); +.076 (39); +.007 (5); +.001 (3).
- (1) Fill by fill against fills.npy: 818/818 and 438/438 at the same moment, no fill only in one list. Largest difference in result 2e-12 bp, in size and order price 0. The older independent version (rebuild/mine.py) run on the same data: 809 fills, 804 the same, +.1596; dearest fee 435 fills, 433 the same, +.0874.
- (1) The frozen text without the code's extra floor ('at least the last BUY print, however old'): +.1580 with 911 fills, dearest fee +.0828 with 476. The difference does not matter.
- (2) HOW FAR THE SWEEPS RAN above our order: 25/50/75/95 % = 39/104/231/806 bp with tiers, 42/111/283/1,054 bp at the dearest fee. Median volume above our price: 987 USD (tiers), 1,401 USD (dearest).
- (2) WIDE BOOK, tiers: in 586 of 818 fills (1,360 of 2,793 USD = 49 %) the first print of the sweep was already above our order, so we would have been the best offer. In 232 fills (1,433 USD = 51 %) the buyer ate through cheaper offers first. Dearest fee: 268 of 438 fills (531 of 1,514 USD = 35 %) were wide.
- (2) Wide-book share by year, tiers: 2020 308 of 375 USD; 2021 978 of 1,954; 2022 73 of 422. In the known years 2024-07..2026-12 it is only 204 of 901 USD (23 %), dearest fee 46 of 466 (10 %).
- (2) Normal offers were usually below us: from mid-2020 the median buyer paid mostly 0-60 bp over fair and we stood at +162 to +300. Exceptions were March 2020 (median +290 bp) and hours such as the night of 16 May 2021, when offers stood 200-490 bp above our order.
- (2) STRESS, tiers / dearest fee (base .164 / .089): rival takes the first .5 PAXG .127 / .073; first 2 PAXG .084 / .050. How far in front the rival stands does not matter, only how much he offers; an unlimited rival leaves zero.
- (2) We go 30 bp lower to beat the rival: .143 / .072; 60 bp lower: .102 / .048. 30 bp lower plus a .5 PAXG rival: .110 / .060. 60 bp lower plus a 2 PAXG rival: .051 / .029.
- (2) All wide-book fills lost to undercutting bots: .084 / .058. Plus rival .5: .076 / .052. Plus rival 2: .062 / .039.
- (2) Each hedge leg 10 bp dearer: .130 / .069. 30 bp dearer: .063 / .030. Hedge gets 10 % of the prints: .124 / .069. One fill an hour: .111 / .067. One fill a day: .050 / .044.
- (2) All together (wide lost, rival .5, legs 10 bp dearer, 10 % of prints, one an hour): .043 / .028, t by week 4.7 / 5.0, worst day -.05.
- (3) AGE OF THE PAXG PRICE, tiers, share of the gain: under 1 min 43 %, 1-5 min 31 %, 5-15 min 19 % (543 USD), over 15 min 7 % (198 USD, 70 bp net instead of about 103). Dearest fee: over 5 min 25 %, over 15 min 7 %. ETH price older than 30 s: 15 % (412 USD) with tiers, 18 % at the dearest fee.
- (3) Only PAXG prices under 15 min: .151 / .083. Under 5 min: .124 / .074. ETH under 30 s: .138 / .076. Both (5 min and 30 s): .110 / .065, worst day -.53.
- (3) BINANCE CHECK, 600 fills since 2020-08-28, tiers: model gain 2,501 USD. Buy-back valued at the Binance price 2 minutes after the coin sale: +20 bp 2,542 USD, +50 bp 1,811 USD. Kraken fills with PAXG price over 5 min old: model 662 USD, Binance +20 bp 601 USD. Dearest fee, 299 fills: 1,323 against 1,434 USD (+20 bp).
- (3) Fills that a fresh Binance fair price would not have produced: 42 of 600, 78 of 2,501 USD = 3 %. Dearest fee 26 of 299, 76 of 1,323 USD = 6 %.
- (3) Before 2020-08-28 (218 fills, 292 USD) there is no Binance PAXG. Valued at Kraken's average buy price of the next 24 h: 329 USD against 291 in the model.
- (4) 2020-03-19 16:57:44: one buyer took 3.5 PAXG at 12.386 ETH, 11 % over fair. We sell .525 PAXG (794 USD) at 11.342 and have the dollars at 16:58:04. The no-loss price was 1,525.80. At 16:59:38 somebody bought PAXG/USD at 1,641.48 and offers stayed near 1,630-1,641. The model bought .014 PAXG at 1,629.93 (17:51) and booked the other 97 % after 2 h 10 min at 1,638, i.e. last price +.5 %. Result -684 bp.
- (4) The next real offers: 1,570 at 19:32 (.68 PAXG) gives -291 bp, so 393 of the 684 bp come from the model's price for the uncovered rest; the day would be -2.31 %. A market order at 17:08 as the rule says: about -704 to -751 bp, day -5.6 to -6.0 %.
- (4) A person with a resting buy order at the no-loss price would have been filled at 16:59:42 (sellers hit bids at 1,515 and lower) at about zero (+15 bp).
- (4) The same pricing touches 28 fills (dearest fee 20). With real cover the total RISES to +.168 / +.092. With strict market orders after 10 min at the last known offer +.5 % it falls to +.131 / +.069. With resting no-loss buy orders it is +.132 / +.080, worst day -.53.
- (5) WINDOWS: 0 holes in the trade ids of 3,978 windows. 83,613 of 144,344 buy prints lie outside. I downloaded ETH/USD for all 192 outside moments whose optimistic premium was above 150 bp, all 97 further ones with 130-150 bp and a print of at least 80 USD, and 150 random ones of at least 80 USD: 439 moments. New fills 0, new losses 0, every total unchanged. Of 6,848 outside prints whose true fair price is now known, none was above 162 bp, the lowest order the careful line ever used.
- (6) CONCENTRATION, tiers: 603 bursts (1 h apart); the best one is 3.3 %, best 10 19 %, best 20 28 %; 67 bursts make half. Best 10 days 27 %, 32 days make half. Without the best 10/20/50 days: .119/.100/.061 (dearest fee .065/.053/.030). May 2021 alone is 28 % (dearest 21 %).
- (6) 2021-01..2022-03 earned .504 %/day (dearest .263); all other 1,249 days .040 (dearest .025). 2022-04..2024-06: 30 fills, .013 (dearest 21 fills, .009). 2022-12..2024-06: 8 fills, .005.
- (6) The tenth of days with the largest ETH range (over 11.4 %) gives 49 % of the income; the quietest quarter 1 %.
- (6) Buyers cannot be identified, but one-buyer runs are visible: 2021-02-19 17:31-17:35, nine purchases of 2.1 or 3.16 PAXG; 2021-01-08 20:25-20:55, eight of 4-12 PAXG. 215 of 818 fills (857 USD, 31 %) came within an hour of the previous one.
- (6) Weeks are not independent (autocorrelation .50): t by blocks of 4 weeks is 3.5 (tiers) and 3.9 (dearest) instead of 5.0 and 5.8. 5-95 % range of the mean: .097..0.250 and .056...131.
### errors_found
- No counting error in rule11.py or open11.py: the published totals are right.
- Uncovered buy-backs are priced at the last price the model itself paid +.5 % after 2 h 10 min. That is wrong in both directions: on 2020-03-19 it overstates the loss against the real next offers by 393 bp, but over all 28 such fills it understates the gain by 69 USD (63.6 instead of 132.9). It does not flatter the result.
- In thin hours the model does not carry out 'then buys at any price'. It waits for other buyers' prints: 358 of 818 buy-backs end later than 10 minutes, 99 later than an hour, the longest after 63.5 h (November 2019). Those 358 fills carry 1,073 of 2,793 USD. Strict market orders at 10 minutes would give roughly .131 / .069 instead of .164 / .089.
- Text and code differ slightly: the freeze text says highest print of the last 300 s; the code also uses the last BUY print however old it is. The effect is small (.158 against .164).
- The published t by week (5.0 / 5.8) is too high because good weeks come in series; 3.5 / 3.9 by 4-week blocks is fairer. It still clears the limit of 2.
- The freeze predicted that thin old markets would show a third to a half of the edge. In fact 2020 and 2021 showed more than the known years, because the books were wider and emptier. A larger number in the old years is therefore not a sign of a stronger rule.
### honest_statement
The test on 2019-2024 failed by the conditions fixed beforehand, because of one day: -5.43 % on 19 March 2020, where the limit was -5 %. That stays.

I recounted everything with my own program and got the same 818 sales one by one. On 1,000 USD the extra over simply holding PAXG was +.164 % a day with Kraken's falling fees and +.089 % at the highest fee.

The sales were really possible at those prices: other people paid more than our price at those moments, and the profit is the same when the buy-back is valued with Binance prices. Old prices did not create it, and no trades were overlooked in the data.

But do not expect this number. In about half of the income (a third at the highest fee) our order would have been the best offer on the screen, and a competing bot could have stepped in front. Without those sales, .08 % a day remains (.06 at the highest fee). With further handicaps on top (a competitor taking the first half ounce, slower and dearer buy-back, at most one sale an hour), about .04 and .03.

Four fifths of the income came in 15 months, January 2021 to March 2022, when Ethereum was wild. From April 2022 to June 2024 there were 30 sales in 27 months and about .01 % a day, practically nothing.

On the losing day somebody bought at an absurd price, we sold, and then the dollar price of PAXG on Kraken jumped 8 % for a few hours. A careful person with a waiting buy order would have got out at about zero, but the rule as written (buy at any price after 10 minutes) would have lost about 7 % on that sale. So the failure is fair.

The .3 % a day target is not reached in any version of this line.
### doubts
- I had read rule11.py before writing my own engine, so it is a separate program but not a blind rebuild. The older version written from the text only gives nearly the same (804 of 818 fills).
- There is no order book history. 'Wide book' is inferred from the first print of each sweep. Whether a bot would really have stepped in front, and how often, cannot be measured; 'all wide-book fills lost' is a hard assumption, 'none lost' a soft one.
- Prints show what others paid. A buyer who sees our cheaper offer behaves the same in this model; a market maker who sees it may not.
- The result of a strict market order at 10 minutes is estimated from the last known buy print, which can be hours old in 2019-2020. Treat .131 / .069 as rough.
- Before 28 August 2020 there is no Binance PAXG price. Those 218 fills (about 10 % of the income) could be checked only against Kraken's own later prints.
- The Binance comparison uses a USDT/USD rate taken from Kraken ETH/USD against Binance ETH/USDT within the windows; the error is a few bp.
- Windows: outside prints of under 80 USD with an optimistic premium of 130-150 bp were not downloaded. One such print alone cannot make the 12 USD minimum fill at 15 %, several in one sweep could; the effect is at most tiny.
- The fee table of December 2026 is applied to old years, as frozen. Kraken outages on the wildest days (for example 19 May 2021, 85 USD of the income) are not modelled.
- The re-pricing variants for 2020-03-19 and the 28 uncovered fills keep the list of fills unchanged; longer waits would block a few later fills.
- None of these variants may be used to change the rule or the verdict: they were computed after the seal was broken.
- For a short time my folder used 389 MB, above the 200 MB limit. I deleted my cache and the Binance file; it is now 35 MB. load.py and getb.py rebuild them.
### code
All in /tmp/claude-0/s/079399616019/scratchpad/work/g7/att_count.
sim.py = my own engine with all stress options; load.py = data (rebuilds its cache, 274 MB); getb.py = Binance PAXGUSDT minutes (run again before a7.py and a13.py).
a1.py = recount and fill-by-fill comparison; c1.py = comparison with rebuild/mine.py.
a3.py, a4.py, a12.py, a16.py = spread and wide-book split; a5.py (output a5.log) = stress table; k1.py = same for the known years.
a6.py, a7.py, a13.py = price ages and Binance check.
a8.py, a9.py, a15.py = 2020-03-19 and uncovered buy-backs.
w1.py, w2.py, w2b.py, w3b.py, w4.py, w5b.py = window check (439 downloaded moments in extra/).
a2.py, a10.py, a11.py, a14.py = months, concentration, bursts, block bootstrap.
Run from that folder with python3 <file>; run a1.py first, then a3.py and a4.py, because later scripts read their saved files.
