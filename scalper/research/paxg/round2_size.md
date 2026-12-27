
### verdict
DOES IT MAKE 0.3 % A DAY? No. Bought with your own money only (no borrowing, no short), the PAXG rule averaged 0.19 % a day in Jan 2023 - Jun 2025 with normal fills and 0.13-0.15 % with harsh fills. 0.069 % of that was simply gold going up. The rule's own part was 0.12 % (normal) or 0.065-0.084 % (harsh), and it has been shrinking: 45/0 with harsh fills added only 0.019 % a day in the first half of 2025. The only calendar periods that averaged 0.3 % were 2020 (Sept-Dec, 0.300) and 2021 (0.308), with normal fills only. For the future I would plan on 0.04-0.10 % a day, about +15 % to +45 % in a middle year. If the effect dies, you are left with gold, minus about one third of its swings. In 10,000 simulated years per case, none compounded at 0.3 % a day. Borrowing 2-3 times your money lifts the backtest average above 0.3 %, but that is not skill: it multiplies the same small profit and all the losses. With gold at +8 % a year and half of today's effect you would need 4.2x leverage, with drawdowns of 36-56 %.

(A) EARNINGS AND RISK, T1 at 1x, Jan 2023 - Jun 2025
- 45/0 made +454 % in total (harsh +229 %), 60/0 made +437 % (harsh +291 %), and holding made +82 %.
- For 45/0 with normal fills the worst day was -4.3 %, the worst week -5.9 % and the worst calendar month -1.5 % (-3.2 % since 2020). The worst drawdown was -8.7 %, and the longest time below a previous high was 161 days.
- Over the whole of 2020-25 the drawdown was -10.7 % to -14.5 % with 161 to 303 days under water. Holding had -21 % and 634 days.
- It trades on 41 % of days (60/0: 30 %), with about 193 round trips a year (60/0: 118), and sits in cash 21 % of the time (60/0: 16 %).
- 79 % of sell-and-buy-back trades win (60/0: 83 %); harsh 71 % and 79 %.
- 60/0 is the more solid of the two. It loses less when fills get worse, trades less and held up in 2025.
- Size limit: the extra gain over holding falls from 0.122 % a day at 1k USD to 0.101 at 5k, 0.086 at 10k, 0.069 at 20k, 0.048 at 50k and 0.036 at 100k (45/0, normal fills).

(B) WHAT WOULD REACH 0.3 %
- Perfect hindsight of the gap, trading at the minute's closing price, gives 2.05 % a day of gap movement in 2023-25 but only 1.13 % in money. Needing 10k USD of volume it is 1.23 and 0.73. At the worst price of each minute with 10k volume it is 0.65 and 0.21, and in 2025H1 the money part is -0.02.
- So even a perfect gap trader who gets the poor side of each minute does not reach 0.3 % extra. The real rule captures 0.129 (normal) or 0.080 (harsh), which is 6 % or 4 % of the optimistic ceiling. The best fixed limits chosen with hindsight add no more than 0.123 % (normal) or 0.090 % (harsh) in 2023-25.
- Long/short on the REAL perpetual (92 days, Apr-Jun 2025) made 0.157-0.169 % a day with normal fills and 0.024 to 0.186 with harsh fills. The spot stand-in had suggested 0.32-0.38 for the same days (harsh 0.13-0.28), so its older numbers (0.37-0.41 for 2023-25) are at least about twice too high. A short is also dangerous: on 2024-04-13 PAXG jumped 18 % in one minute. A 1x short lost 40 % within the day and a 2x or 3x short was wiped out.
- Being 2-3x long when PAXG is cheap passes 0.3 only in some versions. With harsh fills it is no better than plain leverage of the same average size in 2025H1.
- Overlays: none of the three helps on top of T1. The weekend rule hurts in 2023-25, FOMC adds nothing there, and J only cuts size.

### recommended_spec
Trade at 1x, long or cash, with no lever and no overlay.
1. RULE: T1 60/0 rather than 45/0 (my preference on robustness; both were already seen in round 1).
   - Fair value = last XAUUSD bid 1-minute close x exp(slow premium).
   - Slow premium = exponential average of ln(PAXG/XAU), half-life 1440 minutes, updated only in minutes when gold is open and PAXG traded.
   - Default is fully in PAXG. A resting sell limit sits at fair x exp(0.0060), rounded up to the tick. After it fills, a resting buy limit sits at fair, rounded down to the tick.
   - Re-price every minute from data that is 1-2 minutes old. Run 24/7, with the gold price frozen while gold is closed. Post-only orders.
