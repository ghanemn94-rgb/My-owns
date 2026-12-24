# Round 3: tail control

Research on 2016-2024 by six independent researchers (`strat_*.py`), candidates and pass rules frozen in `../freeze/FREEZE5.md` (commit 9acd316) before the other years were opened.

| file | content |
|---|---|
| `e3.py` | 1-minute engine used from this round on (true previous close, NYSE half days, one full minute of delay, cost floor) |
| `strat_risk.py`, `strat_calendar.py` + `cal.py`, `fomc.py` | the two parts that were adopted (size and stop, events) |
| `strat_smooth.py` + `sm.py`, `strat_model.py`, `strat_anatomy.py`, `strat_diversify.py` | averaging, small model, graded dip, Bitcoin trend sleeve: not adopted |
| `v3.py`, `open5.py` | frozen combination and the one-time opening. Output: `results/OPEN5_*.txt` |
| `diag.py`, `prof.py`, `fair.py`, `shock.py`, `final3.py`, `hourly3.py` | information after the opening. Output: `results/DIAG.txt`, `FAIR.txt`, `FINAL3.txt` |
| `world_ibs.py` | the weak-close effect on 31 stock indices. Output: `results/world_ibs.txt` |

Shipped = F of FREEZE5 (6 % / volatility, no cap, 1.5-sigma stop, events). The scripts read minute data from a scratch folder that is not part of the repository.

Applying the rules: C2 failed rule 1 (average Sharpe difference -0.134, limit -0.05). F0 passed (CVaR better in 5 of 5 sets, worst day in 4 of 5, average Sharpe difference -0.046). Events passed rule 2 (+61 % in 1999-2015, +1.4 % in 2025-26, holiday +19 %, FOMC +54 %, Sharpe +0.09 on C2 and +0.07 on F0).
Bitcoin passed rule 3 by the letter (+0.2 % over 2025-2026) and was left out because that is no benefit. Rule 4 (2x cost) was written for A, which had already failed; for F the Sharpe at 2x cost is 0.95 over 2010-04..2026-03.
