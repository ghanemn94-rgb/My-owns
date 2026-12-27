
### verdict
No. A learned model does forecast PAXG inside the day, but the skill is about a fifth or less of what .3 %/day needs and it does not pay futures fees.

SKILL in the untouched check (2026-07-01..11-30), rank correlation of the combined model (ridge + LightGBM on token data, plus gold models trained on 2015+) with the next move:
- 5 min +.023, 15 min +.030, 1 h +.018, 4 h -.002, 1 day -.046.
- In design (2025-07..2026-06) these were +.044, +.056, +.054, +.049 and +.047.

STRONGEST 10 % of forecasts in the check moved the right way by only +.4 bp (5 min), +.7 bp (15 min) and -.1 bp (1 h). A round trip costs 4 bp with limit orders and 10 bp with market orders.

NEEDED for .3 %/day in the same months, long/short at 1x with ideal timing:
- 2 bp a side: correlation .12-.17 for horizons of 5 min to 4 h.
- 5 bp a side: correlation .21-.31 (56-60 % of all blocks right).
- Spot, long or cash, at 9 bp: at least .42.

ACCOUNT, frozen rules, long/short perpetual, 5 bp, real funding:
- The mean of all ten rules made -.034 %/day in the check (t -1.5). Holding PAXG on spot made about -.060.
- The best design rule (R1) showed +.350 %/day in design. In the check it never traded: it stayed short while PAXG fell and made +.076 (t .7), of which .016 is funding. By the letter of my pass line it passes (alpha t 16.8), but that is only steady funding income, not forecasting. I count it as not proven.

Even with the no-trade band picked in hindsight in the check, the best of 20 models made +.21 %/day at 5 bp. With no fees at all, trading every forecast at market prices gave at most +.27.

CONTROLS:
- A planted signal with correlation about .22 was found (LightGBM read .20) and earned +.50 %/day at 5 bp, so an edge of the needed size would have been seen.
- With shuffled features the correlation stayed below .013 (15 min) and .038 (1 h).

### candidates

