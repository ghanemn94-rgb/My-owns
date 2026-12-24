# US system, second round: order of work and review

Scripts keep the paths of the scratch folder they ran in; data files are not in the repository.

1. Design on 2016-2024 (`devm.py`, `neigh.py`), rules and hashes committed in `dc30109` (`../freeze/FREEZE4.md`, `HASHES4.txt`).
2. Opened once per period with `open4.py`: `results/OPEN_T1.txt` (2010-2015), `OPEN_T2.txt` (1999-2010, synthetic 3x), `OPEN_T3.txt` (2025-01..2026-03).
   - Rule A met: P beats the previous version on mean and Sharpe in all three.
   - **Rule B not met: P has Sharpe 0.35 in 2010-2015, 0.5 was required.**
   - Rule C: `trend` rejected, `spy` accepted. Rule D not met: 0.3 %/day may not be claimed.
3. After the opening (not clean tests): `pspy.py` (P + spy, the shipped rules), `cancel.py` (keep the old intraday exit of the dip position), `hourly.py` (April-October 2026), `stats_real.py`, `final_table.py` (all published numbers, `results/FINAL_TABLE.txt`), `repo_check.py`.
   `m2.py` gained the `cancel` option after the freeze; the frozen copy is the one in `dc30109`.
   `OPEN_T3.txt` starts with a short warm-up that skips the January 2025 crash days; the published 2025-2026 numbers come from one continuous 2010-2026 run instead.

## Review by three independent agents

- **Re-implementation** from the written rules (`independent_sim.py`): 0.115 / 0.309 / 0.370 %/day against 0.096 / 0.293 / 0.362. With the engine's conventions switched on it matches within 1 bp on 99.95 % of days.
- Known imperfections of the engine, left as they are because each moves the mean by less than 0.006 %/day in every period:
  - the previous close used for the gap contains the last-bar/official-close ratio of the same day;
  - the SOXL sleeve is off on days with fewer than 60 bars of SOXL or SOXS, known only after the close (187 days);
  - the dip fills at the open of the 15:57 bar, not one minute later (a later fill is slightly better);
  - a momentum position still open when a dip is bought is sold at 16:00 instead of 15:57 (258 trades).
- Decision minute, 2016-2024, mean / Sharpe / drawdown: 15:55 0.258/1.42/-47, 15:56 0.275/1.51/-44, 15:57 0.293/1.60/-38, 15:58 0.283/1.53/-41, 15:59 0.295/1.57/-49.
- SOXL/SOXS at 10 bp before 2013: 2010-2015 falls from 0.096 to 0.085.
- Alpha against 50/50 buy and hold, %/day (t): 2010-15 0.030 (0.6), 2016-24 0.206 (4), 2025-26 0.247 (1.6).
- **Shipped code**: the paper ledger never took the momentum exit from its second day on, booked a split as a loss, died on one failed request, kept trading on stale prices and let the two halves drift apart. All fixed; `tests/test_us.py` runs the ledger through many sessions and compares it with the backtest, and fails when the old exit and split bugs are put back.
- The hourly approximation hid the worst day (2026-11-05: -10.7 % instead of -28.7 %). Published numbers use 5-minute bars from 2026-10-22 on.
