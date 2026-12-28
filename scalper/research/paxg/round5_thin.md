### verdict
NOT PASSED. No thin venue gives a usable edge.

HTX's low PAXG price is not an opportunity. All 649 prints in 64 minutes of polling were bot prints within 5 bp of the middle of an empty 279 bp spread. None came within 20 bp of the bid or ask. PAXG withdrawals are switched off there, and the whole book holds about 4,800 USD of bids and 1,700 USD of asks. A private person could trade about 0 USD a day by resting orders.

Across the other venues I froze 2 main rules and 6 side rules (one side rule at two fee levels, so 9 lines) and looked once at 2026-07-02..12-26. Both main rules failed the careful version (15 % of printed volume, 1,000 USD):
- Indodax x20/y150: +.019 %/day over holding, t 1.56.
- Bitso x10/y150: +.027 %/day over holding, t 1.79.

One side rule, Indodax PAXG/IDR buy -50 bp / sell +75 bp, crosses the t > 2 line by the letter: +.048 %/day over holding, Newey-West t 2.26. I still count it as not passed:
- The plain t is only 1.62, and 9 looks need about t 2.8.
- Without its best 3 of 177 days it is +.018 (t 1.07).
- It is worth .48 USD a day on 1,000 USD and never more than about 1.2 USD a day at any account size.
- It probably needs an Indonesian residence permit.
### passed
False
### candidates
- NOT PASSED, closest thing found (side rule S1): Indodax PAXG/IDR, long or cash. Fair price = Binance PAXGUSDT 60 s old (119 s with candle timing) x USDTIDR (60 min median) x 24 h rolling median premium. Resting buy at fair -50 bp, resting sell at fair +75 bp. Fees: buy 12.2 bp, sell 33.2 bp (maker .10 % + exchange fee .0222 % + .21 % income tax on sells). DESIGN 2025-12-05..2026-06-30, 1,000 USD: central (60 % of volume) .237 %/day against .025 holding, extra +.212 (NW t 3.27), deepest fall -10.7 %, 2.95 round trips/day; careful (15 %) .125 %/day, extra +.100 (NW t 1.92), deepest fall -14.2 %. SINGLE LOOK 2026-07-02..12-26, 1,000 USD: central .029 %/day against -.050 holding, extra +.079 (NW t 2.34, plain 2.24), .79 USD/day, deepest fall -13.5 %, 1.56 trips/day; careful -.002 %/day, extra +.048 (NW t 2.26, plain 1.62), .48 USD/day, deepest fall -16.1 %, 1.50 trips/day. Capacity: careful extra is 1.12 USD/day at 5,000, 1.20 at 10,000 and 1.20 at 50,000; central 2.27 / 3.05 / 4.78 USD/day.
- NOT PASSED (main rule M2): Bitso PAXG/USD, buy -10 bp, sell +150 bp, Binance price 60 s old, fee .30 % each side (bitso.com/fees, lowest tier). In practice it holds PAXG and sells rare spikes. DESIGN 2025-07-02..2026-06-30, 1,000 USD: central extra +.060 %/day (plain t 3.9), careful +.045 (plain t 3.4). SINGLE LOOK, 1,000 USD: central +.033 (NW t 2.18), careful +.027 (NW t 1.79, plain 2.18), .27 USD/day. Buy prints more than 150 bp above fair came on only 7 days (Aug 12, 13, 22; Sep 2, 28, 29; Oct 3), none after Oct 3. At 10,000 USD the careful extra is .49 USD/day.
- NOT PASSED (main rule M1): Indodax buy -20 bp, sell +150 bp, same fees. DESIGN, 1,000 USD: central +.197 %/day (NW t 3.42), careful +.080 (NW t 2.93). SINGLE LOOK: central +.035 (NW t 1.37), careful +.019 (NW t 1.56), .19 USD/day.
### numbers
- Freeze: FREEZE_THIN.txt sha256 8157c3699d8076e59d236fb904a3b9d30528e7995757d73897153091884ea99f, written 2026-12-27 21:38:57 UTC before the look; look.py sha256 155f5cde2eab65944e718f60e9f5d63c90b27d11ef09560ba16fbfa988dbc385. All five hashes were checked again at the end and are unchanged.
- SINGLE LOOK, 1,000 USD, extra over holding %/day, central (60 %) | careful (15 %), NW t in brackets: M1 Indodax 20/150 +.035 (1.37) | +.019 (1.56). M2 Bitso 10/150 +.033 (2.18) | +.027 (1.79). S1 Indodax 50/75 +.079 (2.34) | +.048 (2.26). S2 Indodax 50/150 +.051 (1.79) | +.027 (1.92). S3 Bitso 30/150 +.033 (2.11) | +.010 (.42). S4 Bithumb 10/50 at 4 bp fee +.019 (.53) | -.016 (-.48). S4b Bithumb at 25 bp -.047 (-1.00) | -.052 (-1.36). S5 KuCoin 5/75 -.001 | -.000. S6 Crypto.com 10/150 .000 | .000.
- SINGLE LOOK, larger accounts, careful extra %/day (NW t) at 5,000 | 10,000 | 50,000 USD: S1 +.022 (1.44) | +.012 (1.35) | +.002 (1.34). M1 +.004 (1.61) | +.002 | +.000. M2 +.010 (1.35) | +.005 | +.001. S2 +.006 (2.02) | +.003 (2.02) | +.001 (2.02), which is .28 USD/day at any size.
- S1 by month in the look, careful, 1,000 USD, Jul..Dec: return +.7, +7.2, -1.9, -2.4, -4.4, +.5 % against holding -1.5, +7.9, -5.3, -6.2, -3.4, -.5 %. It holds PAXG 87 % of the time. End value 985 USD against 903 for holding. The hack-week exclusion fixed in advance gives +.049 (NW t 2.58).
- Attack on S1 after the look (careful, 1,000 USD): orders 2 / 300 / 600 s old +.051 / +.051 / +.046, so speed is not the problem. Without the best day +.037 (t 1.75); without the best 3 days +.018 (t 1.07). Without the currency help +.028 (t 1.38). At taker-level maker fee +.028 (t 1.34). Premium window 6 h +.037 (t 1.21), 7 d +.062 (t 1.87). Neighbours: 50/50 +.033 (.85), 75/75 +.075 (2.55), 50/100 +.043 (2.72), 30/75 +.020 (1.00), 30/50 +.011 (.33), 100/100 +.065 (1.39).
- HTX live, 1.07 h, 774 polls every 5 s next to Binance: spread 279 bp (278-283). Bid -331 bp and ask -62 bp against Binance. Best bid median 12.5 USD, best ask 100.7 USD. Nothing within 100 bp of the middle.
- HTX full book near 21:23 UTC: bids total 4,795 USD, of which 0 within 300 bp and 41 USD within 500 bp of the world price; asks total 1,742 USD, of which 566 USD within 100 bp of the world price.
- HTX prints: 649 of 649 within 5 bp of the middle, median 153 USD each, about half buys. This adds up to a claimed 2.3 M USD/day. No trade ids are missing, so nothing was hidden from the feed.
- HTX daily median gap to Binance: -4..+1 bp Dec 2-6, -25 Dec 7, -40 Dec 9, -256 Dec 11, -444 Dec 15 (worst), -314 Dec 17, -104 Dec 18, -83..-151 Dec 19-27, -196 live now.
- HTX upper-bound test (counts bot prints as fills): +-100 bp shows +.51 %/day (t 2.8), but those fills are bot prints around a middle that jumps when tiny quotes flicker. +-50 bp loses .74 %/day.
- Share of live prints strictly inside the spread (count / value): HTX 100/100 %, Bitrue 100/100, Poloniex 95/94, WhiteBIT 71/13, BingX 65/67, DigiFinex 39/27, LBank 36/24, Gate 29/2, MEXC 9/7. KuCoin, Bitget, Bitstamp, Crypto.com, Gemini, Bithumb and Korbit about 0. XT also shows 0, but its book mirrors Binance.
- Prints beyond +-20 bp of fair in the live hour: 0 USD on Gate, KuCoin, Bitget, MEXC, LBank, WhiteBIT, BingX, XT, DigiFinex, Bitstamp, Crypto.com, Gemini, Bithumb, Korbit and HTX. Only Poloniex shows any (bot prints).
- Live medians, spread bp | gap to Binance bp | USD bid/ask within 10, 50, 100 bp. Gate .6|1.0|32k/36k,137k/155k,168k/193k. KuCoin 3.6|2.0|2.2k/3.4k,55k/47k,63k/59k. Bitget 0|1.8|26k/30k,122k/160k,122k/241k. LBank 0|.6|108k/114k,115k/117k,236k/343k. BingX 5.1|0|10k/10k,218k/208k,415k/305k. WhiteBIT 9|0|9k/9k,211k/225k,425k/565k. Kraken 1.8|1.3|93k/116k,653k/799k,1.06M/1.13M.
- Live medians, continued. Bitstamp 3.9|1.4|57k/47k,142k/123k,143k/125k. Crypto.com 0|2.4|36k/34k,96k/181k,102k/198k. Gemini 71|30|0/0,53k/8,53k/8. Bitso 10.8|2.4|22k/10k,25k/10k,25k/10k. CEX.IO 28|2.3|0/0,372k/124k,372k/124k. BtcTurk 5.9|2.7|18k/114k,31k/121k,32k/121k. Bithumb 18.5|-12|0/0,2k/21k,2k/24k. Korbit 2.1|-16|6k/7k,60k/112k,60k/112k. Coinone 164|84|0,0,7k/1k. Bitkub 122|53|0,0,8k/1.4k.
- Live medians, continued. Indodax 31|-22|0/0,27k/53k,27k/53k. Foxbit 6-41|-11|250/7,16k/19k,838k/22k. Mercado 126|-29|0,0,1k/4.5k. MAX TWD 347|111|0. Poloniex 434|78|0.
- Monthly gap to Binance, median bp [5 %, 95 %] in the late period. Gate 0 [-3,3]. KuCoin 0 [-5,6]. Bitget 0 [-3,3] (archive ends Aug). Bitstamp -1..-11. Crypto.com -2..-10. Bitso -6..+3 [-27,35]. Bithumb -8..-99 (its won premium moves). Indodax Jul 12, Aug -17, Sep 45, Oct 40, Nov 11, Dec 4 [-113,212].
- Monthly gap, design period: Gate, KuCoin and Bitget within +-6 (Bitget 5 % low -36 in Dec 2025). Indodax Dec 33, Jan 30, Feb 8, Mar 33, Apr 7, May 11, Jun 33 [-63,189].
- Indodax real volume, mean USD/day: Jul-Sep 2025 15-20k, Oct 69k, Nov 29k, Dec 38k, Jan 84k, Feb 92k, Mar 77k, Apr 30k, May 26k, Jun 25k, Jul 11k, Aug 24k, Sep 17k, Oct 19k, Nov 15k, Dec 7.6k. No PAXG trade at all in the live hour, so the edge shrinks with the volume.
- Design grids, best 1,000 USD cell or share of cells with positive alpha: Gate 4 % positive, best alpha .029. Bitget 10 %, best .018. KuCoin 21 %, best 30/50 alpha .089 (t 2.05), which falls to .004 with orders 10 s old. Crypto.com 29 %, best extra +.025 (t 2.3), +.008 at 60 s. Bithumb 80 %, but dead at 300 s delay or 25 bp fee. Bitkub 39 %, best +.014 (t 1). Coinone 47 %. Bitso 62 %. Indodax 46 % in rupiah accounting over 1,000-10,000 USD.
- Look-ahead test: inputs of Indodax, Bithumb and KuCoin were cut at 2026-03-15. All 109,406 / 86,968 / 2,277,572 earlier quotes are identical (largest difference 0).
### dead
- HTX paxgusdt: no real trades at the edges, withdrawals closed, no design period (listed 2026-12-02). As a taker, buying at the ask and selling at the bid loses about 2.7 % plus .4 % fees. Buying at -62 bp and waiting for the gap to close is limited to 100 USD at the best ask (566 USD within 100 bp of the world price) that cannot be withdrawn.
- Poloniex paxg_usdt: 434 bp spread and bot prints of 20 USD or less with random sides, also at the ask. Same picture as HTX.
- Gate and Bitget: too close to Binance. At .10 % fee each side almost every resting-order cell loses.
- KuCoin: the design edge needs orders younger than about 10 s, came mainly from Aug 2025 - Jan 2026, and gave 0 in the look (about 1 round trip in 6 months).
- Crypto.com Exchange: .25 % maker fee against far prints that hardly exist; 0 round trips in the look.
- Bithumb: careful extra negative in the look even at the .04 % coupon fee.
- Bitstamp (.30/.40 % base fee, only 5 weeks of design data) and Gemini (.60/1.20 % fee against a 71 bp spread, about 5k USD/day): fees are larger than the spread or gaps.
- Too small to matter, USD/day: CEX.IO 26-309 (eight 5-day samples), Bitkub about 2,400 in the design and under 1,000 now, Coinone about 4,300 in the design and under 1,000 now (candle volume counted twice), Mercado about 60-120 live, MAX a few hundred, Backpack about 660. Upbit USDT and BTC pairs have 56 and 213 trade minutes since June 2026.
- Foxbit: 13 two-day samples from July 2025 to Oct 2026 show no trades. The first trades found are in Dec 2026 (about 5k USD/day), so it has no design data.
- Bitrue, BingX, WhiteBIT, DigiFinex, XT, CoinW, LBank and MEXC: books copy Binance (gap 0-1 bp), no print beyond 10 bp in the live hour, and part of the prints are inside the spread. No far prints means nothing to earn.
### facts
- WHY HTX is cheap (my reading): its public API shows PAXG (ERC20) deposit allowed, withdraw prohibited, rechecked 2026-12-27 22:03 UTC. Nobody can carry cheap PAXG out, so nothing pulls the price back. Any quoting market maker is gone: the gap opened on Dec 7 and broke open on Dec 11. 28 of 1,261 active HTX coins have deposits open and withdrawals closed. When withdrawals were switched off is not published anywhere I could reach. The first PAXG trade there was 2026-12-02 10:30 UTC.
- Closed withdrawals alone do not explain it: XAUT on HTX is also closed but trades with a gap of 0 bp and a 17 bp spread, while LDO, STRK and RENDER trade 360-600 bp low.
- HTX risk, sanctions: UK sanctions on Huobi Global S.A. 2026-05-26 (theblock.co 402591). EU transaction ban from 2026-08-23 (theblock.co/post/409668).
- HTX risk, access: Binance stopped transfers with HTX from 2026-08-23 (cointelegraph.com/news/binance-restrict-htx-10-crypto-platforms). FCA settlement 2026-10-29, UK clients got a 48 h window to leave (cryptoslate.com/htx-exits-uk-leaving-customers-to-request-a-48-hour-withdrawal-window). Accounts at other exchanges were frozen after receiving HTX money (chaincatcher.com/en/article/2283476). Earlier hack and 258 M USD outflow in Nov-Dec 2023 (Bloomberg 2023-12-10).
- KuCoin risk: EU transaction ban in force 2026-12-18; EU users must withdraw by 2027-01-07 (theblock.co 455938).
- MEXC risk: FinCEN order of 2026-11-06 names MEXC a primary money laundering concern (fincen.gov/system/files/2026-11/MEXC-Section-9714.pdf). Original effective date 2026-12-10; a January 9, 2027 date is reported second hand. Bitso closes accounts that touch MEXC money (descubre.vc, 2026-12-17).
- Bitget risk: hack 2026-09-24, about 351.6 M USD, withdrawals paused and then restored by early October (cryptobriefing.com/bitget-pauses-withdrawals-351-million-hack).
- Indodax risk: rupiah and coin deposits and withdrawals stopped 2026-10-29 after attacks and came back in steps from Nov 1-2 (cryptobriefing.com/indodax-suspends-deposits-withdrawals-cyberattack; ekonomi.republika.co.id 2026-11-02; teknologi.bisnis.com 2026-11-01). Trading in PAXG went on. Hack of about 22 M USD in Sept 2024. OJK summoned Indodax in Jan 2026 over missing client money.
- Indodax access: a third-party page says foreigners need passport plus residence permit KITAS/KITAP and a tax number (defillama.com/exchange/indodax/information). Indodax's own academy page speaks of the passport only.
- Indodax fees: API says maker .10 %, taker .20 %. Sell tax .21 % since 2025-08-01 (PMK 50/2025, KPMG taxnewsflash Nov 2025). Exchange fee .04 % halved to .02 % from 2026-03-01 (market.bisnis.com 2026-02-27), reported .00555 % from 2026-10-01 (coinedition.com).
- Mercado Bitcoin: incident 2026-11-02, deposits and withdrawals stopped, losses put at 38-49 M USD, withdrawals back for 188 coins only 45 days later (crowdfundinsider, siliconreport).
- Binance itself was hacked 2026-10-29 20:20 UTC for about 6.3 bn USD; withdrawals stopped, first coins back 2026-11-01 (techcrunch.com 2026-11-01, aljazeera 2026-11-01). Its PAXG price stayed within a few bp of Gate and KuCoin in those days, so it remained a valid reference.
- Korean venues: Bithumb fined 36.8 bn won with a 6-month partial suspension in March 2026, stayed by court 2026-05-01 (theblock.co 399706). Coinone fined 5.2 bn won on 2026-04-13 (theblock.co 397206). A Korean real-name bank account is needed; only about 90 foreign accounts are active (koreatimes.co.kr 2026-08-23).
- Other venues: Gemini closed its UK, EU and Australian accounts on 2026-04-06 (theblock.co 388664). LBank: disputed freeze of about 1 M USDT since 2026-09-19 (crypto.news). Poloniex: about 100 M USD hack Nov 2023 and OFAC settlement 7.6 M USD (blockworks). For Gate I found nothing newer than a 24 h withdrawal stop in Feb 2023 and its Hong Kong exit in 2024.
- Base fees used per side, maker: HTX .20 % (reviews 2026). Gate .10 % (its own pages Sept 2026; other sites say .20). KuCoin and Bitget .10 % (API). Bitso .30 % (bitso.com/fees). Crypto.com .25 % (official fee page). Bithumb .04 % with coupon / .25 % without (Korean press, undated for 2026). Bitkub .25 % (bitkub.com/en/fee/cryptocurrency). Coinone .20 % assumed.
- Lead for a forward test only, not evidence: Korbit (now Digital X) charges 0 % for one year from 2026-08-24 (news.mtn.co.kr). Its PAXG trades with a 2 bp spread, about 54 M USD/day at the pace of the live hour, all prints within about 10 bp of fair. This volume exists only since 2026-12-24, looks like somebody farming volume, and needs a Korean identity. Coinone also offers 0 % by voucher since 2026-08-26.
- Deposit and withdrawal of PAXG open per public API: Gate, KuCoin, Bitget, Bitstamp, WhiteBIT, LBank, Poloniex, Bithumb, Coinone, Korbit, XT, MAX, DigiFinex.
- Not reachable or refused, and not worked around: Mercado Bitcoin history (403), CoinEx, BitMart, NovaDAX, Hibt, ProBit, AscendEX, Tapbit, Tokocrypto and Binance TR.
### errors_found
- Indodax edge first overstated: valuing the rupiah account through the minute-by-minute USDTIDR price created false gains. Accounting in rupiah cut careful 5,000 USD results to near zero (for example 75/75 central from .122 to about .05 %/day alpha).
- Candle bias: the reference inside the same minute gave false fills. Fixed by taking the price from before the minute opened. Candle volume was counted for both low and high; now halved.
- Bitget file: the quantity column was quote volume, so the first tables were wrong by the price factor. Fixed.
- Statistic mismatch: the first freeze text promised a Newey-West t but the code printed a plain t. Corrected and hashed again before any late data was opened. Both are reported.
- Indodax exchange fee was .0444 % before 2026-03-01, not the .0222 % I used for the design. With the higher fee the design careful extra of 50/75 falls from .100 to .090 %/day; the look is not affected.
- My earlier note dated the HTX hack and 258 M USD outflow to Nov 2025. The correct date is Nov-Dec 2023.
- HTX candle wicks look like real far trades (915 lows and 763 highs beyond 60 bp since Dec 11), but they have the same print size as the bot and random price levels. A backtest on HTX candles would report a false profit.
- CEX.IO and Foxbit full downloads hung or returned nothing, so I stopped them and used samples. One helper that waited for them timed out, without effect on the results. The Crypto.com trade download was too slow; I used complete 1-minute candles instead.
- The live table shows wrong values for Upbit (empty asks) and Independent Reserve and none for Luno (no exchange rate); these rows are not used.
### trials
3700
### doubts
- Trials: about 3,700 simulation runs in all, covering about 650 different (venue, buy distance, sell distance) rules; 9 rule lines in the single look. With 9 lines a t of about 2.8 is needed, and S1 has 2.26.
- S1 meets the letter of the pass line I wrote before the look (careful, NW t > 2, 1,000 USD). I report passed = false because the freeze file calls it a side rule for information, counts 8 looks, and the two main rules failed. Someone who reads the line literally could call it a pass worth .48 USD a day.
- The NW t of S1 is larger than its plain t because daily extras reverse (lag-1 correlation -.30). If that reversal is only marking noise, 2.26 is too kind.
- Indodax, Bithumb, Coinone, Bitkub and Crypto.com were tested on 1-minute candles. Only the low and high are known, so the volume that really traded through my price is an assumption (half the minute, then 60 % or 15 %).
- Design data for Indodax start only 2025-12-05, because the USDTIDR rate on Binance begins 2025-11-29. Most of the design profit came from Dec 2025 - Mar 2026, when volume was 2-10 times today's.
- Rupiah cash and local tax: S1 holds rupiah about 13 % of the time, and the rupiah lost about 2.9 % against USDT in the look. Results are in rupiah against holding PAXG in rupiah.
- I could not find out on which day HTX closed PAXG withdrawals or whether it will reopen them. If it does, the gap should close within hours, but the money at stake is a few hundred USD.
- Bitstamp, Gemini, Korbit, MAX, Foxbit and HTX have too little data before July 2026 for a design, so they are described, not tested.
- The live check is one Sunday evening hour (20:59-22:03 UTC), which is quieter than a weekday. The pollers ran past the required 60 minutes and I stopped them after that.
- Some access rules and fees come from third-party pages (Indodax for foreigners, Coinone, Bithumb without coupon, CEX.IO .15-.25 %), not from official ones.
### code
Folder: /tmp/claude-0/s/079399616019/scratchpad/work/g6/thin