2. SIZE: at most about 10k USD (extra over holding 0.086 %/day normal, 0.052 harsh in 2023-25) and never above 50k (0.053 and 0.027). A smaller account does better per dollar.
3. PLANNING NUMBERS TO SHOW THE OWNER: 0.04-0.10 % a day. Expect a year between about -11 % and +79 % if gold drifts +8 % (5 % to 95 % range over the two non-zero effect cases), a drawdown of about 10 % in a normal year and 16-25 % in a bad one, and up to 10 months without a new high.
4. FOR THE COORDINATOR: watch the extra return over holding, not total profit, because gold's own rise hides decay. The 'gap gain' (movement of the gap captured minus fees, ignoring what gold did meanwhile) is a second useful measure.
5. DO NOT USE: shorting, margin, perpetual leverage, weekend(), fomc() or J on top. Borrowing and shorting are also outside the brief (spot, long or cash).
6. If the owner still insists on borrowing: 2x T1 60/0 gave 0.356 %/day normal and 0.287 harsh in 2023-25, but only 0.157 harsh in 2020-22. The deepest drawdown was -31 to -32 %, and under gold +8 % and half effect it is worth 0.148 %/day, not 0.3.

### code
Folder /tmp/claude-0/s/079399616019/scratchpad/work/g2/size. Run each file from inside that folder, with POLARS_MAX_THREADS=2, NUMBA_NUM_THREADS=2 and NUMBA_CACHE_DIR=$PWD/nbc. Each run took well under 100 s.
- /tmp/claude-0/s/079399616019/scratchpad/work/g2/size/lev.py: the account simulator. It reuses the round-1 fill engine in work/g/token/tok.py unchanged. s=Sys(); sl=s.sleeve(60,0) (add **HARSH for harsh fills); x=s.run(s.events([(weight_when_long,weight_when_out,sl)],cost),rate=.08,mm=.0909). x['R'] = daily returns from 2020-08-28 (days s.D). Also returned: liquidation time, smallest margin, interest, fees, funding, daily low equity. boot(r) = one-year block bootstrap. HARSH = 5 minutes lag, 10,000 USD taker volume, price 3 bp through the limit.
- /tmp/claude-0/s/079399616019/scratchpad/work/g2/size/part.py: partial(s,a,b,cap,share,lag,fee) = T1 with partial fills, for account sizes.
- /tmp/claude-0/s/079399616019/scratchpad/work/g2/size/a1.py: year and month tables and trade statistics; writes series.pkl. a2.py = an older capacity run without weekends (part.py replaces it). a3.py = one-year bootstrap (run a1.py first).
- /tmp/claude-0/s/079399616019/scratchpad/work/g2/size/b1.py: hindsight ceiling. b2.py = best fixed limits per year. b3.py = plain leverage and 'more when cheap'. b4.py = long/short on the spot stand-in. b5.py = real perpetual with funding.
- /tmp/claude-0/s/079399616019/scratchpad/work/g2/size/ovx1.py and ovx2.py export the round-1 overlays; c1.py puts them on top of T1. c2.py = independent leverage check, leverage with size, forward table, gold stress. c3.py = stand-in against the real perp on the same days, matched-exposure test, truncation test.
Saved output: b1.txt, b3.txt, b4.txt, b5.txt in the same folder.