### numbers
- SETUP. Perpetual PAXGUSDT, a decision every 5 minutes, fill at the open of the minute that starts 1 minute later, 1x, simple returns, %/day per calendar day, real 4 h / 8 h funding. Design 2025-07-01..2026-06-30 (365 days). Check 2026-07-01..11-30 (153 days, one look). 253 token features and 61 gold features. Token models are refit every month on all PAXG perpetual data since 2025-03-29 with a gap of the horizon plus 1 day. Gold models are refit every 1 January on XAUUSD from 2015, first forecast 2017.
- FEES. Binance support FAQ, as quoted by a web search (page updated 2026-05-01): regular user maker .02 %, taker .05 % a side; another source gives 10 % off when paid in BNB. The public fee table itself showed no figures without a login, and I found no page that lists PAXGUSDT separately. A community post says maker fees on 'TradFi' perpetuals go to 0 from 2026-12-30; I could not confirm that PAXGUSDT is included.
- HOLDING PAXG. Check -.060 %/day price only, -.076 with funding on the perpetual. Design +.064 and +.050. A long pays about .013-.016 %/day of funding.
- SKILL, COMBINED MODEL, design then check. 'All' = share of all blocks right; '10 %' and '1 %' = strongest forecasts: share right / mean move in bp.
5 min: correlation .044 (t 13) then .023 (t 4.9); all 51.7 % then 51.1 %; 10 %: 52.6 / +.23 then 52.8 / +.38; 1 %: 53.2 / +1.5 then 56.7 / +1.8.
15 min: .056 (t 11) then .030 (t 3.8); 52.3 then 51.4 %; 10 %: 54.0 / +.59 then 55.0 / +.73; 1 %: 53.4 / +2.0 then 54.6 / +1.1.
1 h: .054 (t 5.7) then .018 (t 1.2); 52.4 then 51.0 %; 10 %: 53.8 / +2.2 then 52.5 / -.1; 1 %: 54.7 / +16 then 48.1 / -6.4.
4 h: .049 (t 2.5) then -.002; 52.0 then 51.1 %; 10 %: 54.5 / +7.2 then 50.1 / -5.6; 1 %: 57.6 / +24 then 37.2 / -30.
1 day: .047 (t .9) then -.046 (t -.7); 51.6 then 53.0 %; 10 %: 60.8 / +30 then 45.7 / -4; 1 % rests on 10 and 6 days.
- BY MODEL, correlation design then check. Token ridge: 5 min .034 then .015, 15 min .044 then .015, 1 h .052 then -.004, 4 h .057 then -.011, 1 day .069 then -.116. Token LightGBM: .035 / .012, .050 / .020, .046 / .009, .027 / -.030, .038 / +.046. Gold model carried over to PAXG: .024 / .026, .023 / .033, .022 / .031, .020 / .015, .020 / -.046. The gold model is the only stable one.
- GOLD MODEL ON XAUUSD ITSELF, LightGBM, out of sample, correlation in 2017-19 / 2020-22 / 2023-25H1 / 2025H2-26H1: 5 min .033 / .025 / .022 / .043; 15 min .034 / .028 / .023 / .031; 1 h .022 / .020 / .032 / .029; 4 h .001 / .012 / .045 / .014; 1 day -.014 / -.005 / .070 / -.058. Mean move of the strongest 10 %: .2-.6 bp at 5 min, .4-1.2 bp at 15 min, .3-3.8 bp at 1 h.
- SKILL FADES OVER TIME. Combined 1 h model, average monthly correlation: 2025-07..2026-02 .071, 2026-03..06 .004, 2026-07..11 .011. The 15 min model fell from .046-.079 a month in 2025H2 to .008-.045 a month in the check.
- NEEDED FOR .3 %/DAY. Artificial forecasts of known quality on the real perpetual path, best band averaged over 12 draws. Each entry: rank correlation / share of all blocks right / mean move of the strongest 10 %.
Design, long/short 2 bp: 5 min .133 / 54.4 % / 3.1 bp; 15 min .115 / 53.8 / 4.6; 1 h .114 / 53.8 / 8.3; 4 h .140 / 54.3 / 20; 1 day .269 / 58.8 / 96.
Design, long/short 5 bp: .232 / 57.8 / 5.7; .202 / 56.7 / 8.1; .182 / 55.8 / 14; .188 / 56.1 / 27; .296 / 59.8 / 107.
Check, 2 bp: .169, .144, .122, .162, .260. Check, 5 bp: .311, .248, .209, .212, .289.
Check, perpetual long or cash at 5 bp: .380, .334, .316, .402, and more than .5 at 1 day.
Spot, long or cash at 9 bp: design more than .4 at 5 min, .355 at 15 min, .340 at 1 h, .363 at 4 h, out of reach at 1 day. Check .422 at 1 h, out of reach at the other horizons.
- WORTH OF THE MEASURED SKILL. An ideal, perfectly calibrated forecast with correlation .02-.05 on the design path is worth +.02 to +.06 %/day at 2 bp and +.00 to +.05 at 5 bp, long/short.
- FROZEN RULES, long/short at 5 bp, design then check, %/day (t). R1 ridge 1 h band 15 bp: +.350 (4.3) then +.076 (.7), no trade in the check. R2 stronger ridge 1 h band 4: +.271 (3.7) then +.001. R3 combined 5 min band 1: +.046 then -.055. R4 combined 15 min band 3: +.062 then -.076 (always long). R5 combined 1 h band 2: +.086 then -.069. R6 combined 4 h band 20: +.091 then +.076 (always short). R7 combined 1 day band 20: +.167 then +.090 (.9). R8 gold model 15 min band 1: +.165 then -.140. R9 gold 1 h band 4: +.145 then -.178. R10 gold 4 h band 4: +.142 then -.062. Mean of all ten: +.152 (3.3) then -.034 (-1.5), alpha -.029.
- SAME RULES AT OTHER COSTS, check. At 2 bp: mean of all -.030, R1 +.076, R2 +.002, R5 -.060. Long or cash on the perpetual at 5 bp: mean of all -.055, R1 0 (always in cash), R2 -.038. Long or cash on spot at 9 bp: mean of all -.049, alpha -.017 (t -1.5).
- DECEMBER 1-26, 2026 (26 days, funding estimated, holding +.011 %/day), long/short at 5 bp: mean of all +.022 (t .4), R1 +.005, R2 -.300, R5 -.108, R8 +.168, R9 +.216, R10 +.438 (t 1.6). Too short to mean anything; correlations +.025 (5 min), +.018 (15 min), +.013 (1 h).
- NO FEES AT ALL, act on every forecast at market prices, combined model, design then check: 5 min +.451 then +.212 %/day, 15 min +.397 then +.269, 1 h +.324 then +.099, 4 h +.231 then +.094. Turnover is 27-160 times the account a day, so the break-even fee is .3 / .35 / .5 / .7 bp a side in design and .13 / .25 / .19 / .35 bp in the check.
- HINDSIGHT TEST. 20 models times 30 band settings, the best picked inside the check: long/short at 2 bp +.211, at 5 bp +.210 (token ridge 4 h, band 8, a few position changes in 5 months, t 2.1). Long or cash at 5 bp: +.067.
- LIMIT ORDERS (filled only if the price trades through, else a market order after 5-30 minutes) are no better than market orders at 5 bp. Combined 15 min band .5, design: ideal 2 bp +.096, market 5 bp -.084, real limit orders -.087 to -.127. R1 +.323 to +.325 against +.350 with market orders.
- ZERO MAKER FEE, limit orders only, check: 60 settings gave between -1.91 and +.113 %/day (best t 1.2), the median is negative. Orders fill mostly when the price moves against them.
- PLANTED SIGNAL. A hidden column was added to the 253 features. (a) 1 h, column correlation about .22: LightGBM out-of-sample correlation .201, +.504 %/day at 5 bp (t 6.2), +.730 at 2 bp; ridge .174 and +.261 at 5 bp. (b) 1 h, about .155: LightGBM .136, +.197 at 5 bp, +.338 at 2 bp. (c) 15 min: LightGBM +.290 at 5 bp (t 3.2), +.843 at 2 bp.
- SHUFFLED CONTROL (feature rows moved by a random 20+ days, full retraining, ridge). 15 min, 25 runs: largest correlation .012 against a real .044; best-band long/short account at 5 bp averages +.07, maximum +.164 %/day. 1 h, 40 runs: largest correlation .037 against .052; best-band average +.09, maximum +.265 against R1's +.350. 4 h, 24 runs: largest .047 against .057; maximum +.209 against +.227. So a design result of +.1 to +.25 %/day is what pure luck gives when the band is chosen afterwards.
- R1 UNDER ATTACK. 22 position changes in the design year, all between 2025-10-10 and 2026-03-23. Without its best 5 days +.243, without the best 10 +.169 %/day. By band at 5 bp, alpha: 4 bp -.03, 6 bp -.08, 8 bp +.19, 10 bp +.16, 15 bp +.37, 20 bp +.24, 30 bp +.04. With the ridge penalty at .03 / .1 / .3 / 1: +.104 / +.075 / +.350 / +.222. Filling 4 hours late still gives +.295, so it is a handful of multi-week direction bets, not a 1-hour forecast.

