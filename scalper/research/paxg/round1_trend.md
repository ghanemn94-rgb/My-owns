VERDICT Trend and momentum do not work as a timing tool for gold after costs. None of about 1,140 design settings beat holding convincingly: best trend alpha t 1.9, best of any setting 3.1, and pure chance gives up to about 3.0. On average the trend rules had negative alpha in 2020-25. On real PAXG every trend rule earned less than holding and none had positive alpha.

Two weak effects have the same sign in all three periods (2001-09, 2009-19, 2020-25). First, hold less when gold volatility is high. Second, be fully invested during a pullback inside an uptrend. Combined (candidate J) they give about 0.004-0.006 %/day (roughly 1.5-2 % a year) above a constant holding of the same beta. Pooled t is 2.95, which is not above noise for this many trials.

J earned 0.028 %/day on PAXG 2020-09..2025-06 after 9 bp per side (10.1 % a year, Sharpe 0.90, max drawdown -17.6 %). Holding earned 0.0325 %/day (11.3 %, 0.79, -21.5 %). So J earns LESS money than holding with less risk; it is a size rule, not a profit engine. The target 'higher return than holding at the same or lower drawdown' was not reached by anything on PAXG.

I would bet on 0.010-0.025 %/day for J, almost all of it from gold's own drift. That is 12 to 30 times below the 0.3 % a day dream. Nothing in this family can come near 0.3 %/day in PAXG spot without leverage. Anyone holding PAXG must accept that gold fell 45 % (2011-09 to 2015-12) and stayed under water until 2020-07. J still lost 34 % in that period, no better than a constant 69 % holding (-33 %). 
TRIALS 1140 20

