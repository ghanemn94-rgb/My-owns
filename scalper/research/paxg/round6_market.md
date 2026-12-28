
### verdict
Kraken's rules allow the KE250 order, and nothing I found switches the careless-buyer sweeps off today. But the income is small, irregular and depends on Kraken leaving PAXG/ETH as it is.

WHAT WORKS:
- One post-only sell order can rest in PAXG/ETH and be re-priced every few seconds without hitting the rate limit.
- It pays the maker fee when a sweep hits it.
- Volume counts towards the fee tier at once.
- Kraken's trading rules call executed trades final. I found no case where Kraken cancelled a client's fill because the price was bad.

WHAT LIMITS IT:
1. Few events. PAXG/ETH had 47 orders above +250 bp in 21 bursts from July to 27 December 2026, only 4 bursts in the half-year before, and none from March to July 2026. PAXG/BTC has almost dried up: 2 such orders since July 2026.
2. Fees. At the lowest tier a fill at +250 bp keeps only about 46 bp after the three legs; at the 2,500 USD tier about 97 bp.
3. Rivals. In my 90-minute live sample another seller stood between +200 and +250 bp in 99 % of the rounds.
4. The same PAXG cannot back two sell orders in two pairs.
5. One Kraken decision could end it overnight. In November 2026 Kraken turned 176 thin pairs into 'synthetic' pairs without an order book. PAXG/ETH was not among them and is still a normal pair.

My rough upper bound for 1,000 USD in July-December 2026, taking all of the first order of every burst: about 1 USD a day (0.10 % a day) before missed fills. That is below the 0.3 % a day dream. It is arithmetic, not the project's simulation.

Kraken can undo fills: its general terms let it correct or cancel trades made 'in error'. I rate this as unlikely but not zero.

