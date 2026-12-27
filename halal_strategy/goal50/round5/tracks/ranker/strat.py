"""Track "ranker" (T4). The learned ranker did not beat simpler rules on data before 2021, so the simple rule is what runs here. Nothing is learned; no dates, no coin names (BTC is used only as the coin others are correlated with).
Each daily close (UTC), among coins older than AGE days whose 30-day median dollar volume is at least VOL:
 1. Near-high winners first: 28-day return > 0 and close above 95% of the 28-day high. The top K1=4 by 28-day return get 1/4 each, spread over the last HOLD=5 daily picks; empty slots stay empty.
 2. The money left idle goes to the K2=5 best coins by the average of four same-day percentile ranks - strength, calm, buying pressure, moves with BTC - but only while more than half of the coins close above their own 20-day average. A coin is kept until it leaves the top 3*K2. Otherwise cash.
Orders fill at the next open (coins.sim)."""
import numpy as np, pandas as pd, functools, coins
D = coins.load(); C, H, L = (pd.DataFrame(x) for x in (D.C, D.H, D.L)); QV, TB = pd.DataFrame(D.QV), pd.DataFrame(D.TBQ); LC = np.log(C); R = LC.diff(); T, N = D.C.shape; LIVE = np.isfinite(D.C)
CLV = ((C - L) / (H - L)).replace([np.inf, -np.inf], np.nan); mp = lambda w: max(2, int(.8 * w))
def params(draw):
    p = dict(lb=28, cut=.95, k1=4, hold=5, vol=3e6, age=90, k2=5, keep=3., bn=20, bth=.5, w=np.ones(8))
    if draw:                                                                  # every parameter moves at once; ranges are in PLAN.txt
        g = np.random.default_rng(7000 + draw); p = dict(lb=int(g.integers(20, 61)), cut=g.uniform(.90, .97), k1=int(g.integers(3, 9)), hold=int(g.integers(1, 11)), vol=g.uniform(2e6, 1e7), age=int(g.integers(60, 121)), k2=int(g.integers(3, 11)), keep=g.uniform(2, 4), bn=int(g.integers(15, 31)), bth=g.uniform(.4, .6), w=g.uniform(.7, 1.4, 8))
    return p
def high(w): return C / H.rolling(w, min_periods=mp(w)).max()
def rank(x, U): return pd.DataFrame(np.where(U & np.isfinite(x), x, np.nan)).rank(axis=1, pct=True).fillna(.5).values - .5
def score(p, U):
    w = [max(3, int(round(a * b))) for a, b in zip((28, 28, 21, 30, 30, 14, 7, 60), p["w"])]; q = lambda k: R.rolling(w[k], min_periods=mp(w[k]))
    s = lambda k, x: x.rolling(w[k], min_periods=mp(w[k])).sum()
    themes = [[high(w[0]), LC - LC.shift(w[1]), q(2).mean() / q(2).std()],                                          # strength
              [-q(3).std(), -q(4).max(), q(4).min()],                                                              # calm: low volatility, no jumps, mild worst day
              [s(5, TB) / s(5, QV), CLV.rolling(w[6], min_periods=max(2, int(.7 * w[6]))).mean()],                 # buying pressure: taker-buy share, close near the day's high
              [q(7).corr(R[D.btc])]]                                                                               # moves with BTC
    S = sum(rank(sum(rank(x.values, U) for x in t), U) for t in themes); return np.where(U, S, -np.inf)
@functools.lru_cache(maxsize=None)
def weights(draw):
    p = params(draw); U = LIVE & (D.AGE >= p["age"]) & (D.LQ >= p["vol"]); m = (LC - LC.shift(p["lb"])).values; near = U & (m > 0) & (high(p["lb"]).values > p["cut"])
    up = (C > C.rolling(p["bn"], min_periods=mp(p["bn"])).mean()).values & U; wide = up.sum(1) > p["bth"] * np.maximum(U.sum(1), 1); S = score(p, U); A = np.zeros((T, N)); B = np.zeros((T, N)); held = []
    for t in range(T):
        o = np.argsort(-np.where(near[t], m[t], -np.inf), kind="stable")[:p["k1"]]; A[t, o[near[t, o]]] = 1 / p["k1"]
        if not wide[t]: held = []; continue
        o = np.argsort(-S[t], kind="stable")[:U[t].sum()]; stay = set(o[:int(np.ceil(p["keep"] * p["k2"]))]); held = [j for j in held if j in stay]
        for j in o[:p["k2"]]:
            if len(held) < p["k2"] and j not in held: held.append(j)
        B[t, held] = 1 / p["k2"]
    A = np.clip(pd.DataFrame(A).rolling(p["hold"], min_periods=1).mean().values, 0, None); W = A + B * np.clip(1 - A.sum(1), 0, 1)[:, None]; return np.where(W < 1e-9, 0., W)      # rounding dust (1e-17) would count as "still wanted" and keep a small position from being sold
def build(start, end, fee_mult=1.0, delay=0, draw=0): return coins.sim(D, weights(draw), start, end, fee=.0015 * fee_mult, delay=delay)
