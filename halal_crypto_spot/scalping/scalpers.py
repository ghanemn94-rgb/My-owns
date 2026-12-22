"""Minute-level, long-only spot scalping simulator with K equal slots (no leverage, cash earns 0).

Signal at close of minute t -> buy at OPEN of t+1. Exits, checked in this order each minute:
  stop   (market)  if low <= stop: filled at min(open, stop)              - stop is assumed hit BEFORE target if both are inside one bar
  target (limit)   if high > target * 1.0001: filled at the target        - price must trade THROUGH the limit, touching is not a fill
  time   (market)  at the next open after `hold` minutes
cost = all-in cost per side (fee + spread + slippage), charged on every entry and every exit.
"""
import sys, pathlib, numpy as np, pandas as pd
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent)); from data1m import load_quarter
from numba import njit
COSTS = {"0.20%/side (your rule)": .0020, "0.12%/side (0.1% fee + 0.02% slip)": .0012, "0.03%/side (zero-fee venue)": .0003, "0.06%/side (zero-fee, 2x stress)": .0006}


def features(a, btc):
    o, h, l, c, qv, n, tb = [pd.Series(a[:, i].astype(np.float64)) for i in range(7)]; c = c.ffill(limit=5); lc = np.log(c); b = np.log(pd.Series(btc[:, 3].astype(float)).ffill(limit=5))
    v5 = qv.rolling(5).sum(); hh = h.rolling(1440).max().shift(1)
    return dict(c=c, lc=lc, h=h, r5=lc.diff(5), r15=lc.diff(15), r60=lc.diff(60), s5=lc.diff().rolling(1440, min_periods=700).std().shift(5) * 5 ** .5,
                vs=v5 / (qv.rolling(1440, min_periods=700).mean().shift(5) * 5), tbr=tb.rolling(5).sum() / v5, hh=hh, b1d=b.diff(1440), adv=qv.rolling(1440, min_periods=700).sum())


def sig_thrust(f, x=5., tb=.6, trend=False): s = (f["r5"] > x * f["s5"]) & (f["tbr"] > tb); return s & (f["b1d"] > 0) if trend else s
def sig_breakout(f, v=10., trend=False): s = (f["c"] >= f["hh"]) & (f["vs"] > v); return s & (f["b1d"] > 0) if trend else s
def sig_crash(f, x15=5., x60=99.): return (f["r15"] < -x15 / 100) | (f["r60"] < -x60 / 100)
def sig_union(f, v=7., x=5., x15=5.): return sig_breakout(f, v) | sig_thrust(f, x) | sig_crash(f, x15)
def sig_dip(f, z=3.): m = f["c"].rolling(60).mean(); return (f["c"] - m) / f["c"].rolling(60).std() < -z
def sig_random(f, p=1 / 1440, seed=0): return pd.Series(np.random.default_rng(seed).random(len(f["c"])) < p) & (f["c"] > 0)