### mechanics
- ORDER LIMITS (live API, 27 Dec 2026). PAXG/ETH: minimum 0.0012 PAXG (about 4-5 USD) and 0.0002 ETH, price 6 decimals, volume 8 decimals, status online. PAXG/BTC: minimum 0.0012 PAXG, 6 decimals. PAXG/EUR and PAXG/USD: minimum 0.0012 PAXG, 2 decimals, minimum value 0.45 EUR / 0.50 USD. ETH/USD minimum 0.002 ETH. Kraken has no PAXG/USDT, PAXG/USDC or PAXG/GBP pair.
- POST-ONLY exists. A post-only order that would trade at once is rejected. AmendOrder also has a post_only flag that rejects an amendment that would cross the book.
- CHANGING THE PRICE: use AmendOrder. EditOrder is deprecated and will be switched off on 1 February 2027. An amendment keeps the order id and the fill history, but a new price goes to the back of the queue at that price.
- RATE LIMITS (per pair, shared by REST, WebSocket and FIX). An amendment costs 1 point, plus 3 if the last change was under 5 s ago, 2 if under 10 s, 1 if under 15 s. Starter account: 60 points, 1 point/s returned, so about one re-quote every 4 s without end. Normal verified account: 125 points, 2.34/s, so about every 1.7 s. Pro level: 180 points, 3.75/s. Re-quoting every 10 s is no problem on any level. Open orders per pair: 60 / 80 / 225.
- TWO SELL ORDERS ON THE SAME PAXG: not possible. A resting order puts its amount on hold; the second order gets 'EOrder:Insufficient funds'. The new order groups (17 December 2026) hold funds once, but only within one pair ('Cross-symbol groups are not supported'), and their child orders cannot be post-only. The balance must be split between PAXG/ETH and PAXG/BTC, or one pair chosen.
- PARTIAL FILLS: the rest of the order stays in the book with its place. The WebSocket 'executions' channel sends one 'trade' message per fill with the last and the cumulative quantity. The last fill can still say 'partially_filled', with a separate 'filled' message after it. REST shows it as vol_exec. The bot should hedge each partial fill as it arrives.
- FEES (Kraken Pro page read 27 December 2026, valid since 9 July 2026), maker/taker: 0 USD .40/.80 %; 2,500 .30/.60; 10,000 .22/.38; 25,000 .20/.35; 50,000 .15/.30; 100,000 .12/.25; 250,000 .10/.22; 500,000 .08/.20. This matches the table in the brief. Large balances held on Kraken can also reach a tier (from 20,000 USD: .22/.38).
- WHEN VOLUME COUNTS: at once. Kraken: 'New trades are added to your 30 day volume immediately, but trades older than 30 days are only removed every few hours'. PAXG/ETH, ETH/USD and PAXG/USD count; EUR/USD and stablecoin pairs do not. A 1,000 USD round trip makes about 3,000 USD of volume, so one trip lifts a new account to the 2,500 tier.
- WHAT A FILL AT +250 bp KEEPS after maker + taker + taker: 46 bp at .40/.80; 97 bp at .30/.60; 150 bp at .22/.38; 158 bp at .20/.35. At +200 bp the lowest tier loses 3 bp. At +300 bp it keeps 95 bp.
- PAXG HAS NO SPECIAL FEE. The full list of 634 discounted pairs built into the fee page contains XAUT/USD and XAUT/USDT but no PAXG pair. PAXG is also not in the maker-rebate list or the stablecoin/FX table.
- A RESTING ORDER HIT BY A SWEEP PAYS THE MAKER FEE. Kraken defines maker as an order that was not matched immediately when it was placed.
- MARKET PRICE PROTECTION (article updated 30 October 2026). Market orders are cancelled when the bid/ask spread is too wide: 10 % for PAXG/ETH and PAXG/BTC, 7.5 % for PAXG/EUR and PAXG/USD. Market BUY orders also have a '5% order spending limit': what does not fit is cancelled. The opt-out flag has been ignored since 18 September 2025.
- FAT-FINGER WARNING (article updated 15 December 2026): only in the Kraken Pro web and mobile app for spot, not in the API. At 3 % or more average slippage the user must type CONFIRM. Kraken's sliced market orders (split when an order would move the price more than 3 %) apply so far only to US margin pairs.
- DO THESE PROTECTIONS END THE SWEEPS? Not so far. All 43 PAXG/ETH orders above 50 USD that passed +250 bp since July 2026 averaged under 3 % slippage (highest 2.83 %), so neither limit would have stopped them.
- HINT THAT THE 5 % LIMIT ALREADY WORKS: before 8 May 2026, 29 of 61 orders that climbed more than 2.5 % went beyond 5.05 %; since then 0 of 26 (highest 5.02 %). I chose that date after seeing the data and some orders come from the same person, so this is a hint, not proof. If true, orders placed far above about +500 bp no longer fill.
- WHO BUYS IN PAXG/ETH (July 2024 - 27 December 2026). Above 100 bp and 50 USD: 1,193 orders, 13.3 million USD, 766 bursts; size median 1,517 USD, upper quarter from 10,241, largest 161,842. Above 250 bp: 161 orders, 4.05 million USD, 74 bursts, median 10,187 USD; the 10 largest bursts are 41 % of the dollars. 96 were market orders and 65 limit orders.
- THEY LOOK LIKE PEOPLE CONVERTING ETH INTO PAXG: round sizes (26, 21, 17, 10, 7, 5 PAXG; 40, 15, 1 ETH), often repeated within minutes. Examples: 16 September 2026 11 orders in 4 minutes (about 153,000 USD); 4 December 2026 10 orders in 8 minutes (about 165,000 USD); 5 November 2026 about 11 orders of exactly 1 ETH in 68 minutes. ETH had fallen a median 1.5 % in the 24 h before a burst (35 % came after a fall above 3 %; 16 % of all hours do).
- WHEN: weekdays far more than weekends (bursts above 250 bp Monday-Sunday 12, 16, 11, 13, 15, 3, 7). Spread over all hours, slightly more at 12-16 UTC.
- FADING OR GROWING? PAXG/ETH above 250 bp by half-year, orders/bursts/USD above the line: 2024H2 8/7/97,000; 2025H1 24/17/187,000; 2025H2 104/28/898,000; 2026H1 7/4/182,000; 2026H2 47/21/378,000. That is bursty with no clear trend; none since 4 December. The smaller sweeps faded: orders above 100 bp fell from 782 (2025H1) and 760 (2025H2) to 96 and 78 in 2026.
- PAXG/BTC (corrected, full period): above 250 bp 105 orders, 9.03 million USD, 34 bursts, largest 848,065 USD (2 February 2026, up to +2,127 bp). By half-year, orders above 50 USD: 19, 11, 68, 5, 2. Since June 2026 only 2, worth 29,570 USD above the line.
- DOES ENOUGH REACH OUR ORDER? In PAXG/ETH a first sweep in 2026H2 had to eat a median 6,803 USD (9 of 10 under 16,931) before +250 bp. Once over the line, at least 1,000 USD was left in 83 % of orders and at least 5,000 USD in 51 %. In PAXG/BTC the sweep first had to eat 37,000-380,000 USD depending on the half-year.
- ARE THE BUYERS INFORMED? Normally no: PAXG on Binance moved between -0.4 and +5 bp in the next 1-10 minutes after PAXG/ETH sweeps. The exceptions are 10 and 17 October 2025, when Kraken's own PAXG was dear: PAXG on Binance rose 188 bp in the next 10 minutes and such fills lose. The bot should stop quoting when Kraken's PAXG/USD is far above Binance.
- COUNTRIES (Kraken page updated 1 December 2026). Not served: Afghanistan, Belarus, Crimea/Donetsk/Luhansk, Cuba, DR Congo, Iran, Iraq, Japan, Libya, North Korea, Russia, Sudan, South Sudan, Syria. In the US, not New York. Residents of Canada cannot deposit, hold or trade PAXG. Kraken says it serves other countries unless they are listed as prohibited. I did not guess the owner's country; he must check his own at sign-up.
- COSTS OUTSIDE TRADING. PAXG withdrawal 0.00017 PAXG (support page) or 0.00021 (fee page), about 0.6-0.8 USD, plus the Paxos on-chain fee of 0.02 %; Ethereum network only. PAXG deposit free, minimum 0.00044 PAXG. A small server costs about 4-6 USD a month (DigitalOcean, Hetzner, AWS Lightsail), i.e. 0.13-0.20 USD a day, which is a real share of about 1 USD a day.

