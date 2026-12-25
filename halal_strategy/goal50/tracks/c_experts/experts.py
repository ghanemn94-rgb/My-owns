"""Paper books of the 11 experts. Each frozen rule runs in its own (copied) engine from the first day of data, pays its own costs, and reports at every close the coin weights it wants to hold from the next open.
papers(coins, draw, fee) -> D, names, G [days x experts] daily log growth of the paper books, W [experts x days x coins] wanted weights."""
import functools, numpy as np, pandas as pd
from dataclasses import replace
import universe as U, v1_engine as V, x_timing as XT, x_selection as XS, x_cointrend as XC, x_learned as XL
from common import DATA
NAMES = ["V1", "D1", "nonprice", "cointrend", "timing", "selection", "unified", "learned", "btc50", "btc200", "ewtrend"]

@functools.lru_cache(maxsize=2)
def data(coins):                                                                                   # CryptoData + dollar volume (.V) + filled closes (.F)
    D = XS.data(coins); B = D.btc; c = D.dfC.iloc[:, B].ffill(); o = pd.Series(D.O[:, B], D.idx).fillna(c.shift(1))
    if (c.notna() & D.dfC.iloc[:, B].isna()).any() or (o.notna().values & np.isnan(D.O[:, B])).any():         # audit: a missing BTC day (close = last close, open = close before) must not turn paper books and trust into NaN = cash for ever, nor switch the averages off for 200 days
        D.dfC = D.dfC.assign(**{D.names[B]: c}); D.C = D.dfC.values; D.O = D.O.copy(); D.O[:, B] = o.values; D._c.clear()
    D.F = D.dfC.ffill(limit=10); D.sg = {}; return D

@functools.lru_cache(maxsize=1)
def chain():                                                                                       # nonprice: Bitcoin network use
    o = pd.read_parquet(DATA / "alt" / "onchain_btc.parquet")[["AdrActCnt", "TxCnt", "FeeTotNtv", "HashRate"]].astype(float); o.index = pd.DatetimeIndex(o.index).as_unit("ns")
    return o.reindex(pd.date_range(o.index[0], o.index[-1])).ffill(limit=7)
def growing(short, long, mid, votes=2):
    o = chain(); a = o.rolling(short).mean(); b = o.rolling(long).mean(); b["HashRate"] = o["HashRate"].rolling(mid).mean(); g = (a > b).sum(axis=1).ge(votes).astype(float).where(a.notna().all(axis=1) & b.notna().all(axis=1))
    g.index = g.index + pd.Timedelta(days=1); return g                                             # published a day later

def uni_score(D, h1=30, h2=90, k=.25, s=.25):                                                      # unified: k x shrunken trend growth - (1-k) x variance / 2
    l = np.log(D.dfC); m = .5 * (l - l.shift(h1)) * 365 / h1 + .5 * (l - l.shift(h2)) * 365 / h2; v = l.diff().rolling(h2, min_periods=h2).var() * 365; mb = m.iloc[:, D.btc]
    return (k * m.mul(s).add((1 - s) * mb, axis=0) - (1 - k) * v / 2).values

def book(D, W, fee, gap=.05, line=.005, delay=0, t0=0, t1=None, detail=False):
    """one real account that follows target weights W[t] (decided at close t, traded at the open of t+1+delay). NAV array from t0 (=1) to t1."""
    C, O = D.C, D.O; t1 = len(C) - 1 if t1 is None else t1; N = C.shape[1]; n = np.zeros(N); last = np.zeros(N); cash = 1.; nav = np.ones(t1 - t0 + 1); q = []; turn = 0.; H = np.zeros((t1 - t0 + 1, N)); eq = 1.
    for t in range(t0, t1 + 1):
        if q and q[0][0] <= t:
            _, w, u = q.pop(0); live = O[t] > 0; px = np.where(live, O[t], last); d = np.where(np.isnan(w), 0., u - n)                                    # units fixed at the decision close
            sell = np.maximum(-d, 0.); v = sell @ px; cash += v * (1 - fee); n = n - sell; b = np.where(live, np.maximum(d, 0.), 0.); a = b @ px; k = min(1., cash / (a * (1 + fee))) if a > 0 else 0.
            n = n + b * k; cash -= a * k * (1 + fee); turn += (v + a * k) / eq
        last = np.where(np.isfinite(C[t]), C[t], last); val = n * last; eq = cash + val.sum(); nav[t - t0] = eq; H[t - t0] = val / eq
        if q: continue                                                                             # (delay only) an order is still on its way
        w = W[t]; cur = val / eq; z = (w == 0) & (cur > 0); d = np.abs(w - cur)
        if d.sum() > gap or (z.any() and w.sum() == 0):
            w = np.where((d >= line) | z, w, np.nan); q.append((t + 1 + delay, w, np.where(last > 0, np.nan_to_num(w) * eq / np.where(last > 0, last, 1.), 0.)))
    return (nav, H, turn) if detail else nav

