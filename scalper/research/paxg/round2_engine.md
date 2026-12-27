
### verdict
Yes, but only a little in the recent period. The only idea that beat T1 in both parts and under both fill sets is to let the levels adapt. Each UTC day, take the sell/buy level pair (and one of two fair values) that earned most on paper over the last 90, 180 or 365 days.

Gain over T1 (paired daily difference; 2025H1 is part of 2023-25H1):
- 2020-22: base +.155 %/day (t 8.4), harsh +.065 (t 4.2).
- 2023-25H1: base +.017 (t 1.8; bootstrap 95% range -.002 to +.034), harsh +.020 (t 2.3; range +.004 to +.037).
- 2025H1 alone: base +.011 (t 0.7), harsh +.040 (t 2.1; the bootstrap range includes zero).
- Last 12 months: base -.005 (t -0.4), harsh +.015 (t 1.2).

Level reached in 2023-25H1: base .207 %/day (hold .069, excess .139, t 8.5). Harsh .153 %/day (excess .085, t 5.8). This does not reach 0.3 %/day.

A fair forward expectation of the improvement is 0 to +.02 %/day. Its main value is protection: T1's 45/0 was picked after seeing all the years, while this rule re-picks its levels using only past data. The fills it gets worse than T1 on are few: it matched or beat T1 in nearly every stress test.

Rungs, other half-lives, time stops, market exits, trend, weekend and FOMC rules did not improve T1.

### recommended_spec
RULE A (adaptive levels). Long PAXG or USDT, no borrowing, 24/7.

1) At the end of each minute j:
- X = last XAUUSD bid 1m close (frozen when gold is closed). P = last PAXGUSDT close. q = 10000*ln(P/X).
- S1 = EMA of q, half-life 1440 minutes, updated only in minutes with both a PAXG trade and a fresh XAU bar.
- S2 = EMA of q, half-life 120 minutes, updated in every minute with a PAXG trade, weekends included.
- Both EMAs are bias-corrected at the start.
- Fair0 = X*exp(S1/1e4). Fair1 = X*exp((0.5*S1+0.5*S2)/1e4).

2) Options: 2 fairs x sell level a in {25,35,45,60,80} bp x buy level b in {0,-10,-20} bp = 30 pairs.

3) Paper books: run every pair as an all-in/all-out paper account under two fill sets.
- BASE: quote lag 2 min, price must trade one tick through the limit, taker volume on the right side in that minute >= 2,000 USD, 7.5 bp a side.
- HARSH: lag 5 min, 3 bp trade-through, 10,000 USD, 10 bp a side.
- Daily score of a pair = average over the two sets of [ln return of the paper account minus ln return of holding PAXG].

4) Capital is split into 3 equal rungs with look-back W = 90, 180 and 365 days. At 00:00 UTC each rung takes the pair with the highest summed score over the last W complete days. With fewer than W days it uses what exists; with fewer than 30 days it uses Fair0 45/0.

5) Orders, re-priced each minute from data at least one full minute old:
- If the rung is long: sell limit at ceil_to_tick(Fair*exp(a/1e4)).
- If the rung is in cash: buy limit at floor_to_tick(Fair*exp(b/1e4)).
- No stop, no time stop, no market orders. Rungs are rebalanced to equal size daily.

6) Safety switch, which never triggered in development: if the best trailing score is <= 0, hold PAXG and place no sell order.

Live, score the paper books on the fills you really observe if they are worse than BASE.

If you want no adaptation at all, use one account with Fair1 and fixed 45/-10. It is slightly better than T1 in both parts and both sets (numbers below), but that pair was picked with hindsight.

### code
All files are in /tmp/claude-0/s/079399616019/scratchpad/work/g2/engine

