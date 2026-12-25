"""Trend family: 8 ways to ride a move, from days to a year. Rules and numbers were chosen on 2014-2017 only; 2018-2020 was scored once, after this file was final.
4h rules (cost 0.20%): fast, squeeze, ratchet, bear.  Rules decided once a day at 00:00 UTC (cost 0.15%): accel, smooth, steady, anchor.
All of them only use closed bars, prices relative to their own past, and no volume."""
import numpy as np, pandas as pd, numba as nb, lib
DAILY = ("accel", "smooth", "steady", "anchor"); FOURH = ("fast", "squeeze", "ratchet", "bear")


def hold(on, off):
    """1 from the bar where `on` is true until the bar where `off` is true (on wins a tie); NaN until the first of the two happens."""
    s = pd.Series(np.nan, on.index); s[off] = 0.; s[on] = 1.; return s.ffill()


@nb.njit(cache=True)
def _trail(on, c, a, k, tmax):
    T = len(c); w = np.zeros(T); p = False; top = 0.; n = 0
    for t in range(T):
        if p and (c[t] < top - k * a[t] or (tmax > 0 and n >= tmax)): p = False      # sold at this bar; a new entry needs a later bar
        elif not p and on[t]: p = True; top = c[t]; n = 0
        if p: top = max(top, c[t]); n += 1
        w[t] = p
    return w


def trail(on, c, a, k=4., tmax=0):
    """Buy when `on`, sell when the close is k average ranges under the best close since the purchase, or after tmax bars."""
    w = pd.Series(_trail(on.to_numpy(bool), c.to_numpy(float), a.fillna(np.inf).to_numpy(float), k, tmax), c.index); return w.where(a.notna())


def experts(D):
    b, d = D.bars("4h"), D.bars("1D"); c, l = b["c"], np.log(b["c"]); C, L = d["c"], np.log(d["c"]); r = L.diff(); day = lambda s: lib.daily_to_4h(s, D); mean = lambda x: sum(x) / len(x); E = {}
    atr = (np.maximum(b["h"], c.shift()) - np.minimum(b["l"], c.shift())).rolling(120).mean()                          # average 4h range of the last 20 days
    # fast: 1, 2 and 3-day moves in units of normal noise
    s = l.diff().rolling(180).std(); z = mean([l.diff(k) / (s * k**.5) for k in (6, 12, 18)]); E["fast"] = hold(z > 1, z < -.5)
    # squeeze: first break upwards after an unusually narrow range
    def squeeze(n):
        hi, lo = c.rolling(n).max(), c.rolling(n).min(); q = np.log(hi / lo).rolling(720).rank(pct=True).shift(); return trail((c > hi.shift()) & (q < .4), c, atr, 4., 90).where(q.notna())
    E["squeeze"] = mean([squeeze(6 * n) for n in (7, 10, 14)])
    # ratchet: new 10/15/20-day high, then a trailing stop
    E["ratchet"] = mean([trail(c >= c.rolling(6 * n).max(), c, atr) for n in (10, 15, 20)])
    # accel: the move is speeding up (MACD line above its own average)
    m = L.ewm(span=12, min_periods=26).mean() - L.ewm(span=26, min_periods=26).mean(); g = m.ewm(span=9, min_periods=9).mean(); E["accel"] = day((m > g).astype(float).where(g.notna()))
    # smooth: only clean trends, net move divided by the path walked
    e = lambda n: L.diff(n) / r.abs().rolling(n).sum(); E["smooth"] = day(mean([hold(e(n) > .35, e(n) < .15) for n in (15, 20, 30)]))
    # steady: 1, 2 and 4-month direction, sized down when the market is wild
    vol = r.rolling(30).std() * 365**.5; v = mean([(C > C.shift(h)).astype(float) for h in (28, 56, 112)]).where(C.shift(112).notna()); E["steady"] = day((4 * v * (.4 / vol).clip(upper=1.)).round() / 4)
    # anchor: price is still near its one-year high
    x = C / C.rolling(365).max(); E["anchor"] = day(hold(x > .75, x < .65))
    # bear: new 10-day high while the long trend is down (rallies the slow experts miss)
    a = C.rolling(200).mean(); under = day((C < a).astype(float).where(a.notna())); E["bear"] = trail((c >= c.rolling(60).max()) & (under > 0), c, atr).where(under.notna())
    return pd.DataFrame(E)[["fast", "squeeze", "ratchet", "accel", "smooth", "steady", "anchor", "bear"]]
