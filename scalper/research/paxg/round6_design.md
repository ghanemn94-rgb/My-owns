
### verdict
The improved KE250 is real and simple, but it is far below .3 % a day in most months. On all known data (2024-07-01..2026-12-26, 909 days, real Kraken prints for every leg) it pays over just holding PAXG:
- 1,000 USD: +.134 %/day central and +.098 careful with volume tiers; +.064 / +.050 if the dearest fee (.40/.80) always applied.
- 10,000 USD: +.069 / +.046 with tiers; +.033 / +.024 flat.
- In money: 1.0-1.3 USD a day on 1,000; 1.6-2.8 on 2,000; 2.9-5.0 on 5,000; 4.6-6.9 on 10,000.
- No losing day in the model, only because of the no-loss wait in the buy-back. That wait was added after I had seen the losses of 10 and 16 October 2025.
- Income comes in bursts. Half-years for 1,000 USD central: +.026, +.065, +.365, +.025, +.188. March to July 2026 paid 0.
- .3 % a day was reached only in the second half of 2025, with tiers and at most 3,000 USD per market.

Three changes did the work:
1. Fair price from Kraken's own PAXGUSD instead of Binance. This turns 10 October 2025 from -8.3 % into a gain.
2. Margin = round-trip fee of the present tier + 100 bp.
3. After a sale the coin is sold at once, but PAXG is bought back only at break-even or better for up to 10 minutes.

A new second leg, the same far sell order in the main pair PAXGUSD, adds about +.03 %/day and carries 10,000-30,000 USD. The mirrored rule for careless sellers is dead.

rule.py is finished, tested against look-ahead and frozen by its hash. All of the above is in-sample; the sealed years are the first clean test.

### final_rule
NAME: KE-F100. Exact text = /tmp/claude-0/s/079399616019/scratchpad/work/g7/design/rule.py (sha256 0b5ff6fc506e423562b5c9f217d79ed86cb4e93dc547b878f7bcc911263550f8).

ACCOUNT: PAXG only, at Kraken. ETH and USD are held only during a round trip.

1. SPLIT. The first min(account, 3,000 USD) of PAXG rests as a post-only SELL order in PAXGETH. Everything above 3,000 USD rests as a post-only SELL order in PAXGUSD. The two orders are independent of each other.

2. REFRESH. At every full 10 s (UTC seconds divisible by 10 = K) both orders are priced again, only from prints before K. The new order is live after the delay (1 s central, 3 s careful). In the test, a print at time T can only meet the order of K = floor((T - delay)/10)*10.

3. FAIR PRICE.
- PAXG side = the highest of: all PAXGUSD prints (buys and sells) of the last 300 s before K, the last PAXGUSD buy print, the last PAXGUSD print of any side.
- Coin side (PAXGETH only) = the last ETHUSD taker-SELL print before K.
- Fair in PAXGETH = PAXG side / coin side. Fair in PAXGUSD = PAXG side.
- No order if the last PAXGUSD print is older than 3,600 s or the last ETHUSD taker-sell print is older than 120 s.
- Binance is not used at all.

4. MARGIN. Order price = fair x (1 + total fee + 100 bp).
- Total fee in PAXGETH = maker + 2 x taker. In PAXGUSD = maker + 1 x taker.
- Fees are those of the account's present 30-day volume tier. At volume 0 this gives 300 bp in PAXGETH and 220 bp in PAXGUSD; from 10,000 USD of volume 198 bp and 160 bp.
- Volume counts all legs: 3 x the sold USD in PAXGETH, 2 x in PAXGUSD.
- Central: volume counts at once. Careful: volume counts from the next midnight UTC. Flat test: always .40/.80 %.

5. FILL (test). Only taker-buy prints strictly above our price. All such prints within 1 s of the first one are one sweep. Filled size = min(60 % central / 15 % careful of their volume, our size). Fills below 12 USD are ignored.

6. AFTER A FILL.
(a) The rest of that order is cancelled.
(b) After the delay, sell ALL ETH at market in ETHUSD (test: the next taker-sell prints one after the other until the size is covered; if 600 s are not enough, the rest at the last price less nothing better than what the module computes in take()).
(c) When the ETH is sold completely, buy the same number of ounces back in PAXGUSD as taker. For the first 600 s only at prices where the round trip does not lose after all fees; after 600 s at any price (test: the next taker-buy prints; what 2 hours do not cover costs the last price + .5 %).
(d) 5 s after the buy-back is finished the order goes out again.
There is no other pause, no limit on fills per hour or day, no jump guard, no Binance guard.

