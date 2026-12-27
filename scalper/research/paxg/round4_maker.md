
### verdict
No. A bot that quotes in the PAXGUSDT perpetual does not earn money at 2 bp a side, and close-in quoting loses even with zero fees.

Why: on average the side that was waiting in the book loses .4 to .8 bp per dollar within 10 to 60 seconds, before any fee, in all 12 months of 2026. The usual spread is about one tick (.02 bp), so there is almost nothing to collect against a 2 bp fee.

- Ordinary two-sided quoting (+-5 bp around the PAXG mid, .3 s delay, 10k USD, 60 % fills), Jan-Jun: -4.86 %/day at 2 bp.
- Same rule, untouched check Jul-Nov: -.39 %/day at 0 bp, -.63 at 1, -.83 at 1.8, -.88 at 2, -1.62 at 5 (t -9.6 at 2 bp).
- Quotes 20 to 40 bp away trade a few times a day and land around zero. They are small random gold positions, not market making.

I fixed 9 rules in a hashed file before opening Jul-Nov 2026. None passed. The best was +.044 %/day at 2 bp (t .8), and it turns to -.034 when only 15 % of volume is ours. The best rule of the Jan-Jun grid (+.295 %/day, t 2.7) made -.131 %/day in the check.

Market orders on the lag of PAXG behind the XAU perp also fail: +.63 bp gross per trade against 10 bp of cost, -.13 %/day.

The .3 %/day dream is out of reach this way: no frozen rule came near a seventh of it in the check, and nothing seen afterwards is proven.

### candidates