## CAND J: volatility target 10 % + full size in an uptrend pullback (best risk/size rule; long or cash, spot)
- rule: Data: XAUUSD 1-minute (only as signal). Daily close C = last XAU price before 17:00 New York, Mon-Fri (session 18:00-17:00 NY; ignore stub sessions with fewer than 30 minutes of data). Need at least 260 closes, better 500.
(1) vol = population standard deviation of the last 60 daily log returns x sqrt(252). target = min(1, 0.10/vol). Base weight w stays as it is and changes to target only if |target - w| >= 0.10, or if target = 1 and w is not 1.
(2) RSI14 with Wilder smoothing: U += (max(dC,0)-U)/14, V += (max(-dC,0)-V)/14, RSI = 100*U/(U+V), run over the whole history. Pullback state switches ON when RSI14 < 40 and C > simple mean of the last 200 closes; it switches OFF when RSI14 > 50.
(3) Fraction of capital in PAXG = 1 while the pullback state is ON, else w. The rest is cash. Never above 100 %, never short.
Execution: decide at the 17:00 NY close, trade PAXG at the first trade at or after 17:01 NY the same day, Friday included. In the XAU test the fill is the first price after 18:00 NY. Turnover is about 1.1 full round trips a year, in about 11 small weight changes a year. The backtest holds the fraction constant day by day and does not charge the tiny drift rebalancing.
- code: /tmp/claude-0/s/079399616019/scratchpad/work/g/trend/final.py (series("J vol10 + pullback","paxg") or "xau" returns the calendar-day series; rebuild() is an independent plain-loop version that gives identical weights)
- design: XAU 2009-03..2019-12, 9 bp: 0.0165 %/day, CAGR 5.5 %, Sharpe 0.53, max DD -34.0 %, t 1.76, 1.1 round trips/year, average exposure 0.76, beta 0.69, alpha 0.0055 %/day t 2.02. A constant weight of 0.69 gives 0.0110 %/day, Sharpe 0.37, DD -32.6 %, so the drawdown is not better than simply holding less.
Extra block 2001-09..2009-02 (GC_F closes, one full day of delay): 0.0377 %/day, CAGR 13.9 %, Sharpe 1.11, DD -15.0 %, alpha 0.0086 t 1.91.
- confirm: XAU 2020-01..2025-06: 0.0351 %/day, CAGR 12.9 %, Sharpe 1.07, DD -17.0 %, t 2.5, exposure 0.75, beta 0.74, alpha 0.0044 %/day t 1.43. HONESTY: the two parts were frozen before the confirm period was opened, but their combination J was formed AFTER seeing the confirm results of the parts. All three blocks pooled: 0.0274 %/day, CAGR 9.8 %, Sharpe 0.85 against 0.70 for holding, alpha 0.0061 %/day, t 2.95 (block bootstrap t 3.3).
- paxg: Real PAXG 2020-09..2025-06. 9 bp: 0.0281 %/day, CAGR 10.1 %, Sharpe 0.90, DD -17.6 %, beta 0.74, alpha 0.0040 %/day t 1.45. 15 bp: 0.0277 %/day, CAGR 9.9 %, alpha 0.0036 t 1.31. One day later: 0.0280, alpha t 1.33. 60 minutes later: 0.0278, alpha t 1.33.
By year, J / hold: 2020 (Sep-Dec) 2.0/-1.5, 2021 -3.7/-5.4, 2022 0.4/0.4, 2023 8.8/10.4, 2024 25.9/29.5, 2025 H1 17.7/25.7 %.
Perp version (proxy on spot prices, 6 bp, 3 % a year funding): 0.0221 %/day, alpha -0.0020 (t -0.7). Funding eats the whole edge, so use spot.
- hold: XAU 2001-09..2009-02: 0.0496 %/day, 17.5 %/y, Sharpe 0.92, DD -30 %. XAU 2009-19: 0.0159 %/day, 4.7 %, 0.37, -44.7 %. XAU 2020-25: 0.0417 %/day, 15.0 %, 0.96, -21.4 %. PAXG 2020-09..2025-06: 0.0325 %/day, 11.3 %, 0.79, -21.5 %.
- robustness: Plateau: 120 neighbours (vol target 8-15 %, vol window 20-120, RSI entry 35/40/45, exit 50/55); 93 % have positive alpha in all three blocks. Median alpha t 1.7 (2001-09), 1.5 (2009-19), 0.9 (2020-25).
Closing hour moved through 8 clock hours: alpha positive in all 8 in both periods (design t 0.9-2.4, confirm t 1.0-2.1).
Leave one year out: lowest pooled alpha t 2.60 (without 2011).
Alpha by year is positive in 17 of 25 years. It loses in slow bear markets: 2012 -0.8, 2013 -2.0, 2014 -3.5, 2015 -0.6 %.
Without the best 1 % of gold days: design 0.0017 %/day (hold -0.0065), confirm 0.0172 (hold 0.0180).
A t of 2.95 over about 1,140 trials is not proof.
- honest_expectation: 0.010 to 0.025 %/day (about 4-9 % a year). Of this only 0.002-0.006 %/day is skill; the rest is gold's drift and can be negative for years.
Bootstrap of 2001-2025: one-year return 10/50/90 % = -5/+10/+26 %, loss year 20 %, yearly max DD median -9 %, 1-in-10 -15 %, 1-in-100 -22 %. Five-year max DD median -15 %, 1-in-10 -24 %, 1-in-100 -34 %.
If gold only drifts 4 % a year: median 4 % a year, loss year 35 %, five-year DD 1-in-10 -32 %, 1-in-100 -45 %.
- worth_sealed_test: True