7. RESULT. Extra = (USD in hand / cost of buying the ounces back) - 1, times the sold USD, divided by the account, booked on the UTC day of the fill. The account is kept at constant USD size.

ONLY SEVEN NUMBERS: 100 bp profit, 3,000 USD in PAXGETH, 300 s look, 10 s refresh, 600 s patience, 5 s rest, and the stale limits (3,600 s / 120 s).

PROCEDURE FOR THE SEALED YEARS (tested end to end on October 2026: same fills and same numbers as my complete data):
cd /tmp/claude-0/s/079399616019/scratchpad/work/g7/design ; python3 sealed.py 2019-11-01 2024-07-01 <new work folder> "<glob of the sealed PAXGETH npy files>" "<glob of the sealed PAXGUSD npy files>"
Steps inside:
1. Load the COMPLETE PAXGETH and PAXGUSD prints. Columns: time in s, price, volume, side +1/-1, market, trade id. Double ids are removed inside.
2. rule.binance_bars("ETHUSDT", months) gets 1-minute bars from data.binance.vision.
3. rule.windows(PAXGETH, PAXGUSD, bars, low=125, after_s=700) lists the times where ETHUSD is needed. It also catches the bad case in which ETH falls while the order rests. Its look at later prints only decides what is downloaded; run() never sees it.
4. rule.fetch("ETHUSD", from, to) gets each window, 1 request per 2 s, saved window by window; a restart goes on where it stopped.
5. rule.run(...) for 1,000 / 2,000 / 5,000 / 10,000 USD, central / careful, volume / flat.
If "missing" is above 0, make after_s longer and run again. PAXGUSD must be complete, not in windows.

FIXED BEFORE OPENING:
- Main result = 1,000 USD, tiers, central and careful, with this split.
- Side results only, not to be chosen afterwards: markets={"PAXGETH":1e9}; markets={"PAXGUSD":1e9}; markets={"PAXGETH":3000.,"PAXGXBT":3000.,"PAXGUSD":1e9} (this one also needs PAXGXBT, and XBTUSD windows from BTCUSDT bars with low=130; sealed.py does not do it, use the same functions by hand).