### dead
- Trading the 5 min to 1 h forecasts on the perpetual: the average useful move is .1-.8 bp per block against 4-10 bp for a round trip.
- 4 h and 1 day forecasts with 253 token features: correlation zero or negative in the check, for ridge and LightGBM combined.
- The gold model traded on PAXG (15 min, 1 h, 4 h): +.14 to +.17 %/day in design, -.06 to -.18 in the check.
- Token models at 1 h (design t 3.7 to 4.3): R2 gave +.001 in the check and -.300 in December.
- Limit orders at 2 bp as a rescue: bad fills cost about as much as the fee saved. Even at zero fee nothing reached t 1.3 in the check.
- Wide no-trade bands: they turn the forecast into a few multi-week long or short bets, which is luck, not skill.
- Single feature groups at 15 min and 1 h (order flow, order book, open interest, premium, gold lead, other markets, time, daily drivers): correlations of 0 to .033 in design. Time of day (.003 / .007) and daily drivers (.000 / -.002) carry nothing.
- A larger LightGBM and stronger or weaker ridge penalties: no better than .05-.06 at 1 h in design.

### facts
- The skill is real but tiny. The gold model has kept a correlation of .02-.04 at 5 and 15 minutes in every period since 2017, including the PAXG check. It is simply far below the fee.
- Lower perpetual fees do help the target: at 1 h, long/short at 5 bp needs correlation .18-.21 while spot long or cash at 9 bp needs .34-.42. The best measured value in the check at 1 h is .031.
- Forecasts are best when gold is closed (nights and weekends): in design 1 h correlation .138 and 15 min .111, against .036 and .039 when gold is open. The moves are then small: the strongest 10 % earn 3.3 bp at 1 h and 1.2 bp at 15 min.
- Speed helps little with minute data. In the check the 5 min token ridge has correlation .024 with an immediate fill, .015 after 1 minute and .006 after 5 minutes.
- Being short the perpetual received about .016 %/day of funding in the check, in line with the earlier coin-against-contract note.
- Median daily volatility was about the same in design (106 bp) and check (109 bp), so the loss of skill is not explained by a calm market.
- Truncation tests passed. Features rebuilt with data cut at four moments were identical. The June 2026 forecasts repeated exactly when later data were added (largest difference 0.0 bp).
- Free data used beyond the brief, all from data.binance.vision: 1-minute BTCUSDT, XAGUSDT and SPYUSDT perpetuals and EURUSDT spot, the PAXG premium index, open interest and long/short ratios, and order-book depth for PAXG and XAU.
- For the memory: LightGBM is several times faster here with one thread and 63 bins when four jobs share the machine (seen in my own run times).