### live_book
- SAMPLE: 302 good rounds, one every 18 s, 22:22:17-23:52:35 UTC on Sunday 27 December 2026 (90.3 minutes), plus a full WebSocket recording with 405,812 messages. One reconnect at 23:48, longest gap 5.6 s. Offsets are against Binance PAXGUSDT / ETHUSDT (or BTCUSDT, EURUSDT).
- PAXG/ETH: median best bid -60 bp, best ask +36 bp, spread 93 bp (10-90 % range 80-140). Offered up to +100 bp 6,810 USD, +200 bp 6,930, +250 bp 11,699 (lowest 2,957, highest 19,560), +300 bp 19,645, +400 bp 30,324. Bids within 250 bp: 19,421 USD.
- IN FRONT OF OUR ORDER at +250 bp in PAXG/ETH: median 11,699 USD (10-90 % range 8,618-12,328). A buyer must spend that much before our first ounce sells.
- WHO SITS IN THE 100-400 bp BAND OF PAXG/ETH: usually 6 orders above 300 USD, together about 23,300 USD. Typical: 0.5 PAXG at about +223; a changing 0.4-0.95 PAXG order at about +236, sometimes +314; two orders of 2.0 PAXG at about +295 and +315; 0.95 PAXG at about +373; further up 4.485 and 3.0 PAXG at about +400-450. In 99 % of rounds a rival of at least 300 USD stood between +200 and +250 bp.
- HOW THEY MOVE: these look like bots with the same idea. The 0.5 PAXG order was moved about every 128 s in steps of about 20 bp, the 0.95 order about every 151 s, the 2.0 orders about every 347 s. Their distance to fair wanders by 10-20 bp, so they follow the price loosely.
- HOW FAST THEY UNDERCUT: 97 times in 90 minutes a new order appeared 1-10 price steps (almost always one step of 0.000001 ETH) below a resting order of 0.4 PAXG or more. Median delay 95 s, 11 times within 2 s, 17 times within 10 s. Most of the small ones are 0.09-0.17 PAXG. After the 0.5 PAXG order moved, the changing order stood just below it in 10 of 33 cases, after a median 1.2 s. An order of ours just above them would be stepped under, but only by small sizes so far.
- PAXG/BTC: median spread 27 bp, best ask -1 bp; 128,609 USD offered up to +100 bp and 142,044 up to +250 bp, so a sweep must be about 12 times bigger than in PAXG/ETH to reach us. About 12 orders above 300 USD stand in the 100-400 bp band. One 0.4 PAXG order near +299 bp was re-quoted about every 1.5 s (1,302 moves); others stand near +395 bp.
- PAXG/EUR: spread 3.5 bp, 309,793 USD offered up to +250 bp. PAXG/USD: spread 1.4 bp, about 498,000 USD offered up to +25 bp and 1.14 million up to +100 bp. Neither is suitable for the far order.
- COST TO BUY PAXG BACK IN PAXG/USD with a market order, before fees, median above the best ask / above the middle price: 1,000 USD 0.2 / 0.9 bp; 5,000 USD 0.5 / 1.3 bp; 10,000 USD 0.9 / 1.8 bp (9 of 10 times under 2.4 bp above the middle). The book was never too thin. Kraken's PAXG/USD was about 5 bp below Binance's USDT price, because USDT traded at about 0.9993 USD.
- COST TO SELL THE ETH: ETH/USD spread 0.06 bp. Selling 1,000 / 5,000 / 10,000 USD cost a median 0.03 / 0.03 / 0.13 bp and at worst 1.4 bp (8 polls). Selling BTC cost about 0.01 bp, at worst 2.7 bp. For these sizes the hedge cost is the fee, not the book.
- TRADES IN THE 90 MINUTES: PAXG/ETH had one print, a buy of 8 USD at -16 bp. PAXG/BTC had 22 prints (2,841 USD), PAXG/EUR 42 (9,417 USD), PAXG/USD 170 (43,047 USD). No sweep happened, so I saw how rivals stand, not how they behave during or after a sweep.