### numbers
- All results are % of account per calendar day, fixed trade size (not compounded), max 1x, long and short, real funding included (never more than about .006 %/day; December funding file not available, set to 0). Design = 2026-01..06 (181 days), check = 2026-07..11 (153 days), Dec = 2026-12-01..26. t = mean / its error; above 2 is the usual minimum.
- GRID, design, median by distance from fair value at .3 s delay, 10k USD, 60 % fills. Net at 0 / 1 / 1.8 / 2 / 5 bp fee (turnover x account per day): +-1 bp -7.6 / -13.0 / -17.3 / -18.3 / -34.4 (538x); +-2 bp -4.5 / -7.7 / -10.4 / -11.0 / -20.9 (328x); +-5 bp -.80 / -1.49 / -2.04 / -2.17 / -4.23 (69x); +-10 bp -.11 / -.23 / -.35 / -.38 / -.80 (14x); +-20 bp -.03 / -.05 / -.07 / -.07 / -.10 (1.6x); +-40 bp +.03 / +.02 / +.02 / +.02 / +.01 (.25x).
- GRID, check, same table: +-1 bp -2.14 / -3.93 / -5.37 / -5.73 / -11.1 (180x); +-2 bp -.91 / -1.67 / -2.28 / -2.43 / -4.72 (76x); +-5 bp -.23 / -.37 / -.48 / -.51 / -.92 (14x); +-10 bp -.051 / -.090 / -.115 / -.124 / -.182 (2.9x); +-20 bp -.015 / -.020 / -.024 / -.025 / -.040 (.5x); +-40 bp -.018 / -.018 / -.018 / -.018 / -.020 (.05x).
- None of the 420 settings with quotes 7 bp or closer was positive at 2 bp in either period. Of all 840 settings, 90 were positive at 2 bp in design and 103 in check; 2 had t above 2 in each period.
- FROZEN RULE R1 (fair = half PAXG mid, half XAU perp fair; +-20 bp; full inventory skew; .1 s): design +.052 (t 1.6); check at 0/1/1.8/2/5 bp +.013/+.008/+.004/+.003/-.012 (t .1 at 2 bp); at 15 % fills +.032 (t 1.1); 50k USD +.013; Dec -.021. Trades .5x account a day (about 5k USD, under .01 % of market volume), average position .24 of account, worst day -1.73 %. Months Jul-Nov: -.049, +.095, +.082, -.001, -.115.
- FROZEN RULE R2 (same fair, +-30 bp, no skew, .1 s): design +.232 (t 2.1), check +.044 (t .8), 15 % fills -.034, 50k -.017, Dec +.015. No fills at all Jul-Sep; the whole gain is November (+.303) after October (-.078).
- FROZEN RULE R3 (best net of the 840: same fair, +-40 bp, no skew, 3 s): design +.295 (t 2.7), check -.131 (t -1.5), 15 % fills -.168, 50k -.174, Dec -.112, worst day -5.0 %, deepest fall 31 %.
- FROZEN RULE R4 (PAXG mid, open at 30 bp, close at 12 bp, .1 s): design +.049 (t 1.7), check +.030 (t 1.05), 15 % fills +.009, 50k +.006, Dec -.043, worst day -2.2 %.
- FROZEN RULE R5 (PAXG mid +-15 bp, half skew, .1 s): design +.081 (t 1.5), check +.006 (t .1), 15 % fills -.009, 50k -.004, Dec -.051. November alone -.32.
- FROZEN RULE R6 (distance = 6 x one-minute volatility): design -.034 (t -2.6), check -.036 (t -4.4), check with zero fee -.008, Dec -.041.
- FROZEN RULE R7 (ordinary market making: PAXG mid +-5 bp, full skew, .3 s): design -4.86 (t -4.7), months Jan-Jun -7.1/-11.3/-6.7/-2.2/-1.0/-1.2, worst day -115 % of account. Check -.881 (t -9.6), months Jul-Nov -.77/-.96/-.86/-.33/-1.50, worst day -5.65 %, 15 % fills -.474, 50k -.408, Dec -1.33. Turnover 24.7x a day, about .25M USD or .34 % of market volume. It would need a rebate of 1.57 bp a side to break even.
- FROZEN RULE R8 (market order when PAXG perp lags XAU perp fair by 7 bp or more, .1 s, out after 60 s): design 2,374 trades, +.19 bp gross each, -1.29 %/day at 5 bp. Check 215 trades, +.63 bp gross (t .4): -.132 %/day at 5 bp, -.047 at 2 bp, +.009 at 0 bp. Dec 78 trades, -.91 bp gross.
- FROZEN RULE R9 (best t of the 756 separate-exit settings: open 40, close 16, 30 s time stop): design +.010 (t 2.2), check -.007 (t -.9), Dec -.033.
- FAST DAYS, net at 2 bp, % of account, 2026-01-30 / 02-02 / 03-23: PAXG mid +-5 bp full skew -104 / -112 / -73 (with 15 % fills -47 / -48 / -36); PAXG mid +-2 bp no skew -222 / -264 / -181; XAU fair +-10 bp full skew -17 / -14 / -6.5; mixed fair +-20 bp full skew, .1 s delay -1.3 / -.1 / +.9; the same at .3 s delay -5.7 / -3.0 / +.9; mixed fair +-30 bp no skew +3.8 / +1.1 / +2.5. Losses above 100 % are possible only because size was held fixed; in reality the account is gone.
- UPPER BOUND, joining the best price and always first in the queue: design -1.02 bp per dollar, -39.5 %/day at zero fee. Check -.83 bp per dollar, -16 %/day at zero fee, -55 at 2 bp. Letting the XAU signal choose the side, first in queue: check best +.24 bp per dollar, +.08 %/day at zero fee (t 1.1), 0 of 111 settings positive at 1 bp. With realistic fills 0 of 111 are positive even at zero fee, in both periods.
- SELECTION FAILS: the 20 best design settings by net averaged +.163 %/day in design and -.034 in check; the 20 best by t went from +.141 to -.023; the 20 best at zero fee from +.186 to -.016.
- LUCK TEST (500 random sign flips of whole days, 420 wide settings): the best t in design is 2.68, chance gives that or more 32 % of the time; best t in check 2.31, chance 70 %; best t over both periods 2.57, chance 46 %.
- SEEN AFTER THE CHECK, NOT PROVEN: PAXG-spot-based fair, +-20 bp, half skew, .1 s, 60 % fills: design +.114 (t 1.7), check +.096 (t 2.3), Dec +.051 (t .9). It fails the realism checks: with 15 % fills check +.011 and Dec -.029; with .3 s delay check +.005 and Dec -.111; with 50k USD check +.025 and Dec -.027.
- SEEN AFTER THE CHECK, NOT PROVEN: trading US news seconds. If the XAU perp moves 10 bp or more in the 2 s after 08:30 or 14:00 New York, buy or sell PAXG by market .3 s later, out after 300 s, 5 bp a side. Net per trade: Jan-Jun +47 bp (4 trades), Jul-Nov +19 bp (17 trades, t 1.6), Dec +5 bp (3 trades, t .1). That is +.011, +.022 and +.006 %/day. With 1 s delay Jul-Nov falls to +9 bp and Dec to -6; with 3 s to +.7 and -19.