def learned(D, draw, fee):
    p = XL.params(draw); X = XL.exposure(draw).reindex(D.idx).fillna(0.).values; T, B = len(D.idx), D.btc; O = D.O[:, B]; C = pd.Series(D.C[:, B]).ffill().values; W = np.zeros(D.C.shape); nav = np.ones(T); cash, n, due = 1., 0., None
    for t in range(T):
        if due is not None and O[t] > 0:
            eq = cash + n * O[t]; d = due * eq - n * O[t]
            if abs(d) > p["band"] * eq or (due == 0 and n > 0): d = min(d, cash / (1 + fee)); n = 0. if due == 0 else n + d / O[t]; cash -= d + abs(d) * fee
            due = None
        nav[t] = eq = cash + n * (C[t] if C[t] > 0 else 0.); W[t, B] = n * C[t] / eq if n > 0 else 0.
        if D.idx[t].dayofweek == p["weekday"]:
            due = X[t]
            if abs(due - W[t, B]) > p["band"] or due == 0: W[t, B] = due
    return nav, W

@functools.lru_cache(maxsize=1)
def papers(coins="user", draw=0, fee=.0015):
    D = data(coins); T, B = len(D.idx), D.btc; a, b = D.idx[1], D.idx[-1]; kw, sg, us, e50, e200 = {}, dict(short=30, long=365, mid=60), {}, 50, 200
    if draw:                                                                                       # each expert gets the neighbour it would get in its own track
        r = np.random.default_rng(draw); j = lambda v: int(round(v * r.uniform(.8, 1.2))); kw = dict(fast=j(50), slow=j(200), wide=j(75), ema=j(20), breadth_n=j(60), weekday=int(r.integers(0, 7))); sg = dict(short=j(30), long=j(365), mid=j(60))
        us = dict(h1=j(30), h2=j(90), k=.25 * r.uniform(.8, 1.2), s=.25 * r.uniform(.8, 1.2)); e50, e200 = j(50), j(200)
    P = V.CP(fee=fee, **kw); v1 = lambda p, **z: V.run(D, a, b, p, **z); out = {}
    out["V1"] = v1(P); out["D1"] = v1(replace(P, use_bear=False, use_volcap=False)); R0 = V.regimes(D, P); g = growing(**sg).reindex(D.idx).values
    out["nonprice"] = v1(P, R=np.where((R0 == 1) & (g == 1), 2, np.where((R0 == 1) & (g == 0), 0, R0))); out["unified"] = v1(P, score=uni_score(D, **us))
    pc = XC.jitter(XC.BASE, draw) if draw else XC.BASE; out["cointrend"] = XC.run(D, a, b, replace(pc, fee=fee)); out["timing"] = XT.simulate(D, a, b, XT.params(draw), fee); out["selection"] = XS.run(D, a, b, replace(XS.params(draw), fee=fee))
    out["learned"] = learned(D, draw, fee); ok = (D.age >= 200) & np.isfinite(D.C); on = ok & (D.C > D.sma(e50)); Z = lambda x: (lambda W: (W.__setitem__((slice(None), B), x), W)[1])(np.zeros(D.C.shape))
    for k, W in (("btc50", Z(on[:, B] * 1.)), ("btc200", Z((D.C[:, B] > D.sma(e200)[:, B]) * 1.)), ("ewtrend", on / np.maximum(on.sum(1, keepdims=True), 4))): out[k] = (book(D, W, fee), W)
    G = np.column_stack([np.diff(np.log(out[k][0]), prepend=0.) for k in NAMES]); W = np.stack([out[k][1] for k in NAMES]); return D, G, W / np.maximum(W.sum(2, keepdims=True), 1.)          # a row never asks for more than 100%
