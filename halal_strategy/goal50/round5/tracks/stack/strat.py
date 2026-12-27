"""Track "stack": three spot modules on one account, in this order of claim on the cash:
  t1  winners still at their 28-day high (empty slots stay empty)  ->  t2  calm steady coins while breadth is good on two horizons  ->  t3  one-day basket after a market-wide flush, idle cash only.
build(start, end, fee_mult=1.0, delay=0, draw=0) -> NAV. Reads only COINS_DIR/coins.npz through BX/lib/coins.py. Long only, weights sum <= 1, one coin <= CAP over all modules. No dates, no coin names, nothing learned.
draw >= 1: all 15 parameters jittered together, see params()."""
import os, sys, warnings, functools; warnings.filterwarnings("ignore")
import numpy as np, pandas as pd
_B = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..")); sys.path[:0] = [p for p in (_B + "/lib",) if p not in sys.path]
import coins
FEE, FEE3, CAP = .0015, .004, .30                      # cost per side of normal trades / of flush-module trades; largest weight of one coin
P0 = dict(lb=28, cut=.95, k1=4, h1=5, floor=3e6, age=90, thr=.06, nb=15, vw=30, tw=21, k2=5, h2=7, bw=20, bth=.50, slow=2.5)
MODS = ("t1", "t2", "t3")                              # order of claim
def params(draw=0):
    if not draw: return dict(P0)
    g = np.random.default_rng(1000 + int(draw)); I = lambda a, b: int(g.integers(a, b + 1)); U = lambda a, b: float(g.uniform(a, b))
    return dict(lb=I(20, 60), cut=U(.90, .97), k1=I(3, 8), h1=I(1, 10), floor=float(np.exp(U(np.log(2e6), np.log(1e7)))), age=I(60, 120), thr=U(.04, .10), nb=I(5, 30), vw=I(20, 60), tw=I(14, 42), k2=I(3, 8), h2=I(5, 10), bw=I(15, 40), bth=U(.40, .60), slow=U(2., 3.))
def elig(D, p): return np.isfinite(D.C) & (D.AGE >= p["age"]) & (D.LQ >= p["floor"])
def _roll(x, k, f): return getattr(pd.DataFrame(x).rolling(k, min_periods=int(.8 * k)), f)().values
def _rank(x, E): return pd.DataFrame(np.where(E, x, np.nan)).rank(axis=1, pct=True).values
def topk(score, ok, K):
    """1/K in each of the K best allowed coins of the day; slots that nobody fills stay empty"""
    s = np.where(ok & np.isfinite(score), score, -np.inf); m = min(K, s.shape[1]); o = np.argsort(-s, 1, kind="stable")[:, :m]; g = np.isfinite(np.take_along_axis(s, o, 1)); P = np.zeros(s.shape); np.put_along_axis(P, o, g / K, 1); return P
def tranche(P, h):
    """average of the last h daily picks: h overlapping tranches, one renewed a day"""
    c = np.cumsum(P, 0); c[h:] = c[h:] - c[:-h].copy(); return np.clip(c / h, 0, None)
def t1(D, p, E, ban=None):
    """score = lb-day return; allowed if it is positive and the close is above cut x the highest high of lb days"""
    lv = np.log(D.C); m = np.full(lv.shape, np.nan); m[p["lb"]:] = lv[p["lb"]:] - lv[:-p["lb"]]; near = D.C / _roll(D.H, p["lb"], "max"); ok = E & (m > 0) & (near > p["cut"]); return m, ok if ban is None else ok & ~ban
def breadth(D, bw, E):
    """share of eligible altcoins that close above their own bw-day average (coins too young to have that average are not counted)"""
    m = _roll(D.C, bw, "mean"); up = D.C > m; A = E & np.isfinite(m); A[:, D.btc] = False; return (up & A).sum(1) / np.maximum(A.sum(1), 1)
def gate(D, p, E): return (breadth(D, p["bw"], E) > p["bth"]) & (breadth(D, int(p["slow"] * p["bw"]), E) > p["bth"])
def t2(D, p, E, ban=None):
    """score = rank of low volatility + rank of mean/deviation of daily log returns"""
    r = pd.DataFrame(np.log(D.C)).diff().values; s = _rank(-_roll(r, p["vw"], "std"), E) + _rank(_roll(r, p["tw"], "mean") / _roll(r, p["tw"], "std"), E); return s, E if ban is None else E & ~ban
def flush(D, p, E):
    """on[t]: the median eligible altcoin fell by thr or more during day t; B[t]: equal weights in the nb most liquid of them"""
    E = E.copy(); E[:, D.btc] = False; r = np.full(D.C.shape, np.nan); r[1:] = D.C[1:] / D.C[:-1] - 1; n = (E & np.isfinite(r)).sum(1); x = np.where(E, r, np.nan); x[n == 0] = 0; med = np.nanmedian(x, 1); on = (n >= 5) & (med <= -p["thr"])
    P = topk(D.LQ, E, p["nb"]) > 0; return on, P / np.maximum(P.sum(1, keepdims=True), 1), med
def compose(D, p, mods=MODS, ban=None):
    """target weights of all modules together, and the part of the flush module"""
    E = elig(D, p); W = np.zeros(D.C.shape); W3 = np.zeros(D.C.shape)
    for m in mods:
        free = np.clip(1 - W.sum(1), 0, 1)[:, None]
        if m == "t1": s, ok = t1(D, p, E, ban); A = tranche(topk(s, ok, p["k1"]), p["h1"])
        elif m == "t2": s, ok = t2(D, p, E, ban); A = tranche(topk(s, ok, p["k2"]), p["h2"]) * gate(D, p, E)[:, None]
        else: on, Bk, _ = flush(D, p, E); A = Bk * on[:, None]
        A = np.minimum(A * free, np.clip(CAP - W, 0, None)); A[A < 1e-9] = 0; W = W + A             # a coin already held only gets what is left up to CAP; rounding dust is not a target (the engine sells out only at exactly 0)
        if m == "t3": W3 = A
    W = W / np.maximum(W.sum(1, keepdims=True), 1.)
    for t in np.flatnonzero((~E & (W > 0)).any(1)): W[t] = np.where(E[t], W[t], np.minimum(W[t], W[t - 1] if t else 0))      # an old pick that no longer passes the universe test may be kept or sold, never bought
    return W, W3
def turn3(W3): return np.r_[0., np.abs(np.diff(W3, axis=0)).sum(1)]
def nav(D, W, x3, start, end, fee_mult=1., delay=0, fee3=None):
    """shared engine at the normal cost; the extra cost of the flush module is then charged on its own full turnover (no netting credit)"""
    f3 = FEE3 if fee3 is None else fee3; n = coins.sim(D, W, start, end, fee=FEE * fee_mult, delay=delay); i = D.idx.get_indexer(n.index) - 1 - delay; e = np.where(i >= 0, x3[np.maximum(i, 0)], 0.) * max(f3 - FEE, 0) * fee_mult; e[0] = 0; return n * np.cumprod(1 - e)
@functools.lru_cache(maxsize=24)
def _weights(draw, mods): D = coins.load(); W, W3 = compose(D, params(draw), mods); return W, turn3(W3)
def build(start, end, fee_mult=1., delay=0, draw=0, mods=MODS): D = coins.load(); W, x = _weights(int(draw), tuple(mods)); return nav(D, W, x, start, end, fee_mult, delay)
