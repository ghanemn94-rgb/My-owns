"""TREND: majority vote of three simple daily trend detectors. In BTC (weight 1) when at least 2 of 3 say "up", else cash (weight 0).
Daily UTC bars; decided at the daily close C[t], executed at the next daily open; cost lib.DAILY per side. Only closes are used (no n, tb, volume).
 A strength: s = sample std (ddof 1) of the last 30 daily log returns. z(n) = ln(C[t]/C[t-n]) / (s*sqrt(n)) for n = 10,15,20,30,40,60. Up if z(n) > 0.75 for at least 3 of the 6 n.
 B averages: up if C[t] > SMA(n) (mean of the last n closes, C[t] included) for at least 3 of the 4 n = 5,10,20,40.
 C channels: four stop-and-hold breakout systems (n,m) = (5,2),(10,3),(20,5),(30,7). Each turns on when C[t] > max(C[t-n..t-1]) and off when C[t] < min(C[t-m..t-1]), otherwise keeps
   its state. Up if at least 2 of the 4 are on.
Warm-up: anything whose window is not yet complete counts as "not up"; every channel system starts off. No other state, no stop, no volatility scaling."""
import numpy as np, pandas as pd
KIND, FREQ, COST = "weights", "1D", .0015                        # COST = lib.DAILY


def _channel(c, n, m):
    x = c.to_numpy(); hi = c.shift(1).rolling(n).max().to_numpy(); lo = c.shift(1).rolling(m).min().to_numpy(); s = False; o = np.zeros(len(x), int)
    for t in range(len(x)):
        if np.isnan(hi[t]) or np.isnan(lo[t]): continue
        if not s and x[t] > hi[t]: s = True
        elif s and x[t] < lo[t]: s = False
        o[t] = s
    return o


def position(get):
    c = get("1D")["c"]; lc = np.log(c); s = lc.diff().rolling(30).std()
    a = sum((((lc - lc.shift(n)) / (s * n**.5)) > .75).astype(int) for n in (10, 15, 20, 30, 40, 60)) >= 3
    b = sum((c > c.rolling(n).mean()).astype(int) for n in (5, 10, 20, 40)) >= 3
    d = sum(_channel(c, n, m) for n, m in ((5, 2), (10, 3), (20, 5), (30, 7))) >= 2
    return ((a.astype(int) + b.astype(int) + d.astype(int)) >= 2).astype(float)