### numbers
- DEFINITIONS. %/day = plain average per calendar day. Excess = log return above holding. Normal fills = maker 7.5 bp a side, 2 minutes lag, price one tick through the limit, at least 2,000 USD taker volume in that minute. Harsh = 10 bp, 5 minutes lag, 3 bp through, 10,000 USD. S1 normal/harsh = 7.5/10 bp, 50 %/20 % of the taker volume beyond the price, lag 2 or less/5. Periods: P1 = 2020-09-15..2022-12, P2 = 2023-01..2025-06, H1 = 2025-01..06.
- HOLD PAXG: P1 -0.006 %/day, drawdown -21.1 %, total -7 %. P2 0.069, drawdown -10.8 %, total +82 %. H1 0.133.
- T1 45/0 normal, 1x: P1 0.221 (excess 0.225 t 11.2, alpha 0.225, drawdown -10.7 %). P2 0.191 (hold 0.069, excess 0.122 t 7.7, alpha 0.138 t 9.5, beta 0.77, drawdown -8.7 %). H1 0.211 (excess 0.078 t 2.5, alpha 0.094 t 3.2).
- T1 45/0 harsh, 1x: P1 0.089 (excess 0.095 t 6.0, drawdown -13.8 %). P2 0.133 (excess 0.065 t 4.7, alpha 0.080 t 6.3, drawdown -10.9 %). H1 0.152 (excess 0.019 t 0.6, alpha 0.034 t 1.2).
- T1 60/0 normal, 1x: P1 0.166 (excess 0.171 t 9.2, drawdown -13.3 %). P2 0.187 (excess 0.118 t 7.8, alpha 0.132 t 9.2, drawdown -7.1 %). H1 0.248 (excess 0.114 t 3.6, alpha 0.127 t 4.1).
- T1 60/0 harsh, 1x: P1 0.088 (excess 0.093 t 5.9, drawdown -14.5 %). P2 0.152 (excess 0.084 t 6.4, alpha 0.096 t 8.0, drawdown -8.0 %). H1 0.214 (excess 0.081 t 3.0, alpha 0.095 t 3.7).
- S1 (bid -20, offer +40) 5k USD normal: P1 0.183 (excess 0.188 t 9.4), P2 0.147 (excess 0.079 t 5.6, alpha 0.095 t 7.6, drawdown -9.2 %), H1 0.167 (excess 0.034 t 1.1). Harsh: P1 0.083, P2 0.101 (excess 0.033 t 2.4, drawdown -11.1 %), H1 0.125 (excess -0.007). At 20k USD P2 excess is 0.049 normal and 0.013 harsh.
- CALENDAR YEARS, %/day, hold | 45/0 normal | 45/0 harsh | 60/0 normal | 60/0 harsh | S1 5k normal | S1 5k harsh. 2020 (from 15 Sep): -0.011 | 0.300 | 0.069 | 0.253 | 0.081 | 0.217 | 0.096. 2021: -0.011 | 0.308 | 0.135 | 0.221 | 0.112 | 0.233 | 0.114. 2022: 0.002 | 0.110 | 0.050 | 0.084 | 0.065 | 0.123 | 0.048. 2023: 0.031 | 0.124 | 0.083 | 0.121 | 0.092 | 0.117 | 0.065. 2024: 0.075 | 0.248 | 0.174 | 0.224 | 0.182 | 0.168 | 0.124. 2025H1: 0.133 | 0.211 | 0.152 | 0.248 | 0.214 | 0.167 | 0.125.
- YEAR TOTALS, hold | 45/0 normal | 45/0 harsh | 60/0 normal | 60/0 harsh. 2021: -5 | +203 | +62 | +121 | +49 %. 2022: -1 | +47 | +18 | +34 | +25 %. 2023: +11 | +56 | +35 | +54 | +39 %. 2024: +30 | +145 | +87 | +125 | +93 %. 2025H1: +26 | +45 | +31 | +55 | +46 %.
- WORST MOMENTS IN P2, day / 7 days / 30 days: 45/0 normal -4.3 / -5.9 / -6.8 %. 45/0 harsh -4.4 / -6.3 / -9.4 %. 60/0 normal -3.4 / -5.6 / -6.3 %. 60/0 harsh -3.3 / -5.7 / -6.6 %. S1 5k normal -3.9 / -6.7 / -7.0 %, harsh -4.7 / -7.2 / -9.6 %. Hold -3.7 / -6.5 / -6.6 %.
- MONTHS 2020-09..2025-06 (58 months), share winning | share beating hold | worst | median. 45/0 normal 88 % | 95 % | -3.2 % | +5.8 %. 45/0 harsh 76 % | 83 % | -4.7 % | +2.6 %. 60/0 normal 84 % | 98 % | -3.3 % | +4.1 %. 60/0 harsh 76 % | 91 % | -5.3 % | +2.1 %. S1 5k normal 79 % | 90 % | -3.7 % | +4.6 %, harsh 67 % | 81 % | -4.1 % | +2.6 %. Months at 0.3 %/day or better in P2: 5, 3, 6, 4 of 30 for the four T1 versions and 3, 2 for S1. Longest time under water: 161, 301, 267, 303, 165, 206 days; hold 634.
- TRADES IN P2. 45/0 normal: 193 round trips a year, a trade on 41 % of days, 21 % of time in cash, 79 % winners, mean +23 bp after fees, worst -259 bp, median 3.3 hours out, longest 162 hours. 45/0 harsh: 174 a year, 71 % winners, +14 bp. 60/0 normal: 118 a year, 30 % of days, 16 % in cash, 83 % winners, +37 bp, worst -248 bp. 60/0 harsh: 103 a year, 79 % winners, +30 bp. S1-like activity at 5k (my partial-fill engine, also trading when gold is closed): fills on 50 % of days, 31 % in cash, turnover 295 times the account a year. S1 win rate not computed, because its fills are partial.
- CAPACITY, partial fills, 45/0, P2 excess %/day at 1k / 5k / 10k / 20k / 50k / 100k / 250k USD: normal 0.122 / 0.101 / 0.086 / 0.069 / 0.048 / 0.036 / 0.023; harsh 0.073 / 0.050 / 0.036 / 0.026 / 0.016 / 0.011 / 0.003. 60/0: normal 0.116 / 0.098 / 0.086 / 0.072 / 0.053 / 0.040 / 0.028; harsh 0.084 / 0.065 / 0.052 / 0.041 / 0.027 / 0.022 / 0.009. Extra dollars a day at 10k: about 8.6 normal, 3.6-5.2 harsh.
- ONE-YEAR BOOTSTRAP, 45/0 (10,000 years, 20-day blocks from P2), gold +8 %. Half the 2023-25 excess (0.061 %/day): median +35 %, 5-95 % range +4..+79 %, chance of a losing year 3 %, bad drawdown (worst 5 %) -16 %. 2025H1 harsh excess (0.019): median +15 %, range -11..+54 %, losing year 19 %, drawdown -22 %. Zero excess: median +8 %, range -17..+43 %, losing year 33 %, drawdown -25 %.
- SAME, 45/0, gold 0 %: medians +25 / +7 / 0 %, losing year 8 / 35 / 51 %. Gold +15 %: medians +43 / +23 / +15 %, losing year 1 / 10 / 20 %. A year compounding at 0.3 % a day (+199 %) had probability 0.0 % in every case.
- SAME, 60/0, gold +8 %: half excess (0.059) median +33 % (+3..+78); 2025H1 harsh excess (0.081, larger than the half case) median +44 % (+11..+92); zero +7 % (-17..+43). S1 5k, gold +8 %: half (0.039) +24 % (-2..+61); 2025H1 harsh (-0.007) +5 % (-18..+36); zero +7 % (-16..+40).
- CEILING with perfect hindsight of the gap, long or cash, 15 bp a round trip, P2 [H1], as gap movement / real money over holding. Minute close, 2k USD volume: 2.05 / 1.13 [1.83 / 0.46]. Close, 10k: 1.23 / 0.73 [1.31 / 0.41]. Worst price of the minute, 2k: 1.09 / 0.33 [1.05 / -0.04]. Worst price, 10k: 0.65 / 0.21 [0.72 / -0.02]. Close, 50k: 0.41 / 0.26 [0.55 / 0.23]. P2 rule: 45/0 normal 0.129 / 0.122, harsh 0.080 / 0.065; 60/0 normal 0.124 / 0.118, harsh 0.088 / 0.084.
- PLAIN LEVERAGE on 45/0 (8 % interest, one-minute lows), P1 | P2 | H1 %/day. 1.5x normal 0.322 | 0.278 | 0.307, harsh 0.125 | 0.191 | 0.219. 2x normal 0.425 | 0.364 | 0.404 (deepest drawdown -24 %, worst week -13 %), harsh 0.162 | 0.249 | 0.286 (-32 %, -15 %). 3x normal 0.633 | 0.538 | 0.597 (-35 %, -19 %), harsh 0.235 | 0.364 | 0.420 (-46 %, -22 %). 4x harsh 0.310 | 0.480 | 0.554 (-58 %, -29 %). No liquidation at any leverage up to 5x in 2020-25.
- PLAIN LEVERAGE on 60/0: 2x normal 0.314 | 0.356 | 0.477 (-31 %, -13 %), harsh 0.157 | 0.287 | 0.410 (-32 %, -13 %). 3x normal 0.465 | 0.525 | 0.707 (-46 %, -19 %), harsh 0.229 | 0.421 | 0.608 (-47 %, -19 %).
- FORWARD VALUE OF LEVERAGE, 45/0, gold +8 %, average %/day and chance of losing half within a year, at 1x / 2x / 3x / 4x / 5x. Half excess: 0.085, 0.153, 0.220, 0.288, 0.356 with 0, 0, 0, 3, 7 %; leverage needed for 0.3 = 4.2x. 2025H1 harsh excess: 0.043, 0.068, 0.094, 0.119, 0.144 with 0, 0, 6, 16, 28 %; needed 11x. Zero excess: 0.024, 0.031, 0.037, 0.044, 0.050 with 0, 1, 12, 28, 41 %. 60/0: 4.3x needed with half excess, 3.3x with its 2025H1 harsh excess.
- LEVERAGE WITH REAL ORDER SIZE, 10k USD account, 45/0, P2 %/day at 1x / 2x / 3x: normal 0.154 / 0.258 / 0.348, harsh 0.104 / 0.173 / 0.234. 60/0: normal 0.155 / 0.263 / 0.360, harsh 0.121 / 0.201 / 0.271.
- MORE WHEN CHEAP on 45/0 (1x by default, 0 when rich, Lx from -c until d), P1 | P2 | H1. 2x from -45 to 0: normal 0.464 | 0.288 | 0.261, harsh 0.198 | 0.177 | 0.131. 3x from -45 to 0: normal 0.710 | 0.385 | 0.311 (drawdown -21 %, week -15 %), harsh 0.307 | 0.222 | 0.111 (-29 %, -16 %). 2x from -30 to +30: normal 0.479 | 0.317 | 0.291, harsh 0.228 | 0.233 | 0.222. 3x from -30 to +30: normal 0.740 | 0.443 | 0.371 (-37 %, -20 %), harsh 0.366 | 0.333 | 0.290 (-39 %, -20 %). 2x from -20 to 0: harsh -0.010 | 0.012 | -0.269. 1.5x from -30 to 0: normal 0.351 | 0.235 | 0.213, harsh 0.119 | 0.127 | 0.077. Chance of losing half in a year under gold +8 % and half alpha: up to 0.8 % for the -30/+30 and -45/0 versions, 34 % for 3x from -20 to 0 harsh.
- LONG/SHORT, SPOT STAND-IN (what-if, perp-like costs 2.5 bp, harsh 5 bp, 3 % a year funding), long at fair and short at +45: P1 0.625 | P2 0.414 | H1 0.394, harsh 0.305 | 0.288 | 0.281. Short at +60: 0.423 | 0.365 | 0.425, harsh 0.244 | 0.286 | 0.353. With margin costs 7.5 bp and 8 % on the short, +45: 0.446 | 0.309 | 0.285, harsh 0.182 | 0.193 | 0.167. Worst drawdown -40 % inside one day (2024-04-13). Bootstrap chance of losing half is 0-0.1 % at 1x (0.4 % or less with no alpha), but 2x and 3x shorts were wiped out in the sample.
- LONG/SHORT, REAL PERP 2025-03-31..06-30 (92 days, real funding 4.1 % a year paid by longs, hold 0.069 after funding). 45/0: long/cash 0.113, long/short 0.157, harsh 0.047 and 0.024. 60/0: long/cash 0.119, long/short 0.169 (alpha 0.094 t 2.2), harsh 0.128 and 0.186. Neutral +-45: 0.013, harsh -0.152. All tighter neutral versions lose. 3x long/cash 60/0: 0.353, harsh 0.381, with beta 2.8 (alpha 0.12-0.16), drawdown -22 to -25 %, worst week -15 to -16 %. Long/short drawdown -8 to -14 %, worst week -5.6 to -8.6 %.
- OVERLAYS on 45/0, change in %/day against T1 alone, P1 | P2 | H1. weekend: normal -0.001 | -0.006 (t -3.0) | -0.015, harsh +0.004 | -0.005 (t -2.6) | -0.012. fomc: normal +0.006 (t 1.9) | 0.000 | +0.012 (t 1.1), harsh +0.004 | 0.000 | +0.010. J as size: normal -0.052 | -0.040 | -0.065, harsh -0.020 | -0.027 | -0.039, with drawdown -9 to -6 % normal and -11 to -6 % harsh in P2, Sharpe 4.81 to 4.96. 60/0 gives the same picture.