Frozen rules and look: FREEZE_THIN.txt, FREEZE_THIN.sha256, look.py (run: python3 look.py seal 2026-07-02 2026-12-27), look.txt (72 lines: 9 rule lines x 4 sizes x 2 volume shares), look_dev.txt (same for the design period), attack.py (attacks on S1 after the look).
Engine: lib.py (data and reference), sim.py (numba fills), lsim.py (venue-currency accounting), lgrid.py and grid.py (grids), lrob.py and rob.py (robustness), trunc.py (look-ahead test), gaps.py (monthly gaps), desc.py (far prints).
Downloads: dl.py, dl2.py, dl3.py into hist/<venue>_dev.parquet and hist/<venue>_seal.parquet.
Live: poll.py, poll2.py, polltr.py, polltr2.py into live/; live_s.py (book table), wash.py (prints inside the spread), flive.py (far prints live).
HTX: htx_ws.py, htx_a.py, htx_far.py, htx_sim.py, htx_1m.parquet, htx_bn.parquet, htx_tr.json.
Reference second data read only from /tmp/claude-0/s/079399616019/scratchpad/work/g6/liquid/dl/ref_dev.npz and ref_late.npz.
Outside this folder only the Python package websocket-client was installed. Folder size 198 MB; my pollers are stopped.

