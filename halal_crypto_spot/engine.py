"""Spot-only, long-only, cash-earns-zero portfolio simulator.

W[t] = target weights computed from data up to and including close t. They are executed at OPEN t+1.
Sells fill first, then buys, scaled so cash never goes below zero (no leverage is even representable).
A coin whose bars stop (delisting) is liquidated at its last close with an extra haircut.
"""
import numpy as np, pandas as pd
from numba import njit

COST, START, DELIST_HAIRCUT = 0.0015, 50_000.0, 0.10


@njit(cache=True)
def _sim(W, O, C, cost, band, start, haircut):
    T, N = W.shape
    eq = np.empty(T); expo = np.zeros((T, N)); turn = np.zeros(T)
    q = np.zeros(N); last = np.zeros(N); cash = start
    ci = np.zeros(N); co = np.zeros(N); t0 = np.zeros(N, np.int64); tr = []
    pnl = np.zeros(N); eq[0] = start
    for i in range(N):
        if C[0, i] == C[0, i]: last[i] = C[0, i]
    for t in range(1, T):
        E = cash
        for i in range(N):
            if q[i] > 0:
                if O[t, i] == O[t, i]: E += q[i] * O[t, i]
                else:                                             # delisted while held
                    v = q[i] * last[i] * (1 - haircut) * (1 - cost); cash += v; E += v; co[i] += v
                    tr.append((i, t0[i], t, co[i] / ci[i] - 1, co[i] - ci[i])); pnl[i] += co[i] - ci[i]
                    q[i] = 0; ci[i] = 0; co[i] = 0
        need = 0.0; buys = np.zeros(N)
        for i in range(N):
            px = O[t, i]
            if px != px: continue
            cur = q[i] * px; tgt = W[t - 1, i] * E
            if tgt <= 0 and cur > 0:
                v = cur * (1 - cost); cash += v; co[i] += v; turn[t] += cur / E
                tr.append((i, t0[i], t, co[i] / ci[i] - 1, co[i] - ci[i])); pnl[i] += co[i] - ci[i]
                q[i] = 0; ci[i] = 0; co[i] = 0
            elif tgt > 0 and cur - tgt > band * E:
                s = cur - tgt; cash += s * (1 - cost); co[i] += s * (1 - cost); q[i] -= s / px; turn[t] += s / E
            elif tgt > 0 and (tgt - cur > band * E or (cur == 0 and tgt > 0.005 * E)):
                buys[i] = tgt - cur; need += tgt - cur
        if need > 0:
            k = min(1.0, max(cash, 0.0) / (need * (1 + cost)))
            for i in range(N):
                if buys[i] > 0 and k > 0:
                    b = buys[i] * k
                    if q[i] == 0: t0[i] = t
                    q[i] += b / O[t, i]; cash -= b * (1 + cost); ci[i] += b * (1 + cost); turn[t] += b / E
        E = cash
        for i in range(N):
            if C[t, i] == C[t, i]: last[i] = C[t, i]
            if q[i] > 0: v = q[i] * last[i]; E += v; expo[t, i] = v
        eq[t] = E
        for i in range(N): expo[t, i] /= E
    for i in range(N):
        if q[i] > 0:
            v = q[i] * last[i]; tr.append((i, t0[i], T - 1, (co[i] + v) / ci[i] - 1, co[i] + v - ci[i])); pnl[i] += co[i] + v - ci[i]
    return eq, expo, turn, tr, pnl


class Result:
    def __init__(s, eq, expo, turn, tr, pnl, names, idx):
        s.eq, s.names = pd.Series(eq, idx), names
        s.expo = pd.DataFrame(expo, idx, names); s.turn = pd.Series(turn, idx); s.pnl = pd.Series(pnl, names)
        s.trades = pd.DataFrame(tr, columns=["i", "t0", "t1", "ret", "pnl"])
        if len(s.trades):
            s.trades["coin"] = [names[int(k)] for k in s.trades.i]
            s.trades["entry"] = idx[s.trades.t0.astype(int)]; s.trades["exit"] = idx[s.trades.t1.astype(int)]
    def window(s, a, b): return stats(s, a, b)


def simulate(W, D, start_date, cost=COST, band=0.05, start=START, end=None):
    """W: DataFrame of targets on D's index. The account opens with cash on start_date (first fill = that day's open)."""
    idx = D["close"].index; i0 = idx.get_loc(pd.Timestamp(start_date)) - 1
    i1 = len(idx) if end is None else idx.get_loc(pd.Timestamp(end)) + 1
    w = W.to_numpy(float)[i0:i1]; w = np.where(np.isfinite(w), w, 0.0)
    assert w.min() >= 0 and w.sum(1).max() <= 1 + 1e-9, "short or leveraged target"
    r = _sim(w, D["open"].to_numpy(float)[i0:i1], D["close"].to_numpy(float)[i0:i1], cost, band, start, DELIST_HAIRCUT)
    return Result(*r, list(W.columns), idx[i0:i1])


def stats(R, a=None, b=None):
    eq = R.eq if a is None else R.eq[pd.Timestamp(a) - pd.Timedelta(days=1):b]
    r = eq.pct_change().dropna(); n = len(r); g = eq.iloc[-1] / eq.iloc[0]
    dd = (eq / eq.cummax() - 1).min(); cagr = g ** (365 / n) - 1
    tr = R.trades
    if len(tr): tr = tr[(tr.exit >= r.index[0]) & (tr.exit <= r.index[-1])]
    e = R.expo.loc[r.index]; btc = e["BTC"] if "BTC" in e else 0 * r
    return dict(daily_geo=100 * (g ** (1 / n) - 1), daily_arith=100 * r.mean(), CAGR=100 * cagr, end50k=START * g, maxDD=100 * dd,
                sharpe=r.mean() / r.std() * 365 ** .5 if r.std() > 0 else 0.0, calmar=cagr / -dd if dd < 0 else np.nan, trades=len(tr),
                win=100 * (tr.ret > 0).mean() if len(tr) else np.nan, expo=100 * e.sum(axis=1).mean(),
                btc=100 * btc.mean(), alts=100 * (e.sum(axis=1) - btc).mean(), turnover_yr=R.turn.loc[r.index].sum() * 365 / n)
