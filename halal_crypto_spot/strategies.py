"""The three frozen architectures. Each returns target weights decided at the daily close (UTC), filled at the next open.

Shared building blocks (one ensemble everywhere, so there is little left to tune):
  donens(x)  mean of five Donchian states, n in (10,20,30,60,90): on when close = n-day high close, off when close = n/2-day low close
  G          donens(BTC): the market regime, 0 / .2 / ... / 1. It scales every position in every strategy
  bear cap   all weights x0.5 while BTC < SMA200
  eligible   >=200 daily bars of history, 30d median volume > $2M, halal allow-list
"""
import numpy as np, pandas as pd
from numba import njit

NS = (10, 20, 30, 60, 90)
P1 = dict(K=4, Kx=10, topn=30, thr=.5, ma_n=50, ext=2.5, tz=.20, capb=.5, moms=(7, 14, 28, 56, 90), ns=NS)
P2 = dict(K=5, Kx=10, topn=30, tv=.5, cap=.34, ma_n=50, mom=28, capb=.5, ns=NS)
P3 = dict(tv=.8, tilt=.5, ma_n=50, capb=.5, ns=NS)


def donchian(x, n, m):
    hi, lo = x.rolling(n, min_periods=n).max(), x.rolling(m, min_periods=m).min()
    s = pd.DataFrame(np.nan, x.index, x.columns).mask(x >= hi, 1.).mask(x <= lo, 0.)
    return s.ffill().fillna(0).where(x.notna(), 0)