- /tmp/claude-0/s/079399616019/scratchpad/work/g2/engine/final.py is the recommended rule. `from final import *; d,R,H,s=series(F=BASE)` or `F=HARSH` returns UTC days, daily return, daily hold return and the engine object; s.allpos holds the 3 rung positions per minute. `python3 final.py` prints the numbers and runs the truncation test. Daily returns are saved in final_B.npy and final_H.npy.
- /tmp/claude-0/s/079399616019/scratchpad/work/g2/engine/eng.py is the extended engine. `s=E(); s.go(a=,b=,sl=,F=BASE)` runs one account; a and b may be minute arrays, with optional time stop, rising buy level and market exit. s.short() prints a comparison with T1, s.pick() does the walk-forward choice.
- /tmp/claude-0/s/079399616019/scratchpad/work/g2/engine/plain.py is the independent plain-Python ledger in ounces and dollars: `python3 plain.py B` or `H`. cmp.py and cmp2.py compare it with the engine.
- Experiments: r0.py (levels), r1.py (rungs), r2.py (half-lives), r3.py (buy level, time stop), r4.py (volatility, trend, weekend, session), r5.py (market exits), r6.py/r7.py (blended fair), r8.py (trend check), r9.py (half-years), r10.py (volatility plus blend), r11.py/r13.py/r14.py/r15.py/r16.py/r17.py/r18.py/r19.py (adaptive levels, stress, placebo, trade stats), r12.py (cheap side, FOMC), f1.py/f2.py (regressions), d1.py (trade anatomy).

common.py, sim.py and tok.py are unchanged copies from work/g/token.

### numbers
- Fill rules. BASE: lag 2 min, one tick trade-through, 2k USD taker volume, 7.5 bp a side. HARSH: lag 5, 3 bp trade-through, 10k USD, 10 bp. Excess = daily log return minus hold. Drawdowns are on daily closes.
- RULE A, 2020-09-15..2022-12, BASE: .375 %/day, hold -.006, excess .380 (t 14.6), alpha .379 (t 15.7), beta .64, max drawdown -10.7% (hold -21.1%)
- RULE A, 2023-01..2025-06, BASE: .207 %/day, hold .069, excess .139 (t 8.5), alpha .158 (t 10.8), beta .72, max drawdown -7.2% (hold -10.8%)
- RULE A, 2025H1 alone, BASE: .222 %/day, hold .133, excess .089 (t 2.8), alpha .107 (t 3.6), max drawdown -7.1%
- RULE A, 2020-09-15..2022-12, HARSH: .154 %/day, hold -.006, excess .160 (t 7.5), alpha .157 (t 8.6), beta .61, max drawdown -14.0%
- RULE A, 2023-01..2025-06, HARSH: .153 %/day, hold .069, excess .085 (t 5.8), alpha .104 (t 8.4), beta .71, max drawdown -7.8%
- RULE A, 2025H1 alone, HARSH: .191 %/day, hold .133, excess .058 (t 2.1), alpha .074 (t 2.9), max drawdown -7.8%
- T1 45/0, BASE: 2020-22 .221 %/day, excess .225 (t 11.2), alpha .225 (t 11.4), drawdown -10.7% | 2023-25H1 .191, excess .122 (t 7.7), alpha .138 (t 9.5), drawdown -8.7% | 2025H1 .211, excess .078 (t 2.5), alpha .094 (t 3.2)
- T1 45/0, HARSH: 2020-22 .089 %/day, excess .095 (t 6.0), alpha .094 (t 6.2), drawdown -13.8% | 2023-25H1 .133, excess .065 (t 4.7), alpha .080 (t 6.3), drawdown -10.9% | 2025H1 .152, excess .019 (t 0.6), alpha .034 (t 1.2)
- PAIRED A minus T1, BASE: 2020-22 +.155 (t 8.4) | 2023-25H1 +.017 (t 1.8; 20-day block bootstrap 95% -.002 to +.034) | 2025H1 +.011 (t 0.7; -.034 to +.035)
- PAIRED A minus T1, HARSH: 2020-22 +.065 (t 4.2) | 2023-25H1 +.020 (t 2.3; bootstrap +.004 to +.037) | 2025H1 +.040 (t 2.1; -.017 to +.098)
- Last 24 months (from 2023-07), hold .080: A BASE .216 %/day, excess .137, vs T1 +.014 (t 1.3); A HARSH .162, excess .084, vs T1 +.021 (t 2.2)
- Last 12 months (from 2024-07), hold .103: A BASE .227 %/day, excess .124, vs T1 -.005 (t -0.4); A HARSH .189, excess .086, vs T1 +.015 (t 1.2)
- A excess by half-year 2020H2..2025H1, BASE: .346 .841 .352 .289 .063 .145 .086 .216 .158 .089; HARSH: .114 .375 .176 .117 .001 .088 .060 .103 .113 .058
- A trades, 2023-25H1 (range over the three rungs): BASE 220-259 round trips a year per rung, net 19-23 bp each, 72-76% winners, median 4 hours in cash, longest 157 hours, worst -308 bp, 70-74% of the time in PAXG. HARSH 190-224 trips, net 12-17 bp, 66-72% winners, worst -313 bp
- Simple fixed alternative (Fair1, 45/-10), difference to T1: BASE +.011 (t 1.1) / +.017 (t 1.9) / 2025H1 +.004; HARSH +.025 (t 2.8) / +.014 (t 1.8) / 2025H1 +.003
- Single account, 180-day look-back, same 30 options (the best look-back, so a peak): BASE +.157 (t 8.4) / +.025 (t 2.4) / +.018; HARSH +.066 (t 4.2) / +.030 (t 3.3) / +.041 (t 2.2)