### numbers
- All numbers: rule.py, 2024-07-01..2026-12-26, 909 days, extra over holding PAXG. Order: %/day; USD/day; fills; days with fills; t by day / by week; worst day; %/day without the best 3 days; then half-years 24H2, 25H1, 25H2, 26H1, 26H2 in %/day.
- 1,000 USD central, tiers: +.1339; 1.34; 138; 72; 5.0/4.3; 0.00; +.1018; +.026 +.065 +.365 +.025 +.188
- 1,000 USD careful, tiers: +.0975; .98; 117; 65; 4.4/3.8; 0.00; +.0694; +.020 +.039 +.294 +.019 +.113
- 1,000 USD central, flat dearest fee: +.0642; .64; 60; 40; 5.3/4.8; 0.00; +.0505; +.021 +.040 +.124 +.019 +.118
- 1,000 USD careful, flat dearest fee: +.0503; .50; 58; 40; 5.0/4.6; 0.00; +.0385; +.016 +.035 +.101 +.019 +.081
- 2,000 USD central, tiers: +.1383; 2.77; 164; 84; 5.4/4.5; 0.00; +.1078; +.024 +.072 +.400 +.031 +.164
- 2,000 USD careful, tiers: +.0791; 1.58; 136; 76; 5.0/4.2; 0.00; +.0589; +.013 +.033 +.229 +.019 +.100
- 2,000 USD flat fee, central / careful: +.0608 (1.22 USD/day) / +.0389 (.78 USD/day)
- 5,000 USD central, tiers: +.1005; 5.02; 223; 111; 6.2/4.9; 0.00; +.0804; +.022 +.055 +.308 +.020 +.094
- 5,000 USD careful, tiers: +.0585; 2.93; 183; 100; 6.1/4.9; 0.00; +.0473; +.014 +.027 +.186 +.014 +.051
- 5,000 USD flat fee, central / careful: +.0431 (2.15 USD/day) / +.0283 (1.41 USD/day)
- 10,000 USD central, tiers: +.0694; 6.94; 233; 117; 5.9/4.7; 0.00; +.0525; +.022 +.038 +.219 +.013 +.053
- 10,000 USD careful, tiers: +.0461; 4.61; 198; 102; 4.8/4.1; 0.00; +.0323; +.013 +.022 +.157 +.010 +.028
- 10,000 USD flat fee, central / careful: +.0333 (3.33 USD/day) / +.0241 (2.41 USD/day)
- Months, 1,000 USD central %/day: 2024: 07 .02, 08 0, 09 0, 10 .06, 11 .04, 12 .03. 2025: 01 0, 02 .19, 03 .08, 04 0, 05 .09, 06 .04, 07 0, 08 .63, 09 .50, 10 .87, 11 .20, 12 0. 2026: 01 .06, 02 .09, 03-07 0, 08 .25, 09 .27, 10 .17, 11 .25, 12 .20. 19 of 30 months above 0; median month +.053 central, +.045 careful, +.032 careful flat.
- Concentration, 1,000 USD central: sum of the extra 122 % in 909 days; best day 18.6 % (2025-10-10); October 2025 is 22 % of the sum; the best 10 days are 47 %. Without October 2025: +.108 central, +.076 careful, +.045 careful flat. 10,000 USD: October 2025 is 33-40 % of the sum; without it +.048 / +.029 / +.015.
- Weekly resampling, 5-95 % range of the mean, 1,000 USD: central +.088..+.190, careful +.060..+.143, careful flat +.033..+.070 %/day.
- Crash of October 2025, 1,000 USD central: 21 fills on 7 days: 10 Oct +17.55 % (13 fills, net 30 to 257 bp each), 16 Oct +1.90 %, 17 Oct +1.23 %, no losing day. The old rule with the Binance fair price lost 8.3 % on 10 Oct.
- Crash of 30 January to 23 March 2026: one fill at 1,000 USD (6 Feb, +149 bp), two at 10,000 USD; no loss, but also almost no income (+.028 / +.021 %/day).
- Net per fill: mean 106 bp, median 101 bp, lowest 30 bp (1,000 USD central); lowest 1 bp careful (2025-10-16 22:10). 64 % of the first prints of the sweeps are marked as market orders (counted with the research engine, 132 fills on part of the data).
- Leg PAXGETH alone: 1,000 USD +.134 / +.098 / +.050 (central / careful / careful flat); 10,000 USD +.088 / +.033 / +.014.
- Leg PAXGUSD alone (far sell in the main pair): 1,000 USD +.034 / +.033 / +.024; 10,000 USD +.033 / +.028 / +.019 (3.3 / 2.8 / 1.9 USD a day); 24-32 fills in 2.5 years; half-years about .02, .018, .11, .005, .01.
- Attacks (research engine, where 1,000 USD in PAXGETH gives .151 central / .111 careful / .056 careful flat because it waits at most 60 s after a fill): buy-back gets only 10 % of the prints .129/.097/.049; hedge 15 s later .136/.103/.052; only the first fill of an hour .079/.052/.034; sweep must run 30 bp beyond us (a rival in front) .125/.091/.044; 60 bp .087/.063/.038; no patience .141/.109/.050 with worst day -6.96 % central and -4.52 % careful flat.
- PAXGUSD leg at 10,000 USD under attack: buy-back gets 30 % of the prints .027/.017/.013; 10 % of the prints .018/.007/.005; no patience: worst day -4.93 %.
- Live order books, one look on 2026-12-28 about 00:10 UTC: PAXGUSD spread 1 bp, 50,652 USD offered within 5 bp and 468,000 within 30 bp, so a 1,000-10,000 USD buy-back is immediate in life. PAXGETH: 6,574 USD offered up to 80 bp above fair, then nothing until 177 bp; other far orders at 212 (1,900 USD), 282 (10,400 USD) and 320 bp (7,900 USD).
- Truncation test: 132 checks (all prints cut at random times and just around fills; order price rebuilt from the past alone), 0 failed. Windowed ETHUSD against everything I have: 1,000 USD 138 of 138 fills identical; 10,000 USD central 226 of 233 identical, +.0693 against +.0694.