### risks
- BIGGEST RISK, PAIR TURNED SYNTHETIC OR REMOVED. Kraken moved 176 thin pairs to synthetic pairs on 9 November 2026 (cancel-only from 6 November). Synthetic pairs have no order book, limit orders do not rest and only the taker fee applies, so the rule would stop the same day. Kraken also delisted 43 thin pairs, many against ETH. PAXG/ETH had one 8 USD trade in my 90 minutes, so it is the kind of pair that is at risk. The bot must check the pair status daily.
- CAN KRAKEN UNDO A FILL? In writing, yes: the Global Terms (2 December 2026) and the EEA terms (16 December 2026) let Kraken correct the price or cancel a transaction made in error, and the EEA terms also allow unwinding for suspected market abuse. The trading rules on the other hand say 'All executed trades are final and binding'.
- HAS KRAKEN DONE IT? I found no case of a client fill cancelled for a bad price. On 20-21 November 2026 BTC/CAD fell to C$24,250 and Kraken said executed trades stand. In the ETH crash of February 2021 trades stood and Kraken paid compensation itself. In September 2019 an order was matched on the wrong side of the book because of Kraken's own bug; its CEO said lucky traders keep their 8,000 and 12,000 USD trades. These were mostly public events, so a quiet correction of one client's trade might never be reported.
- PROTECTION COULD GET STRICTER. If Kraken lowers the 5 % limit to about 2-3 %, applies the 3 % warning to more order types, or extends sliced market orders from US margin pairs to all spot pairs, most sweeps would stop below or near +250 bp.
- FEW EVENTS, FEW PEOPLE. In 2026H2 the three largest bursts made 56 % of the dollars above +250 bp; in 2026H1 98 %. The longest wait between days with a sweep was 78 days in 2024H2, and nothing passed +250 bp from March to July 2026. Months without income are normal.
- COMPETITION. Rivals stand at +200-250 and +295-315 bp and react within seconds to minutes. If bigger orders move to +200-240 bp, our share falls or we must quote lower, where the lowest fee tier earns nothing (+200 bp loses 3 bp).
- WRONG-SIDE FILLS. When Kraken's own PAXG is dear (10 and 17 October 2025), buyers above our price are bots that are right, and the PAXG has to be bought back dearer. A stop rule on Kraken's own PAXG/USD price is needed.
- HEDGE GAP. Between our fill and the ETH sale plus PAXG purchase we hold ETH. If the bot, server or Kraken fails in those seconds, we carry ETH price risk instead of gold.
- CUSTODY. All PAXG must stay on Kraken. Kraken's terms offer no deposit insurance, and its Proof of Reserves covers only BTC, ETH, SOL, USDC, USDT and XRP, not PAXG. At a possible gain near 0.1 % a day at best, this risk to the whole balance matters.
- API CHANGE. A bot written with EditOrder stops working on 1 February 2027; it must use AmendOrder.
- RULES OF CONDUCT. Kraken forbids spoofing, layering and wash trading. One real order that is meant to be filled is fine; many orders placed and pulled to steer others are not.