### dead
- Quoting at 1 to 7 bp around any fair value (PAXG mid, XAU perp with 1-minute to 1-day premium, PAXG spot, or a mix), with or without inventory skew: 0 of 420 settings positive at 2 bp in either period.
- Using the XAU perp to protect or steer the quotes: it helps (check -.66 against -.88 %/day at +-5 bp full skew, .3 s) but the forecast is only about .3 to .4 bp, far below a 2 bp fee.
- Using PAXG spot to predict the PAXG perp: no measurable effect.
- Quote distance that follows volatility: 540 settings, 35 positive at zero fee, none at 1 bp or more.
- Separate closing orders and time stops: 756 settings, best design result +.049 %/day, which became +.030 (t 1.05) in the check and -.043 in December.
- Quoting only at certain hours, on weekends, in calm gold, or against small trades: the average waiting order loses in every one of these groups. Only trades printed 20 bp or more away from the XAU fair earn (+3 to +11 bp after 60 s), and they are just .1 to 2.5 % of volume.
- Market orders on ordinary lags (gap 5 to 10 bp): gross about 0 to 2 bp against 10 bp cost.
- Market orders on big lags (15 bp or more, 10k filled at real trade prices, .1 s delay, out after 60 s): design 200 events, +.3 bp gross, -.107 %/day; check 20 events, +25 bp gross, +.020 %/day (t 1.4); Dec 9 events, +17 bp gross, +.024 %/day (t .4). The two periods disagree and it is far below .3 %/day.
- News follow-through at 10:00 New York: negative in design (-8.9 bp gross after 300 s on 16 events) and in check (-7.4 on 8).

### facts
- PAXGUSDT perpetual volume per day in 2026, million USD: Jan 275, Feb 326, Mar 291, Apr 115, May 73, Jun 63, Jul 62, Aug 81, Sep 70, Oct 67, Nov 77, Dec 54.
- Average result of the waiting side, all trades, before fees, bp per dollar after 10 s / 60 s: Jan -.66/-.70, Feb -.80/-.69, Mar -.65/-.66, Apr -.49/-.56, May -.62/-.67, Jun -.60/-.67, Jul -.69/-.82, Aug -.42/-.44, Sep -.57/-.67, Oct -.48/-.55, Nov -.59/-.69, Dec -.54/-.69.
- No best bid/ask history (bookTicker) exists for this contract on data.binance.vision, monthly or daily. bookDepth exists daily since 2025-03-27, roughly every 30 s, but only as totals within .2 % and 1 to 5 % of price, so it cannot show the spread.
- Depth within .2 % on each side: usually 2 to 3 million USD (Mar-Jun). On the fast days the median was 1.0 (01-30), .97 (02-02) and 1.4 to 1.5 (03-23), with lows of .19 to .40 million.
- The PAXG perp closes only part of its gap to the XAU perp quickly: in June about 6 % in 1 s, 17 % in 5 s, 30 % in 30 s; in January close to none.
- Fees: a Binance help page shows .02 % maker and .05 % taker in worked examples and a 10 % discount for paying in BNB (1.8 bp). The live fee table showed no records, so the account's own rate should be checked in the app.
- A user post on Binance Square says maker fees on gold and similar perpetuals become 0 % from 2026-12-30 08:00 UTC. PAXGUSDT is not named and I could not confirm it. Even at 0 bp, close-in quoting still loses.
- In 2025 the PAXG perp reacted slowly to US news: at 08:30 and 14:00 New York from April to December, 394 slots, it never moved 10 bp within 2 s, but it did 34 times within 60 s. So the news rule had no trades to test in 2025.
- No facts in this report came from stored memory.

