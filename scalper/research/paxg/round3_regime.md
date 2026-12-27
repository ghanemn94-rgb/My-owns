
### verdict
No. High volatility does not make scalps or swing rules on PAXG alone pay after 9 bp a side. I tested 973 settings in 11 rule groups on hourly realised volatility known the evening before (20-day or 5-day, above 20 % or above 30 % a year).

MAIN REGIME (20-day vol above 20 %): 481 design days before 2025-07 and 242 check days 2025-07..2026-11.
- The median setting adds nothing even before costs: gross alpha +.002 %/day in design and -.008 on real PAXG in the check. After 9 bp it is -.053 and -.065 %/day.
- No group's best setting beats the shuffled-block null after costs. In design the p-values are .10 to .91. The one exception is time of day (p .005), and it still loses after costs (-.046). In the check they are .17 to .96.
- The best setting per group in design, bought on real PAXG in the check, has alpha between -.14 and +.025 %/day, none with t above 1.
- No setting in any regime, in design or check, reached .30 %/day.

CEILING: with perfect foresight in the high-vol check period, real PAXG long-or-cash at 9 bp earns 1.35 %/day on 1-hour blocks, .83 on 4-hour blocks and .39 on 1-day blocks. So .3 %/day would be three quarters of everything a perfect daily forecaster earns.

ACCURACY NEEDED for .3 %/day in 2026 volatility:
- Acting on every forecast: 78 % (1 h), 74 % (4 h), 86 % (1 day). It cannot be reached with holds of 3 days or longer.
- A forecaster who also knows exactly which forecasts are strong and skips the rest: 61 % (1 h), 63 % (4 h), 75 % (1 day), measured over all blocks.
- What simple past-price signs achieved in high volatility: 1 h 51.7 % in design and 50.8 % in the check; 4 h 53.6 % and 50.4 %. At 1 day, betting against yesterday was right 56 % of the time in both periods and still earned nothing, because the wrong days are bigger.

OWNER'S TABLE is in 'numbers'. In short: 52 % accuracy earns about 0, 55 % at best about .02 to .07 %/day, 60 % at best .06 (every forecast, 1 day) to .24 (ideal selective, 1 h).

### candidates

