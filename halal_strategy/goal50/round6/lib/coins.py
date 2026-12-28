"""Binance spot universe with dead coins, daily (UTC). Everything indexed t is known at the close of t; orders fill at the open of t+1.
load() -> D: idx (days), ent ('SYM#life'), matrices days x coins O H L C (USD), QV (dollar volume), N (trades), TBQ (taker-buy dollars), USDT (a USDT pair traded); AGE (days of history), LQ (30-day median dollar volume), EL = AGE>=90 & LQ>=3m: what may be bought. D.btc = index of BTC.
sim(D, W, start, end, ...) -> NAV of target weights W[t]. Long only, sum<=1, cash 0%. A coin that stops trading is cashed at 90% of its last close.
Folder: env COINS_DIR (design = cut at 2020-12-31, full)."""
import os, numpy as np, pandas as pd, functools, numba as nb
class _D: pass
@functools.lru_cache(maxsize=1)
def load(minq=3e6, minage=90):
    z = np.load(os.environ["COINS_DIR"] + "/coins.npz"); D = _D(); D.idx = pd.DatetimeIndex(z["cal"]); D.ent = z["ent"].astype(str); D.sym = np.array([e.split("#")[0] for e in D.ent])
    for a, b in dict(O="o", H="h", L="l", C="c", QV="qv", N="n", TBQ="tbq").items(): setattr(D, a, z[b].astype("f8"))
    D.USDT = z["usdt"]; h = np.isfinite(D.C); D.AGE = np.cumsum(h, 0); D.LQ = pd.DataFrame(D.QV).rolling(30, min_periods=25).median().values
    D.EL = h & (D.AGE >= minage) & (D.LQ >= minq); D.btc = int(np.flatnonzero(D.sym == "BTC")[0]); return D
@nb.njit(cache=True)
def _run(O, C, W, i0, i1, fee, band, delay, hair):
    T, N = C.shape; n = np.zeros(N); last = np.zeros(N); cash = 1.; nav = np.ones(i1 - i0 + 2); ex = np.zeros(i1 - i0 + 2); turn = 0.; w = np.zeros(N); have = False; gone = np.zeros(N)
    for j in range(N):
        for t in range(i0):
            if np.isfinite(C[t, j]): last[j] = C[t, j]
    for t in range(i0 - 1, i1 + 1):
        if have:
            eq = cash
            for j in range(N):
                if n[j] > 0: eq += n[j] * (O[t, j] if np.isfinite(O[t, j]) else last[j])
            for j in range(N):                                                   # sells first
                if n[j] > 0 and np.isfinite(O[t, j]):
                    d = w[j] * eq - n[j] * O[t, j]
                    if d < 0 and (w[j] <= 0 or -d > band * eq): cash += -d * (1 - fee); turn += -d / eq; n[j] += d / O[t, j]
                    if w[j] <= 0: n[j] = 0.
            need = 0.
            for j in range(N):
                if w[j] > 0 and np.isfinite(O[t, j]):
                    d = w[j] * eq - n[j] * O[t, j]
                    if d > 0 and (n[j] == 0 or d > band * eq): need += d * (1 + fee)
            k = min(1., cash / need) if need > 0 else 0.
            for j in range(N):
                if w[j] > 0 and np.isfinite(O[t, j]):
                    d = w[j] * eq - n[j] * O[t, j]
                    if d > 0 and (n[j] == 0 or d > band * eq): cash -= k * d * (1 + fee); turn += k * d / eq; n[j] += k * d / O[t, j]
        val = 0.
        for j in range(N):
            if np.isfinite(C[t, j]): last[j] = C[t, j]; gone[j] = 0
            elif n[j] > 0:
                gone[j] += 1
                if gone[j] >= 5: cash += n[j] * last[j] * hair * (1 - fee); n[j] = 0.
            val += n[j] * last[j]
        nav[t - i0 + 1] = cash + val; ex[t - i0 + 1] = val / (cash + val); s = t - delay
        if s >= 0:
            have = True
            for j in range(N): w[j] = W[s, j] if np.isfinite(W[s, j]) else 0.
    return nav, ex, turn
def sim(D, W, start, end, fee=.0015, band=.02, delay=0, hair=.9, detail=False):
    """W: days x coins, target weight decided at the close of each day (same row = hold; changes below `band` of equity are not traded)"""
    i0 = max(D.idx.searchsorted(pd.Timestamp(start)), 1); i1 = D.idx.searchsorted(pd.Timestamp(end), "right") - 1; W = np.nan_to_num(W); assert W.min() >= 0 and W.sum(1).max() <= 1 + 1e-9
    nav, ex, turn = _run(D.O, D.C, W, i0, i1, fee, band, delay, hair); s = pd.Series(nav, D.idx[i0 - 1:i1 + 1]); return dict(nav=s, expo=pd.Series(ex, s.index), turn=turn / (len(s) / 365.25)) if detail else s
def stats(n):
    y = (n.index[-1] - n.index[0]).days / 365.25; r = n.pct_change().dropna(); return dict(cagr=100 * ((n.iloc[-1] / n.iloc[0]) ** (1 / y) - 1), dd=100 * (n / n.cummax() - 1).min(), sharpe=r.mean() / r.std() * 365.25 ** .5 if r.std() > 0 else 0.)
def yearly(n): g = n.groupby(n.index.year).last(); g = pd.concat([n.iloc[:1].rename(index={n.index[0]: g.index[0] - 1}), g[g.index > n.index[0].year] if n.index[0].month == 12 else g]); return (100 * (g / g.shift() - 1)).dropna().round(0).astype(int).to_dict()
