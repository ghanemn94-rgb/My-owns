"""Back test of core.py on 1-minute bars. run(paxg, gold) takes two polars frames: paxg t o h l c qv tbq n (Binance klines, t = open time in UTC ms), gold t c (rows only while gold is open)."""
import math, numpy as np
from .core import Premium, Account, HALF, SELL, BUY, LAG, CENTRAL, HARSH

MIN, DAY = 60000, 86400000


def tick_of(day):
    """Binance tick size of PAXGUSDT: 1 USD from 2021-08-27 to 2025-05-15, 1 cent before and after"""
    return 1.0 if np.datetime64("2021-08-27") <= day <= np.datetime64("2025-05-15") else 0.01


def grid(paxg, gold):
    t0, t1 = int(paxg["t"][0]), int(paxg["t"][-1]); n = (t1 - t0) // MIN + 1; g = {"t": t0 + np.arange(n) * MIN}
    def put(f, c, fill): v = np.full(n, fill); k = (f["t"].to_numpy() - t0) // MIN; q = (k >= 0) & (k < n); v[k[q]] = f[c].to_numpy()[q]; return v
    for c in ("h", "l", "c"): g[c] = put(paxg, c, np.nan)
    for c in ("qv", "tbq", "n"): g[c] = put(paxg, c, 0.)
    g["gold"] = put(gold, "c", np.nan); return g


def fair_values(g, half=HALF):
    """fair value known at the END of every minute (nan before the average is warm)"""
    p = Premium(half); F = []; X = P = None; log = math.log
    for c, n, x in zip(g["c"].tolist(), g["n"].tolist(), g["gold"].tolist()):
        if n > 0: P = c
        if x == x:
            X = x
            if n > 0: p.add(log(c / x))
        F.append(p.fair(X) or math.nan)
    return np.array(F)


def run(paxg, gold, start, sell=SELL, buy=BUY, lag=LAG, size=1e4, share=.6, fee=7.5e-4, g=None, F=None):
    """-> dict: days, r (daily return), hold (daily return of just holding PAXG), fills [(t, side, price, ounces)], invested. the account is put back to `size` every UTC midnight so that size keeps its meaning"""
    g = g or grid(paxg, gold); F = fair_values(g) if F is None else F
    i0 = int((np.datetime64(start).astype("datetime64[ms]").astype(np.int64) - g["t"][0]) // MIN)
    P = float(g["c"][:i0][g["n"][:i0] > 0][-1]); a = Account(0., size / P, share, fee); D, R, H = [], [], []; p0 = P; inv = 0.
    H_, L_, C_, Q_, B_, N_, T_ = (g[k].tolist() for k in ("h", "l", "c", "qv", "tbq", "n", "t")); F_ = F.tolist()
    tk = tick_of(np.datetime64(T_[i0], "ms").astype("datetime64[D]"))
    for i in range(i0, len(T_)):
        if N_[i] > 0:
            f = F_[i - lag]
            if f == f: a.minute(T_[i], H_[i], L_[i], Q_[i], B_[i], f, tk, P, sell, buy)
            P = C_[i]
        if (T_[i] + MIN) % DAY == 0:
            v = a.value(P); D.append(T_[i] // DAY); R.append(v / size - 1); H.append(P / p0 - 1); inv += a.oz * P / v
            a.usd *= size / v; a.oz *= size / v; p0 = P; tk = tick_of(np.datetime64(D[-1] + 1, "D"))
    return dict(days=np.array(D).astype("datetime64[D]"), r=np.array(R), hold=np.array(H), fills=a.fills, invested=inv / len(D), size=size)


def stats(x, lo=None, hi=None):
    """mean %/day, of holding, extra (log), t of the extra, beta, alpha, t of alpha, deepest fall, per year"""
    k = np.ones(len(x["days"]), bool)
    if lo: k &= x["days"] >= np.datetime64(lo)
    if hi: k &= x["days"] < np.datetime64(hi)
    r, h = x["r"][k], x["hold"][k]; e = np.log1p(r) - np.log1p(h); n = len(r); b = np.cov(r, h)[0, 1] / h.var(ddof=1); al = r - b * h
    dd = lambda z: float((np.cumprod(1 + z) / np.maximum.accumulate(np.r_[1, np.cumprod(1 + z)])[1:] - 1).min())
    turn = sum(p * o for t, s, p, o in x["fills"] if k[np.clip(np.searchsorted(x["days"], np.datetime64(t, "ms").astype("datetime64[D]")), 0, len(k) - 1)]) / x["size"]
    return dict(days=n, mean=100 * r.mean(), hold=100 * h.mean(), extra=100 * e.mean(), t=e.mean() / e.std(ddof=1) * n ** .5, beta=b, alpha=100 * al.mean(), t_alpha=al.mean() / al.std(ddof=1) * n ** .5,
                dd=100 * dd(r), dd_hold=100 * dd(h), total=100 * (np.prod(1 + r) - 1), total_hold=100 * (np.prod(1 + h) - 1), trips=turn / 2 / n * 365)


def line(lab, s):
    return f"{lab:34s} {s['days']:4d} d | {s['mean']:+.3f} %/day (hold {s['hold']:+.3f}) extra {s['extra']:+.3f} t {s['t']:+.1f} | beta {s['beta']:.2f} alpha {s['alpha']:+.3f} t {s['t_alpha']:+.1f} | fall {s['dd']:.0f} (hold {s['dd_hold']:.0f}) | total {s['total']:+.0f} (hold {s['total_hold']:+.0f}) % | trips/yr {s['trips']:.0f}"
