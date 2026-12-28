### verdict
Mixed, with a small real pass far below the dream.

1. Market-order round trips are dead in every pair. By the time you react (.3 / 1 / 3 s) the dear price is gone. Someone who made every good print himself would still have earned only a few USD a day in normal months.

2. Resting far sell orders on Binance (PAXGBTC, PAXGTRY, PAXGUSDC) used to pay. PAXGBTC gave about +.4 to +.7 %/day over holding on 2,500 USD from 2024-11 to 2025-02, at margins of 40-60 bp. That faded through 2025 and was close to zero from 2026-03. The frozen Binance rules FAILED in July-December 2026: t -.4 to 1.4 in the careful version. The lira pair is also closed to people without a verified Binance TR account since 2025-11-13. Turkish holidays show no effect.

3. Two thin pairs outside Binance passed the single look 2026-07-01..12-26. The rule is one sell order for all PAXG, far above fair. After a fill the coin is turned into USDT or USD and PAXG is bought back within seconds in the same venue.
- KuCoin PAXG-BTC, order 70 bp above fair, all fees 30 bp. With 1,000 USD: +.057 %/day over holding in the careful version (t 2.8), +.088 central (t 3.0).
- Kraken PAXGETH, order 250 bp above fair, all fees 200 bp. With 1,000 USD: +.058 careful (t 3.0), +.083 central (t 3.2).
- Both rules were also positive on 2024-07..2025-06, which had not been looked at before: careful t 7.3 and 3.6.

4. Capacity decides. Half KuCoin, half Kraken in the single look (a mix put together after the look), careful to central:

| Account | USD a day | %/day |
|---|---|---|
| 1,000 | .72-.93 | .072-.093 |
| 5,000 | 1.7-3.4 | .034-.069 |
| 10,000 | 1.8-5.0 | .018-.050 |
| 50,000 | 1.8-6.3 | .004-.013 |

