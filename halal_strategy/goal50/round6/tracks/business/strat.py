"""Track business. Own the coins whose business is cheap and grows faster than its price; half size when most businesses shrink; cash when bitcoin is below its trend.
score  = G + V.  G: mean rank of 30-day growth of fees, revenue, DEX volume, tvl, application fees (all minus the coin's own price change over the same days), tvl without own token, stablecoins, active addresses, transactions.
         V: mean rank of fees, revenue, holders' revenue, tvl, DEX volume, active addresses per dollar of market cap (ranked inside applications / chains). A missing value is neutral (0), few values are shrunk to 0.
picks  = the N best of all eligible coins, equal weight, chosen once a week.   size = 1 if more than half of the coins with data have growing business, else LOW.   gate = bitcoin above its mean of MA days (daily).
Everything of row t is known at the close of t; coins.sim fills at the open of t+1."""
import os, sys, functools; sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "lib"))
import numpy as np, pandas as pd, coins, info
from scipy.stats import rankdata
BASE = dict(N=10, day=6, g=30, ma=50, thr=.5, low=.5, shrink=2., wg=1.)      # day 6 = decided at the close of Sunday (UTC)
def params(draw=0):
    p = dict(BASE)
    if draw:
        r = np.random.default_rng(1000 + draw); j = lambda x, s=.3: x * r.uniform(1 - s, 1 + s)
        p = dict(N=int(round(j(10))), day=int(r.integers(7)), g=int(round(j(30))), ma=int(round(j(50))), thr=j(.5, .2), low=j(.5), shrink=j(2.), wg=j(1.))
    return p
def sh(X, k): Y = np.full(X.shape, np.nan); Y[k:] = X[:-k]; return Y
def L(X):
    with np.errstate(all="ignore"): return np.where(X > 0, np.log(X), np.nan)
def rk(X, OK, mn):
    R = np.full(X.shape, np.nan); ok = np.isfinite(X) & OK
    for t in np.flatnonzero(ok.sum(1) >= mn): j = np.flatnonzero(ok[t]); R[t, j] = (rankdata(X[t, j]) - .5) / len(j) - .5
    return R
GROW = [("fees_30d", 1e4, 1), ("rev_30d", 1e4, 1), ("dexvol_30d", 1e6, 1), ("tvl", 1e6, 2), ("tvl_exown", 1e6, 0), ("stables_chain", 1e6, 0), ("adr_act_30d", 100, 0), ("tx_cnt_30d", 100, 0), ("ecofees_30d", 1e4, 1)]
VAL = ["fees_30d", "rev_30d", "holders_rev_30d", "tvl", "dexvol_30d", "adr_act_30d"]
@functools.lru_cache(maxsize=1)
def data():
    D = coins.load(); F = info.load(D, "fundamentals"); F = {k: F[k] for k in {a for a, _, _ in GROW} | set(VAL) | {"kind", "mcap"}}
    mc = np.where(F["mcap"] > 1e6, F["mcap"], np.nan); V = []
    for k in VAL: x = np.where(F[k] >= 0, F[k], np.nan) / mc; a = rk(x, D.EL & (F["kind"] == 1), 5); b = rk(x, D.EL & (F["kind"] == 2), 5); V.append(np.where(np.isfinite(a), a, b))
    return D, F, np.stack(V)
def mean_shrunk(A, s): n = np.isfinite(A).sum(0); return np.nansum(A, 0) / (n + s)
@functools.lru_cache(maxsize=8)
def growth(g):
    D, F, _ = data(); P = L(D.C); m = L(pd.DataFrame(D.C).rolling(30, min_periods=24).mean().values); q = {0: 0., 1: m - sh(m, g), 2: sh(P, 2) - sh(P, g + 2)}; X = []
    for k, floor, usd in GROW: b = sh(F[k], g); X.append(L(F[k]) - L(np.where(b >= floor, b, np.nan)) - q[usd])
    X = np.stack([np.where(D.EL, x, np.nan) for x in X]); n = np.isfinite(X).sum(0); mean = np.nansum(X, 0) / np.maximum(n, 1); c = (n > 0).sum(1)
    breadth = np.where(c >= 5, ((mean > 0) & (n > 0)).sum(1) / np.maximum(c, 1), 0.)
    return np.stack([rk(x, D.EL, 8) for x in X]).astype("f4"), breadth
@functools.lru_cache(maxsize=32)
def weights(draw=0):
    p = params(draw); D, F, V = data(); G, breadth = growth(p["g"]); S = p["wg"] * mean_shrunk(G, p["shrink"]) + mean_shrunk(V, p["shrink"])
    c = pd.Series(D.C[:, D.btc]); size = (c > c.rolling(p["ma"]).mean()).values * np.where(breadth > p["thr"], 1., p["low"])
    W = np.zeros(D.C.shape); last = np.zeros(W.shape[1]); wd = D.idx.dayofweek.values
    for t in range(len(W)):
        if wd[t] == p["day"]: last = np.zeros(W.shape[1]); j = np.flatnonzero(D.EL[t]); last[j[np.argsort(-S[t, j], kind="stable")[:p["N"]]]] = 1. / p["N"]
        W[t] = last * size[t] * D.EL[t]                                             # a pick that is no longer eligible today is neither bought nor kept
    return W
def build(start, end, fee_mult=1., delay=0, draw=0): return coins.sim(data()[0], weights(draw), start, end, fee=.0015 * fee_mult, delay=delay)
