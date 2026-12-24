"""swing: volatility-normalised breakout OR volatility-expansion regime on 4h bars, averaged over 3 windows and 4 bar grids.

Idea: Bitcoin's return came from two states: the price is strong against its own recent noise, or the market is expanding (wide bars) while
price is above its 20-day mean. Quiet bars below the mean drifted down, and buying dips (RSI2, z-score, down streaks, capitulation volume) lost.

Exact rule. Input: 1h bars only (o, h, l, c). Volume, n and tb are not used.
1. Build 4h bars four times, from bins that start at 00, 01, 02 and 03 UTC (+4h steps). The very first bin of a history may be partial; it only affects warm-up. For each of the four grids, at each 4h close t:
2. BREAKOUT, for n in (20, 30, 40) bars: z_n = (c - mean(c, n)) / std(c, n, ddof=1), windows include bar t. State S_n starts at 0.
   If S_n is on: count 1 more bar; switch off if z_n < 0 or if the count has reached 84 bars (14 days).
   Then, if S_n is off (also when it was switched off on this very bar) and z_n > 1 (and not z_n < 0): switch on, count = 0.
   B = (S_20 + S_30 + S_40) / 3.
3. EXPANSION: tr = (max(h, previous c) - min(l, previous c)) / previous c; q = mean(tr, 12 bars) / mean(tr, 120 bars).
   State A starts at 0, switches on when q > 1.35 and off when q < 1.00, else keeps its value.
   E = 1 if A is on and c > mean(c, 120 bars), else 0.  (120 bars = 20 days)
4. Grid weight = max(B, E). Final weight = plain average of the four grid weights, each held until its own next 4h close. So w is in {0, 1/12, .., 1}.
Warm-up: a rolling value that does not exist yet is NaN and every comparison with NaN is false (state stays off); weights are 0 before the first 4h close.
The weight is indexed by the 1h bar whose close is the 4h close, so the engine trades at the next 1h open. Cost 0.20% per side.
"""
import numpy as np, pandas as pd
KIND = "weights"; FREQ = "1h"; COST = .0020
NS, Z_IN, Z_OUT, CAP = (20, 30, 40), 1., 0., 84          # 4h bars
FAST, SLOW, Q_IN, Q_OUT = 12, 120, 1.35, 1.              # 2 days / 20 days


def _state(on, off, cap):
    """0/1 state machine: off-rule first, then on-rule, on the same closed bar."""
    s = np.zeros(len(on)); live = False; k = 0
    for t in range(len(on)):
        if live:
            k += 1
            if off[t] or k >= cap: live = False
        if not live and on[t] and not off[t]: live = True; k = 0
        s[t] = live
    return s


def _grid(h1, off):
    b = h1.resample("4h", offset=f"{off}h").agg({"h": "max", "l": "min", "c": "last"}); c = b["c"]; B = np.zeros(len(b))
    for n in NS:
        z = ((c - c.rolling(n).mean()) / c.rolling(n).std()).to_numpy(); B += _state(z > Z_IN, z < Z_OUT, CAP)
    p = c.shift(); tr = (np.maximum(b["h"], p) - np.minimum(b["l"], p)) / p; q = (tr.rolling(FAST).mean() / tr.rolling(SLOW).mean()).to_numpy()
    E = _state(q > Q_IN, q < Q_OUT, 10**9) * (c > c.rolling(SLOW).mean()).to_numpy()
    w = pd.Series(np.maximum(B / len(NS), E), b.index + pd.Timedelta("3h"))     # last 1h bar inside the 4h bar
    return w.reindex(h1.index).ffill().fillna(0.)                               # a 4h bar that is not complete yet falls outside the index


def position(get):
    h1 = get("1h"); return sum(_grid(h1, k) for k in range(4)) / 4