So .3 %/day is not there. This is extra on top of holding PAXG, and holding fell 9.7 % in that half year. Fills come in clusters: three December days made 52 % of the KuCoin result, and its t counted by weeks is only 1.9.
### passed
True
### candidates
- KU70 (main frozen rule). Venue KuCoin, pair PAXG-BTC. Hold PAXG only. Keep one resting SELL order for all PAXG at fair x 1.0070, where fair = last Binance PAXGUSDT buy print / BTCUSDT, both at least 1 s old (3 s careful). Re-quoting every 10 s cost almost nothing in the design year. When filled: sell the BTC for USDT and buy PAXG in KuCoin PAXG-USDT with market orders 1 s (3 s) later. Fees 10+10+10 bp (public KuCoin API, 2026-12-27). Filled only by taker-buy prints above our price, 60 % (central) or 15 % (careful) of their volume.
- KU70 extra over holding, central / careful, %/day. Design 2025-07..2026-06: 1,000 USD .236/.166, 5,000 .130/.045, 10,000 .070/.024, 50,000 .015/.005 (t 6.5-8.5). SINGLE LOOK 2026-07-01..12-26: 1,000 .088/.057 (t 3.0/2.8), 5,000 .047/.014 (t 2.7/2.7), 10,000 .025/.007 (t 2.8/2.7), 50,000 .005/.001 (t 2.8/2.7). In USD a day: .88/.57, 2.35/.71, 2.53/.71, 2.53/.71. About .3 fills a day, and no losing day after costs in the model. Never-seen older year 2024-07..2025-06: 1,000 USD .105/.065 (t 8.3/7.3), 10,000 USD .029/.013.
- KE250. Venue Kraken, pair PAXGETH. Same rule with the order at fair x 1.0250 (fair = Binance PAXGUSDT / ETHUSDT); after a fill sell ETH for USD and buy PAXG in PAXGUSD. Fees 40+80+80 bp (Kraken Pro tier 1 since 2026-07-09, Kraken blog). SINGLE LOOK, central / careful: 1,000 USD +.083/+.058 %/day (t 3.2/3.0), 5,000 .053/.022 (t 2.9/2.8), 10,000 .036/.011 (t 2.8/2.8), 50,000 .008/.002 (t 2.8/2.8). In USD a day: .83/.58, 2.66/1.09, 3.55/1.09, 3.76/1.09. 39 fills in 179 days. With real Kraken prints for both hedge legs: +43.7 bp net a fill, worst fill +29 bp.
- KE250 in other periods, 1,000 USD, central / careful: design year +.061/+.050 %/day (none in 2026-03 and 2026-04, and nearly all of it before 2026-02); never-seen year 2024-07..2025-06 +.021/+.016 (t 4.1/3.6).
- Half KuCoin (KU70) + half Kraken (KE250), put together after the look. Single look central / careful, %/day: 1,000 USD .093/.072 (t by day 4.1/3.9, by week 2.7/2.6), 2,000 .086/.057, 5,000 .069/.034, 10,000 .050/.018, 50,000 .013/.004. Deepest fall at 1,000 USD -17.9/-19.6 % against -24.3 % for holding.
- KU50 (KuCoin, 50 bp) also passed by the letter: 1,000 USD +.037/+.025 %/day, t 3.1/2.8, but it is worse than KU70. KE130 (Kraken PAXGETH, 130 bp, fees 98 bp) had +.064/+.041, t 3.3/3.4, but its fee tier needs 20,000 USD on the platform or 10,000 USD of volume in 30 days, so at 1,000 USD it does not count.
### numbers
- Holding PAXG: 2025-07..2026-06 +20.6 % (+.051 %/day); 2026-07-01..12-26 -9.7 % (-.057 %/day), from 4,004.47 to 3,616.66 USDT.
- How far the pairs run (volume weighted, gross, both legs at real prints .3 s later, PAXGTRY 2025-07..2026-06): median -1 to +3 bp, 95 % of volume below 4-8 bp, 99 % mostly below 7-17 bp. Three fees cost 22.5 bp.
- Ceiling for market orders, if we had made every good print in the thin pair ourselves, both directions added: PAXGTRY about 0-4 USD a day in most months, 82 in October 2025 and 15 in January 2026; PAXGBTC 1-30 USD a day, 100 in October 2025 and 25 in December 2026; PAXGUSDC (two fees) .1-23, 56 in October 2025.
- Reacting to a dear print with market orders, 10,000 USD, 2025-07..2026-06, sum over the year: PAXGBTC +226 to +306 USD at .3 s, +69 to +116 at 1 s, -27 to -82 at 3 s, all of it from October 2025; PAXGTRY -57 to -226; PAXGUSDC -19 to -145.
- Volume a day in June 2026: PAXGBTC 95 PAXG (about 360,000 USD), PAXGTRY 271, PAXGUSDC 259, PAXGU 2.2, PAXGUSD1 1.7, KuCoin PAXG-BTC 8. OKX PAXG-TRY .1 PAXG on Sunday 2026-12-27.
- Binance resting sells, 2,500 USD, order 50 bp over fair, central, %/day over holding. PAXGBTC: 2024-08 .447, 2024-11 .624, 2024-12 .547, 2025-02 .441, 2025-06 .031, 2025-10 .097, 2026-02 .073, 2026-03 .013, 2026-04 to 06 0. PAXGTRY: 2025-02 .176, 2025-12 .098, 2026-01 .144, 2026-02 .041, 2026-03 .007, then 0 to .01. PAXGUSDC: 2025-05 .102, 2025-09 .084, 2026-01 .029, 2026-03 .009, then 0.
- Frozen Binance rules in the single look, careful, 1,000 / 10,000 USD, %/day: BB35 PAXGBTC -.0026 / +.0021 (t -.4 / 1.3); BU50 PAXGUSDC +.0055 / +.0025 (t 1.4 / 1.2); BT40 PAXGTRY -.0029 / -.0003 (t -.7 / -.7). All fail.
- Kraken PAXGXBT rules KX250 and KX130 in the single look: 2 and 5 fills in 179 days (central), t 1.4. Not proven.
- KU70 single look by month, 1,000 USD, central, %/day (fills): Jul .009 (1), Aug .043 (4), Sep .034 (6), Oct .074 (7), Nov .074 (9), Dec .333 (34). KE250: Jul 0, Aug .105 (8), Sep .134 (11), Oct .076 (7), Nov .094 (7), Dec .091 (6).
- KU70 by month in the design year, 5,000 USD, central, %/day: 2025-07 .052, 08 .120, 09 .033, 10 .448, 11 .176, 12 .089, 2026-01 .137, 02 .258, 03 .089. In May and June 2026, 2,500 USD earned 1.90 and 1.14 USD a day.
- KU70 attack, 61 fills: net 33.7 bp a fill with the book model, 38.3 with real KuCoin PAXG-USDT buy prints, 36.6 at the worst buy print within 30 s; 1 fill in 61 lost (-25 bp). Without the best 3 days +.043 %/day instead of +.088; t by weeks 1.9.
- KE250 single look, central, 1,000 USD: t by weeks 3.0, without the best 3 days +.045 %/day. The orders that filled us ran through the PAXGETH book from about +20 to +250-530 bp.
- KuCoin PAXG-USDT cost to buy against the Binance ask (live book 2026-12-27): 500 USD 5.5 bp, 1,000 7.3, 2,500 9, 5,000 14, 10,000 19. This was used as the hedge cost.
- Live top of book, 2,474 snapshots in .7 h on Sunday 2026-12-27: Binance taker edges before fees median -1.6 to -9 bp, best +5.3 bp, never near fees. Spreads: KuCoin PAXG-BTC 51 bp, Kraken PAXGXBT about 38, PAXGETH about 86.
### dead
- Every round trip with market orders, in every pair tested and at every delay (.3 / 1 / 3 s).
- PAXGU and PAXGUSD1: too little volume (2 PAXG a day each in June 2026). PAXGU has a zero maker fee for all users since 2026-03-05, yet the best setting made about 7 USD in four months on 10,000 USD.
- OKX PAXG-TRY: all buy prints more than 28 bp dear from 2026-03-13 to 06-30 would have given about 43 USD in total.
- Kraken PAXGEUR: premiums above the fees almost never happen (none in most months), only in 2025-07, 2025-10 and 2026-05, with a trace in 2026-01.
- Kraken PAXGXBT: a few huge sweeps until February 2026, then 2 to 5 fills in half a year.
- Lira holidays and shocks: on Turkish holidays the mean premium was -7.2 to +.8 bp and the far-order gain was no better than on workdays. On the largest one-day lira moves the pair followed USDTTRY; the premium stayed within about 13 bp. The mean lira premium is about 0.
- Resting close to fair (15-25 bp gross) loses in every Binance pair, because the order is filled when PAXG itself jumps. Below about 30 bp on Binance and 40 bp on KuCoin nothing is left after fees.
- Binance far orders since 2026-03: books are now deep (about 23,000 USD on offer in PAXGBTC below 45 bp on 2026-12-27) and few sweeps get through.
### facts
- Binance TRY spot pairs: since 2025-11-13 only people with a verified Binance TR account can place orders; non-Turkish citizens are shut out (fxnewsgroup.com report of the Binance notice). I found no newer notice, and did not find Binance's own page.
- Binance base fees .100/.100 %, with BNB .075/.075; USDC pairs .095 (.07125 with BNB) (Binance fee page, read 2026-12-27). PAXG/U: zero maker fee for all users from 2026-03-05 until further notice, taker standard (Binance notice). No PAXG/USD1 promotion for normal users was found.
- Kraken Pro since 2026-07-09: tier 1 .40/.80 %, tier 2 (2,500 USD volume in 30 days) .30/.60, tier 3 (10,000 USD volume or 20,000 USD on the platform) .22/.38 (Kraken blog). One 1,000 USD round trip makes about 3,000 USD of volume, so tier 2 should be reached after the first fill; the test did not use this.
- KuCoin PAXG-BTC, PAXG-USDT and BTC-USDT all show .1 % maker and taker in the public API (2026-12-27).
- Who fills these orders: single market buys of about 300 to 48,000 USD that climb through 16-60 price levels of a thin book in one instant. It is pay for giving depth to impatient buyers, not a forecast of gold.
- KuCoin and Kraken results hardly move together (daily correlation .18-.28 in the single look, about 0 in 2024-25).
- The PAXG amount grows a little with each fill. Between fills the account is 100 % PAXG, so the full gold risk stays.
### errors_found
- My first KuCoin hedge waited up to 60 s for prints and hid the cost of the book. Replaced by the live book cost; both versions agree within about 5 bp in the single look.
- The Kraken hedge model (Binance price + 5 bp) was too kind in October 2025: with real Kraken prints the 47 simulated PAXGETH fills of that month (200 bp order, 105 bp fees) averaged -46 bp, against about +81 bp in the model. For the whole year real prints gave 1,543 USD against 1,908 in the model. In the single look the real prints were slightly better than the model.
- KE130 as frozen for small accounts assumes a fee tier that a 1,000 USD account does not have, so I do not count it.
- At 50,000 USD the full balance went into one order; the simple hedge cost then makes some Kraken fills a loss. A real order should be capped near 5,000-10,000 USD.
- A parser error in the kline download was fixed before any result was used.
### trials
509
### doubts
- Clusters: 28 of the 61 KuCoin fills came on 3-5 December 2026. Counted by weeks KU70 alone has t 1.9, not above 2; KE250 has 3.0 and the pair together 2.5-2.7.
- About 500 settings were tried in design and 9 rules were frozen. A strict correction for 9 rules leaves KU70 (careful t 2.8) and KE250 (3.0) near the edge. The never-seen older year speaks for them, but KU70 was picked on the KuCoin design year.
- The edge shrinks when competition comes: Binance paid the same way and died within a year. March and April 2026 had no Kraken PAXGETH fill at all at 250 bp.
- Prints show what was traded, not our true place in the book. Other bots may undercut a visible order. Trades by the market maker with himself on KuCoin cannot be ruled out, although the sweeps look like normal market orders.
- The KuCoin hedge cost comes from one Sunday's book and is applied to all years.
- Order gaps while re-quoting, exchange outages during crashes and partial leftovers of BTC or ETH are not modelled. The best days are exactly the busy ones.
- Binance results assume fees paid in BNB, which means holding a little BNB. KuCoin and Kraken were tested without discounts.
- PAXG must sit on KuCoin or Kraken all the time. At 1-6 USD a day the pay is small against the risk of the venue itself. Whether these venues accept the owner was not checked.
- OKX fees (.08/.10 %) were taken from the task and not verified. Kraken fees before 2026-07-09 (.25/.40 %) are from the old fee table seen in search.
- Next step if wanted: a paper run on live KuCoin and Kraken order books with the frozen rules, judged after at least 60 fills, before any money.
### code
Folder /tmp/claude-0/s/079399616019/scratchpad/work/g6/pairs (reduced data in data/, 748 MB).
Freeze: FREEZE_PAIRS.txt, sha256 d6e8a35a9e048e17fefab13d9a3f97c7401161d7c9da5b8354985bb77869d191; hashes of lib.py, maker.py, kr_mk.py, open.py in FREEZE_PAIRS.sha256, all verified before the look and again at the end.
Single look: python3 open.py 2026-07 2026-12 -> data/open_h2.txt. Design: data/open_design.txt. Never-seen older year: data/open_old.txt.
Main parts: dl.py, conv.py, ku.py, kr.py (downloads); lib.py (prices known before / after a time); ceil1.py (ceiling); taker.py (market orders); maker.py (Binance resting orders); kr_mk.py (KuCoin and Kraken resting orders); grid.py, mon.py (design tables); lira.py (holidays and shocks); att_ku.py, att_ke.py, kr_real.py (attacks with real hedge prints); combo.py (both venues); depth.py, live.py, live_an.py (live books); trunc.py, check.py (truncation tests: identical trades, difference 0).
Core of the rule: L = ceil_tick(last Binance PAXGUSDT buy print before T-lag / last closed second of BTCUSDT or ETHUSDT x (1+m)); filled if a taker-buy print is above L, n = min(account PAXG, share x volume above L); result = L(1-f1) x coin price(T+lag)(1-f2) / (PAXG price(T+lag) x (1+impact)(1+f3)) - 1.

