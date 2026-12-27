"""Track "adaptive": 28 simple long-only sleeves + an online learner that moves money towards the sleeves that are paying and to cash when none is.
build(start, end, fee_mult, delay, draw) -> NAV.   Everything at row t uses closes up to t; fills at the open of t+1."""
import os, sys, functools, numpy as np, pandas as pd, numba as nb
_B = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))); sys.path[:0] = [p for p in (_B, _B + "/lib") if p not in sys.path]
import coins
NAMES = "btc20 btc50 btc100 btc200 btcbrk btcdip btchold big10 big10own allbreadth volman calm5 wh14 wh28 wh56 yearhigh calm_breadth calm_btc flush15 flushbtc rs60 dual mom30 revquiet pullback flow closeloc nolottery".split()
F = lambda x: pd.DataFrame(x)
def mean(x, k): return F(x).rolling(k, min_periods=max(2, int(.8 * k))).mean().values
def std(x, k): return F(x).rolling(k, min_periods=max(2, int(.8 * k))).std().values
def rmax(x, k, m=None): return F(x).rolling(k, min_periods=m or int(.8 * k)).max().values
def lag(x, k): y = np.full_like(x, np.nan); y[k:] = x[:-k]; return y
def top(S, M, k):
    """equal 1/k weights on the k highest scores among mask M; missing slots stay empty; equal scores: first in the (alphabetical) column order, so later listings cannot change past picks"""
    S = np.where(M & np.isfinite(S), S, -np.inf); a = np.argsort(-S, axis=1, kind="stable")[:, :k]; W = np.zeros(S.shape); np.put_along_axis(W, a, (np.take_along_axis(S, a, 1) > -np.inf) / k, 1); return W
def full(W): s = W.sum(1, keepdims=True); return np.divide(W, s, out=np.zeros_like(W), where=s > 0)      # spread over the coins found
def tr(W, h): return F(W).rolling(h, min_periods=1).mean().values if h > 1 else W                          # h overlapping daily tranches
def prank(x, M): return F(np.where(M, x, np.nan)).rank(axis=1, pct=True).values
class Par:
    """draw 0 = the written settings; draw >= 1 = every number jittered together: look-backs x0.7-1.4, counts x0.6-1.6, holds x0.6-1.6, thresholds +-25-40%"""
    def __init__(s, draw): s.r = np.random.default_rng(1000 + draw) if draw else None
    def look(s, k): return k if s.r is None else max(2, int(round(k * np.exp(s.r.uniform(np.log(.7), np.log(1.4))))))
    def cnt(s, k): return k if s.r is None else max(2, int(round(k * np.exp(s.r.uniform(np.log(.6), np.log(1.6))))))
    hold = cnt
    def num(s, x, lo, hi): return x if s.r is None else s.r.uniform(lo, hi)
