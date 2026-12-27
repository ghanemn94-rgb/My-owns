
### verdict
I could not refute the claim in practice. As worded, though, it is wrong in three places.

(1) As arithmetic, "impossible" is false for the perpetual. Long/short at 2-5 bp a side, .3 %/day needs 58-68 % right calls on 4-hour blocks (2023 needs up to 77 %) and 58-80 % on 1-hour blocks. Even a daily decision is possible in every year (63-88 %). On spot at 9 bp a daily decision is impossible in 2021-2024 and over the whole period, but possible in 2025 and 2026.

(2) "No tested signal comes near" is false at ZERO cost. My frozen 5-minute forecaster made +.396 %/day (t 4.7) on 2026-07..11, and +.254 (t 2.9) one minute late. It trades 206 sides a day, so it breaks even at .19 bp a side. The cheapest PAXG venues I found cost 1.6-2.5 bp a side. After real costs it is about zero.

(3) The carry is a little better than .01. On Binance I get .0096-.0104 %/day after fees. With the short on Hyperliquid it is about .017 (2025-04..2026-06) and .018 (2026-07..11), on Kraken .017 and .023. That is before gap changes and with other venue risks.

FINAL JUDGEMENT. .3 %/day is a growth of 1.094 a year in logs, or x2.99. It needs a yearly Sharpe ratio of at least 1.48 at any leverage. At 1x with PAXG's 18.9 % volatility it needs 5.9 (3.8 with 2026's volatility), at 3x 2.2. The best tradable Sharpe seen on unseen data is 1.09 (size rule B), with an error of about .85, and it fell to .09 on 1975-2000. My own frozen rules after costs gave -.99 to +.53.

- 1x: no reasonable expectation. Honest value is .03 %/day from holding or .01-.02 from carry. 0 of 20,000 simulated years lost half.
- 3x: no. Chance of losing half in a year is 31 % without skill, 14 % with a holding-like Sharpe of .6, 7 % with 1.09. Chance of reaching .3 %/day over a year is .5-8 %.
- 10x: no. Chance of losing half is 94 %, 86 % and 76 %. In 2025-10 a 10x long and a 10x short would each have been closed by force within six days of each other.

### candidates