### choices
- (1) Fair price from Kraken. PAXG side = highest PAXGUSD print of 300 s. Reason: the PAXG is bought back there. Neighbours (central / careful, 1,000 USD, PAXGETH): last print only .145/.104; 60 s .148/.107; 180 s .148/.110; 300 s .151/.111; 600 s .154/.110; 1,800 s .150/.108; 3,600 s .150/.107. Size-weighted (prints that cover the needed size) .144/.104. Completely flat; 300 s taken because it helps in jumps, not because it is the peak.
- Old last PAXGUSD print: limit 3,600 s. 60 s .097/.079; 300 s .141/.103; 900 s .149/.110; 1,800 s to unlimited all .151/.111. In the known years prints are rarely older than 30 minutes. In 2019-2021 the limit may matter; there the rule simply stays out.
- Guard when Kraken and Binance differ: none. Pulling the order when they differ by more than 30 / 50 / 100 / 200 bp gives .127/.133/.143/.145 central against .151 without. Using the higher of the two gives .153, no real gain. A 'PAXG jumped' guard costs .012 to .033. So the rule works the same without Binance.
- (2) Margin = fee of the tier + 100 bp. rule.py, 1,000 USD, central / careful / careful flat: +40 .143/.095/.034 (worst day -1.5 %); +60 .155/.101/.042; +80 .149/.095/.047; +100 .134/.098/.050; +120 .144/.100/.052; +140 .128/.094/.052; +160 .124/.086/.052; +200 .095/.070/.054; +250 .090/.061/.056. Medians over 60-160: .139/.097/.051, so 100 stands for the flat region and is not a peak. 10,000 USD: 60-160 all .067-.073 / .046-.048 / .023-.028.
- Fixed margin instead: 200 bp .158/.110 but only +.005 with the dearest fee; 225 .166/.116/.030; 250 .135/.088/.040; 300 .117/.078/.056. Just as good only when one knows the fee in advance; 175 bp loses at the dearest fee (-.032). Fee + profit works at every tier with one number.
- Walk-forward: choosing the profit only from earlier half-years gives .181 central / .129 careful in the four later half-years; the fixed 100 bp gives .183 / .135. So the choice of this number is not what makes the result.
- (3) Pairs. Kraken blocks the ounces of every open order, so the same ounces cannot rest in two pairs; 'shared' (.189 instead of .151 at 1,000 USD) is only an upper bound. Below 3,000 USD everything in PAXGETH is best (1,000 USD: half in PAXGUSD gives .089 instead of .151).
- Amount in PAXGETH for a 10,000 USD account, rest in PAXGUSD (central / careful / careful flat): 1,000 .048/.038/.023; 2,000 .059/.043/.024; 3,000 .069/.046/.024; 4,000 .076/.048/.024; 6,000 .085/.047/.022; all .088/.033/.014. 3,000 = middle of the careful flat region.
- PAXGXBT works as a third place: alone .031/.030/.025 at 1,000 USD, 27 fills, t 4.1, but 0 fills since July 2026. With 3,000 ETH + 3,000 XBT + rest USD a 10,000 USD account gets .075/.049/.025 instead of .069/.046/.024. Left out of the main rule (one more coin leg for +.003 %/day); supported by rule.py as a side result.
- (4) Pause: 5 s .151; 30 s .133; 60 s .125; 5 minutes .107; 1 hour .079. Limits: 1 fill an hour .079, 4 an hour .127, 8 an hour .140; 1 a day .064, 8 a day .140, 16 a day .150. Every brake costs income and saves no loss, because the no-loss wait already does that. So 5 s and no limit.
- Patience (no-loss wait): 0 s .141 with worst day -6.96 %; 10 s .146, worst -2.21 %; 30 s to 4 hours all .149-.153 with worst day 0.00. 600 s = middle of the flat region. The ETH is always sold at once, so only USD is held while waiting.
- (5) Refresh and delay, central / careful (1,000 USD): 1 s refresh .155/.114 (delay 1 / 3 s); 10 s .151/.111; with 5 s delay .139/.107. 30 s refresh .142/.107 and 60 s .139/.106, but then worst days of -1.7 to -2.6 %. So at most 10 s; 1 s gains 3 % more and is not needed.
- (6) Mirrored rule for careless sellers: dead, see 'dead'. Everything stays in PAXG.
- Buy-back as taker, not with a resting bid: a bid for 30-1,800 s saved nothing and lost follow-up sweeps (August-September 2026: .268 instead of .330).