### numbers
- OWNER'S TABLE A, act on every forecast. Real PAXG moves of 2026-01-01..2026-11-13 (225 trading days), trend removed, 9 bp a side, %/calendar day at 52 / 55 / 60 % accuracy: 15 min -2.91 / -2.69 / -2.30; 1 h -.69 / -.57 / -.38; 4 h -.15 / -.09 / +.01; 8 h -.07 / -.02 / +.05; 1 day -.01 / +.01 / +.06; 3 days .00 / +.02 / +.04; 5 days .00 / +.02 / +.04. Break-even accuracy: 90 %, 70 %, 59 %, 56 %, 53 %, 52 %, 51.5 %.
- OWNER'S TABLE B, ideal selective forecaster (knows the exact strength of each forecast, trades only when the expected gain beats the cost; accuracy is still counted over all blocks), same data, 52 / 55 / 60 %: 15 min .00 / .00 / .19; 1 h .00 / .05 / .24; 4 h .00 / .06 / .22; 8 h .01 / .07 / .19; 1 day .00 / .04 / .12; 3 days .01 / .03 / .07; 5 days .02 / .04 / .08. This is an upper limit for that skill. At 60 % on 1 h it trades 1.2 times a day, acts on 29 % of the hours and is right 68 % of the time on them. With 7.5 bp maker cost: 1 h .00 / .07 / .29, 4 h .00 / .07 / .24, 1 day .00 / .05 / .12.
- Accuracy needed for .3 %/day in 2026: every forecast: 15 min 94 %, 1 h 77.6 %, 4 h 74.2 %, 8 h 76.4 %, 1 day 85.8 %, 3 days and longer impossible. Ideal selective: 15 min 62.3 %, 1 h 61.2 %, 4 h 62.8 %, 8 h 64.8 %, 1 day 75.1 %, 3 days and longer 99 % or impossible.
- Perfect-foresight ceiling at 9 bp, %/calendar day for 1 h / 4 h / 1 day blocks: design high vol (gold) 1.07 / .66 / .35; check high vol (real PAXG) 1.35 / .83 / .39; check above 30 % (real PAXG) 2.00 / 1.17 / .55; all of 2026 (real PAXG) 1.34 / .83 / .41; calm days before 2025-07 .55 / .38 / .21. High volatility raises the ceiling about 2 times.
- Days: 20-day vol above 20 %: design 481 (30 spells), check 242 (5 spells). Above 30 %: 64 and 52. 5-day vol above 20 %: 455 and 199. Above 30 %: 93 and 44. Holding gold per calendar day in these: design +.025 log (+.033 simple), check -.052 log (-.040 simple), PAXG check -.041 simple.
- MAIN REGIME BY GROUP: median gross alpha design -> check (gold), then median alpha at 9 bp design -> check (real PAXG), %/day. Momentum in -.006 -> -.001, -.054 -> -.064. Momentum out (leave after a fall) -.008 -> +.012, -.079 -> -.056. Breakout -.003 -> +.030, -.037 -> -.015. Crash reversal +.008 -> -.006, -.018 -> -.043. Leave after a spike +.004 -> .000, -.020 -> -.033. Opening range +.002 -> -.023, -.070 -> -.103. Trend 1-20 days -.003 -> .000, -.043 -> -.041. Time of day +.001 -> -.001, -.128 -> -.130. Z-bands long +.007 -> -.008, -.025 -> -.033. Z-bands exit -.011 -> -.031, -.050 -> -.064. Daily pullback .000 -> .000, .000 -> .000.
- BEST SETTING PER GROUP IN DESIGN -> real PAXG in the check, alpha at 9 bp %/day (t), with the design null p for the best t. Momentum 4h>2sd hold 3d +.006 -> -.042 (-1.2), p .62. Leave after 1h fall>1.5sd for 3d +.005 -> +.004 (.4), p .43. Donchian 72h/36h -.010 -> -.004 (-.1), p .80. Buy 1d fall>5sd hold 1d +.012 -> +.023 (.9), p .10. Leave after 1d rise>4sd for 3d +.003 -> +.025 (.8), p .53. NY 08:20 fade -.048 -> -.122 (-4.1), p .48. 3-day trend -.012 -> -.034 (-.9), p .91. Hold 10:00-02:00 NY -.046 -> -.138 (-3.5), p .005. 4h z<-3 +.019 -> -.019 (-.8), p .27. 4h z>2.5 exit +.015 -> -.048 (-1.9), p .18. 2 down days hold 5d +.038 -> -.025 (-.6), p .21.
- Selection does not carry over: the 50 best design settings had mean alpha +.013 %/day and gave -.012 on real PAXG in the check (26 % positive). Rank correlation of gross alpha between design and check is .10 (main regime), .09, .13 and -.03 in the others. Only 1 of 24 settings with t>1 in design also had t>1 in the check.
- Above 30 % (20-day): median alpha -.057 in design, -.087 on PAXG in the check. The 50 best design settings went from +.042 to +.030 (70 % positive), all of it buying dips in January to April 2026. Group averages have no t above 1.3 before costs apart from trend, which was -.116 (t -2.0) on real PAXG in the check.
- After crash hours in high volatility, mean next move in bp, design / check gold: after a 1 h fall >3 sd, next 1 h +5 / +5, next 4 h +3 / -10, next day +7 / -16. After 1 h >4 sd, next day +45 (t 2.1) / -39 (t -1.1). After 4 h >4 sd, next 1 h +1 / +24 (t 1.5, 43 cases). After a 1-day fall >2 sd, next day +24 / -51. A round trip costs 18 bp.
- Power: in the check a rule that is in the market half the time needs about .08 %/day of alpha for t = 2; in design about .04. A true .3 %/day would have shown a t of about 7.

### dead
- Momentum and breakouts after big hours (5 min to 4 h triggers, 4 h to 120 h highs) in high volatility: no gross edge, -.02 to -.06 %/day after costs.
- Buying after crash hours or crash days (2-5 sd, hold 15 min to 3 days): sometimes positive in design, reversed in the check; median -.043 on PAXG.
- Opening ranges of London 08:00 and New York 08:20 / 09:30: 0 of 81 settings positive after costs in design or check.
- Trend filters of 1 to 20 days in high volatility: 1 of 36 positive net of costs in design. Above 30 % the trend average loses .13 %/day before costs in the check (t -2.2, gold).
- Time of day: 0 of 168 windows positive after costs. The strong design effect (10:00-02:00 NY +14.6 bp a day, t 3.2; 02:00-10:00 NY -11.0 bp, t -2.7) was -5.1 and -2.2 bp in the check, so it vanished, and it never covered 18 bp anyway.
- Z-score bands on 15 min to 4 h bars, both buying dips and stepping out of spikes.
- Daily pullbacks (RSI2, n-day lows, down days): median exactly 0; the best design setting went from +.038 to -.025.
- Betting against yesterday in high volatility, tested after the check was open: right 56 % of days, but gross alpha -.002 %/day in design and -.007 in the check (median of 12 clock times), net alpha -.041 and -.042.