## CAND B: volatility target 10 % alone (frozen before confirm; simplest size rule)
- rule: Same data, clock and fills as J. Weight = min(1, 0.10 / annualised standard deviation of the last 60 daily log returns), changed only when the target differs from the held weight by at least 0.10 (or when the target reaches 1).
- code: /tmp/claude-0/s/079399616019/scratchpad/work/g/trend/final.py (series("B vol target 10%", ...)); definition in /tmp/claude-0/s/079399616019/scratchpad/work/g/trend/strat.py
- design: XAU 2009-19: 0.0123 %/day, CAGR 4.0 %, Sharpe 0.42, DD -34.7 %, t 1.40, 0.4 round trips/year, exposure 0.73, beta 0.65, alpha 0.0020 %/day t 0.77. 2001-09: 0.0345 %/day, 12.7 %, Sharpe 1.14, DD -13 %, alpha 0.0080 t 2.2.
- confirm: XAU 2020-25: 0.0318 %/day, CAGR 11.6 %, Sharpe 1.03, DD -16.5 %, exposure 0.72, beta 0.70, alpha 0.0028 %/day t 1.03. Pooled alpha 0.0040 %/day t 2.15.
- paxg: 9 bp: 0.0261 %/day, CAGR 9.3 %, Sharpe 0.87, DD -17.0 %, alpha 0.0028 t 1.16. 15 bp: 0.0259, alpha t 1.09. One day later: alpha t 0.99.
- hold: Same as in J: PAXG 0.0325 %/day, 11.3 %, Sharpe 0.79, DD -21.5 %.
- robustness: Close-to-close volatility with windows 40-120 days and targets 8-20 % gives design alpha t 0.3-1.3; 60 days is the best window. Better volatility forecasts from intraday data (30-minute realised, HAR) predict volatility better but do NOT give more return (alpha t -1.0 to 1.3), so the exact window is partly luck. Alpha negative in 2012-2016. In 2011-15 the drawdown was the same as a constant 70 % holding (-35 against -33 %).
- honest_expectation: 0.009-0.022 %/day at 70 % average exposure, of which 0-0.004 is better than a constant 65-70 % holding.
- worth_sealed_test: False

## CAND E: pullback in an uptrend alone (frozen before confirm; rare trades)
- rule: Same data, clock and fills as J. Buy 100 % PAXG when RSI14 (Wilder, daily 17:00 NY closes) < 40 and the close is above the 200-day mean. Sell everything when RSI14 > 50. Otherwise cash.
- code: /tmp/claude-0/s/079399616019/scratchpad/work/g/trend/final.py (series("E pullback in uptrend", ...))
- design: XAU 2009-19: 0.0092 %/day, CAGR 3.3 %, Sharpe 0.71, DD -7.4 %, t 2.33, 2.2 trades/year, exposure 0.11, beta 0.09, alpha 0.0077 t 2.05. 24 trades, mean gross 166 bp, 83 % winners, 13 sessions held. 2001-09: 21 trades, mean 116 bp, 86 % winners, alpha t 0.4.
- confirm: XAU 2020-25: 0.0096 %/day, CAGR 3.4 %, Sharpe 0.68, DD -6.3 %, alpha 0.0053 t 0.93. 12 trades, mean gross 175 bp, 83 % winners. Pooled alpha 0.0056 %/day t 1.92.
- paxg: 9 bp: 0.0061 %/day, CAGR 2.2 %, Sharpe 0.53, DD -5.2 %, alpha 0.0036 t 0.70. 11 trades, mean gross 115 bp, 73 % winners. 15 bp: 0.0054 %/day.
- hold: PAXG 0.0325 %/day; E is in the market only 11 % of the time.
- robustness: Grid of 81 settings: median design alpha t 0.63, best 3.12; median confirm alpha t about 0.5; no rank correlation of settings between the periods (-0.05), so the exact parameters mean nothing. One day of delay does not hurt.
Closing hour shifted over 12 hours: Sharpe 0.43-0.79.
BUT an event study with fixed horizons shows no clear entry effect: 10 sessions +40 bp over the uptrend average, t 1.3; 20 sessions +95 bp, t 2.0; in 2001-09 about zero. The high win rate comes from the exit (sell after recovery), and the worst paper loss inside a trade was about -7.5 %.
- honest_expectation: 0.003-0.008 %/day as a stand-alone rule; only useful as an add-on to a partly invested position (J).
- worth_sealed_test: False

