# Round 5: crypto only, 60% a year, on every coin Binance spot ever listed
Result: not met. See the last section of `../VERDICT.md`; criteria and selection were pushed in commit 24fd9e9 before the opening. Raw output in `opened/`.

Rebuild (about 2 GB, needs network): set `BX` to an empty work folder and run inside this folder
1. `dl.py` - daily candles of 1,276 pairs, dead ones included (writes `keys.csv`, `d1.parquet` in the current folder; move them to `$BX`)
2. `panel.py` - prices per coin and trading life, `$BX/full` and `$BX/design` (cut at 2020-12-31). Token screen: `screen.py` on top of `screen_base.py`
3. `hourly.py` - hour-by-hour features for the learned track (`$BX/hf/daily.parquet`)
4. `COINS_DIR=$BX/design python3 evaluate5.py tracks/<name>` - research window; `COINS_DIR=$BX/full` - 2021-2026
- `open5.py` is the one-time opening as it was run (it checks `v2/frozen5.json` and paths of the work folder), `ledger5.py` the independent ledger, `diag5.py` and `t2_after.py` the description made afterwards.
- `data_fixes.json`: blind data check (wrong opens on first USDT days, one false split, token review).
- tracks: `stack` (primary), `ranker`, `adaptive`, `learned`. `PLAN.txt` in each has the design tables and what failed.
