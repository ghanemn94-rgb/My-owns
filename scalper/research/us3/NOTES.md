# Round 3: tail control

Research on 2016-2024 by six independent researchers (`strat_*.py`), candidates and pass rules frozen in `../freeze/FREEZE5.md` (commit 9acd316) before the other years were opened.

| file | content |
|---|---|
| `e3.py` | 1-minute engine used from this round on (true previous close, NYSE half days, one full minute of delay, cost floor) |
| `strat_risk.py`, `strat_calendar.py` + `cal.py`, `fomc.py` | size, stop and events: first adopted, only the size is left |
| `strat_smooth.py` + `sm.py`, `strat_model.py`, `strat_anatomy.py`, `strat_diversify.py` | averaging, small model, graded dip, Bitcoin trend sleeve: not adopted |
| `v3.py`, `open5.py` | frozen combination and the one-time opening. Output: `results/OPEN5_*.txt` |
| `diag.py`, `prof.py`, `fair.py`, `shock.py`, `final3.py`, `hourly3.py` | information after the opening. Output: `results/DIAG.txt`, `FAIR.txt`, `FINAL3.txt` |
| `world_ibs.py` | the weak-close effect on 31 stock indices. Output: `results/world_ibs.txt` |

| `parts.py`, `parts26.py`, `parts_table.py`, `simple.py`, `simple_table.py` | what each part earned in every set. Output: `results/PARTS.txt`, `SIMPLE.txt` |
| `hourly4.py`, `final4.py`, `five4.py`, `extra4.py`, `chart4.py` | the shipped one-decision version. Output: `results/FINAL4.txt`, `FIVE4.txt`, `EXTRA4.txt`, `../../results/us_daily.csv`, chart |
| `final5.py` | holding at equal risk, the rule without SPY, odds with 1999-2010, frozen rules for the shipped version. Output: `results/FINAL5.txt` |
| `independent_sim.py`, `independent_check.py` | second simulator, written by a reviewer from the written rules only, and its comparison with the shipped rule. It loads `events.py`, which exists only in commit 06b1bda |

The scripts read minute data from a scratch folder that is not part of the repository.

## What the frozen rules said
C2 failed rule 1 (average Sharpe difference -0.134, limit -0.05). F0 passed (CVaR better in 5 of 5 sets, worst day in 4 of 5, average Sharpe difference -0.046). Events passed rule 2 (+61 % in 1999-2015, +1.4 % in 2025-26, holiday +19 %, FOMC +54 %), but nearly all of it came from the synthetic years 1999-2010. Bitcoin passed rule 3 by the letter (+0.2 % over 2025-2026) and was left out because that is no benefit.
**Rule 4 was failed and first overlooked.** It was written for A, and commit 06b1bda shipped F without applying it to F. Over all sealed years at 2x cost the Sharpe of F is 0.34, base has 0.42. By the letter F should not have been shipped.

## What is shipped now, and why
Only the dip rule with size min(1, 6 % / vol20). No stop, no events, no momentum, no inverse funds. Frozen rules applied to it afterwards (`final5.py`, `results/FINAL5.txt`): rule 4 is passed (Sharpe at 2x cost 0.52, base 0.43). **Rule 1 is failed**: at equal volatility the 1 % CVaR is better in only 1 of 5 sets and the worst day in 1 of 5 (both need 4), although the average Sharpe difference is +0.04. The size makes the losses smaller because the positions are smaller, it does not improve the tail for the same risk. The version was chosen for simplicity and lower cost, not because it passed the risk rule.
**This choice was made after all sealed years had been opened.** The principle was "keep only what earned something outside 2016-2024", which is reasonable but post hoc. No untouched historical data is left for it; only paper trading from here on is a clean test.
Removed: momentum (+0.007 to +0.010 %/day outside the design years to 2026-03, about +0.013 to +0.017 with 2026-04..12, where most of it came in June, t below 1; -0.005 to -0.022 on the five funds, more than half of all orders); stop (worst day -17.2 to -12.9, mean 0.116 to 0.096 %/day, to 2026-03); FOMC days (-13.1 % in 2010-15, -2.4 % in 2025-01..2026-03, -3.6 % in 2026-04..12); holiday eves (about +0.003 %/day).

## Known weaknesses of the numbers
* The SPY condition was accepted in round 2 after 2010-15 and 1999-2010 had been seen (FREEZE4 rule C). Without it the shipped rule makes 0.026 %/day in 2010-15 (with it 0.079) and 0.060 in 1999-2010 (with it 0.105). Those years are no clean test of it.
* Holding a smaller amount of the two funds, scaled to the same volatility, did better in 2010-15 (22 % a year, drawdown -38 %, against 15 %, -45 %) and about as well over 2010-15 and 2025-26 together (24 %, -50 %, against 27 %, -53 %).
* SOXL cost in the minute engine is 10 bp per side until 2017 (thin volume) and 5 bp after that. The shipped code uses 5 bp throughout.
* The 1999-2010 row uses half of the money for each fund at all times. Earlier tables of this round (`FINAL4.txt`, `PARTS.txt`) put everything in synthetic TQQQ before SOXL's series starts in June 2000.
* The five other funds were not untouched: older rule versions had been tried on them in 2016-24 and 2025-26. Only 2010-15 was unopened. The shipped rule earns 0.069 %/day there in 2016-24 and only 0.025 in 2021-24.
* Beyond the market exposure the extra return outside the design years is 0.049 %/day with t = 1.1.
* 2026-04..10 uses hourly bars, 1999-2010 uses synthetic 3x series. 2024-11-13 and 2024-11-15 are missing in `us_daily.csv` (holes in the minute data), so 2024-11-18 covers three sessions; six more days have shorter holes.
* Yahoo has no last bars for some funds on half days; the live code takes the close from the row at the bell. Before this fix the SOXL close of 2026-11-27 was 4.6 % off.