# DEAD
- Time-series momentum, moving averages, crosses, Donchian channels, hysteresis bands, multi-horizon averages (115 settings, 5-252 days, long or cash, 9 bp): design alpha t at most 1.45. Momentum over 5-31 days earned 0.002-0.008 %/day against 0.016 for holding. Average of 14 horizons: design 0.0104 %/day, alpha t 0.37; confirm 0.0231 against 0.0417 for holding, alpha -0.0073 t -1.41; PAXG 0.0188 against 0.0325.
- Best looking trend rule of design, 126-day momentum x vol target 15 %: design 0.0194 %/day, Sharpe 0.66, DD -22.5 %, alpha t 1.90. Confirm 0.0267 against 0.0417 for holding, DD -24.2 % (worse than holding), alpha t -0.46. PAXG 0.0218, alpha t -0.17. Dead.
- Trend ensemble (126-252 days) x vol target 15 %: design Sharpe 0.53, alpha t 1.51; confirm alpha t -0.75; PAXG alpha t -0.49. With the pullback add-on (F): design alpha t 2.07, confirm -0.23, PAXG -0.14.
- Donchian 40/20: design Sharpe 0.56, DD -16 %, alpha t 1.36, but the neighbours fall to Sharpe 0.19-0.38; confirm alpha t -0.48, PAXG 0.0165 %/day alpha t -0.08.
- Uptrend AND low volatility only (126-day momentum > 0, vol60 < 16 %): design 0.0198 %/day, Sharpe 0.81, alpha t 2.39 (neighbourhood median 1.4); confirm alpha 0.0010 t 0.11; PAXG 0.0188 %/day, alpha t 0.44.
- Weak close effect ('close in the lowest 30 % of the day range, hold to the next day'): does not exist in gold. Net design -0.0254 %/day, t -3.3 at 9 bp, about 55 round trips a year. Gross, by closing hour: next 24 h after a weak close averages -4 to +5 bp at all 24 clock hours, and the difference from the mean is never above t 0.7. In the 09:30-16:00 NY range the low 30 % is followed by -0.8 bp overnight, the high 30 % by +6.7 bp. The opposite of equities.
- RSI(2) < 5/10/20/30, 1-4 down days, new 3-20 day lows, Bollinger dips without a trend filter: all lose against holding (net alpha t -0.5 to -3.7). With a 200-day filter RSI(2)<10 exit>70 had t 1.7 in design but alpha -0.0109 %/day (t -1.5) in 2001-09.
- Pullbacks on 1, 2, 4, 8, 12-hour bars inside a daily uptrend (200 settings): 1-2 hour bars gross -5 to +6 bp per trade against 18 bp cost; 8-12 hour bars gross 36-134 bp but only 1-7 trades a year, best net t 1.8.
- Hourly momentum: the sign of the last 23 trading hours has gross alpha 0.023 %/day (t 3.6) in design, but that is about 3 bp per round trip with 264 round trips a year; net -0.10 %/day on spot, dead even with perp maker fees. Momentum and breakouts of 1-3 hours are negative gross (alpha t -1.3 to -3.3).
- ATR trailing stops after 20/55/100-day breakouts (3, 5, 8 ATR): alpha t -1.0 to +0.8.
- Monthly or weekly decisions: monthly 126-day momentum looks good in design (0.0216 %/day, alpha t 1.92), but monthly 63/189/252-day are 0.005/0.010/0.013. A single lucky horizon.
- Other markets as trend filter (dollar index with corrected dates, TIP, IEF, 10-year yield, SLV, GDX, SPY, HYG; 63/126/200 days; votes of gold + dollar + TIP; GDX/gold): 33 settings, best design alpha t 1.14, median in confirm -0.57, best design decile 0 % positive in confirm.
- Drawdown rules: leave gold when it is 5/10/15/20 % below its 63/126/252/504-day high: 20 settings, median design alpha t 0, all with negative alpha in confirm. CPPI with a floor below the one-year high (final versions): pooled alpha 0.0007-0.0012 %/day, t 0.4-0.6, i.e. the same as holding less.
- Avoiding or buying after shocks (|move| > 1.5-2.5 sd, 1/5/10 days): alpha t -2.9 to +0.9. Selling when over-extended above the 50/100/200-day mean: design alpha t -1.2 to +1.5, no plateau.
- Long/short perp at 1x: 126-day momentum with vol target gives confirm 0.0169 %/day before 0.0056 funding, DD -34 %, alpha t -0.3; Donchian long/short -0.005 %/day in confirm. The short side loses to gold's drift.