######## ATTACK
### survives
True
### verdict
Only the Kraken half survives. The arithmetic is right, but the main rule on KuCoin is no longer usable in practice.

1. The single-look numbers are real. My own simulator, built from raw KuCoin, Kraken and Binance files, gives +.090 / +.059 %/day over holding for KU70 (report .088 / .057) and +.089 / +.062 for KE250 (report .083 / .058). These are for 1,000 USD, central / careful. I found no clock error, no look-ahead and no bid-ask bounce sold as profit. The fills come from single market buys that climb through many price levels. Re-quoting only every 30 s hardly changes the result.

2. KU70 (KuCoin) should be dropped. The report missed that the EU put KuCoin's operator on its Russia sanctions list on 17 December 2026. The ban on transactions has been in force since 18 December. Binance stopped transfers to and from KuCoin the same day, and Bybit is reported to have done so too. In addition, 49 % of the half-year gain came on 3-5 December, while PAXG rose about 41 % against BTC. From 7 to 26 December the rule earned 1.20 USD in total on 1,000 USD. Its t counted by weeks is 1.9, which is not a pass.

3. KE250 (Kraken) survives the single look: 39 fills, none lost with real Kraken prints for both hedge legs, 44.5 bp net a fill, t by weeks 2.9. The design-year figure was far too kind. With real Kraken hedge prints it drops from +.063 to +.017 %/day (t .6), because Kraken's own PAXG price jumped on 10 and 17 October 2025.

