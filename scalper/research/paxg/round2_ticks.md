
### verdict
Yes, the limit-order fills of T1 and S1 are real. The feared flaw (orders already marketable when placed) is small. What limits the result is order size.

I rebuilt both rules on all 14.7 million PAXGUSDT aggregated trades, 2020-09 to 2025-06.

T1 45/0 with $5k, trade-through fills, gold known 1 s after the minute close. Excess over holding in %/day:
- 2020-22: +0.193 (t 10.6). The 1-minute model said 0.225.
- 2023-25H1: +0.115 (t 7.4). The 1-minute model said 0.122.
- 2025H1: +0.102 (t 2.9). The 1-minute model said 0.078.

A sell order that was already marketable when placed accounts for 14 % of sold volume and 15 % of the 2023-25 profit. Marketable buys are 18 % of volume and add about nothing. If every marketable order is rejected (post-only), the 2023-25 excess goes from 0.115 to 0.109. If an order counts only after a later trade has proved it was not marketable, it is still 0.104.

The profit comes from PAXG spikes. In the 5 minutes before a sell fill PAXG rose about 21 bp while gold moved -4 bp. Price does not run against us after fills: sells gain +6 / +9 / +18 / +22 bp after 1 / 5 / 60 / 240 minutes.

Size matters a lot. In my central model (30 s delay, post-only, 50 % of volume, 10k USD queue) the 2023-25 excess of T1 45/0 is 0.129 at $1k, 0.109 at $5k, 0.093 at $10k, 0.074 at $20k and 0.050 at $50k. In the harsh model it is 0.081 / 0.059 / 0.043 / 0.029 / 0.015.

- **T1 60/0:** as good or better in 2025H1, and it holds up better at large size and high fees.
- **S1 (-20/+40):** its fills are real too, but its 2025H1 excess is only 0.00-0.05 and not significant.

Total return is not 0.3 %/day. The central model at $10k gives 0.16 %/day in 2023-25, when holding gave 0.069.

### recommended_spec
**A. One-minute fill rule for years without tick data**

It is implemented in m1.py as M1.run(a, b, fair, lag, share, frac=True, fee, cap).

1. The quotes of minute i use the fair value known at the end of minute i-lag. Sell limit L = ceil(fair*(1+a)/tick)*tick for all ounces held. Buy limit = floor(fair*(1+b)/tick)*tick for all cash held.
2. The sell fills only if high >= L + 1 tick. USD filled = min(order, share * taker-BUY volume of that minute * min(1, (high-L)/max(high-low, tick))), at price L.
3. The buy is the mirror image: low <= L - 1 tick, taker-SELL volume, and (L-low)/(high-low).
4. Fills are partial and the rest stays open. At most one side fills per minute. The account is reset to a fixed size every UTC day.
5. Tick was 1 USD from 2021-08-27 to 2025-05-15, and 0.01 before and after that.

Settings:
- Matches trade-through ticks at 1 s delay: lag 1, share 1.0, fee 7.5 bp. RMSE 0.008 %/day over 15 strategy/size cells by year 2021-25, bias +0.004, daily correlation 0.98.
- Matches trade-through ticks at 60 s delay: lag 2, share 1.0, fee 7.5 bp. RMSE 0.008, bias +0.004.
- CENTRAL, recommended for the headline: lag 2, share 0.6, fee 7.5 bp (or lag 1, share 0.5). RMSE 0.008, bias about -0.002.
- HARSH: lag 2, share 0.15, fee 10 bp. RMSE 0.0075, bias about 0.

Do not use T1's all-or-nothing rule (whole order fills if taker volume >= 2,000 USD) above about $5k. It gives 0.122 for 2023-25 at every size, while ticks give 0.088 at $20k and 0.066 at $50k.

**B. Order handling I recommend**

1. Fair = last closed gold minute * exp(EMA of ln(PAXG/gold)), half-life 1440 minutes, updated only in minutes when gold is open and PAXG traded.
2. Sell at fair+45 or fair+60 bp, buy back at fair. Keep orders on 24/7.
3. Send post-only orders. If one is rejected, try again at the next minute, or place it at the best price that is still maker; that second choice was slightly better in both periods.
4. Move an order only when fair has moved more than about 5-10 bp. This costs nothing and cuts order changes from about 490 to 40-110 a day.
5. Reaction time is not critical up to about 60 s. At 5-10 minutes the edge halves.
6. Plan for $10k or less per account. Do not promise the small-account numbers for $20k or more.

