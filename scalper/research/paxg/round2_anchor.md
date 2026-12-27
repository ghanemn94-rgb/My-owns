
### verdict
1) LIVE SOURCE. Primary: the Swissquote public XAU/USD quote (free, no key). Fallback and cross-check: the OKX XAU-USDT-SWAP ticker (free, official API, 24/7). The timing of Swissquote while gold is OPEN is NOT yet proven, because gold was closed during my whole test.

2) DOES THE STRATEGY SURVIVE? Yes, if the gold price is real gold, at most about 2 minutes late, and the sell distance is 60-75 bp instead of 45.
- Second part 2023-01..2025-06, harsh fills, excess over holding. Exact gold price: 45/0 +.065, 60/0 +.084, 75/0 +.076 %/day. One minute late plus 1 bp noise: +.059, +.078, +.077. With an error the size of the OKX perpetual's: +.041, +.072, +.074.
- 2025H1 alone, harsh: 45/0 falls from +.019 to -.005 (1 minute late) and -.029 (OKX-sized error). 75/0 stays at +.073 to +.077.
- A price 10-20 minutes late breaks 45/0 in 2025H1 (harsh -.072 and -.158 %/day).
- With the real OKX perpetual as the only anchor (80 days, Apr-Jun 2025), excess was +.075 base / +.026 harsh at 60/0, against +.133 / +.089 with spot gold (paired t -2.2 / -2.7). It is a fallback, not an equal.

3) XAUT ON WEEKENDS: not better than freezing Friday's price. XAUT misses the Sunday reopening by 30.6 bp rms; frozen gold misses by 25.1 bp (132 weekends, 2023-25). Strategy profit is the same or slightly lower. As the only anchor all week, XAUT keeps about half the excess in 2023-25 and lost money in 2020-22 on bad prints.

4) SEALED TEST. The best anchor is not a perpetual. HistData.com, the same source as the development file, has XAUUSD 1-minute bars for 2026-01-01..2026-11-13. I stored 309,249 rows unseen. OKX XAU-USDT-SWAP is also stored: 783,360 rows, 2025-07-01 00:00 to 2026-12-26 23:59 UTC, 0 gaps. Weekend rule to fix now: freeze the last price before the close, as in development.

### recommended_spec
LIVE ANCHOR
Primary A: GET https://forex-data-feed.swissquote.com/public-quotes/bboquotes/instrument/XAU/USD . Take the list entry with the largest ts, then the last item of its spreadProfilePrices. Price = (bid+ask)/2, time = ts (ms).
Fallback B: GET https://www.okx.com/api/v5/market/ticker?instId=XAU-USDT-SWAP . Price = (data[0].bidPx + data[0].askPx)/2, time = data[0].ts (ms).
Poll both every 15-20 s; use the last value of each minute.

FAIR VALUE. Each source S has its OWN premium average E_S = EMA of ln(PAXG last / S), half-life 1440 minutes. It is updated once a minute only when gold is open, S is fresh and PAXG traded. fair_S = S*exp(E_S). Never mix two sources in one average: the live perpetual was about 38 bp above Swissquote. A source may be used after 3000 of its own updates (about 2-3 trading days), so start both feeds at least 3 trading days before the first order.

GOLD HOURS (New York clock). Open Sun 18:00 - Fri 17:00 except 17:00-18:00 daily; no session on Good Friday, 25 Dec, 1 Jan. While closed, keep the last open price frozen and keep the orders active.

STALE RULE while open. A is stale if ts is older than 120 s, or the spread is above 10 bp, or the mid has not changed for 5 minutes. B is stale if ts is older than 60 s, or the spread is above 5 bp, or the mid has not changed for 5 minutes. The unchanged-price rule would have fired 9 times in 2.5 years on real spot gold.

SWITCHING. Use A if fresh. If A goes stale, keep its last value for 10 open minutes, then use fair_B. If both are stale, keep the last fair value for 60 minutes, then cancel orders and keep the position.

SANITY CHECK. If gold is open, both are fresh and |ln(fair_A/fair_B)| > 40 bp, cancel orders and alert. This was true in 0.5 % of open minutes in Apr-Jun 2025.

THRESHOLD. With a live anchor use 60/0 to 75/0, not 45/0. The final choice belongs to the engine and size researchers.