def donens(x, ns=NS): return sum(donchian(x, n, n // 2) for n in ns) / len(ns)


def features(D, exclude=(), ma_n=50, ns=NS):
    C, V = D["close"], D["qvol"]; F = {"C": C}
    V = V.where(V.notna() | C.isna(), 2.5e6)                       # close-only 2017-18 sources carry no volume
    adv = V.rolling(30, min_periods=20).median()
    el = (C.notna().cumsum() >= 200) & (adv > 2e6) & C.notna(); el[[c for c in exclude if c in el]] = False
    alt = el.copy(); alt["BTC"] = False
    rel = C.div(C.BTC, axis=0); up = rel > rel.rolling(ma_n, min_periods=ma_n).mean()
    F.update(el=el, alt=alt, liq=adv.where(el).rank(axis=1, ascending=False), up=up, adv=adv,
             breadth=(up & alt).sum(axis=1) / alt.sum(axis=1).clip(lower=1), ethbtc=up["ETH"],
             G=donens(C[["BTC"]], ns)["BTC"], bear=~(C.BTC > C.BTC.rolling(200, min_periods=200).mean()),
             vol=np.log(C).diff().rolling(20, min_periods=15).std() * 365 ** .5)
    return F


@njit(cache=True)
def _hold(rank, ok, on, cl, ext, K, Kx, extx, tz):
    """Slot machine: enter best-ranked ok coins, keep while ok and rank<=Kx. Top-lock: once close/SMA50>extx, exit tz below peak close."""
    T, N = cl.shape; H = np.zeros((T, N)); h = np.zeros(N); hi = np.zeros(N); lk = np.zeros(N)
    for t in range(1, T):
        for i in range(N):
            if h[i] > 0:
                hi[i] = max(hi[i], cl[t, i])
                if ext[t, i] > extx: lk[i] = 1
                if (lk[i] > 0 and cl[t, i] < hi[i] * (1 - tz)) or not ok[t, i] or not (rank[t, i] <= Kx) or not on[t]: h[i] = 0; lk[i] = 0
        n = int(h.sum())
        if on[t]:
            for r in range(1, K + 1):
                if n >= K: break
                for i in range(N):
                    if rank[t, i] == r and ok[t, i] and h[i] == 0: h[i] = 1; hi[i] = cl[t, i]; lk[i] = 0; n += 1
        H[t] = h
    return H


def regime_rotator(D, exclude=(), **k):
    """S1. Cash <-> BTC <-> altseason leaders."""
    p = {**P1, **k}; F = features(D, exclude, p["ma_n"], p["ns"]); C, G = F["C"], F["G"]
    A = ((F["breadth"] > p["thr"]) * 1. + F["ethbtc"] * 1.) / 2                      # share of book open to alts: 0, .5, 1
    score = sum((C / C.shift(m) - 1).where(F["alt"]).rank(axis=1, pct=True) for m in p["moms"]) / len(p["moms"])
    ok = F["alt"] & (F["liq"] <= p["topn"]) & (C > C.shift(28)) & F["up"]
    rk = score.where(ok).rank(axis=1, ascending=False, method="first").fillna(1e9)
    ext = (C / C.rolling(50, min_periods=50).mean()).fillna(0)
    on = ((A * G) > 0).to_numpy()
    W = pd.DataFrame(_hold(rk.to_numpy(), ok.to_numpy(), on, C.to_numpy(), ext.to_numpy(), p["K"], p["Kx"], p["ext"], p["tz"]), C.index, C.columns)
    W = W.div(p["K"]).mul(A, axis=0); W["BTC"] = 1 - W.sum(axis=1)                   # everything not in alts is BTC ...
    return W.mul(G, axis=0).mul(np.where(F["bear"], p["capb"], 1.), axis=0).clip(lower=0)      # ... scaled by the BTC regime


def trend_leaders(D, exclude=(), **k):
    """S2. Volatility-sized trend leaders. BTC competes in the same pool as alts."""
    p = {**P2, **k}; F = features(D, exclude, p["ma_n"], p["ns"]); C = F["C"]
    up = F["up"].copy(); up["BTC"] = True
    s = donens(C, p["ns"]).where(F["el"] & (F["liq"] <= p["topn"]) & up, 0); ok = s > 0
    rk = (s * 1000 + C / C.shift(p["mom"]) - 1).where(ok).rank(axis=1, ascending=False, method="first").fillna(1e9)
    H = _hold(rk.to_numpy(), ok.to_numpy(), np.ones(len(C), bool), C.to_numpy(), np.zeros(C.shape), p["K"], p["Kx"], 1e9, 0.)
    W = (pd.DataFrame(H, C.index, C.columns) * s * p["tv"] / F["vol"]).clip(upper=p["cap"]).fillna(0)
    W = W.div(W.sum(axis=1).clip(lower=1), axis=0)
    return W.mul(F["G"], axis=0).mul(np.where(F["bear"], p["capb"], 1.), axis=0)


def majors_core(D, exclude=(), **k):
    """S3. BTC trend, vol-targeted, tilting half into ETH only while ETH beats BTC and ETH itself trends."""
    p = {**P3, **k}; F = features(D, exclude, p["ma_n"], p["ns"]); C, vol = F["C"], F["vol"]
    W = pd.DataFrame(0., C.index, C.columns); size = lambda c: (p["tv"] / vol[c]).clip(upper=1).fillna(0)
    e = (donens(C[["ETH"]], p["ns"])["ETH"] * size("ETH")).where(F["ethbtc"] & F["el"]["ETH"], 0) * (F["G"] > 0) * p["tilt"]
    W["ETH"] = e; W["BTC"] = F["G"] * size("BTC") * np.where(e > 0, 1 - p["tilt"], 1.)
    return W.mul(np.where(F["bear"], p["capb"], 1.), axis=0)


FINAL = {"S1 Regime Rotator": regime_rotator, "S2 Trend Leaders": trend_leaders, "S3 Majors Core": majors_core}

# Pre-registered neighbourhood for the plateau test: one change at a time, all reported
SLOW, FAST = (15, 30, 45, 90, 120), (8, 15, 20, 40, 60)
GRID = {
 "S1 Regime Rotator": [dict(K=3, Kx=8), dict(K=5, Kx=12), dict(K=6, Kx=15), dict(Kx=6), dict(topn=20), dict(topn=45), dict(thr=.4), dict(thr=.6), dict(ma_n=35), dict(ma_n=70),
                       dict(ext=2.0), dict(ext=99.), dict(tz=.15), dict(tz=.3), dict(capb=1.), dict(capb=0.), dict(moms=(14, 28)), dict(moms=(28, 56, 90)), dict(ns=SLOW), dict(ns=FAST)],
 "S2 Trend Leaders": [dict(K=3, Kx=6), dict(K=4, Kx=8), dict(K=7, Kx=14), dict(K=10, Kx=20), dict(Kx=5), dict(topn=20), dict(topn=45), dict(tv=.3), dict(tv=.4), dict(tv=.7), dict(cap=.25), dict(cap=.5),
                      dict(ma_n=35), dict(ma_n=70), dict(mom=14), dict(mom=56), dict(capb=1.), dict(capb=0.), dict(ns=SLOW), dict(ns=FAST)],
 "S3 Majors Core": [dict(tv=.5), dict(tv=.65), dict(tv=1.), dict(tv=1.3), dict(tilt=.25), dict(tilt=.75), dict(tilt=1.), dict(tilt=0.), dict(ma_n=35), dict(ma_n=70), dict(ma_n=100), dict(capb=1.), dict(capb=0.),
                    dict(ns=SLOW), dict(ns=FAST)],
}