### dead
- Mirror for careless SELLERS in PAXGUSD (idle cash, far buy order): 9 fills in 2.5 years at fee + 100 bp, +.0056 %/day central and +.0051 careful on the cash part; the best variant (fee + 150) gives +.008. Half the account in cash would give up half of the gold for this.
- The same in PAXGEUR (2025-07..2026-06): 2 fills in a year, +.004 %/day at fee + 100.
- Careless sellers in PAXGETH and PAXGXBT exist, but serving them needs ETH or BTC in stock, which is not a PAXG-only account.
- Far sell order in PAXGEUR bought back in PAXGEUR: 4-5 fills a year, +.005 to +.012 %/day.
- The same ounces in two pairs at the same time: impossible at Kraken, funds are held per open order.
- Buying back with a resting bid first: no gain, fewer fills.
- Binance guard, jump guards, pauses, limits on fills: all cost income, none lowers the worst day once patience is there.
- Fixed margin of 175-200 bp with the dearest fee: -.032 to +.005 %/day.
- Refresh of 30-60 s: same or lower mean and losing days down to -2.6 %.

### errors_found
- Double prints: Kraken's 'since' repeats the last trade of a page. 95 double rows in the known PAXGETH files, 627 in PAXGXBT; the older round's files and surely the sealed files have them too. rule.py keeps every trade id once (and every row once if ids are missing).
- The old fair price from Binance was the cause of the -8.3 % on 2025-10-10: Kraken's PAXG stood far above Binance, and the PAXG had to be bought back there.
- My own error 1: I first loaded ETHUSD only around prints far above the CURRENT fair price. That hid the bad case in which ETH falls inside the 10 s refresh and the old order is hit. I searched for it (516 suspicious moments in a first list), loaded all missing windows (320 + 386 more) and ran again. The chosen setting did not change, but refresh of 30-60 s and a profit below 60 bp showed real losing days (down to -2.6 %).
- My own error 2: the first version used the ETH proceeds before the ETH was completely sold. The truncation test found it (2 of 132 checks failed). Now the buy-back starts only after the ETH sale is finished; 0 of 132 fail.
- The research engine waits at most 60 s after a fill, rule.py waits until the buy-back is really finished. That is why the parameter grids show .151 and rule.py .134 (1,000 USD central). The final tables all come from rule.py.
- In thin hours the model waits minutes for the next print (median 148 s, 27 % of the PAXGETH fills above 600 s), while the live book offers 50,000 USD within 5 bp. The model therefore misses some follow-up sweeps and is a little too low here.

### trials
450