DO NOT USE AS ANCHOR: gold-api.com, Yahoo GC=F, any PAXG venue, or XAUT alone.

SEALED TEST (fix before opening)
- Primary run: x = development xau() as warm-up + gold_sealed/xau1m_2025H2.parquet + HistData 2026. Period 2025-07-01..2026-11-13.
- Second run: OKX XAU-USDT-SWAP for the whole 2025-07-01..2026-12-26, with its own premium average warmed up on Apr-Jun 2025, frozen when gold is closed. Report 2026-11-14..12-26 only from this run.
- Weekend rule in both: FREEZE.
- One declared side run: spot gold moved by the perpetual while gold is closed (weight 1). For information only; it cannot replace the primary.
- Do not use Binance XAUUSDT as anchor: its weekend index rule changed inside the period.

### code
All in /tmp/claude-0/s/079399616019/scratchpad/work/g2/anchor/ (run from that folder).
- /tmp/claude-0/s/079399616019/scratchpad/work/g2/anchor/live_anchor.py : the rule above as code. a=Anchor(); a.minute(now_ms, paxg_last, paxg_traded, *fetch()) once a minute -> dict(fair, src, ok, why). `python3 live_anchor.py` prints whether gold is open and the age of both sources.
- /tmp/claude-0/s/079399616019/scratchpad/work/g2/anchor/live_test.py : replays that module on Apr-May 2025 and breaks the feeds.
- /tmp/claude-0/s/079399616019/scratchpad/work/g2/anchor/sealed_gold.py : hist() and okx(frozen=True or False) return t,o,h,l,c for Tok(x=...). DO NOT CALL before the rules are frozen.
- /tmp/claude-0/s/079399616019/scratchpad/work/g2/anchor/anc.py : s=Anc(); X0,f0=s.gold(); s.set(X,fresh); s.one(60,0,"harsh") -> daily returns with any anchor X.
- Replays: r1.py delays; r2.py noise; r4.py, r10.py, r11.py, r16.py OKX and PAXG perpetuals; r5.py, r6.py, r8.py, r14.py XAUT and weekends; r7.py outages; r9.py Kraken PAXG; r12.py thresholds with live-like error; r13.py look-ahead test.
- /tmp/claude-0/s/079399616019/scratchpad/work/g2/anchor/poll.py SECONDS MINUTES OUT.jsonl, then pa.py OUT.jsonl : feed test and summary. STILL TO RUN when gold opens: at 22:50 UTC `python3 poll.py 15 40 poll_open.jsonl; python3 pa.py poll_open.jsonl`.
- Sealed files, unopened: /tmp/claude-0/s/079399616019/scratchpad/gold_sealed/okx_xau_swap_1m.parquet (t o h l c vol, vol in ounces) and /tmp/claude-0/s/079399616019/scratchpad/work/g2/anchor/SEALED_DO_NOT_OPEN/histdata_xauusd_2026_01..11.csv.
- Development downloads: /tmp/claude-0/s/079399616019/scratchpad/work/g2/anchor/dl/ (OKX swap from 2025-04-09, OKX XAUT from 2024-07, Bitfinex XAUT 2020-08..2025-06, Kraken PAXG 2024-07..2025-06, Coinbase PAXG from 2025-05-08).