### robustness
- My minute simulator equals the round-1 T1 series to 6e-7 a day at 1x. For 2x and 3x a separate leg-by-leg calculation gives total log growth 6.632 against 6.635 and 9.637 against 9.643.
- Truncation test of the combined 'more when cheap' account at 2022-07-03 and 2024-11-06: daily returns identical, so there is no look-ahead in the new pieces.
- A separate partial-fill engine at 1k USD reproduces the all-or-nothing P2 result (0.191 total, 0.122 excess for 45/0).
- 60/0 survives harsh fills better than 45/0: P2 excess falls from 0.118 to 0.084 against 0.122 to 0.065, and H1 stays 0.081 against 0.019.
- The profit is not only a few days, but it is concentrated. Without the best 1 % of days the P2 excess of 45/0 falls from 0.122 to 0.095, and without the best 5 % to 0.046. Harsh: 0.065 to 0.044 to 0.003. 60/0 harsh: 0.084 to 0.061 to 0.021.
- 90-day windows averaging at least 0.3 % a day in P2: 45/0 normal 12 %, harsh 1 %; 60/0 normal 10 %, harsh 5 %. Best window 0.44 %, worst -0.04 %.
- The bootstrap barely changes with the block length (5, 20 or 60 days): the 5 % year is +4, +4, -1 % and the median +34, +35, +35 % (gold +8 %, half excess).
- Matched exposure: 'more when cheap' beats plain leverage of the same average size in P1 and mostly in P2, but with harsh fills in H1 every version is worse than plain leverage (2x from -45 to 0: 0.131 against 0.170 for 45/0). It fails the brief's bar.
- Stand-in against real perp on the same 92 days: the stand-in gives long/short 0.317 (45) and 0.379 (60), the real perp 0.157 and 0.169. Harsh: 0.131 and 0.279 against 0.024 and 0.186. The stand-in overstates by about 1.5 to 5 times.
- Best fixed pair chosen with hindsight in a grid of 67 pairs: P2 normal 50/0 with 0.123, harsh 60/-20 with 0.090. 45/0 and 60/0 sit on the plateau, so no choice of limits reaches 0.3 in P2. Even hindsight per year reaches a 0.3 total only in 2020 and 2021 with normal fills.
- Gold stress outside this sample (XAU 2009-2025): worst day -11.3 % (April 2013), worst week -16.0 % (Sept 2011), worst 30 days -17.7 %. Simple multiplication gives a -48 % week at 3x and -80 % at 5x, far worse than the 2020-25 backtest shows.