### code
Folder: /tmp/claude-0/s/079399616019/scratchpad/work/g2/ticks/code

Run with POLARS_MAX_THREADS=2 NUMBA_NUM_THREADS=2 python3 <file>.

- **/tmp/claude-0/s/079399616019/scratchpad/work/g2/ticks/code/eng.py** is the trade-level engine.
  - Usage: from eng import *; E=Eng(); R=E.run(a=45,b=0,fair='T',d=1,X=np.inf,share=1.,mode=1,fm=7.5e-4,ft=9e-4,cap=5e3); E.ex() gives daily log excess; E.show('label') needs E.capu=cap; E.go('label',**same args) does both.
  - d = delay in seconds after the gold minute closes. X = USD that must trade at the limit before we fill (inf = trade-through only). need = ticks beyond the limit. lat = seconds before the opposite order is live after a fill. settle = seconds an order must rest before it counts.
  - mode: 0 maker fee always; 1 plain limit, 9 bp on orders marketable when placed; 2 post-only reject; 3 best maker price; 4 marketable order takes; 5 live retry; 6 proof of resting.
  - S1 = a=40, b=-20, fair='S'.
  - Fills are in E.T (microseconds) and E.L (side 0 sell / 1 buy, price, ounces, marketable flag, order age in s, 1 = through / 0 = at limit / 2 = taker, minute index, fee, cash after).
- **/tmp/claude-0/s/079399616019/scratchpad/work/g2/ticks/code/m1.py** is the one-minute twin: M1(E).run(a,b,fair,lag,share,frac,Q,thr,fee,cap). Running the file prints the calibration table.
- m2.py compares it with ticks by size and year. m3.py calibrates against the central and harsh models.
- ver2.py holds the independent rewrite, the truncation test and the null market.
- a2.py with attr.py does the profit attribution. a3.py gives prices after fills. a4.py has the strictest fill models. a5.py tests slow bots and gold-shut hours. a6.py tests fewer order moves. clk.py tests the gold clock and volume per price level. g1.py (size | delay) and g2.py produce the grids and the central/harsh tables.

Data:
- /tmp/claude-0/s/079399616019/scratchpad/work/g2/ticks/tr/YYYY-MM.parquet: trades, time in microseconds, m = buyer is maker.
- /tmp/claude-0/s/079399616019/scratchpad/work/g2/ticks/T_*.npy, tickday.npy, min.npz.
- /tmp/claude-0/s/079399616019/scratchpad/work/g2/ticks/daily.npz: daily returns of the central and harsh runs, keys like central_T45_10000, plus D and H (hold).

The zip files were deleted after checksum tests; dl.py followed by conv.py rebuilds them.