# FACTS
- DATA DEFECT found and reported: Yahoo daily files of futures (*_F) and DX_Y_NYB are dated one day EARLY in US summer time (GC_F against XAU 13:00 NY: return correlation 0.43 as stored, 0.98 after repair). gl.fdaily fixes it. All my numbers use repaired dates.
- Mass check of 616 settings, no selection. Rank correlation of alpha t between 2009-19 and 2020-25: trend 0.16 (median confirm alpha t -0.60), other markets -0.20, volatility size 0.03 (median confirm +0.26), dips 0.62 (partly because expensive rules lose in both). Best design decile in confirm: trend 24 % positive, volatility size 88 %, dips 87 %.
- Noise level: with circularly shifted returns the best of 389 settings reaches net alpha t 2.1 (median) and 3.0 (95 %). The real maximum over those 389 was 2.05.
- In 2001-09 the slope of next returns on past 42-252-day momentum was NEGATIVE (t -2.3 to -2.8), in 2009-19 about zero. Gold has a drift that comes in bursts, not a usable daily trend effect.
- State table, bp per session: uptrend + low vol 8.2 (2001-09) and 7.1 (2009-19); uptrend + high vol 2.2 and -0.9; downtrend + low vol 20.3 and -2.0; downtrend + high vol 14.6 and -1.4. Only 'less in high volatility inside an uptrend' repeats. It is why a volatility target helps a little.
- Volatility of gold is well predictable: correlation of log forecasts with the realised variance of the next 21 sessions is 0.69 for 60-day close-to-close and 0.75 for HAR on 30-minute data. Use HAR for risk limits, but it does not improve return.
- Size choice, pooled 2001-09..2025-06 (%/day, CAGR, Sharpe, max DD). 100 % hold: 0.0324, 10.9 %, 0.70, -45 %. Constant 70 %: 0.0227, 7.9 %, 0.70, -33 %. Constant 50 %: 0.0162, 5.7 %, 0.70, -24 %. Vol target 8 %: 0.0181, 6.4 %, 0.76, -27 %. 10 %: 0.0238, 8.4 %, 0.80, -35 %. 12 %: 0.0273, 9.6 %, 0.79, -38 %. 15 %: 0.0301, 10.5 %, 0.76, -41 %. J: 0.0274, 9.8 %, 0.85, -34 %. No rule avoided the 2011-15 bear market; only holding less did.
- What a PAXG holder should expect (bootstrap 2001-2025): one year -8/+11/+33 % (10/50/90 %), loss year 23 %. Five-year max drawdown median -23 %, 1-in-10 -35 %, 1-in-100 -46 %. With gold drift of only 4 % a year: loss year 42 %, five-year drawdown 1-in-10 -44 %.
- PAXG execution at 17:01 NY is easy at this trading frequency: median wait for the first trade 0 minutes, 95 % 3 minutes, max 28. Filling 60 minutes later changes results by less than 0.001 %/day.
- PAXG held the way these rules hold it earns the gold return; the shortfall of PAXG against XAU in the tables (0.0325 against 0.0417 %/day) is because the PAXG file starts in 2020-09, after gold's peak.
- January was positive in all three blocks (+2.5, +1.7, +2.8 % a month; t 2.0, 1.2, 1.9) and June negative in all three (-1.0, -2.3, -0.4). With 12 months tested this is weak, not a finding.
- For the sealed test: J used GC_F daily closes 2001-09..2009-02 as an extra block, so a sealed 2004-2009 gold period is NOT independent for J; only data after 2025-06-30 is. The alpha of J is about 0.6 t per square root of a year, so 1.5 years can only show t near 0.7. The test can expose a failure but cannot prove the rule. Fair pass criteria: Sharpe above holding and alpha above 0 against the beta-matched holding.
- Trial counts: about 1,140 design settings including the 120-setting plateau grid of J. About 20 rules were looked at individually in 2020-25: 8 frozen first, then I, J, size rules and 3 long/short versions. The 616-setting mass check and the J grid also used 2020-25, but nothing was selected from them.