4. One point works in the rule's favour. The report charged the dearest Kraken fee on every trade. Kraken lowers fees with 30-day volume and says new trades count at once. With that counted, KE250 makes about +.20 careful / +.30 central in the single look and +.15 / +.17 in the design year, for 1,000 USD. I added this after the look, so it still needs a live paper test.

5. The .3 %/day dream is not reached on careful numbers at any account size. The income comes in bursts: 17 days with fills out of 179, none from 5 to 26 December 2026, and none from March to June 2026.
### numbers
- KU70 rebuilt, 2026-07-01..12-26, hedge on real KuCoin PAXG-USDT buy prints. 1,000 USD: central 55 fills, 38.7 bp net, +.0903 %/day, t 3.2 by day, 1.9 by week, +.0459 without the best 3 days. Careful: 50 fills, +.0585 %/day, t 2.9 by day, 1.9 by week.
- KU70, USD a day, central / careful: 5,000 USD 2.61 / .73; 10,000 USD 2.89 / .73. The report had 2.35 / .71 and 2.53 / .71.
- KE250 rebuilt, same days, flat tier 1 fees, 1,000 USD: central 39 fills, 41.6 bp, +.0894 %/day, t 3.2 by day, 3.0 by week, +.0493 without the best 3 days. Careful: 36 fills, +.0617 %/day, t 3.0 by day, 2.8 by week.
- KE250 with real Kraken PAXGUSD and ETHUSD prints after each fill, central, 1,000 USD: 44.5 bp net, worst fill +28 bp, +.0956 %/day. At 10,000 USD: 45.3 bp, +.0477 %/day, but 10 % of the hedges needed more than 6 minutes of prints.
- 95 % range from redrawing 7-day blocks, 1,000 USD, central / careful, %/day: KU70 .033-.171 / .020-.114; KE250 .041-.143 / .027-.101 (flat tier 1).
- Slower re-quoting, central, 1,000 USD, every 10 / 30 / 60 s: KU70 +.087 / .083 / .081; KE250 +.089 / .090 / .080. So a normal internet connection is enough.
- KuCoin events: 3-5 December gave 79.4 of the 161.6 USD earned on 1,000 USD. Without those days KU70 is +.047 central / +.029 careful %/day. From 18 to 26 December (after the sanctions) it is +.011 / +.003 %/day, one fill.
- KuCoin PAXG-BTC volume a day: 7.9 PAXG in June 2026, 1.9-4.4 from July to November, 16.1 in December. About 50 PAXG in one hour on 13 December and 100 PAXG in one hour on 14 December were almost all buys at normal prices; they did not help this rule.
- KuCoin book now: about 970 USD offered at 15 bp above fair and only about 1,180 USD in total below 70 bp. Kraken PAXGETH book now: about 12,300 USD offered below 250 bp, so only market buys larger than that reach the order.
- Kraken fills are few and bunched: 17 days with fills in 179. The sweeps were 441 to 67,700 USD, often the same size several times within a minute (16 September, 7 October, 5 November, 4 December). That looks like a handful of careless buyers. Taking only the first fill of each burst: +.048 central / +.034 careful %/day at tier 1.
- October 2025 with real hedge prints, 1,000 USD, central: KE250 lost .284 %/day (model +.253). On 10 October alone it lost 8.3 % against holding (22 fills), and 17 October cost another 1.65 %.
- KU70 in October 2025, central, 1,000 USD: on 10 October it lost 4.2 % against holding (31 fills, worst -816 bp), although the whole month stayed positive at +.52 %/day.
- KE250 design year 2025-07..2026-06, flat tier 1 fees, 1,000 USD: central model +.063, real hedge +.017 (t .6); careful model +.052, real hedge +.028 (t 2.3). With 5,000 USD, central: model +.051, real hedge +.032 (t 2.6). No fills in July and December 2025 or from March to June 2026.
- KE250 with Kraken's published volume tiers and real hedges, single look, central / careful, %/day (USD a day): 1,000 USD .304 / .197 (3.04 / 1.97); 5,000 .254 / .084 (12.7 / 4.2); 10,000 .182 / .042 (18.2 / 4.2). t by week 2.6-2.9.
- The same in the design year: 1,000 USD .170 / .151; 5,000 .186 / .106; 10,000 careful .065. t by week 3.1-3.5.
- Volume tiers with a slow user (single look, model hedge, careful, re-quote every 30 s, only the first fill of each burst): 1,000 USD +.093 %/day = .93 USD a day; 5,000 +.034 = 1.71; 10,000 +.017 = 1.71.
- Fees checked 2026-12-27. The KuCoin API shows .1 % maker and taker for PAXG-BTC and PAXG-USDT. Kraken's fee page shows .40/.80 at the start, .30/.60 from 2,500 USD, .22/.38 from 10,000 USD, .20/.35 from 25,000 USD of 30-day volume.
- PAXG deposits and withdrawals are open on KuCoin by its API (Ethereum only, withdrawal fee .0006 PAXG, about 2.2 USD). Kraken lists PAXG as enabled.
- Clock test: KuCoin PAXG-USDT prints fit Binance best at a shift of 0 s, and PAXG-BTC prints fit prices about 1 s old. The files are on the right clock.
### errors_found
- Missed exchange risk that decides the case: KuCoin Global (Peken Global Limited) was placed under an EU transaction ban on 17 December 2026, in force from 18 December. EU customers have until 7 January 2027 to leave. Binance no longer handles transfers with KuCoin. The report only says it did not check whether the venue accepts the owner. Sources: KuCoin's own statement of 2026-12-17, forklog.com of 2026-12-19 on Binance, and several crypto news sites.
- The Kraken design-year result (+.061 / +.050 %/day) rests on a hedge at Binance prices. With real Kraken prints it is +.017 / +.028 at 1,000 USD. The report says the hedge model was too kind in October 2025, but it still prints the high numbers for KE250.
- 'No losing day after costs' holds only for the single look. On 10 October 2025 real hedge prints gave -4.2 % (KuCoin) and -8.3 % (Kraken) against holding, on 1,000 USD, central. In a crash PAXG itself becomes dear on the small venue, and the rule keeps selling cheap and buying back dear.
- The frozen rule compares with Binance's PAXG price. For Kraken it should compare with Kraken's own PAXGUSD price, because the coin is bought back there. This is a fault in the design, not only in the test.
- The error in the other direction: charging tier 1 fees on every Kraken trade understates the result about threefold in the single look. The first round trip of a 1,000 USD account already moves about 3,000 USD and brings the next tier.
- The mix 'half KuCoin, half Kraken' was chosen after the look and half of it now sits on a sanctioned venue. That table should not be used as an expectation.
- KU70 is called a pass on its t by day (2.8-3.0). Its fills are bunched, so the t by week of 1.9 is the honest number, and with 9 frozen rules that is not enough.
### honest_expectation
These figures are for Kraken only, as extra on top of holding PAXG. They come from the careful version with real hedge prints, over the design year and the single look. The low end is the dearest fee on every trade; the high end counts Kraken's volume discounts.