### errors_found
- MY OWN BUG, FOUND AND FIXED: my first loader for the BTC minute prices of July 2024-June 2025 read the wrong columns (the automatic column names start at 0 here). All PAXG/BTC premiums of that year came out near -9,999 bp and it looked as if there had been no sweeps. After the fix that year has 30 orders above +250 bp and 50 USD (19 in 2024H2, 11 in 2025H1). PAXG/ETH used other price files and was not affected.
- MY OWN BUG, FOUND AND FIXED: 4 PAXG/BTC orders in the first seconds of a month had no fair price and were wrongly counted as sweeps in the monthly tables. They are removed. PAXG/ETH had none.
- CHECK OF THE FAIR PRICE: if I use the least favourable Binance fair price within one minute before or after, 141 of the 161 PAXG/ETH sweeps still pass +250 bp (42 of 43 since July 2026), and 80 of the 105 in PAXG/BTC. The counts are not made by stale prices.
- CHECK OF THE DATA: the newly downloaded PAXG/ETH trades give the same number of buy orders (33,242) as the round-5 files.
- KRAKEN'S OWN PAGES DISAGREE on the PAXG withdrawal fee: 0.00017 PAXG on the support page, 0.00021 on the fee page. The app shows the valid one.
- THE API NO LONGER GIVES FEES: the fee lists in the public pair data are now empty. The bot must read its real fee from the private TradeVolume call.

### doubts
- The live sample is one Sunday evening of 90 minutes without a single sweep. Weekday books can be thicker, and I cannot say how rivals act right after a sweep.
- The start date of the 5 % spending limit is unknown. The web archive is blocked here and I did not work around it. The data suggest between May and August 2026, which I read off after seeing the numbers.
- The notice about the 176 synthetic pairs is now offline (404). I know its text only from the search index. I found no public list of the next pairs and no statement about PAXG/ETH.
- 'No case found' of a cancelled client fill is not proof that there was none. I searched news, Kraken's pages and a few complaints only.
- The trade data do not show who is behind an order. 'People converting ETH' is my reading of round sizes and repeats.
- The upper bound of about 1 USD a day for 1,000 USD uses 18,696 USD of first-of-burst volume above the line in 180 days times 97 bp. It assumes we get everything, always at the 2,500 USD tier. With the brief's 60 % or 15 % share it is about 0.6 or 0.15 USD a day. Repeat orders in a burst could add to it. The project's simulation decides, not this.
- The share of a sweep that would have reached us assumes that other sellers would not have reacted to our order. With rivals stepping one price step below, the real share can be lower.
- Rate limits, order holds and partial-fill messages come from Kraken's documents. I had no account and tested no order.
- Whether Kraken accepts the owner, and with which limits, depends on his country, which I did not guess.

