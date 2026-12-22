THIRD CRYPTO TEST, INFORMATION ONLY. Written before the ML sleeve touches 2025-07..2026-11.
FREEZE2.md says: if the wick sleeve fails, no crypto in the final answer. It failed. That rule stands whatever this test shows.
Purpose: learn whether the walk-forward ML book is worth paper trading later. It is the 6th crypto idea read on this holdout.
Strategy: work/ml/strategy.py as delivered, variant "stag", gross about 1, trained walk-forward (dev rows via hist_root="data", then new rows as they become known), non-crypto perps removed with tradfi.json. One run with normal cost, and the same positions at 2x cost.
Label "worth paper trading" only if Sharpe >= 1.0, mean without the best 1 % of days > 0, and Sharpe at 2x cost > 0.5. Otherwise "failed".
Dev result seen: 2021-02..2025-06 0.152 %/day, Sharpe 3.50, max drawdown -10.5 %.