######## ATTACK
### survives
False
### verdict
No candidate survives (survives = false refers to the edge). The researcher's own verdict, NOT PASSED, holds up. I downloaded the data again and wrote my own simulator, and the single-look numbers came back almost exactly.

Closest candidate, Indodax PAXG/IDR (buy 50 bp below fair, sell 75 bp above fair), 1,000 USD, careful version (15 % of volume): I get +.048 %/day over holding, Newey-West t 2.26, plain t 1.62, +.47 USD a day. The report says +.048, 2.26, 1.62 and .48.

It is not a data trick. Candle times and volumes match the real trade tape, the reference price is lagged correctly, and the low and high prints are real sells and buys. It is still not usable, for five reasons:
1. The proof is too weak. Nine rule lines were looked at, so a two-sided p of about .024 becomes about .21. Without the best 3 of 177 days it is +.017 (NW t .94); without the best 5 it is +.002.
2. The design period is weaker than reported. With the fee that was really charged then, my engine gives +.059 %/day with t 1.0, not +.100 or +.090 with t 1.92. Price differences of 1-4 bp in the fair value change the design result by a third. Design and look pooled (384 days): +.054, NW t 1.64.
3. It needs perfect fills. Missing 30 % of the trading minutes at random gives a median of +.038 (NW t 1.71). Needing prints 5 bp beyond my price, because bots outbid by 1 rupiah, gives +.032 (NW t 1.62).
4. It did not make money by itself: -.002 %/day in the look, because PAXG fell. It only lost less than holding.
5. It is tiny and fading. It earns about 1.1 USD a day at most at any account size in the careful version. Volume fell from about 25,000 USD a day in August to 6,500 in December, and November-December gives +.010 %/day (t .3).