### sources
- https://support.kraken.com/articles/201648183 (Market Price Protection, updated 30 October 2026)
- https://support.kraken.com/articles/360036553832 (fat-finger warning, updated 15 December 2026)
- https://support.kraken.com/articles/sliced-market-orders-explained
- https://support.kraken.com/articles/synthetic-pairs
- https://support.kraken.com/articles/native-pairs-moving-to-sythetic-pairs (now 404; text known from the search index only)
- https://support.kraken.com/articles/202966886 (30-day volume, updated 14 December 2026)
- https://support.kraken.com/articles/cross-platform-fee-tier-changes
- https://support.kraken.com/articles/pairs-eligible-for-maker-fee-rebates
- https://support.kraken.com/articles/360001389303 (order minimums)
- https://support.kraken.com/articles/360000767986 (withdrawal fees)
- https://support.kraken.com/articles/where-is-kraken-licensed-or-regulated (updated 1 December 2026)
- https://support.kraken.com/articles/support-for-43-existing-trading-pairs
- https://docs.kraken.com/exchange/guides/general/amends.md
- https://docs.kraken.com/exchange/guides/general/ratelimits.md
- https://docs.kraken.com/exchange/guides/general/group-orders.md
- https://docs.kraken.com/exchange/guides/general/errors.md
- https://docs.kraken.com/exchange/changelog
- https://www.kraken.com/pro/fees (read 27 December 2026)
- https://www.kraken.com/legal/exchangetradingrules
- https://www.kraken.com/legal/global-terms
- https://www.kraken.com/legal/eea-terms
- https://www.kraken.com/proof-of-reserves
- https://assets.kraken.com/marketing/legal/market-rulebook-1.pdf
- https://blog.kraken.com/news/kraken-reacts-to-market-selloff
- https://www.theblock.co/news/markets/2021-03-03-kraken-eth-flash-crash-refunds-96967
- https://dailyhodl.com/2019/09/16/bitcoin-jumps-to-12000-on-kraken-due-to-matching-bug
- https://thenextweb.com/news/kraken-bug-apparently-let-users-buy-bitcoin-for-8000-and-instantly-sell-it-for-12000
- financefeeds.com and financemagnates.com (BTC/CAD crash of 20-21 November 2026)
- https://www.digitalocean.com/pricing/droplets, https://www.hetzner.com/cloud, https://aws.amazon.com/lightsail/pricing
- Live data: https://api.kraken.com (AssetPairs, Depth, Ticker), wss://ws.kraken.com/v2, data-api.binance.vision; history: data.binance.vision and the project's kraken_known files (PAXG only from 1 July 2024; the sealed folder was not opened)

### code
All scripts are in /tmp/claude-0/s/079399616019/scratchpad/work/g7/market/ (run from that folder with python3). My two recorders were stopped at about 23:53 UTC; no files of others were changed.
- rest.py, ws.py: live recorders -> live/rest.jsonl and live/ws_1798410137.jsonl.gz
- livefinal.py, lrest.py: spreads, USD in front of +250 bp, cost to buy PAXG
- levels.py 'PAXG/ETH' 100 450 0.3, fast.py, penny.py 'PAXG/ETH', levels_lib.py: rival orders, how they move and undercut
- trades_live.py, ethsell.py: live trades; cost to sell ETH or BTC
- bdl.py (fixed): BTC minute prices 2024-07..2025-06
- sweeps.py PAXGETH|PAXGXBT 2024-07 2026-12 new -> sw_*_new.parquet, one row per taker buy order. Drop rows whose 'top' or 'usd' is not finite after a rebuild.
- who.py, stream.py, below.py, flow.py, more.py, riv.py: buyers, half-year stream, USD below the line, later price move, bursts, rivals hit
- attack.py: recount with the least favourable fair price within +-60 s

Main formula: premium in bp = (PAXGETH price / (Binance PAXGUSDT / Binance ETHUSDT) - 1) * 10000, Binance prices taken 1 s before the trade.
Left after fees for a fill at +250 bp = 1.025 * (1 - maker) * (1 - taker)^2 - 1.