### dead
- 0.3 % a day at 1x, long or cash: not reached in P1, P2 or H1 under either fill assumption. Only the part-year 2020 and 2021 touched it, with normal fills.
- weekend() on top of T1: P2 -0.006 normal (t -3.0) and -0.005 harsh (t -2.6). T1 45/0 is already in cash at 83 % of the weekend signals, so the profit is counted already.
- fomc() on top of T1: +0.004 to +0.006 in P1, zero in P2, never above t 1.9, from only 17 events. Not an improvement by the brief's rule, though it does no harm.
- Candidate J on top of T1: loses 0.020-0.083 %/day. It lowers the drawdown only because it holds less; Sharpe hardly moves.
- Extra leverage only for small discounts (from -20 to 0): with harsh fills 2x gives -0.010 | 0.012 | -0.269 and 3x loses in all three periods.
- Market-neutral trading on the real perp (short above +a, long below -a, flat at fair): +-15, +-20 and +-30 lose even with normal fills, +-45 makes 0.013 normal and -0.152 harsh.
- Tight limits on the real perp to use its lower fee (20/0, 15/0, 10/-10): all negative, -0.03 to -0.63 %/day with normal fills and worse with harsh.
- Short positions of 2x or more: account wiped out on 2024-04-13 at 20:47 UTC.
- 3x buy-and-hold of PAXG without rebalancing: liquidated on 2022-09-01.

