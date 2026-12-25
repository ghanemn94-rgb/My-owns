"""LEARNED track, frozen rule (L5): a ridge model of next week's BTC return, refit every month on all past data, decides how much of the account is in BTC; the rest is cash.
 Features (price only): distance from SMA50, distance from SMA200, last-7-day return (all in units of volatility), short/long volatility ratio. History starts 2012.
 Label: open t+1 -> open t+8, divided by 30-day vol. A fit at day T uses only labels that ended at least 7 days before T.
 Penalty: prior that all features together explain a weekly correlation of 0.10; never tuned. No free drift: the average past gain is not assumed to continue (no intercept).
 Size: half Kelly = .5 * forecast annual Sharpe / annual vol, 0..100%. Weekly decision (Sunday close, next open), trades under 5% of equity skipped. Coins and non-price inputs were tested and dropped (research.py)."""
import functools, numpy as np, pandas as pd
import universe as U
from common import DATA
P0 = dict(h=7, embargo=7, f1=50, f2=200, rev=7, vn=30, v1=20, v2=180, ic=.10, kelly=.5, band=.05, weekday=6)
def params(draw):
    p = dict(P0)
    if draw:
        r = np.random.default_rng(draw)
        for k, v in P0.items():
            if k == "weekday": p[k] = int(r.integers(0, 7))
            elif k in ("h", "embargo", "rev"): p[k] = int(r.integers(6, 9))
            else: x = v * r.uniform(.8, 1.2); p[k] = int(round(x)) if isinstance(v, int) else x
    return p

@functools.lru_cache(maxsize=1)
def btc_long():                                                                              # 2012 -> last day of the data
    c = pd.read_pickle(DATA / "crypto.pkl"); h = pd.read_parquet(DATA / "alt/btc_2012_2016.parquet"); h = h.loc[:c["close"].index[0] - pd.Timedelta(days=1)]
    O, C = (pd.concat([h[k], c[k]["BTC"]]).astype(float) for k in ("open", "close")); C = C.ffill(); return O.fillna(C.shift(1)), C      # audit: a missing price must not turn every later fit into NaN

@functools.lru_cache(maxsize=64)
def exposure(draw):
    """share of equity in BTC wanted at each daily close; the fit in force is the one made on the first day of that calendar month"""
    p = params(draw); O, C = btc_long(); l = np.log(C); r = l.diff(); v = r.rolling(p["vn"]).std(); s = lambda n: np.log(C.rolling(n).mean()); vol = lambda n: r.rolling(n).std()
    X = pd.DataFrame({"trend50": (l - s(p["f1"])) / v / p["f1"] ** .5, "trend200": (l - s(p["f2"])) / v / p["f2"] ** .5, "last_week": (l - l.shift(p["rev"])) / v / p["rev"] ** .5, "vol_ratio": np.log(vol(p["v1"]) / vol(p["v2"]))}).dropna()
    y = (np.log(O.shift(-1 - p["h"]) / O.shift(-1)) / v / p["h"] ** .5).clip(-3, 3).reindex(X.index).values; d = X.index; A = X.values; k = A.shape[1]; f = np.zeros(len(d)); m = d.year * 12 + d.month; a = np.flatnonzero(np.r_[True, m[1:] != m[:-1]])
    for i, e in zip(a, np.r_[a[1:], len(d)]):
        n = d.searchsorted(d[i] - pd.Timedelta(days=1 + p["h"] + p["embargo"]), "right")       # purge
        if n < 60: continue
        mu, sd = A[:n].mean(0), A[:n].std(0); z = lambda B: ((B - mu) / sd).clip(-3, 3); Z = z(A[:n]); w = 1 / p["h"]      # overlapping daily rows: h of them = one observation
        f[i:e] = z(A[i:e]) @ np.linalg.solve(w * Z.T @ Z + np.eye(k) * k / p["ic"] ** 2, w * Z.T @ y[:n])
    return (p["kelly"] * pd.Series(f, d) * (365 / p["h"]) ** .5 / (v.reindex(d) * 365 ** .5)).clip(0, 1)

@functools.lru_cache(maxsize=4)
def prices(coins): D = U.crypto(coins); return pd.Series(D.O[:, D.btc], D.idx), pd.Series(D.C[:, D.btc], D.idx).ffill()      # audit: missing close -> last close

def build(start, end, coins="user", fee_mult=1.0, delay=0, draw=0):
    p = params(draw); fee = .0015 * fee_mult; O, C = prices(coins); idx = C.index; W = exposure(draw).reindex(idx).fillna(0).values; O, C = O.values, C.values
    i0 = idx.searchsorted(pd.Timestamp(start)); i1 = idx.searchsorted(pd.Timestamp(end), "right") - 1; dec = [t for t in np.flatnonzero(idx.dayofweek == p["weekday"]) if t < i1]
    prev = [t for t in dec if t < i0 - 1]; due = {i0 + delay: W[prev[-1]]} if prev else {}; due.update({t + 1 + delay: W[t] for t in dec if t >= i0 - 1})      # starts with the latest weekly decision
    cash, n, nav = 1., 0., [1.]
    for t in range(i0, i1 + 1):
        if t in due and not O[t] > 0: due.setdefault(t + 1, due[t])      # audit: no open that day -> the order waits for the next open
        elif t in due:
            eq = cash + n * O[t]; w = due[t]; d = w * eq - n * O[t]
            if abs(d) > p["band"] * eq or (w == 0 and n > 0):
                if d > 0: d = min(d, cash / (1 + fee))
                n = 0. if w == 0 else n + d / O[t]; cash -= d + abs(d) * fee
        nav.append(cash + n * C[t])
    return pd.Series(nav, idx[i0 - 1:i1 + 1])