def sleeves(D, draw=0):
    """dict name -> days x coins target weights (float32)"""
    P = Par(draw); C, H, L, QV = D.C, D.H, D.L, D.QV; b = D.btc; EL = np.isfinite(C) & (D.AGE >= P.num(90, 60, 120)) & (D.LQ >= P.num(3e6, 2e6, 1e7)); ALT = EL.copy(); ALT[:, b] = False
    r = C / lag(C, 1) - 1; lr = np.log1p(r); bc = C[:, b:b + 1]; X = {}; T = len(C); I = lambda g: np.asarray(g, float).reshape(-1, 1)
    def btc(g): W = np.zeros(C.shape); W[:, b] = np.nan_to_num(np.asarray(g, float)); return W
    ret = lambda k: C / lag(C, k) - 1
    sma = lambda k: mean(C, k); bsma = lambda k: bc[:, 0] > mean(bc, k)[:, 0]
    k = P.look(20); ab = (C > sma(k)) & ALT; BR = ab.sum(1) / np.maximum(ALT.sum(1), 1); BG = BR > P.num(.5, .4, .6); G50 = bsma(P.look(50))
    for nm, k in (("btc20", 20), ("btc50", 50), ("btc100", 100), ("btc200", 200)): X[nm] = btc(bsma(P.look(k)))
    hi, lo = rmax(bc, P.look(20))[:, 0], -rmax(-bc, P.look(10))[:, 0]; g = np.zeros(T); on = 0.
    for t in range(T):
        c = bc[t, 0]; on = 1. if c >= hi[t] else 0. if c <= lo[t] else on; g[t] = on
    X["btcbrk"] = btc(g); X["btcdip"] = btc(bsma(P.look(100)) & (ret(P.look(3))[:, b] < 0)); X["btchold"] = btc(np.isfinite(bc[:, 0]))
    X["big10"] = full(top(D.LQ, EL, P.cnt(10))); X["big10own"] = top(D.LQ, EL, P.cnt(10)) * (C > sma(P.look(50)))
    B20 = full(top(D.LQ, EL, P.cnt(20))); X["allbreadth"] = B20 * I(BG)
    br = np.nansum(np.nan_to_num(lag(B20, 1)) * np.nan_to_num(r), 1); v = std(br[:, None], P.look(30))[:, 0] * 365 ** .5; X["volman"] = B20 * I(np.minimum(1., np.divide(P.num(.5, .35, .65), v, out=np.zeros(T), where=v > 0)))
    v30 = std(lr, P.look(30)); X["calm5"] = full(top(-v30, EL, P.cnt(5))) * I(G50)
    cut = P.num(.95, .90, .97)
    for nm, k in (("wh14", 14), ("wh28", 28), ("wh56", 56)): k = P.look(k); R = ret(k); X[nm] = tr(top(R, EL & (R > 0) & (C > cut * rmax(H, k)), P.cnt(4)), P.hold(5))
    X["yearhigh"] = tr(top(D.LQ, EL & (C > cut * rmax(H, P.look(365), 120)), P.cnt(5)), P.hold(5))
    k = P.look(21); sc = prank(-v30, EL) + prank(mean(lr, k) / std(lr, k), EL); cl = top(sc, EL, P.cnt(5)); h = P.hold(7); X["calm_breadth"] = tr(cl, h) * I(BG); X["calm_btc"] = tr(cl, h) * I(G50)
    M = np.full(T, np.nan); ok = ALT.sum(1) >= 5; M[ok] = np.nanmedian(np.where(ALT, r, np.nan)[ok], 1); X["flush15"] = full(top(D.LQ, ALT, P.cnt(15))) * I(M <= P.num(-.06, -.10, -.04))
    X["flushbtc"] = btc(lr[:, b] < -P.num(2., 1.5, 2.5) * std(lr[:, b:b + 1], P.look(60))[:, 0])
    k = P.look(60); R = ret(k); ra = C / bc; X["rs60"] = tr(top(R, EL & (R > 0) & (R > R[:, b:b + 1]) & (ra > mean(ra, P.look(20))), P.cnt(5)), P.hold(5))
    k = P.look(30); R = ret(k); A10 = full(top(D.LQ, ALT, P.cnt(10))); ar, bb = np.nansum(A10 * np.nan_to_num(R), 1), np.nan_to_num(R[:, b]); X["dual"] = tr(A10 * I((ar > bb) & (ar > 0)) + btc((bb >= ar) & (bb > 0)), P.hold(5))
    R = lag(C, 3) / lag(C, 3 + P.look(30)) - 1; X["mom30"] = tr(top(R, EL, P.cnt(5)), P.hold(5)) * I(G50)
    up = C > sma(P.look(50)); R = ret(P.look(7)); q = mean(QV, P.look(7)) / mean(QV, P.look(30)); X["revquiet"] = tr(top(-R, EL & up & (R < 0) & (q < 1), P.cnt(5)), P.hold(3))
    X["pullback"] = tr(top(ret(P.look(30)), EL & up & (ret(P.look(3)) < 0), P.cnt(5)), P.hold(3))
    tb = lambda k: mean(D.TBQ, k) / mean(QV, k); X["flow"] = tr(top(tb(P.look(7)) - tb(P.look(30)), EL, P.cnt(5)), P.hold(5)) * I(BG)
    clv = np.divide(C - L, H - L, out=np.full(C.shape, .5), where=H > L); X["closeloc"] = tr(top(mean(clv, P.look(7)), EL, P.cnt(5)), P.hold(5)) * I(G50)
    U = top(D.LQ, EL, P.cnt(20)) > 0; g = mean(D.N, P.look(7)) / mean(D.N, P.look(30)); q = P.num(.7, .6, .8); X["nolottery"] = full((U & (prank(rmax(lr, P.look(30)), U) <= q) & (prank(g, U) <= q)).astype(float)) * I(BG)
    ok = EL.copy(); ok[:, b] = True                                                                         # a coin that lost its eligibility while a tranche was running is sold, never bought
    assert list(X) == NAMES; return {k: (np.nan_to_num(v) * ok).astype("f4") for k, v in X.items()}
def f8(W): W = W.astype("f8"); return W / np.maximum(W.sum(1, keepdims=True), 1.)
def paper(D, X, fee, delay=0):
    """each sleeve's own paper book, net of cost: daily simple returns, days x sleeves (row t known at the close of t)"""
    R = np.zeros((len(D.idx), len(X)))
    for j, W in enumerate(X.values()): R[1:, j] = coins.sim(D, f8(W), D.idx[1], D.idx[-1], fee=fee, delay=delay).pct_change().values[1:]
    return R
# ---------- learners: R (net returns to date) -> P (weights decided at the close of t); unspent money is cash
@nb.njit
def _simplex(v):
    x = np.maximum(v, 0.)
    if x.sum() <= 1: return x
    u = np.sort(v)[::-1]; c = 0.; th = 0.
    for i in range(len(u)):
        c += u[i]; q = (c - 1) / (i + 1)
        if u[i] - q > 0: th = q
    return np.maximum(v - th, 0.)