### facts
- In P2, 0.069 of the 0.191 %/day (36 %) is just gold rising. With gold at +8 % a year that part is only 0.021 %/day, so reaching 0.3 needs an excess of 0.279: 2.3 times the normal and 4.3 times the harsh 2023-25 result of 45/0.
- Sitting in cash costs gold's rise. With gold at +0.133 %/day in H1 and 16-17 % of the time in cash, about 0.02 %/day is given up. The gap gain of 45/0 harsh in H1 was 0.076 but the money gain only 0.019, so part of the weak H1 is missed gold and noise, not only a dead gap.
- Catching every turn of the gap is not the same as catching money. Hindsight gap profit of 1.09 %/day at the worst minute price turns into 0.33 %/day of money, because the gap often closes through a gold move while you are out.
- The spread of the gap around its slow average (gold open) was 33, 44, 25, 37, 32 and 21 bp in 2020, 2021, 2022, 2023, 2024 and 2025H1. The share of minutes above +45 bp was 10.6, 4.2, 2.4, 8.4, 7.5 and 2.5 %.
- In Apr-Jun 2025 the real perp's gap was almost as wide as spot's (14.5 against 15.4 bp) with median daily volume of 43 M against 14 M USD, yet T1 earned less on it even with the lower fee.
- Median PAXG spot volume per day: 0.3 M USD in 2020, 3.9 in 2021, 3.2 in 2022, 1.6 in 2023, 2.2 in 2024 and 7.9 in 2025H1.
- 2024-04-13, 20:45-21:40 UTC (a weekend): PAXG rose 18 % within one minute and minutes later fell up to 8.9 % within one minute. T1 long/cash was safe because it had already sold. Any short was in mortal danger.
- A 0.3 % day is not rare: T1 has one on 31-45 % of days. Averaging it is the hard part, because the losing days are as large as the winning ones.
- Static limits do not fix the decay: 45/0 harsh made 0.146, 0.048, 0.052, 0.100 and 0.019 excess in 2021, 2022, 2023, 2024 and 2025H1.