### robustness
- Truncation test: data cut at 2021-08-17 07:00, 2023-11-09 13:17 and 2025-04-22 03:00 UTC, both fill sets, all three rungs: 0 minutes with a different position.
- Independent plain-Python rewrite over the full period: daily returns correlate .9996 (BASE) and .9999 (HARSH) with the engine. %/day by part is .3762/.2072/.2221 vs .3754/.2074/.2221 (BASE) and .1531/.1527/.1913 vs .1536/.1528/.1913 (HARSH). 13 and 11 of 1,750 days differ by more than 1 bp, nearly all in 2020-12 to 2021-02. I did not trace each one; the likely cause is a different level pick on near-tied scores.
- Look-back, single account, difference to T1 in 2023-25H1: 45 days +.011 base / +.016 harsh; 90: +.014/+.023; 120: +.016/+.019; 180: +.025/+.030; 270: +.024/+.017; 365: +.010/+.006; 730: +.016/+.002, and 730 is worse than T1 in 2025H1 (-.021/-.035).
- Changing the table (sell 35-80 only; 30/45/60 x 0/-15; 20-100 x +10..-30) or the second fair (weight .33/.5/.67, half-life 60/120/240) keeps all six differences to T1 positive. In 2023-25H1 they range from +.010 to +.029.
- Stress fills with levels chosen as usual (two-account version, 180 days), difference to T1 in 2023-25H1: lag 5 +.015; 10 bp fee +.010; 3 bp trade-through +.013; 50k USD volume +.008; harsh with lag 10 +.014; harsh with 10 bp trade-through -.002.
- If the paper books are scored on the same very harsh fills (10 bp trade-through, lag 5, 10k USD, 10 bp), A earns excess .057 in 2023-25H1 and .062 in 2025H1. T1 earns .032 and -.016.
- Placebo: moving the chosen level path to a random other date (60 draws) gives mean excess .116 base / .046 harsh in 2023-25H1, against .139 / .085 for the real path. None of the 60 placebos matched it, so the recent level choice carries real information.
- Scoring matters. In a single 180-day account in 2023-25H1, scoring on HARSH only gives +.007 base / +.027 harsh; scoring on BASE only gives +.018 base / +.001 harsh. That is why the average of the two is used.
- Concentration: dropping the best 1% of days, the 2023-25H1 difference to T1 falls from 1.7 to 0.4 bp/day (base) and from 2.0 to 0.9 bp/day (harsh). The difference is positive in 63% / 73% of months. The excess over hold is positive in 97% / 93% of months.
- Quarterly difference to T1 for the last four quarters: base -0.3, -3.4, -0.7, +2.7%; harsh -0.1, -1.8, -2.0, +9.1%. The 2025H1 harsh gain comes from one quarter.