### numbers
- All rows: %/day per calendar day. Excess = daily log return minus that of holding. Hold: 2020-22 -0.006 (max drawdown -21 %), 2023-25H1 +0.069 (-11 %), 2025H1 +0.133 (-8 %). 2020 starts 2020-09-15; 2025 ends 2025-06-30.
- T1 45/0, $5k, trade-through 100 %, 1 s delay, maker 7.5 bp / marketable-when-placed 9 bp: 2020-22 0.187, excess 0.193, t 10.6, dd -11 %. 2023-25 0.184, excess 0.115, t 7.4, dd -7 %. 2025H1 0.236, excess 0.102, t 2.9, dd -7 %. 220 round trips a year, invested 81 %.
- T1 60/0, $5k, same fills: 2020-22 0.148, excess 0.153, t 8.9, dd -13 %. 2023-25 0.174, excess 0.105, t 7.2, dd -8 %. 2025H1 0.250, excess 0.116, t 3.2, dd -8 %. 123 round trips a year, invested 86 %.
- S1 -20/+40, $5k, same fills: 2020-22 0.205, excess 0.210, t 9.9, dd -10 %. 2023-25 0.146, excess 0.078, t 5.5, dd -9 %. 2025H1 0.152, excess 0.019, t 0.6, dd -9 %. 160 round trips a year, invested 76 %.
- T1 45/0 trade-through excess by year 2020/21/22/23/24/25H1: $1k .469 .311 .111 .101 .171 .114; $5k .284 .261 .098 .089 .146 .102; $10k .212 .227 .092 .081 .128 .093; $20k .161 .191 .079 .070 .110 .079; $50k .089 .132 .058 .051 .082 .066
- T1 60/0 trade-through excess by year: $1k .341 .232 .076 .088 .136 .125; $5k .232 .208 .075 .078 .128 .116; $10k .182 .188 .072 .070 .118 .110; $20k .135 .164 .063 .058 .106 .098; $50k .079 .123 .054 .041 .087 .080
- S1 trade-through excess by year: $1k .519 .314 .129 .098 .116 .014; $5k .336 .275 .108 .085 .099 .019; $10k .269 .247 .097 .081 .090 .022; $20k .201 .203 .082 .070 .077 .020; $50k .121 .149 .052 .044 .055 .013
- CENTRAL model (30 s delay, post-only, marketable orders rejected and retried next minute, 50 % of volume, also fills at the limit after 10k USD, 7.5 bp), T1 45/0 $10k: 2020-22 0.130, excess 0.136, t 8.6. 2023-25 0.162, excess 0.093, t 6.5, beta 0.77, alpha 0.108, t 8.3, dd -8 %. 2025H1 0.208, excess 0.074, t 2.4, alpha 0.089, t 3.0.
- CENTRAL T1 45/0 excess, 2020-22 / 2023-25 / 2025H1: $1k .226/.129/.108; $5k .168/.109/.089; $20k .100/.074/.061; $50k .060/.050/.037
- CENTRAL T1 60/0 excess, 2020-22 / 2023-25 / 2025H1: $1k .170/.116/.120; $5k .135/.103/.110; $10k .113/.090/.098 (t 7.8/6.6/3.0); $20k .091/.075/.081; $50k .058/.057/.064. Total return at $10k: .108/.159/.231. dd -8 % in 2023-25.
- CENTRAL S1 excess, 2020-22 / 2023-25 / 2025H1: $1k .250/.102/.047; $5k .188/.088/.045; $10k .148/.072/.031 (t 9.2/5.6/1.0); $20k .108/.056/.021; $50k .064/.036/.011
- HARSH model (60 s delay, order counts only after proof it was resting, 20 % of trade-through volume, 10 bp a side), T1 45/0 excess 2020-22 / 2023-25 / 2025H1: $1k .125/.081/.077; $5k .077/.059/.054 (t 5.9/4.4/1.9); $10k .055/.043/.040; $20k .032/.029/.022; $50k .011/.015/.010
- HARSH T1 60/0: $1k .116/.087/.095; $5k .083/.067/.073 (t 6.4/5.3/2.5); $10k .065/.055/.058; $20k .044/.042/.049; $50k .018/.026/.039. HARSH S1: $5k .092/.039/.003; $10k .064/.030/.002; $20k .040/.023/.000
- Queue model at 1 s delay, T1 45/0 $5k, excess 2020-22 / 2023-25 / 2025H1: fill at the limit after 2k USD .219/.146/.126; after 10k .205/.128/.110; after 50k .195/.117/.103; trade-through only .193/.115/.102. Typical volume at a price level before it breaks: median 0.5k-3.8k USD, volume-weighted median 5k-17k USD in the 1-dollar-tick years.
- Marketable when placed (2023-25, T1 45/0, $5k, 1 s delay), volume / net per round trip / share of profit: neither order marketable 71 % / 29 bp / 85 %; only the sell 11 % / 35 bp / 16 %; only the buy 15 % / -1 bp / -1 %; both 3 % / -6 bp / -1 %. T1 60/0: 74 % of volume and 84 % of profit from clean pairs. S1: 60 % and 94 %. In 2020-22 clean pairs give 80 % of profit in all three.
- Handling of marketable orders, T1 45/0 $5k 1 s delay, excess 2020-22 / 2023-25 / 2025H1: maker fee anyway .196/.117/.104; 9 bp .193/.115/.102; post-only reject .183/.109/.092; best maker price .204/.123/.098; takes at trade price .200/.124/.102; proof of resting .165/.104/.089.
- Delay after the gold minute, T1 45/0 $5k, excess 2023-25 / 2025H1: 1 s .115/.102; 5 s .114/.102; 30 s .113/.097; 60 s .110/.090; 120 s .102/.072; 300 s .092/.051; 600 s .068/.027. T1 60/0: 60 s .104/.114; 120 s .102/.099; 300 s .097/.076. S1: 60 s .075/.028; 120 s .070/.035; 300 s .059/-.002.
- Gain of the sell price against PAXG 1/5/60/240 minutes later, 2023-25: T1 45/0 +6/+9/+18/+22 bp; T1 60/0 +11/+14/+26/+33; S1 +4.5/+8/+16/+22. Sells marketable when placed (T1 45/0): -5/-2/+9/+16. Gold after a T1 45/0 sell moves only +1.2/+1.3/+1.0/+0.4 bp.
- Gain of the buy price, 2023-25: T1 45/0 +2/+5/+8/+11 bp; T1 60/0 +3/+7/+9/+9; S1 +4/+9/+11/+13. Buys marketable when placed (T1 45/0): -6/-3/+3/+6.
- Net profit per round trip in 2023-25 after 15 bp fees ($5k, 1 s delay): T1 45/0 24 bp, T1 60/0 37 bp, S1 22 bp. In 2025H1: 21, 35 and 6 bp.