The second candidate, Bitso buy 10 / sell 150 bp, is also confirmed as failed: +.026 %/day, NW t 1.77. It sold on only 8 days, one of them for 17 cents, and none of real size after Oct 3. HTX is confirmed as a trap: withdrawals are closed, the book is empty, and all 100 of the latest prints sat in the middle of a spread of about 280 bp.
### numbers
- Raw data I downloaded myself: Indodax PAXGIDR 1-minute candles 2025-11-28..2026-12-27 (568,680 minutes, 57,363 with trades), Binance PAXGUSDT and USDTIDR 1-minute candles, and 27,000 Bitso trades from 2026-06-28. The researcher's Indodax file has no differing low, high or volume; I only have 25 newer minutes.
- SINGLE LOOK 2026-07-02..12-26, S1 Indodax 50/75, 1,000 USD, fees 12.2 / 33.2 bp, my engine. Central (60 % of volume): return +.027 %/day, holding -.050, extra +.077 (plain t 2.17, NW 2.30), .78 USD/day, deepest fall -13.7 %. Careful (15 %): return -.002, extra +.048 (plain 1.62, NW 2.26), .47 USD/day, deepest fall -16.3 %.
- S1 careful by size: 5,000 USD +.022 %/day (NW 1.39), 1.07 USD/day. 10,000 USD +.012 (1.33), 1.12 USD/day. 50,000 USD +.002 (1.32), 1.12 USD/day. This matches the report within .1 USD.
- Main rule M1 Indodax 20/150, 1,000 USD: central +.032 (NW 1.40), careful +.019 (NW 1.63), .18 USD/day. S2 50/150 careful +.025 (NW 1.94). Both fail, as reported.
- S1 extra by month, careful, 1,000 USD, Jul..Dec: +2.21, -.71, +3.31, +3.72, -1.08, +1.05 %. Jul-Aug +.025 %/day (NW .87), Sep-Oct +.117 (2.67), Nov-Dec +.010 (.33). Most of the profit is Sep-Oct.
- S1 without the best day +.037 (plain 1.33, NW 1.98); without the best 3 +.017 (.72 / .94); without the best 5 +.002 (.10 / .12). Best days: Sep 28 +2.03 %, Oct 22 +1.99, Dec 5 +1.46, Oct 30 +1.44. The top 10 days hold 54 % of all sales.
- In favour of S1, stated fairly: weekly t 2.26, two-week t 2.41, block bootstrap 95 % range about +.01 to +.09, and orders 7 min old still give +.051. The day-to-day reversal (lag-1 correlation -.30) raises the Newey-West t. The effect may be real, but nine looks weaken it to p about .21.
- S1 design 2025-12-05..2026-06-30, 1,000 USD: central +.181 %/day (NW 2.88). Careful +.068 (NW 1.15) at the fees used in the report and +.059 (NW 1.01) with the older, higher exchange fee. The report shows +.100 (NW 1.92) and +.090.
- Reason for the design gap: my fair price and theirs mostly differ by 1-4 bp, but on Feb 18 and Feb 22, 2026 this decided whether the account was in PAXG or cash. Those two days alone explain 5.5 percentage points. With 3 bp of random noise the design result runs from +.064 to +.102.
- Missing 30 % of trading minutes at random, 60 runs: look median +.038 (5-95 %: +.023..+.051), NW median 1.71, above 2 in 28 % of runs. Design median +.037, NW .61.
- Stricter fills in the look, careful, 1,000 USD: print must go 5 bp beyond my price +.032 (NW 1.62), 10 bp +.029 (1.53), 20 bp +.025 (1.10). At taker-level fees +.028 (1.35). No currency help +.026 (1.28). 5 % of volume +.026 (2.12).
- Pessimistic mix (7 min old quotes, 5 bp beyond, 10 % of volume, 30 % of minutes missed): 1,000 USD +.034 %/day = .33 USD/day; 5,000 USD +.011 = .57; 10,000 USD +.006 = .61. NW t 1.6-1.8.
- Where the money comes from: sells sit about 101 bp above Binance x rupiah rate, buys about 6 bp below, about 109 USD a day on each side. It sells local premium spikes (daily median gap up to +230 bp in October) and buys back near the world price. In December the largest daily median gap was +23 bp.
- Rule grid of 42 neighbours, careful, 1,000 USD: the mean in the look is +.037 %/day, but the rank correlation between design and look is .04. Which rule was best in the design says nothing about which was best later.
- Real Indodax tape (500 trades, 2026-12-19 08:22 to 12-27 19:31 UTC): candle low and high equal the tape in 100 % of 333 minutes, volume in 99.7 % (one minute is cut off at the start), no clock shift. Sells more than 50 bp below fair were 57 prints worth 6,864 USD, against 4,420 USD in the candle view, so the volume assumption is not too kind.
- On the same tape, buys more than 75 bp above fair were 5 prints worth 17 USD in 8.5 days. The rule could buy last week but could hardly sell. Median print 5.4 USD, total about 4,600 USD a day.
- Bots outbid each other: in 21-28 % of minutes the traded price moves by only 1 to 200 rupiah (under .03 bp) from the last one. A resting order at my price would often be jumped.
- Volume, USD/day by month (candles): Jul 10,600, Aug 25,300, Sep 17,600, Oct 20,100, Nov 14,700, Dec 6,500.
- Bitso M2 10/150, fee .30 % each side (confirmed by the Bitso API: lowest tier maker .300 %, taker .360 %), 1,000 USD: central +.033 %/day (NW 2.18), careful +.026 (NW 1.77), .24 USD/day. Without the best 3 days +.007. Sales on 8 days: Aug 12, 13, 22, Sep 2, 28, 29, Oct 3 and .17 USD on Dec 4. At 10,000 USD: .42 USD/day. S3 30/150 careful: +.011 (NW .48).
- HTX, my own check about 22:06 UTC: PAXG deposit allowed, withdrawal prohibited. Best bid 3500.03 (-335 bp) for 12 USD, best ask 3597.22 (-66 bp) for about 100 USD. Whole book 4,795 USD bids and 1,746 USD asks. All 100 latest prints at 3548.6-3548.8, exactly in the middle of the spread, on both sides.
- Korbit lead, my look about 22:10 UTC: 500 prints in 121 seconds worth about 3.7 M USD, a pace of roughly 2.6 bn USD/day, about 50 times the pace in the report. This is volume farming under a zero-fee offer, not a market to earn from.
### errors_found
- No error found that changes the verdict. The look numbers for S1, M1, S2, M2 and S3 are reproduced within about .001-.006 %/day.
- The design figure for S1 careful (+.100 %/day, NW 1.92) is overstated as evidence. An equally valid engine gives +.068 (1.15), or +.059 (1.01) with the fee charged then. The report mentions the fee but not that the result hangs on a few fills in February 2026.
- The stress tests in the report assume every possible fill happens. They miss missed minutes and bots outbidding by 1 rupiah. Either one takes the Newey-West t below 2.
- The report's t of 1.07 without the best 3 days is a Newey-West value. My values are NW .94 and plain .72, so it is slightly weaker.
- The report puts the edge over holding first. It should say as clearly that S1 lost .002 %/day in the look at 1,000 USD, .028 at 5,000 and .039 at 10,000.
- The Korbit volume of about 54 M USD/day is not stable. I saw a pace of about 2.6 bn USD/day, which makes farming even more likely.
- The Indodax exchange fee may be .0111 % on rupiah pairs since 2026-03-01 (one Indonesian blog citing an Indodax notice), not .0222 %. That would help by only .002 %/day.
- My own first run without currency help gave zero fills because of an empty first value in my script. I fixed it; the correct value is +.026 %/day.
### honest_expectation
Plan with 0. If the small Indodax effect is real and continues, the extra over simply holding PAXG would be about:
- 1,000 USD: .03-.05 %/day, .3-.5 USD a day.
- 5,000 USD: .01-.02 %/day, .6-1.1 USD a day.
- 10,000 USD: .006-.012 %/day, .6-1.1 USD a day.