### numbers
- CEILING, real PAXGUSDT perpetual 2025-04..2026-12, perfect foresight, long/short/cash, %/day at 0 / 2 / 5 bp a side: 5 min 12.99 / 9.29 / 6.58; 15 min 7.69 / 6.19 / 4.81; 1 h 3.88 / 3.45 / 2.96; 4 h 1.96 / 1.85 / 1.71; 8 h 1.48 / 1.43 / 1.35; 1 day .92 / .90 / .87. Spot long/cash at 9 bp, 2020-09..2026-12: 1 h .97, 4 h .57, 1 day .30, the same as ceiling.py.
- HIT RATE for .3 %/day when every block is traded long/short, perpetual 2025-04..2026-12, 0 / 2 / 5 bp: 5 min 51.2 / 73.3 / impossible; 15 min 51.9 / 64.4 / 83.2; 30 min 52.8 / 61.6 / 75.0; 1 h 53.9 / 60.0 / 69.4; 4 h 57.6 / 60.7 / 65.3; 8 h 60.0 / 62.1 / 65.1; 1 day 66.2 / 67.2 / 68.9 %.
- HIT RATE by year at 2 / 5 bp, order 1 h; 4 h; 1 day (2021-24 use spot prices as stand-in, no perpetual existed): 2021 61/71; 64/70; 79/82. 2022 64/76; 66/72; 77/80. 2023 65/80; 68/77; 85/88. 2024 63/75; 66/73; 78/81. 2025-04..12 62/72; 63/68; 71/73. 2026 H1 58/65; 58/62; 63/64. 2026-07..11 61/71; 62/67; 68/69. December 2026 60/69; 60/64; 68/70 %.
- Perfect foresight of DAILY blocks at 5 bp, long/short: 2021 .50, 2022 .53, 2023 .41, 2024 .52, 2025-04..12 .70, 2026 H1 1.15, 2026-07..11 .85 %/day. So .3 is arithmetically possible in every year, against .21-.28 on spot long/cash in 2021-24.
- IDEAL SELECTIVE forecaster (knows the strength of each forecast, best no-trade band, drift removed), hit rate over all blocks at 0 / 2 / 5 bp. 2026 H1: 5 min 50.6 / 54.6 / 58.3; 15 min 51.1 / 54.2 / 57.2; 1 h 52.0 / 54.3 / 56.5; 4 h 53.4 / 54.9 / 56.5; 1 day 61.0 / 61.9 / 62.9. 2026-07..11: 5 min 50.8 / 57.0 / 64.1; 15 min 51.2 / 55.7 / 60.7; 1 h 52.8 / 55.9 / 59.3; 4 h 55.9 / 57.9 / 60.2; 1 day 64.8 / 65.6 / 67.3. 2025-04..12: 1 h 53.2 / 57.2 / 61.7; 4 h 57.4 / 60.0 / 63.2.
- The same as correlation (IC) needed in 2026-07..11 at 2 / 5 bp: 1 h .178 / .280, 4 h .235 / .308. At 0 bp: 5 min .024, 1 h .083. What I reached on that unseen window: 5 min .048, 15 min .043, 1 h .003 to .025, 4 h -.041 to .000.
- What a real IC of .05 is worth with ideal selection in 2026-07..11: 1 h .001 %/day at 5 bp and .011 at 2 bp; 4 h .001 and .020. In 2026 H1: 1 h .008 and .040; 4 h .012 and .043.
- FROZEN PERPETUAL RULES, walk-forward design 2025-09..2026-06, then the single look 2026-07..11 (holding -.0589), %/day with real funding. M1 trees 1 h, 5 bp: +.0203 then -.0043 (t -.06, Sharpe -.09). M2 trees 1 h, 2 bp: +.1087 (t 1.3) then -.0486 (t -.64, Sharpe -.99). M3 ridge 4 h, 5 bp: +.0463 then -.0447 (t -.54, Sharpe -.84). M4 trees 5 min, 1.2 bp: -.0669 then +.0330 (t .34, Sharpe .53, alpha t 1.15). M5 trees 5 min, zero cost: +.516 (t 4.9) then +.396 (t 4.7, Sharpe 7.3).
- M5 one minute late: +.289 then +.254 (t 2.9). Break-even cost of M5: .25 bp a side in design, .19 in the check, .12 when one minute late.
- December 2026 (26 days, noise), holding +.0106: M1 +.131, M2 -.225, M3 -.219, M4 +.144, M5 +.507 (zero cost).
- FUNDING on Binance PAXGUSDT: 3,681 payments, 2025-03-27..2026-11-30, sum 8.433 %, .0137 %/day on the size of the short, 21 % of payments negative, lowest -.0625 %, highest +.0210 %. 2025-03..2026-06 .0130, 2026-07..11 .0160 %/day. No December file is published yet.
- CARRY on the minute path with fees and margin moves, 2025-04..2026-11: 75 % coin / 25 % margin +6.01 % = .0096 %/day; 80/20 +6.51 % = .0104 %/day, 3.9 %/yr, deepest fall -.22 %. In 2026-07..11 the 80/20 version gave .0104.
- Too little margin destroys the carry, 2025-04..2026-11: 90/10 had 2 forced closings and ended at -3.4 %; 95/5 had 48 forced closings and ended at -51 %.
- GAP contract minus coin: median -4 to -5 bp almost every month, 5-95 % about -7 to -2 bp in 2026. A random 30-day hold gains .1 bp from gap change, sd 3.2, 1-99 % range -9 to +9 bp. The one bad month is October 2025: -480 to +640 bp at minute closes.
- JUMPS, largest one-minute moves. Perpetual last price: +16.6 % (2025-10-16 22:10), +15.5 % and -18.5 % (2025-10-10). Mark price, which decides forced closing: +9.25 % (2025-10-16), +8.3 % and -9.4 % (2025-10-10); -13.5 % within 5 minutes; +32 % within 7 days. Spot: +18.0 % (2024-04-13), +9.3 % (2025-10-16), -8.9 % (2024-04-13). Hyperliquid PAXG fell 24 % inside one 4-hour candle on 2025-10-10.
- LEVERAGE ON THE CARRY with a dollar loan, %/day at 3x / 5x / 10x: free loan .041 / .069 / .138; 3 %/yr .020 / .028 / .047; 4 % .013 / .014 / .017; 6 % -.002 / -.013 / -.043. For .3 %/day it would take about 22x with a FREE loan, which the October 2025 jumps would have wiped out.
- FUNDING ELSEWHERE, %/day on the short's size (2025-04..2026-06 is approximate for the split; last figure is 2026-07..11): Hyperliquid whole .0221, last .0227; Kraken .0256 (from 2025-12-17), .0298; Lighter .0205, .0136; KuCoin .0173, .0198; MEXC .0098, .0160; Deribit .0071, .0121. With 80 % coin and fees spread over a year in 2026-07..11: Hyperliquid .0176, Kraken .0232, KuCoin .0152, Binance .0122.
- TWO-VENUE PAIR (short Hyperliquid, long Binance, each leg 2x of own money): +.0165 %/day gross, +.0135 in 2026-07..11, minus .38 % fees once.
- SHARPE NEEDED for a growth of .3 %/day (volatility 2020-09..2026-12 18.9 %/yr): 1x 5.87, 3x 2.21, 10x 1.52, lowest possible 1.48 at 7.8x. With 2026's 29.7 %: 1x 3.83, 3x 1.67, 10x 1.85. In the market half of the time at 1x: 8.2. Best growth for a given Sharpe: .56 gives .043, 1.09 gives .163, 1.48 gives .300 %/day. Holding PAXG since 2020-09: Sharpe .60.
- CHANCE OF LOSING HALF IN A YEAR, 20,000 years drawn from real PAXG days, long side, loan 5 %/yr, forced closing on the day's low, at 1x / 3x / 10x. Sharpe 0: 0 / 30.6 / 94.5 %. Sharpe .6: 0 / 14.3 / 85.8. Sharpe 1.09: 0 / 6.7 / 75.8. Sharpe 1.48: 0 / 3.5 / 66.9. Sharpe 2.2: 0 / .8 / 51.2.
- CHANCE OF REACHING .3 %/day over the year, 1x / 3x / 10x. Sharpe 0: 0 / .5 / 2.1 %. Sharpe .6: 0 / 2.8 / 8.2. Sharpe 1.09: 0 / 8.2 / 18.3. Sharpe 1.48: 0 / 17.0 / 29.4.
- BINANCE PAXG/U SPOT, zero maker fee: volume 25,000 USD/day (2026-03..06). A maker who took ALL the flow would have lost 9.5 USD/day (60 s later). Frozen rule +-5 bp, fair 1 s old, 2026-07..11: -.93 USD/day at 60 s (t -1.6), -.18 at 1 h. The whole market is too small and the flow is adverse.
- LIGHTER PAXG PERPETUAL, fee 0/0, last 10,000 public trades 2026-12-18..26: 496,000 USD/day, spread 3.2-3.5 bp on a Sunday. Taker chasing prints away from fair: -.3 to -3 bp a trade up to a 3 bp threshold and worse beyond. Maker account, 40 settings: -.55 to +.16 %/day, best t 1.4. If one maker won ALL flow beyond +-1 to 2 bp: about 7-9 USD/day at 60 s, 16-36 at 600 s, both within noise.
- MEXC PAXG PERPETUAL, maker 0 and taker 2 bp, spread 1.0 bp: 24 maker settings on December 2026 candles with one-minute-old quotes: -.53 to +.24 %/day, best t 1.7, no evidence of profit.
- FUTURES FEES used: Binance USD-M normal user maker .02 %, taker .05 %, confirmed as the example on the Binance FAQ.