@nb.njit
def learn(R, t0, kind, H, eta, cp, g, n0, K=5):
    """kind 0 EQ, 1 switch, 2 hedge, 3 share, 4 kelly, 5 top5, 6 gate x equal (soft switch). H = half-life in days (0 = never forget)"""
    T, S = R.shape; P = np.zeros((T, S)); lam = .5 ** (1. / H) if H > 0 else 1.; w0 = 0.; w2 = 0.; m = np.zeros(S); cv = np.zeros((S, S)); q = np.ones(S) / (S * (1 + cp)); qc = cp / (1 + cp); prior = 1. / (S * (1 + cp)); pc = qc; x = np.ones(S) / S
    for t in range(T):
        if t < t0: P[t] = 1. / S; continue
        r = R[t]; l = np.log1p(r); w0 = lam * w0 + 1; w2 = lam * lam * w2 + 1; d = l - m; m = m + d / w0; 
        cv = lam * cv + np.outer(d, l - m)
        if kind == 3:
            q = q * (1 + r); s = q.sum() + qc; q /= s; qc /= s; a = 1. / H if H > 0 else 0.; q = (1 - a) * q + a * prior; qc = (1 - a) * qc + a * pc; P[t] = q; continue
        n = w0 * w0 / w2
        if kind == 0 or n < 10: P[t] = 1. / S; continue
        z = np.zeros(S)
        for j in range(S):
            sd = np.sqrt(max(cv[j, j] / w0, 1e-18)); z[j] = m[j] / (sd / np.sqrt(n)) if sd > 1e-8 else 0.
        if kind == 1: P[t] = (m > 0) / S
        elif kind == 6: P[t] = 1. / (1. + np.exp(-eta * 1.7 * z)) / S
        elif kind == 2: e = np.exp(eta * z); P[t] = e / (e.sum() + cp * S)
        elif kind == 5:
            o = np.argsort(-z)[:K]
            for j in o: P[t, j] = (z[j] > 0) / K
        elif kind == 4:
            k = n / (n + n0); mu = np.zeros(S); V = np.zeros((S, S)); gm = 0.
            for j in range(S): mu[j] = m[j] + .5 * cv[j, j] / w0; gm += mu[j] / S
            mu = k * mu + (1 - k) * gm
            for i in range(S):
                for j in range(S): V[i, j] = cv[i, j] / w0 * (1. if i == j else .8)
            L = 0.
            for i in range(S): L = max(L, np.abs(V[i]).sum())
            L = g * L + 1e-12
            for _ in range(150): x = _simplex(x + (mu - g * (V @ x)) / L)
            P[t] = x
    return P
KIND = dict(EQ=0, switch=1, hedge=2, share=3, kelly=4, top5=5, soft=6)
def weights(R, t0, learner, H, eta=1., cp=.25, g=2., n0=365., smooth=7, K=5): return tr(learn(R, t0, KIND[learner], float(H), eta, cp, g, n0, K), smooth)
def first(D): return int(np.argmax(D.EL.sum(1) >= 8))                                                        # first day with a tradable market
def mix(X, P):
    W = np.zeros(next(iter(X.values())).shape)
    for j, w in enumerate(X.values()): W += P[:, j:j + 1] * w
    s = W.sum(1, keepdims=True); return W / np.maximum(s, 1.)
# ---------- the delivered allocator: average of nine follow-the-leaders (3 memories x 3 widths), so that no single memory or width has to be right
HS, KS = (15, 30, 60), (3, 5, 8)
class Cfg:
    """learner settings of a draw: one common memory factor x0.5-2, each width x0.6-1.6, smoothing 4-11 days, every sleeve missing with probability 20%"""
    def __init__(s, draw=0, n=len(NAMES)):
        g = np.random.default_rng(9000 + draw); f = 2 ** g.uniform(-1, 1) if draw else 1.; s.H = [h * f for h in HS]; s.K = [max(2, int(round(k * np.exp(g.uniform(np.log(.6), np.log(1.6)))))) for k in KS] if draw else list(KS)
        s.smooth = int(g.integers(4, 12)) if draw else 7; s.keep = np.flatnonzero(g.random(n) >= .2) if draw else np.arange(n)
def allocate(R, t0, c=None):
    c = c or Cfg(); r = R[:, c.keep]; P = np.zeros(R.shape); P[:, c.keep] = sum(weights(r, t0, "top5", h, smooth=c.smooth, K=min(k, r.shape[1])) for h in c.H for k in c.K) / (len(c.H) * len(c.K)); return P
@functools.lru_cache(maxsize=80)
def target(fee_mult=1., delay=0, draw=0):
    D = coins.load(); X = sleeves(D, draw); return mix(X, allocate(paper(D, X, .0015 * fee_mult, delay), first(D), Cfg(draw)))
def build(start, end, fee_mult=1., delay=0, draw=0): return coins.sim(coins.load(), target(fee_mult, delay, draw), start, end, fee=.0015 * fee_mult, band=.005, delay=delay)