### errors_found
- My own pass line was badly written. It allowed 'net above 0 and alpha t above 2' without asking for trades. R1 meets it by the letter (+.076 %/day, alpha +.016, t 16.8), but it made no trade in the check: it was a constant short that collected funding. The result must not be quoted as a pass.
- In the skill tables of the gold model the 'all blocks' hit rate of 33-39 % is not a real hit rate: when gold is closed the forecast is zero and was counted as wrong. The 10 % and 1 % figures and the combined-model figures are not affected.
- The Binance fee page shows no futures fees without a login, so 2 and 5 bp rest on the support FAQ as quoted by the search tool.
- No error found in the coordinator's data that affects this work. December funding is missing in the zip files; I estimated it from the premium index.

### trials
2184

### doubts
- The check was looked at once for the 11 frozen lines. After that I ran descriptive tests on it (hindsight bands, zero fees, other ridge penalties for R1). None was used to choose anything, but the period is now used up.
- R1 beat all 40 shuffled runs in design and was not refuted by losing trades, because it never traded. It acts only in violent weeks like October 2025 to March 2026. I think it is mostly luck: it fell to +.075 with a slightly different penalty, and its sister rule R2 made nothing. It could be followed on paper at no cost.
- The check has only 153 days. A true edge of .05 %/day in an account could not be told apart from zero. The statement about .3 %/day is much firmer, because it rests on the forecast skill over about 44,000 decisions and on the planted signal.
- The token models had only 3 to 20 months of perpetual data to learn from. More data could raise the skill somewhat, but the gold model with 11 years of data has the same small skill.
- The planted signal was a simple one. A signal hidden only in the product of two columns was not found well (LightGBM correlation .054 against about .22 planted), so a strong but purely combined effect could be missed.
- Fills use minute bars. I had no order-book replay, so limit-order results are estimates. A bot reacting in under a second could catch slightly more, which this study does not measure.
- The strongest-1 % figures rest on few days (6-37 days for 1 h and longer), so they are not reliable in either direction.
- XAUUSD ends on 2026-11-13. After that the gold features come from the Binance XAU perpetual, which touches the last 17 days of the check and all of December.
- Trial count: about 78 forecast models; 2,100 model-and-band settings in design, most read at 4 cost and account types; 84 limit-order settings. The after-look tests come on top.

### code
Folder: /tmp/claude-0/s/079399616019/scratchpad/work/g4/learn (533 MB, raw downloads never kept on disk)
FREEZE.txt with freeze.sha: rules and sha256 of all code used, written before the check was opened. open.log: the single look. need2.log, plant.log, plant60b.log, null60.log, null_b.log, grp.log: controls and tables.
code/dl.py: public downloads from data.binance.vision.
code/feat.py: 5-minute rows for the PAXG perpetual (des = data cut at 2026-07-01, full = all). code/trunc.py: truncation test.
code/gold.py: gold model on XAUUSD 2015+ (gold_full.py = same with only the 2025 and 2026 refits). code/g1.py: its skill by period.
code/ml.py: walk-forward ridge and LightGBM, skill measures. code/r1.py, r2.py: design runs and combinations. code/grp.py: feature groups. code/split.py: by month, volatility and gold open or closed.
code/acct.py: account with no-trade band, fees and funding. code/maker.py, mk1.py: limit-order fills. code/zero.py: zero maker fee.
code/need.py, need2.py: skill needed for .3 %/day. code/ctl.py: planted signal. code/null.py: shuffled control.
code/open.py: the check. code/hind.py, post.py, look.py, r1rob.py: attacks after the look.
Run with one thread, for example: OMP_NUM_THREADS=1 python3 -W ignore code/open.py