### robustness
- Trade data are complete: 58 monthly files 2020-09..2025-06 with checksums verified, no missing trade ids, no time going backwards. Rebuilt into minutes they match the stored klines except for at most 184 of 1.9 million minutes.
- A second plain-Python version written from the raw trades and raw gold gives identical fills in two windows: 1000 of 1000 (May-July 2024) and 438 of 438 (April-June 2025).
- Truncation test passed at 2022-06-15, 2024-04-13 and 2025-05-20: fills before the cut do not change.
- Null market: same trade times, sizes and aggressor sides, but a premium that is a pure random walk. The engine LOSES 0.035-0.048 %/day (40 bp daily premium noise, 4 seeds) and 0.06-0.10 (80 bp, 4 seeds), so it does not create profit by itself.
- The attribution adds up: round-trip profits sum to 162 % and 105 % of capital in the two periods, against 161 % and 105 % for the daily excess.
- Ignoring all fills in the first 5 / 10 / 30 / 60 s after an order is placed (T1 45/0, $5k), 2023-25 excess: .113 / .111 / .104 / .093 (base .115). 2020-22 falls more, to .072 at 60 s, mainly because with a 1-cent tick the price is changed almost every minute and an order rarely gets that old.
- Requiring trades 2 ticks beyond the limit: T1 45/0 .172 / .081 / .069, T1 60/0 .139 / .082 / .101, S1 .182 / .043 / .002 (2020-22 / 2023-25 / 2025H1, $5k). T1 60/0 suffers least.
- Fee 10 bp a side: T1 45/0 .159 / .093 / .079, T1 60/0 .135 / .092 / .100, S1 .186 / .063 / .005. With 15 bp on orders marketable when placed: T1 45/0 .147 / .086 / .074.
- A slow bot (60 s after the gold close, 60 s before the opposite order is live, post-only, 10k queue, 50 % of volume, $10k) still gives T1 45/0 .092 and T1 60/0 .088 in 2023-25; 2025H1 .071 and .085.
- Months with positive excess (central, $10k), 2023-25: T1 45/0 93 % of 30, T1 60/0 97 %, S1 90 %. 95 % block-bootstrap range in 2023-25: T1 45/0 0.068-0.120, T1 60/0 0.064-0.116, S1 0.048-0.097 %/day. For S1 in 2025H1 the range includes zero (-0.019 to +0.084).
- Without the best 1 % of days the 2023-25 excess is .069 (T1 45/0), .065 (T1 60/0), .053 (S1). Without the best 5 % it is .028 / .026 / .013.
- Moving orders only when fair moved more than 2 / 3 / 5 / 10 bp (central-type settings at 1 s delay, $10k): T1 45/0 2023-25 excess .094 / .095 / .097 / .101 against .095 when every change is followed. Order changes fall from 492 to 257 / 192 / 112 / 39 a day.