### dead
- (1) Rungs at different sell levels: the mean is just the average of the single levels. 40/60/80 at buy 0: base -.042 / -.011, harsh -.004 / +.005 vs T1. Rungs only help 2025H1 (+.010 / +.033), because wider levels worked better there.
- (2) Other half-lives (.5, 2, 3 days), averages of 1/3/7, .5/1/3 and 1/3 days, and premium updated on weekends: all within about +/-.015 of T1. No gain.
- (2) Gold's lead in the last 5-60 minutes: real in regressions, but mostly under 2 bp per standard deviation at 60 minutes in the full sample and close to nothing in 2025H1. Not tradable on its own.
- (3) Buy level: -10 helps harsh (+.028 t 4.7 / +.012 t 2.3) and is neutral in base. -20 and -30 lose in base. +10 is worse in both parts.
- (3) Buy level rising with time: no gain over a flat level. Market buy after 12 h costs .06-.08 %/day, after 24 h .03-.05, after 48 h about .01 more than having no stop; after 96 h it makes no difference.
- (4) Gold trend (50/100/200-day mean): looks good in 2020-22 (+.067, t 4.3) but the same lower levels help just as much there when gold is in an uptrend, so it is an effect of the era, not of the trend. In 2023-25H1 it adds +.001 to +.004. 1-day and 5-day momentum: nothing.
- (4) Sell level scaled with gold volatility: +.006 to +.011 on average, too small to justify a parameter, and nothing on top of the adaptive levels. Scaled with PAXG's own dispersion: no better, or worse.
- (4) No trading on weekends loses .015-.04 %/day. Different weekend, Asian or US-hours levels: no consistent gain. Pausing during the 17-18 NY break: slightly worse.
- (4) Cash after a negative FOMC reaction (17 events): loses .02 %/day on top of T1. Pausing orders around the statement: no effect.
- (5) Market sale at 60/80/100 bp rich on top of the limit order: no effect or slightly worse. Market sales instead of limit sales: clearly worse (base -.036 to -.082 in 2023-25H1).
- Cheap-side account (cash by default, buy at -45, sell at fair): base alpha is good (.247 / .089), but it trails hold in 2025H1 and loses money there under harsh fills. It would lower drawdown, not raise return.
- Choosing the best fixed levels on 2020-22 only (Fair1, 25/-20) would have been worse than T1 in 2023-25H1: base -.004, harsh -.031.

### facts
- The richness of PAXG has a fast and a slow part. Over the next 1-4 hours roughly 40-55% of the gap to the 1-day average closes, but the target is not the 1-day average. Averages of the last 15 minutes to 4 hours carry about three quarters of the weight, in both parts. That is the reason for Fair1.
- Anatomy of a T1 trade in 2023-25H1 (base): 38 bp gross = sold 44 bp rich, bought back at about -1, minus 1.4 bp gold rise and 5.2 bp rise of the slow premium while in cash. In 2025H1 gold rose 6.6 bp per trade while in cash, and gross fell to 29 bp.
- The best level moves with the era: 25/-20 to 35/-10 in 2020-22, 35-55 in 2023-24, 60-80 in 2025H1. No fixed level is best throughout. This is what the adaptive choice exploits.
- Levels chosen for the last development day (2025-06-30): 60/-20, 80/-20 and 60/0, all on Fair0.
- The BASE rule is weak wherever the tick is 0.01 USD, because one tick through is then almost a touch. The engine uses 0.01 before 2021-10 and from 2025-05. In the data, prices are whole dollars from at least mid-September 2021 until 2025-05-15, and the smaller tick starts on 2025-05-16.
- With the correct tick for 1-15 May 2025 the results barely move: A 2025H1 excess .085 base / .056 harsh, T1 .087 / .021. The base advantage in 2025H1 is then zero.
- PAXG volume in this data was about 1.5-3.2 million USD a day in 2023-24 and 11 million a day in 2025H1.
- Nothing after 2025-06-30 was read. No memory notes were opened or used.

### trials
314

### doubts
- The gain over T1 since 2023 is small and only borderline significant (t 1.8 base, 2.3 harsh) after about 314 settings, all on data that had already been seen. In the last 12 months it is zero under base fills. The large gain is in 2020-22, mostly 2021, and should not be expected again.
- The rule often picks tight levels (25/-20), which depend most on the fill model. If real fills are worse than BASE and the paper books do not know it, it will trade too tightly: scoring on BASE while living in HARSH removes the whole gain in 2023-25H1. The paper books must be calibrated on real fills.
- A 1-minute bar model cannot see queue position or who gets filled when gold jumps. The tick researcher's result should overrule both fill sets.
- The fills assume the whole rung trades at once if taker volume in that minute is at least 2k or 10k USD. At 50k USD the 2023-25H1 excess falls to about .041 %/day (T1 .033), so the edge is small for larger accounts.
- The edge itself is shrinking: the base excess was .38 in 2020-22, .14 in 2023-25H1 and .09 in 2025H1. In 2025H1 the 95% range for the harsh excess includes zero (-.010 to +.110).
- Rule A is more complex than T1: 60 paper accounts a day and three rungs, so there are more ways to go wrong live. If simplicity matters more, fixed 45/-10 on Fair1 gave about the same gain since 2023, but it was chosen with hindsight.
- Everything depends on a live XAUUSD price with less than 2-5 minutes of delay that matches the history used here. Weekend quotes rest on a frozen gold price; a large Monday gap would hit a rung that is in cash. The worst single trade was -462 bp.