### numbers
- HOW TO READ: base = 7.5 bp a side, orders 2 minutes late, price must trade one tick through, at least 2,000 USD of taker volume in the minute. Harsh = 10 bp a side, 5 minutes late, 3 bp through, at least 10,000 USD. Excess = %/day over holding PAXG. Three values = 2020-09..2022 / 2023-01..2025-06 / 2025H1. Hold = -.006 / .069 / .133.
- REFERENCE, spot gold 45/0: base %/day .221/.191/.211, excess +.225 (t 11.2)/+.122 (7.7)/+.078 (2.5), alpha 2023-25 +.138 (t 9.5), max drawdown -11/-9/-9 %. Harsh excess +.095 (6.0)/+.065 (4.7)/+.019 (0.6), drawdown -14/-11/-11 %. Matches round 1.
- REFERENCE, spot gold 60/0: base .166/.187/.248, excess +.171/+.118 (t 7.8)/+.114 (3.6), alpha 2023-25 +.132 (9.2), drawdown -13/-7/-7 %. Harsh excess +.093 (5.9)/+.084 (6.4)/+.081 (3.0), alpha +.096 (8.0), drawdown -15/-8/-8 %.
- DELAY 45/0, harsh excess 2023-25 / 2025H1: 1 min +.059/-.005; 2 min +.052/-.010; 5 min +.039/-.043; 10 min +.022/-.072; 20 min -.008/-.158. Base: 1 min +.117/+.078; 2 min +.112/+.073; 5 min +.094/+.040; 10 min +.079/+.008; 20 min +.040/-.094.
- DELAY 60/0, harsh excess 2023-25 / 2025H1: 1 min +.079/+.041; 2 min +.076/+.053; 5 min +.062/+.021; 10 min +.056/+.033; 20 min +.040/-.017. Base: 1 min +.116/+.115; 5 min +.102/+.074; 10 min +.090/+.077; 20 min +.074/+.035.
- NOISE fresh every minute (5 seeds), harsh excess 2023-25 / 2025H1: 45/0 at 3 bp +.059/+.010, 6 bp +.043/-.019, 12 bp -.043/-.216. 60/0 at 3 bp +.081/+.072, 6 bp +.076/+.062, 12 bp +.041/+.008.
- NOISE that lasts (half-life 60 min), harsh excess 2023-25 / 2025H1: 45/0 at 3 bp +.064/+.014, 6 bp +.058/+.008, 12 bp +.026/-.047. 60/0 at 3 bp +.084/+.076, 6 bp +.079/+.070, 12 bp +.065/+.052.
- THRESHOLD WITH LIVE-LIKE ERROR, harsh excess 2020-22 / 2023-25 / 2025H1. One minute late + 1 bp: 45/0 +.091/+.059/-.005, 60/0 +.089/+.078/+.043, 75/0 +.083/+.077/+.073, 90/0 +.071/+.069/+.065. OKX-sized error (12 bp lasting, half-life 150 min, + 2 bp): 45/0 +.080/+.041/-.029, 60/0 +.087/+.072/+.058, 75/0 +.088/+.074/+.074, 90/0 +.075/+.071/+.085.
- REAL OKX PERPETUAL as anchor, frozen when gold is closed, 2025-04-12..06-30 (80 days, hold .027), excess OKX vs spot gold: 45/0 base +.063 vs +.069, harsh +.003 vs -.020; 60/0 base +.075 vs +.133, harsh +.026 vs +.089; 75/0 base +.069 vs +.115, harsh +.051 vs +.088. Only 12-42 round trips each. Paired difference: 45/0 t -0.2/+0.6, 60/0 t -2.2/-2.7, 75/0 t -1.6/-2.2.
- PAXG PERPETUAL as anchor, same 80 days: 45/0 base +.068, harsh +.014; 60/0 base +.087, harsh +.045. Drawdown -7 to -8 %.
- XAUT ALONE as anchor (Bitfinex XAUT/USDT, median of the last 5 prints), excess: 45/0 base +.029/+.076/+.048, harsh -.021/+.024/-.036; 60/0 base +.055/+.078/+.056, harsh +.019/+.046/+.029. Raw prints in 2020-22: -.207 %/day at 45/0 base.
- XAUT ALONE as anchor (OKX XAUT-USDT, 2024-07-09..2025-06-30), harsh excess against spot gold: 45/0 +.001 vs +.073, 60/0 +.044 vs +.104, 75/0 +.062 vs +.093.
- WEEKEND RULE, harsh excess 2023-25 / 2025H1. Frozen gold: 45/0 +.065/+.019, 60/0 +.084/+.081. Moved by XAUT, half weight: +.064/+.015, +.085/+.081. Full weight: +.057/+.008, +.078/+.074. No orders while gold is closed: +.046/-.010, +.063/+.048.
- SUNDAY REOPENING ERROR, rms bp, frozen vs token: Bitfinex XAUT/USDT 2023-25 25.1 vs 30.6 (132 weekends), 2025H1 36.6 vs 36.8; OKX XAUT 2025H1 36.6 vs 32.0 (26 weekends); OKX gold perpetual Apr-Jun 2025 44.5 vs 38.7 (11 weekends); PAXG itself 2023-25 25.1 vs 63.6.
- LIVE FEED TEST, Sunday 2026-12-27 17:49-18:11 UTC, gold closed, 88 rounds every 15 s, no errors. Swissquote: price and ts frozen at Fri 25 Dec 22:00:00 UTC (honest time), spread 1.4 bp, 126 ms. gold-api: frozen price but updatedAt always 10-18 s old. Yahoo GC=F: no 1-minute bars, last trade 24 Dec 18:44:57 UTC.
- LIVE FEED TEST, 24/7 sources: OKX swap ts 0.7 s old, spread 0.27 bp, range 3.3 bp. OKX XAUT ts 0.7 s, spread 0.28 bp. Binance XAUT and PAXG spread 0.03 bp, no time stamp. Kraken PAXG spread 0.03 bp, no time stamp. Coinbase PAXG spread 2.2 bp, last trade 78 s old (median).
- LEVELS against the Swissquote mid during the test: gold-api +1.6 bp, OKX swap +38.5, OKX index +37.2, Yahoo Feb future +41.5, OKX XAUT -18.8, Binance XAUT -19.0, Kraken XAUT -25.7, Binance PAXG -46.0, Kraken PAXG -51.1, Coinbase PAXG -51.1. Each source needs its own premium average.