### dead
- The idea that the T1/S1 profit is mainly an artefact of stale prices at placement is wrong: post-only rejection costs only 5-6 % of the excess of T1 45/0 (about 2 % for T1 60/0, none for S1) in 2023-25.
- T1's all-or-nothing one-minute rule with a 2,000 USD volume test is not usable above about $5k. It overstates 2023-25 by about 0.03 %/day at $20k and 0.06 at $50k for T1 45/0.
- Raising that volume test to 5k, 10k or 20k USD does not repair it: error 0.03-0.05 %/day against 0.008 for the partial-fill rule.
- S1 at $20k or more: 2025H1 excess is 0.02 or less in every fill model except the optimistic 2k and 10k queues at 1 s delay, and those are not significant either.
- Any size of $50k with harsh fills: 0.01-0.03 %/day in 2023-25.
- Reaction times of 10 minutes: T1 45/0 2025H1 excess drops to 0.027 and S1 turns to -0.094.

### facts
- PAXGUSDT tick size: 1 cent until 2021-08-26, 1 US dollar from 2021-08-27 to 2025-05-15, 1 cent again from 2025-05-16. Today's market is therefore like the last 46 development days, not like 2022-2024.
- In those last 46 days (cent tick) the $5k trade-through excess was .177 (T1 45/0), .230 (T1 60/0), .042 (S1). One day, 2025-06-23, gave 285 and 357 bp of the T1 results in the central $10k run. From 2025-01-01 to 05-15, at $10k with central-type settings and 1 s delay, it was .052 / .072 / .013.
- The one-minute partial-fill rule is too low in the cent-tick window for T1 (.133 against .177 at $5k for 45/0), so it is on the safe side there.
- Results depend on account size and share of volume only through their ratio: $5k with 50 % of the volume gives the same result as $10k with 100 %.
- Gold leads: after a gold minute with a move above 4 bp, PAXG has made 19 % of that move at the close and 33 % one minute later in 2024. In June 2025 it was 59 % at the close, 65 % after 5 s and 79 % after one minute. The market became much faster in 2025.
- The PAXG reaction starts about when the gold minute starts, so the gold clock is right to within roughly 15 seconds. The 30 s and 60 s delay tests cover that uncertainty.
- Sells made while gold is shut (weekend and daily break) are 28 % of T1 45/0 volume and 23 % of its profit in 2023-25. In 2025H1 they are 37 % and 45 %.
- Quoting only while gold is open cuts T1 45/0 from .115 to .090 in 2023-25 and from .102 to .057 in 2025H1.
- Fills are small: the median fill is about 55 USD, with 9-18 fill events a day at $5k. Following every price change means about 350-390 sell-order changes a day.
- Buys marketable when placed (gold just jumped up) earn about nothing. Placing the buy at the best maker price instead of at the limit is a small improvement in both periods.
- I used no stored memory notes for this work.

### trials
348

### doubts
- The thresholds (45/0, 60/0, 20/40) were chosen in round 1 on these same years. I tested only whether the fills are real, so the levels are still optimistic from selection. Only the sealed data can answer that.
- The edge shrinks over time: T1 45/0 at $10k central gives .197 in 2021 and .074-.117 a year since 2022, with 2025H1 at .074 (t 2.4). PAXG also reacts to gold much faster in 2025.
- There is no order-book data. Marketable orders are judged from the last trade and its aggressor side, and the queue is assumed (2k, 10k, 50k USD). The proof-of-resting model limits this error but does not remove it.
- Our own order would change the market. As the best offer we could be undercut or make spikes smaller. The 20-50 % volume share is only a rough allowance, and this gets worse with size.
- The present cent-tick market has only 46 days in the sample, and one fast news day (2025-06-23) carries much of it. On that day the engine sold and bought back within seconds; a slower bot would get less, although a 60 s wait costs only 0.004 %/day over 2023-25 and 0.012 in 2025H1.
- Profit is concentrated: without the best 5 % of days the 2023-25 excess falls to about .03 %/day. A bot that is offline during spikes loses most of the edge.
- The gold price is a bid-only one-minute feed. A live gold feed with other timing or gaps could give a different fair value; I tested delay, not feed differences.
- Fees assume 7.5 bp with the BNB discount and no rebate. At 10 bp the 2023-25 excess at $5k is .093 (T1 45/0), .092 (T1 60/0), .063 (S1).
- The one-minute fill rule was calibrated on 2020-2025H1. If the volume pattern inside a minute changes later, its 0.008 %/day accuracy may not hold. In 2020 it was up to 0.09 too low, for tiny accounts.
- The trial count is approximate: about 290 tick-level runs and 58 one-minute fill rules. None was used to choose strategy thresholds.