### dead
- Hourly and 4-hour forecasting of the PAXG perpetual with ridge and trees (returns of PAXG perp, spot and OKX gold, gaps, order flow, volatility, clock): IC .05-.07 in the design walk-forward fell to -.04..+.03 on 2026-07..11. All rules that pay 2-5 bp lost.
- 5-minute forecasting: a real but tiny edge, .19 bp a side. It cannot pay any spread I found.
- Binance PAXG/U with zero maker fee: negative before and after the freeze.
- Zero-fee venue Lighter as taker: 1-minute candles showed +4 bp a trade in 2026-04..06, but that was bid-ask bounce. With real buyer and seller prints it is negative.
- Zero-fee venues as maker (Lighter, MEXC): about zero within noise on short samples.
- Borrowing dollars to enlarge the carry: nothing left at a loan rate of 4-5 %/yr or more.
- Carry with 10 % margin or less: closed by force in October 2025.
- INCOME SOURCES, snapshot 2026-12-27 from https://yields.llama.fi/pools (DefiLlama). Lending PAXG: Aave v4 .06 %/yr = .0002 %/day (30-day mean .03 %/yr), Morpho, Fluid and Kamino 0. Risk: contract failure for no pay.
- Pools of PAXG with another gold coin (XAUT): Uniswap v3 .01 % pool .10 %/yr now, 1.6 %/yr 30-day mean = .004 %/day; Curve 1.5 %/yr = .004 %/day. Risk: one issuer failing leaves you holding the bad coin.
- Pools of PAXG with a dollar coin: Uniswap v3 .3 % pool 22.6 %/yr 30-day mean = .062 %/day but 0 on the day of the snapshot, .99 M USD in the pool; .05 % pool 7.6 %/yr = .021 %/day, also 0 that day. These are fees BEFORE the loss from price moves (about 1 %/yr for a full-range pool at 2026 volatility, a multiple of that in a narrow range). Highest headline figure found, still a fifth of the goal.
- PAXGy, the leasing version of PAXG launched 2026-09-24: market-implied about 2.7-2.9 %/yr = .007-.008 %/day (Pendle on X Layer, 47,000 USD pool). Risk: borrower default can lower the exchange rate. https://yellow.com/news/paxos-paxgy-gold-leasing-return
- Exchange savings: a search result gives Kraken .1 %/yr on flexible PAXG = .0003 %/day; I could not open the page. I found no confirmed figure for Binance Earn or Nexo.
- Options on PAXG: Deribit launched them in December 2024 (https://insights.deribit.com/exchange-updates/deribit-partners-with-paxos-to-launch-pax-gold-futures-and-options-trading/), but its public list showed NO PAXG option on 2026-12-27. An ideal monthly covered call on GLD at the gold volatility index gave +.011 %/day over its market share in 2008-2026 and -.002 since 2025-07, before any spread.
- Maker rebates on Binance: the spot programme (terms of 2024-09) needs 25 M USD a week or .05 % of all maker volume just for a zero fee, and .15 % for a .4 bp rebate. https://www.binance.com/en/support/announcement/6311b67d26804bf48c5d62f5beb91202. The futures programme page lists other coins, not PAXG. Out of reach for a private account.
- Zero-fee offers now running: PAXG/U on Binance spot, maker 0 since 2026-03-05 'until further notice' (https://www.cryptotimes.io/2026/03/05/binance-adds-avax-link-ltc-paxg-zec-trading-pairs/, seen as search text only); Lighter 0/0 for standard accounts with a 300 ms taker delay (https://docs.lighter.xyz/trading/trading-fees); MEXC 0 maker / 2 bp taker (its public contract data).
- Binance 0 % maker for TradFi perpetuals since 2026-03-31 (https://www.binance.com/en/support/announcement/detail/e3424d3a781841eb8b507bc694c0ca3a): the page names no contracts. PAXGUSDT is a token contract, so it is probably not covered; I could not confirm it.

### facts
- Where 'impossible' is right as arithmetic: spot long/cash at 9 bp with one decision a day in 2021, 2022, 2023, 2024 and over the whole period; and trading every 5-minute block at 5 bp in most years (not in 2021 at 92 % and 2026 H1 at 95 %). Everywhere else on the perpetual it is not impossible, only far beyond any measured skill.
- A small forecast of the next 5 minutes really exists on the perpetual: IC .044 in design, .048 on unseen data, .033 when one minute late. The market's spread and fees are 8-13 times what it is worth.
- The perpetual lowers the bar a lot against spot (4 h in 2026: from 77 % to about 58-67 %), but simple and machine-learned forecasts sit at 50-52 %.
- The formula 'growth = Sharpe squared / 2' must not be used on the carry. Its daily Sharpe is above 10, but it cannot be geared: the loan costs as much as the funding, and jumps close the short by force.
- PUBLISHED RECORD: I found no audited or peer-reviewed gold or PAXG intraday strategy with .3 %/day after costs. Several items below were read only as search summaries or abstracts.
- Best gold claim found: arXiv 2511.08571, 'Forecast-to-Fill', a daily gold futures backtest, not real money. Actual result 2.65 %/yr at .91 % volatility; the advertised 43 %/yr is only a scaling up to 15 % volatility, and even that is .098 %/day. Its own stress table shows Sharpe .94 at normal cost and below 0 at 1.5 times cost, against the headline 2.88. https://arxiv.org/html/2511.08571v1
- China gold futures, 5-minute technical rules 2018-2021: the profit is called illusory after data snooping and costs. https://www.sciencedirect.com/science/article/abs/pii/S1042443121001876
- Spot gold 5-minute rules 2008-2014, 66,297 tried: some gross profit, costs not shown. https://www.cxoadvisory.com/technical-trading/high-frequency-technical-trading-of-gold-and-silver/. A Copenhagen thesis on intraday gold: gross Sharpe up to 1.61, but below the market after costs. https://research-api.cbs.dk/ws/portalfiles/portal/59803241/651553_Thesis_Contract_13383.pdf
- PAXG does not lead gold futures in shared hours (hourly data 2024-02..2025-12). https://journals.sagepub.com/doi/10.1177/21582440261504102
- Yardstick: Medallion, the best known fund, about 66 %/yr before and 39 %/yr after its fees = .14 and .09 %/day, reported with about 12.5x leverage, and a 2024 paper disputes even that (https://arxiv.org/abs/2405.10917v1). .3 %/day is 199 %/yr.
- Private day traders: 97 % of Brazilian futures day traders who lasted more than 300 days lost money. https://econpapers.repec.org/RePEc:fgv:eesptd:525. Trading-contest winners do show more than 199 % in some years, but they are the single best of many, use high leverage, and my sources contradict each other.
- Hyperliquid can close profitable shorts by force in a crash (auto-deleveraging, reported for 2025-10-10: https://thedefiant.io/newsletter/defi-daily/the-ultimate-10-10-crash-autopsy). A carry with its short there can lose its hedge at the worst moment. Liquidity is also thin: median 1.3-2.4 M USD a day since June 2026.
- Most PAXG-only income I can support: coin plus a short on Hyperliquid (.018 %/day), with PAXGy instead of plain PAXG adding about .006, so roughly .024 %/day or 9 %/yr, with issuer, borrower, exchange and forced-closing risk stacked on each other. This sum is my estimate, not a test.
- I read the stored memory note on the owner's return targets (60 %/yr crypto, 50 %/yr US stocks). No number here comes from it.

### errors_found
- NOTES.md says 'with a daily decision .3 % is out of reach for anybody'. This holds for spot long/cash in 2021-2024 and over the whole period only. The coordinator's own table shows 89 % (2025) and 85 % (2026), and on the perpetual it is possible in every year.
- NOTES.md says 'no tested signal comes near it'. This must read 'after costs'. At zero cost a frozen 5-minute rule gave .396 %/day on unseen data.
- The claim takes .01 %/day as the best carry. That is Binance only. The same coin with the short on Hyperliquid or Kraken paid about .017-.023 %/day after fees, before gap changes and with more venue risk.
- carry.py's 'most it could give with perfect foresight, .014 %/day' is also Binance only, with 75 % in the coin.
- carry.py left out gaps and jumps. I measured them: no harm with 20-25 % margin, forced closing with 10 % or less. The .010 %/day figure stands.
- ceiling.py is correct. My own code gives the same values (1 h .97, 4 h .57, 1 day .30; hit rates 92 and 87 %). Small inconsistency: foresight is in log growth, hit rates in simple average returns; the effect is negligible here.
- Own error found and fixed: my first Lighter test on 1-minute candles suggested +4 bp a trade at t above 10. It was bid-ask bounce, because candles do not show who was the buyer.
- Trap for others: Gate's public contract data show a maker rebate of .75 bp for PAXG. Published comparisons give normal users 2 bp maker and 5 bp taker, so that field should not be used as the real fee.

### trials
225

### doubts
- Before 2025-03 there was no PAXG perpetual. The long/short ceilings for 2021-2024 use thin spot prices, whose bounce makes 5- and 15-minute foresight look too good.
- The funding sums and ceilings of 2026-07..11 were partly known from earlier rounds or computed as descriptions before my freeze. Only M1-M5 and the PAXG/U rule were a real single look. The Lighter, MEXC and other-venue studies were not frozen and are exploratory.
- The Lighter maker and real-print taker results rest on 8.5 calm days around Christmas and the MEXC result on 26 days, because older public data are not served. Lighter traded about three times as much in April-June 2026. A very small account (about 1,000 USD) that wins a good share of that flow is not ruled out by arithmetic, but the best of my settings had t 1.4 and the money would be a few dollars a day.
- M5 enters at the first trade of the next minute, so part of its .396 may be bounce. The one-minute-late version (.254, t 2.9) is the cleaner figure.
- Results for other venues are funding income only: fees are included, but gap changes, transfers for margin, auto-deleveraging and exchange failure are not in the number.
- The best unseen Sharpe of 1.09 comes from 1.4 years and one rally. Its true value may well be near holding (.6) or lower.
- The ruin table draws from PAXG days of 2020-2026 with a daily reset. Losing half at 1x showed 0 of 20,000, but gold itself fell 44 % in the past, PAXG fell 36 % in 2026, and a failure of issuer or exchange is not in the table.
- Several web facts (Kraken savings rate, PAXG/U promotion terms, academic abstracts) were read as search summaries because the pages refused access. The Binance dollar loan rate was found only as a second-hand figure of about 11 %/yr for November 2025, so the loan table shows a range.
- A stronger forecaster than mine may exist. To reach .3 %/day at 2 bp it would need an IC of about .13-.24 on 1-4 hours, roughly three or more times what I saw even in design.

### code
Folder: /tmp/claude-0/s/079399616019/scratchpad/work/g4/refute/code (outputs in ../out, downloads in ../dl, 262 MB in total).
c1.py: perfect foresight and every-block hit rates, spot and perpetual. c2.py: ideal selective forecaster.
carry.py: funding, gap, jumps. carry2.py: minute path with mark price, margin and forced closing, loan table. carry3.py and fundx.py: funding on seven other venues and pairs. mark.py: mark price jumps.
feat.py, ml.py, mlev.py, open.py: features, walk-forward models, skill table, frozen test. FROZEN.txt and frozen.sha256: rules fixed 2026-12-27 19:34 UTC before the single look; open.py sha256 4a28ba1e680694fed96ff0498c136a9b43d88ae2279f9bf321dd2e5947099032. trunc.py: truncation test, 87,973 rows, largest difference 0.0.
u1.py, u2.py: Binance PAXG/U zero-fee maker. lagan.py, ltan.py, ltan2.py: Lighter candles and real trades. mx.py: MEXC maker. poll.py: live order books of four venues, about 21 minutes used.
ruin.py, liq.py: Sharpe needed, forced-closing days, chance of losing half. gvz.py: covered call. inc.py, opt.py, ven.py: pools, options, venue fees.