### robustness
- No look-ahead: cutting the data at 2022-07-03 and 2024-11-06 gave identical positions for the XAUT anchor and the XAUT weekend rule. Shifting the anchor from 3 minutes early to 1 minute late changes the result smoothly (60/0 base, 2023-25: +.130, +.125, +.118, +.118, +.116).
- My setup reproduces the round 1 reference numbers exactly, base and harsh.
- The live module, run minute by minute on Apr-May 2025, matches the array version: median difference 0.005 bp, 99 % of minutes within 6 bp, maximum 24 bp.
- Broken feeds in the live module: Swissquote dead or stuck for a day -> it moves to OKX after 10 minutes with a median fair-value error of 12 bp; a price 1 % wrong for 1 hour -> caught, 79 minutes without orders; both dead 3 h -> orders cancelled after 60 minutes.
- Outages cost little. 24 h every two weeks, unnoticed: 60/0 harsh excess 2023-25 goes from +.084 to +.067; if noticed and orders cancelled, +.076. 2-6 h once a week: almost no change.
- The weekend result is flat over the whole weight range (0, .25, .5, .75, 1 of the XAUT move): 2023-25 base 45/0 between +.120 and +.126. So the choice does not depend on tuning.
- Clock of the HistData 2026 files, checked from time stamps only with the round 1 rule: 42 of 45 weekends end Fri 16:58-16:59 New York (the others are 2 early closes at 12:58 and Good Friday), 44 of 45 start Sun 18:00, and no sampled bar falls outside gold hours.
- HistData and OKX overlap in the sealed period: 309,247 of 309,249 HistData minutes are also in OKX (times only).

### dead
- gold-api.com: updatedAt is renewed every few seconds although the price has been frozen since Friday, so staleness cannot be seen.
- Yahoo GC=F: it is a future (+41 bp to spot today), it jumps when the contract rolls, and it is empty while closed. COMEX data on free pages is usually about 10 minutes late (from memory, not measured), and a 10-minute delay costs .06 %/day of 2023-25 excess at 45/0 even with exact spot gold.
- Another PAXG venue as anchor: at 221 T1 sales since 2024-07 the median richness was 37.0 bp on Binance and 36.8 bp on Kraken, so the whole token is rich, not Binance. Kraken as anchor gives 45/0 -.063 base / -.107 harsh and 60/0 +.018 / -.011.
- XAUT as the only anchor: weaker in every period, and it lost money in 2020-22 on raw prints.
- Averaging XAU and XAUT, or trading only when both agree: no consistent gain. 60/0 harsh 2023-25: +.076 and +.069 against +.084.
- Stopping orders while gold is closed: loses about 25 % of the 2023-25 excess at 60/0.
- Not reachable from here: Dukascopy (connection reset), Bybit (country block, 403), Pyth (401). Coinbase PAXG starts only 2025-05-08 and Kraken XAUT only in September 2025, so neither helps for development.

