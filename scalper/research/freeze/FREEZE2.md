SECOND CRYPTO TEST, written before the wick-bid (mean-reversion) sleeve touches 2025-07..2026-11. Follows the failed 4-sleeve book (see FREEZE.md, HOLD_real.txt).
Why a second test is allowed: the sleeve was designed on dev data only, by a researcher who never saw the holdout. Why it is weaker evidence: it is the 5th crypto idea read on this holdout, and I already know that the related "dip" sleeve was weakly positive there (Sharpe 0.76, one -35 % day).
Strategy: work/mrev/strategy.py exactly as delivered, leg="combo" (S1 1m majors + S2 5m top-50), 5 % of equity per bid, total gross <= 1, 10 bp trade-through, worst fills taken first when the cap binds, funding + maker/taker + slippage. Marked to market on every 5m/1m close.
Universe: non-crypto perps removed with tradfi.json; S1 uses the same 12 coins as in dev.
PASS only if ALL hold on 2025-07-01..2026-11-30: Sharpe >= 1.0; mean without the best 1 % of days > 0; both legs positive; max drawdown better than -25 % on daily closes.
If it passes: reported as an optional second engine, to be paper traded first, at most 50 % of capital. If it fails: no crypto in the final answer. No re-runs with changed parameters.
Dev result as delivered (415 trials): design Sharpe 3.80, confirm 3.73, 0.176 / 0.135 %/day at gross <= 1, daily DD -11.4 %, intraday low -44 % (2021-05-19).
Extra report (not part of the pass rule): intraday drawdown at 5m closes and bar lows.