### facts
- Being right more often than wrong is not enough. In high volatility the day after a down day rose 59 % (design) and 56 % (check) of the time, but the mean gain was only +6 and 0 bp, because the losing days are larger.
- High volatility raises the possible gain about 2 times (daily sd 184 bp in 2026 against about 90 bp on calm days), but it does not make direction easier to forecast from past prices.
- In 2026 PAXG follows gold inside 5 minutes with correlation .94 (day .998), so signals from gold and fills on PAXG give nearly the same result. The gold history is therefore a fair test bed for today's PAXG.
- The faintest live pattern is dip buying in extreme volatility: z-score of 2 h closes over 100 bars, buy below -2, sell above 0, only when 5-day vol is above 30 %. Alpha per day inside that regime was +.087 (t 1.4) in design and +.234 (t 1.9) on real PAXG in the check. That is 18 trades in 17 years, 4 of them in the check, and one trade (2026-02-02, +1,029 bp net) makes 70 % of the check profit. Spread over all days it is about .03 %/day in the check and .003 in design. The same rule with 20 or 50 bars earns nothing, and the group's best is inside the null (p .45 and .24). It is too rare for a paper test to prove anything in under about 5 years, so I do not list it as a candidate.
- Lower cost does not rescue the rules: the median gross alpha is about 0, so maker orders at 7.5 bp only make the loss smaller.
- Volatility as an on/off switch is not reliable either. Holding gold earned +.025 %/day in high vol and +.022 in calm times before 2025-07, but -.052 and +.210 after.

### errors_found
- 'Gold became 2-3 times more volatile in 2026' is at the high end. Daily-return volatility was 29.3 % in 2026 against 19.0 % (2025), 15.0 % (2024) and 13.0 % (2023), so about 1.5 to 2.3 times. The median 20-day volatility was 22.8 % against about 13 %, or 1.7 times. Only 23 % of 2026 days were above 30 %. This has no effect on past results, but expectations built on 3 times are too high.
- The design spells named in the task are mostly not high volatility by the task's own rule. Only 14 % of days in 2009 (March to December) and 18 % in 2016 had 20-day vol above 20 %. I used the volatility rule itself instead of the calendar spells. It also catches parts of 2010, 2012 and 2021.
- Real PAXG has no day with 20-day vol above 30 % before 2025-07, so the 30 % regime cannot be tested on the real token before the check period. Only the gold proxy has those days (64 days, 5 spells).
- I did not check the Freeze 7 and Freeze 8 numbers; that is outside my question.

### trials
5208

### doubts
- The check period was opened once for the 11 fixed groups. The crash-hour table, the clock-time test of yesterday's reversal and the stress test of the dip rule were run after that, so they are not clean tests; they only support negative or 'not proven' statements.
- The check is one episode: 5 spells, dominated by January to April 2026. In the 30 % regimes it has 52 and 44 days, so real effects under about .1 to .2 %/day there cannot be seen.
- Edges below about .04 %/day in design and .08 in the check cannot be excluded in the main regime.
- Gold before 2020 is a bid-price file and PAXG did not exist or was thin; design results are gold prices with PAXG costs. Fills are market orders at the last price one minute after the signal, 9 bp a side, with no size effect. In a crash real slippage would be worse.
- Table B assumes perfectly calibrated forecasts and uses thresholds chosen on the same data, so it is a ceiling for that skill, not a forecast. Its simulation noise is about .03 to .04 %/day.
- The accuracy tables have the 2026 trend removed. Holding PAXG itself was -.024 %/day over those days; a rising year would add roughly half of the trend.
- Checks on my own work: no position changed when all later prices were replaced (truncation test on all 973 settings); three rules rebuilt trade by trade from the raw minute files matched the engine within .002 %/day; a planted 30 bp effect was found with t 4.0 (p 0), a planted 15 bp effect with p .03.
- Trial count: 973 settings in 5 regimes (4,865, including calm days), 44 group averages, 72 crash-table cells, 15 accuracy cells, 170 clock variants, 42 dip variants.

### code
All in /tmp/claude-0/s/079399616019/scratchpad/work/g3/regime/
grid.py (5-minute grid on 17:00 New York days, writes grid.npz); base.py (volatility regimes known the evening before); look.py (regime overview); fam.py (the 11 groups, 973 settings); evalf.py (costs, alpha, shuffled-block null); test_la.py (truncation test); design.py (d1.txt); check.py (c1.txt, single look at 2025-07..2026-11, gold and real PAXG); ens.py (e1.txt, group averages); event.py (after big hours); ceil.py (perfect foresight); acc.py (accuracy tables); signacc.py (sign accuracy, hour of day); d1rev.py and dip.py (post hoc); verify.py (raw trade-by-trade check); control.py (planted effect); final.py (selection carry-over).
Run order: python3 grid.py; python3 test_la.py; python3 design.py 'rv20>20' des 200; also design.py for 'rv20>30', 'rv5>20', 'rv5>30' and 'rv20<=20' with des 0; python3 check.py; then the others.
Main rules: position in slot i uses prices known before slot i; trade at the last price one minute later; net = position*return - 9 bp*|change|; alpha = net - beta*holding, by trading day, divided by calendar days; null = the days of returns shifted against the signals (random clock shift inside each day for the time-of-day group).
acc2.py is an unused stub. The run for 7.5 bp and for the 30 % regime was an inline script with the same method as acc.py and is not saved.