### facts
- OKX XAU-USDT-SWAP: first 1-minute candle 2025-04-09 10:01 UTC, 24/7, contract 0.001 oz, tick 0.1. It has no missing minutes because minutes without trades are filled with flat candles: judge activity by vol > 0.
- Binance XAUUSDT archive starts 2025-12-11 (from the task text). I did not open it.
- OKX documentation (help page 'Commodity Perpetuals'): trading is 24/7. When the traditional price stops updating, its weight in the index falls to zero over 5 minutes and other perpetuals (Binance, Hyperliquid, OKX itself) take over. The index is capped at +-10 % of the last traditional close.
- OKX index weights seen live on Sunday: Binance index 60 %, Hyperliquid oracle 30 %, OKX's own perpetual 10 %. The Hyperliquid value was frozen and the Binance one crept in tiny steps (about 0.01 bp per 20 s). So on weekends the exchanges mostly quote each other; they are not independent gold prices.
- Binance XAUUSDT weekend index: per secondary reports (I could not open the official notices) it was fixed at the last value until 2026-05-08 21:00 UTC, then a smoothed order-book price; session times changed again on 2026-09-15 21:00 UTC. Binance's own learn page still describes the older fixed mode.
- Reports conflict on whether Binance stopped weekend trading of commodity perpetuals from 2026-09-15 (24/5) or only changed pricing. The Binance index still moved this Sunday, which suggests its order book is live. Count weekend rows and volume before relying on it.
- OKX swap against spot gold, Apr-Jun 2025: premium minus its 1-day average had sd 12.4 bp; the two fair values differed with sd 12.5 bp (16.9 in April, 8.4 in June). It follows spot within the same or the next minute.
- Real XAUUSD: an unchanged 1-minute close for 5 minutes or more happened 9 times in 2023-01..2025-06 and 36 times in 2020-22.
- PAXG moves far more than gold on weekends: 72 bp rms in 2023-25 and 98 bp in 2025H1, against a gold gap of 25 and 37 bp.
- HistData 2026 is one free file per month. The November file stopped at 13 Nov and December was not offered today; later data may appear in January.

### trials
290

### doubts
- Swissquote was only seen while gold was closed. Its update rate, real delay and spread in open hours, at the Sunday open and around news, are unproven. Run the 22:50 UTC feed test, and ideally several weekdays, before trading. My 120 s and 10 bp limits are assumptions until then.
- The Swissquote address is an undocumented public feed. It can change or be blocked without notice, so the OKX fallback must run from day one.
- The fallback is clearly weaker: with the OKX perpetual alone the 60/0 excess fell from +.133 to +.075 (base) and from +.089 to +.026 (harsh). This rests on 80 days in the perpetual's first months; it may be better or worse in 2026.
- 2026 can differ in structure. With deep 24/7 gold perpetuals, weekend prices carry more information (correlation of the XAUT weekend move with the Sunday gap: .26 in 2020-22, .41 in 2023-25, .61 on OKX in 2025H1). Freezing Friday's price could then sell PAXG when gold is truly going to open higher. That is why the perpetual-on-weekends side run should be declared now.
- From 2026-11-14 to 12-26 only perpetuals are available, so those six weeks are a weaker test and should be reported separately.
- The preference for 60-75 bp comes from data everyone has already seen. 45/0 is better in 2020-22 base fills. The part that is mine is that wider thresholds tolerate anchor error better; the level itself needs the sealed test.
- Development gold is a BID price from one dealer; live I recommend the mid. The constant half spread is absorbed by the average, but sudden spread widening is not modelled.
- The OKX and Swissquote error models (sd 12 bp, 1 minute late) are guesses based on Apr-Jun 2025 and on how the feeds look. True errors around news are larger and come exactly when PAXG also moves.
- Disclosure: I did not open the sealed files' prices, but while testing sources I saw today's live quotes, Yahoo's 52-week high and low for gold, three Kraken XAUT trades from September 2025, and a few gold prices in search-result titles. None was used in any choice.
- Beyond the task text I stored HistData 2026 in my own SEALED_DO_NOT_OPEN folder; my scripts read only its time stamps and counts. I stopped the OKX XAUT download at 2024-07 because Bitfinex already covers 2020-25.