- 1,000 USD: about .03 to .17 %/day, or .30 to 1.70 USD a day
- 5,000 USD: about .025 to .10 %/day, or 1.20 to 4.90 USD a day
- 10,000 USD: about .013 to .06 %/day, or 1.30 to 5.70 USD a day

A small rented server for the bot would come off that. I assume about .15-.20 USD a day, which matters for the 1,000 USD account.

Expect nothing for weeks or even four months, then most of the money on a few days. The account stays fully in PAXG, so the gold price decides the result: holding lost 9.7 % in that half year, far more than a small extra repairs.

The main risk is a crash day like 10 October 2025, when the rule lost 8.3 % against holding in one day at the dearest fee. Next to that stand the risk of leaving all coins on one exchange and the chance that the few careless buyers disappear.

On KuCoin a private person should expect nothing and keep no money there. No careful number supports .3 %/day.
### doubts
- The volume-discount numbers are my own addition after the look. They follow Kraken's published fee table, but they were not frozen, so they are a reason for a paper test and not proof.
- Prints show what was traded, not our true place in the queue. Kraken's live book already has sellers at 222 bp and 274 bp, and a new order can be undercut at any time.
- All Kraken profit depends on someone paying 3-5 % too much with a market order. If Kraken adds price protection for market orders, or those few buyers stop, the income is zero. There were no fills after 4 December 2026.
- I rebuilt the single look, October 2025 for both venues and the full Kraken design year. I did not rebuild the KuCoin design year, the Binance pairs or the year 2024-07..2025-06.
- I took the EU ban from KuCoin's own statement and news sites and did not read the legal text. I did not check which venue accepts people from which country.
- A March 2026 notice on a KuCoin page for Australia lists PAXG/USDT as delisted, yet the global API still shows it trading (38.6 PAXG in 24 hours). I take that notice as Australian only.
- Partial fills, exchange outages in a crash and order rejections are not modelled. The best and the worst days are exactly those.
- The BTC leg on KuCoin uses Binance's BTC price, not KuCoin prints.
- Next step if wanted: a paper run on Kraken PAXGETH only, with the fair price taken from Kraken's own PAXGUSD and ETHUSD, a stop when Kraken's PAXG is far from Binance's, and a verdict after at least 40 fills. At the recent pace that takes about half a year.
### code
Folder: /tmp/claude-0/s/079399616019/scratchpad/work/g6/attack_pairs (nothing taken from the researcher's simulator)

- dl.py: raw daily files from KuCoin (PAXGBTC, PAXGUSDT trades) and Binance (PAXGUSDT aggTrades, BTCUSDT and ETHUSDT 1 s) into raw/
- dly.py: the same for Kraken's design year (Binance files only; its data folder raw2/ was deleted after use)
- kr.py: Kraken trades -> kr_eth.npy, kr_oct.npy, kr_year.npy
- sim.py: own simulator. The order is re-quoted every R seconds from old information, filled by taker-buy prints strictly above it, and hedged on real prints
- run1.py -> run1.txt: main table and re-quote test
- lst.py: every fill with its sweep
- rob.py: block redraws, bursts, periods, margins
- khedge.py -> h1.txt..h5.txt: real Kraken hedge prints (cache in kc.json)
- kyear.py -> y1.txt..y3.txt: Kraken design year with real hedges and volume tiers
- tier.py, tier2.py, lookt.py: Kraken volume tiers in the single look
- kuoct.py: KuCoin in October 2025
- clock.py, krlook.py, wash.py, books.py: clock test, Kraken sweeps, odd-volume check, live books

Core line: L = ceil(last Binance PAXGUSDT taker-buy price before T-lag / last finished second of BTCUSDT or ETHUSDT x (1+m)); a fill needs a taker-buy print > L; n = min(account, share x volume above L); result = L(1-f1) x coin price(T+h)(1-f2) / (PAXG price(T+h)(1+f3)) - 1