### trials
360

### doubts
- Everything here uses 2020-25 data that was already seen when T1 was chosen, so even the 'half excess' case is a guess, not a measurement. Only the sealed period can tell. The effect is falling, and zero excess is a real possibility.
- Fills are inferred from 1-minute bars. The place in the queue, cancelled orders and competing bots are not seen. If live fills are worse than 'harsh', 45/0 at 5-10k USD earns nothing over holding (H1 partial-fill excess +0.008 at 5k and 0.000 at 10k).
- The rule needs a live gold price that is reliable to a few bp and at most 1-2 minutes old. A wrong or frozen feed turns it into random trading. I did not test feed failures.
- My preference for 60/0 over 45/0 leans on H1, which is half a year (t 3.0 harsh) and was already seen. In P1 45/0 was better with normal fills and equal with harsh ones.
- The real perp sample is only 92 days with high noise: the 0.169 %/day of long/short 60/0 has t 1.3. It neither proves nor rules out a short leg in other market conditions.
- The low chances of losing half at 2-3x come from a period with a strong gold bull market and a working effect, and without a 2011 or 2013 style gold fall. True chances are higher. The bootstrap also cannot create jumps it has not seen, such as a PAXG redemption, issuer or exchange problem, which would hit a 1x holder too.
- Leverage rows use fixed 8 % interest, liquidation at a 1.1 margin level for spot and 5 % for the perp stand-in and real perp. Real tiers, borrow limits for PAXG and exchange rate changes were not checked.
- PAXG trades in USDT while gold is in USD, so a USDT de-peg would look like a gap and mislead the rule. I did not isolate those days.
- S1 'harsh' is my own definition (5 minutes lag, 20 % share, 10 bp), so it is not exactly comparable with T1 harsh. The number of trials is approximate, but nothing I tried was adopted as a new improvement.