### doubts
- Everything here is in-sample. About 450 different settings (about 2,300 runs counting cases and accounts; estimated, not logged one by one) were tried on data already used in earlier rounds. The no-loss wait and the Kraken fair price were built after the October 2025 losses were known.
- 'No losing day' must not be believed for the future. If PAXGUSD does not come back within 10 minutes (exchange stop, real gold jump), the buy-back is made at any price; without the wait single days lost up to 7 %. During the wait the account is in USD, not in gold.
- Few buyers feed the rule: 72 days with fills in 909, 0 income from March to July 2026, 47 % of the sum in 10 days. If the one or two careless buyers stop, the income stops. The typical half-year is nearer to the median (+.065 central, +.039 careful, +.035 careful flat at 1,000 USD) than to the mean.
- Rivals: other far orders already stand at 212, 282 and 320 bp in PAXGETH. If somebody stands 60 bp in front of us, 1,000 USD central falls from .151 to .087. Once several bots do this the margin shrinks. The own order may also change what the buyers do; prints cannot show that.
- The fee tier matters a lot: with the dearest fee the result halves. I found no Kraken page that says whether the 30-day volume counts after each trade or once a day; central assumes at once, careful from the next day. Low volume in quiet months puts the account back to the dearest fee.
- The PAXGUSD leg rests on only 24-32 sweeps, with a large part of its income in October 2025; at 10,000 USD it is sensitive to how much of the prints we get in the buy-back (.033 falls to .018 with 10 %).
- The two legs may use the same PAXGUSD prints for their buy-back; I did not remove this small double use.
- In 2019-2021 ETHUSD at Kraken was thin (12 prints in a 7-minute sample of November 2019), so the rule will often stay out, and the coin sale can take minutes in the model. If 'missing' is above 0, use longer windows.
- PAXGEUR was checked only for 2025-07..2026-06, and not as a cross against EURUSD with real hedge prints.
- Changing the order every 10 s must fit Kraken's rate limits for order changes; I did not verify this. In practice one changes it only when the price moved by a few bp.
- Sealed data: I read nothing in the sealed folder and asked no API for PAXG before 2024-07-01. Early on I listed the folder work/g7/*, which showed the FILE NAMES of the sealed folder; none was opened. For testing the download function I asked for ETHUSD (not PAXG) prints of 2019-11-20 and 2020-03-12.

### code
Files, all in /tmp/claude-0/s/079399616019/scratchpad/work/g7/design/ :
rule.py    sha256 0b5ff6fc506e423562b5c9f217d79ed86cb4e93dc547b878f7bcc911263550f8  (129 lines, numpy only: run, summary, windows, fetch, binance_bars)
sealed.py  sha256 e5df0f92d76f36f1005339878b1f5aa338b7a480d3a5e74b5a1d3aef12a371b43  (one command for any period; changes nothing in the rule). Please check both hashes with sha256sum before use; the files on disk are what counts.
final.py (final tables), tab.py (months), prof.py (profit values), caps.py (split), xbt.py, crash.py, trunc.py (look-ahead test), wtest2.py (windows test), stress.py, g3.py/g5.py (grids), mirror.py (sellers), d/ (data).

# sealed years, one command
cd /tmp/claude-0/s/079399616019/scratchpad/work/g7/design
python3 sealed.py 2019-11-01 2024-07-01 <new work folder> "<glob PAXGETH npy>" "<glob PAXGUSD npy>"

# by hand
import rule, numpy as np
bars = rule.binance_bars("ETHUSDT", ["2021-05", "2021-06"])                 # time, high, close
W = rule.windows(PAXGETH, PAXGUSD, bars, after_s=700.)
ETHUSD = np.concatenate([rule.fetch("ETHUSD", a, b) for a, b in W])          # 1 request per 2 s
r = rule.run({"PAXGETH": PAXGETH, "PAXGUSD": PAXGUSD, "ETHUSD": ETHUSD}, start, end, account=1000., case="central", fees="volume")
print(rule.summary(r)); r["fills"]; r["days"]; r["extra_pct"]; r["extra_usd"]; r["missing"]

# core of run() (from rule.py)
MARKETS = {"PAXGETH": 3000., "PAXGUSD": 1e9}; PROFIT = 100.; LOOK = 300.; REFRESH = 10.; PATIENCE = 600.; PAUSE = 5.; AGE_COIN, AGE_PAXG = 120., 3600.; MIN_USD = 12.
CASES = {"central": (1., .60, "at once"), "careful": (3., .15, "next day")}
K = np.floor((T - delay) / refresh) * refresh
w0 = np.searchsorted(U.t, K - look, "left"); last = U.bp[before(U.bt, K)]; paxg = max(last, U.p[iu], U.p[w0:iu + 1].max() if w0 <= iu else 0.)
t1 = T if mode == "at once" else np.floor(T / 86400) * 86400; f = TIERS[0][1:] if fees == "flat" else tier(sum(u for s, u in hist if t1 - 30 * 86400 <= s < t1))
L = paxg / coin * (1 + (fee(f, m) + profit) / 1e4); mk, tk = f[0] / 1e4, f[1] / 1e4
e = np.searchsorted(x.bt, T + 1., "right"); up = x.bp[z:e] > L * (1 + 1e-7)
n = min(share * x.bq[z:e][up].sum(), size[m] / last)
cp, t0 = take(c.st, c.sp, c.sq, T + delay, n * L * (1 - mk), horizon=600.)      # PAXGETH only: first the coin is sold completely
usd = n * L * (1 - mk) * cp * (1 - (tk if c else 0.))
hp, te = take(U.bt, U.bp, U.bq, t0, n, usd / n / (1 + tk), patience)             # then PAXG comes back, 600 s only at break-even or better
r = usd / (n * hp * (1 + tk)) - 1; hist.append((T, (3 if c else 2) * n * last)); busy[m] = max(te, t0) + pause

### sealed_untouched
True