More money does not help, because the market trades only about 6,500 USD a day now. The dream of .3 %/day is 6 to 50 times larger than this. November and December gave only +.010 %/day at 1,000 USD, so even the low end is not safe.

These figures are over holding, not profit. The account would still be about 86 % in PAXG and rises or falls with gold. In the look it lost .002 %/day at 1,000 USD and fell 16 % at its worst.

The main risk is the exchange. Indodax lost about 22 M USD in a hack in September 2024 and stopped all deposits and withdrawals on 2026-10-29. If the chance of losing the money there is 5 % a year (my assumption), that costs about .14 USD a day per 1,000 USD, a third of the hoped gain at 1,000 USD and more than the whole gain at 10,000. A person living outside Indonesia may not be able to open an account at all, and getting rupiah in and out costs extra.

For Bitso expect about 0: roughly .24 USD a day on 1,000 USD in the look, from a handful of spikes that stopped after Oct 3. For HTX expect a loss: the PAXG cannot be withdrawn.
### doubts
- I rebuilt Indodax and Bitso and rechecked HTX live. I did not rebuild the negative results for Gate, KuCoin, Bitget, Crypto.com, Bithumb, Coinone, Bitkub and Bitstamp; those rest on the researcher's work.
- The real Indodax tape reaches back only to 2026-12-19. For earlier months the split of volume between low and high is still an assumption, although last week it was too low rather than too high.
- S1 could still be a small real effect: the whole family of wide sell rules was positive in the look (mean +.037 %/day) and weekly and two-week t values are above 2. Only new data can decide that, and it would be worth less than about 1 USD a day.
- Whether a foreigner needs an Indonesian residence permit at Indodax is not settled. A third-party page says yes, other pages mention only a passport, and I found no official page.
- I found no official source for the full Indodax fee or for the cost of moving rupiah or PAXG in and out. The API confirms maker .10 %, taker .20 % and that deposits are open. The .21 % sales tax comes from Indonesian tax rule PMK 50/2025.
- Results are in rupiah. S1 holds about 14 % rupiah, and the rupiah fell about 2.9 % against USDT in the look according to the report. I did not recheck that number.
- I ran roughly 500 extra simulations after the look, most of them random stress runs, plus 42 neighbour rules. None was used to pick a new rule, and the better neighbours seen there are not evidence.
- The Korbit pace comes from only two minutes of trades.
### code
Folder: /tmp/claude-0/s/079399616019/scratchpad/work/g6/attack_thin

dl_a.py: my own download of Indodax PAXGIDR, Binance PAXGUSDT and USDTIDR 1-minute candles (ind.parquet, PAXGUSDT.parquet, USDTIDR.parquet).
dl_bitso.py: Bitso trades (bitso.parquet).
mysim.py: my own simulator for Indodax (fair price known 60 s before the minute opens, 60-minute median rupiah rate, 24 h median premium from closed candles only, fills only when a print goes strictly through my price).
s1.py: look and design numbers. s2.py: best days, bootstrap, fees, print must go further, premium window, older quotes. s3.py: noise, missed minutes, 42-rule grid, no currency help. s4.py: real tape against candles, profit source, prices after each trade. s5.py: pooled result, pessimistic mix, volume by month.
tape.py: checks candle times and volume against tr.json (500 real Indodax trades).
bitso.py: rebuild of the Bitso rules.
cmp.py: day-by-day comparison with the researcher's engine, used only to explain the design gap.

Run mysim-based scripts from inside that folder, for example: python3 s1.py