### errors_found
- My first guess of the best bid and ask was wrong: tiny trades of about 9 USD print on the wrong side of the book (June: .74 % of trades, .09 % of volume), probably against hidden retail orders. I now ignore wrong-side prints under 100 USD within 1 s. All design grids were run again before freezing. Conclusions did not change, but one wide-quote result fell from +.107 to +.058 %/day, which shows how fragile those are.
- Not redone after that repair: the first-in-queue bound with 96 settings, and the first three rows of fast-day numbers. Repaired figures I did compare were close.
- The earlier fast spot simulator in the g3 folder uses the same last-trade guess of the quote. I did not check whether tiny wrong-side prints disturb it too; worth a look.
- After the check was opened I edited two shared files (to load December spot data and to store the one-second series in a smaller number format), so their hashes no longer match the frozen list. I re-ran frozen rule R1 afterwards and got identical numbers.
- No error was found in the coordinator's or earlier researchers' logic.

### trials
2650

### doubts
- The best bid and ask are guessed from the last trades because no quote history exists. Real queue position is unknown, so 60 % and 15 % of trade-through volume are assumptions. The negative answer does not depend on this: joining the best price, even first in queue, loses before fees. The near-zero wide-quote results do depend on it.
- The check was a single look for the 9 frozen rules. The full grid, the PAXG-spot setting, the big lags and the news rule were looked at on Jul-Nov afterwards, so Jul-Nov is no longer clean for those ideas. The news rule was hashed before I ran it on December, but I had already seen big-lag figures for the check, and December gave only 3 trades.
- The news idea rests on 24 trades in 2026 and most of the gain is a few of them: without the best two, Jul-Nov falls from +19 to +7 bp per trade and December turns strongly negative. It also needs about .3 s reaction in the most violent seconds of the day, when real slippage can be worse than trade prices show. Paper-watching it costs nothing; it does not deserve money.
- Trade count is the number of settings (2,560 in the planned grids plus about 90 afterwards). Most grids were run twice because of the quote repair, and exit times are not counted separately.
- The rules were tested one after another on the same 11 months, and volume fell from about 300 to about 70 million USD a day, so design and check are quite different markets. The sign of the close-in quoting result is the same in both.
- Checks passed: cutting the data at two dates leaves earlier fills and days unchanged (June with the old quote guess, September with the repaired one); a separate slow rewrite gave identical fills on 5 settings over 10 hours; letting the bot see 1 s ahead makes results clearly better, so the test does react to cheating.
- Not modelled: exchange outages, rejected or rate-limited orders, liquidation, and December funding. All of these would make results worse or leave them about the same.

### code
All in /tmp/claude-0/s/079399616019/scratchpad/work/g4/maker (1.76 GB, raw downloads deleted; nothing outside this folder was changed). Scripts in /tmp/claude-0/s/079399616019/scratchpad/work/g4/maker/code: dl.py (download), lib.py (loading, quote guess), prem.py (one-second series), mark.py and cond.py (average result of waiting orders), sim.py, sim2.py, sim3.py (quote simulators), grid.py, grid2.py, grid3.py, bound.py, touch.py (searches), taker_ev.py and taker_lib.py (market orders), frozen.py (rules R1-R9), checks.py, checks2.py, verify.py (truncation, leak and independent rewrite), show.py and mon.py (tables). After the check: big.py, big2.py (big lags), news.py, news2.py, ruleE.py (news seconds), chk25.py (2025 speed). Hashes: /tmp/claude-0/s/079399616019/scratchpad/work/g4/maker/frozen.sha (frozen.py sha256 852f7d40876956127ee26414099381c7acf448807bb54e8c8da72aaeee6f2e26, 2026-12-27 20:16:05 UTC, before the check was opened) and /tmp/claude-0/s/079399616019/scratchpad/work/g4/maker/ruleE.sha. Results of the one look: /tmp/claude-0/s/079399616019/scratchpad/work/g4/maker/frozen_chk.txt and /tmp/claude-0/s/079399616019/scratchpad/work/g4/maker/frozen_dec.txt.