@njit(cache=True)
def _run(S, O, H, L, C, K, tp, sl, trail, hold, cool, cost, day_tp):
    """returns equity per minute and trades [entry_minute, exit_minute, coin, gross_ret, reason]"""
    T, N = O.shape; cash = 1.; q = np.zeros(N); ep = np.zeros(N); et = np.zeros(N, np.int64); hi = np.zeros(N); cd = np.full(N, -10 ** 9); last = np.zeros(N); lb = np.zeros(N, np.int64); tr = []; eq = np.empty(T); n = 0; eq[0] = 1.; day0 = 1.; locked = False
    for t in range(1, T):
        if t % 1440 == 0: day0 = eq[t - 1] if t > 1 else 1.; locked = False
        if day_tp > 0 and not locked and t > 1 and eq[t - 1] >= day0 * (1 + day_tp): locked = True      # daily target reached: flatten and stop until 00:00 UTC
        for i in range(N):                                         # 1) exits
            if q[i] > 0 and O[t, i] > 0:
                px = 0.; why = 0; st = ep[i] * (1 - sl) if sl > 0 else 0.
                if trail > 0: st = max(st, hi[i] * (1 - trail))
                if t - et[i] >= hold or locked: px = O[t, i]; why = 3
                elif L[t, i] <= st: px = min(O[t, i], st); why = 1
                elif tp > 0 and H[t, i] > ep[i] * (1 + tp) * 1.0001: px = max(ep[i] * (1 + tp), O[t, i]); why = 2
                if why: cash += q[i] * px * (1 - cost); tr.append((float(et[i]), float(t), float(i), px / ep[i] - 1, float(why))); q[i] = 0.; n -= 1; cd[i] = t + cool
            elif q[i] > 0 and t - lb[i] > 720:                     # no trade for 12h = halted/delisted: write down to 90% of last price
                px = .9 * last[i]; cash += q[i] * px * (1 - cost); tr.append((float(et[i]), float(t), float(i), px / ep[i] - 1, 5.)); q[i] = 0.; n -= 1
        E = cash
        for i in range(N):
            if q[i] > 0: E += q[i] * last[i]
        for i in range(N):                                         # 2) entries at the open of t from the signal at the close of t-1
            if n < K and not locked and q[i] == 0 and S[t - 1, i] and O[t, i] > 0 and t > cd[i]:
                b = min(E / K, cash)
                if b > .5 * E / K: q[i] = b * (1 - cost) / O[t, i]; cash -= b; ep[i] = O[t, i]; et[i] = t; hi[i] = O[t, i]; n += 1
        E = cash
        for i in range(N):
            if C[t, i] > 0: last[i] = C[t, i]; lb[i] = t; hi[i] = max(hi[i], H[t, i])
            if q[i] > 0: E += q[i] * last[i]
        eq[t] = E
    for i in range(N):                                             # quarter end: flatten
        if q[i] > 0: cash += q[i] * last[i] * (1 - cost); tr.append((float(et[i]), float(T - 1), float(i), last[i] / ep[i] - 1, 4.))
    eq[T - 1] = cash; return eq, tr


def prep(q):
    X, ix = load_quarter(q); names = list(X); st = lambda j: np.stack([X[n][:, j].astype(np.float64) for n in names], 1)
    return dict(ix=ix, names=names, F={n: features(X[n], X["BTC"]) for n in names}, O=st(0), H=st(1), L=st(2), C=st(3))


def simulate(P, sig, K=4, tp=0., sl=0., trail=0., hold=60, cool=5, cost=.0012, exclude=(), day_tp=0., **k):
    S = np.stack([(sig(P["F"][n], **k).fillna(False).to_numpy(bool) if n not in exclude else np.zeros(len(P["ix"]), bool)) for n in P["names"]], 1)
    eq, tr = _run(S, P["O"], P["H"], P["L"], P["C"], K, tp, sl, trail, hold, cool, cost, day_tp)
    d = pd.Series(eq, P["ix"]).resample("1D").last(); r = d / d.shift().fillna(1.) - 1; T = pd.DataFrame(tr, columns=["t0", "t1", "coin", "gross", "why"])
    if len(T): T["entry"] = P["ix"][T.t0.astype(int)]; T["mins"] = T.t1 - T.t0; T["coin"] = [P["names"][int(i)] for i in T.coin]
    return r, T


def stats(r, T):
    g = (1 + r).cumprod(); n = len(r); return dict(geo=100 * (g.iloc[-1] ** (1 / n) - 1), cagr=100 * (g.iloc[-1] ** (365 / n) - 1), end50k=50000 * g.iloc[-1], dd=100 * (g / np.maximum(g.cummax(), 1) - 1).min(), sharpe=r.mean() / r.std() * 365 ** .5 if r.std() > 0 else 0,
                trades=len(T), per_day=len(T) / n, gross_bp=1e4 * T.gross.mean() if len(T) else np.nan, win=np.nan)
