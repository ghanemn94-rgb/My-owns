"""Track "learned": boosted trees that re-teach themselves which coins beat the others, from 46 daily and 14 hour-by-hour inputs. No rule about any single input is written by hand, no dates, no coin names (BTC only as reference).
Universe: 90+ days old, 30-day median dollar volume >= $3m (training also uses coins down to $1m). Label: 3-day return minus the average coin's, from the average price of hours 1-4 of day t+1 (so the closing-price bounce is not learned).
Refit on the first day of each quarter on all past days whose label has ended; nothing is traded before 365 days with 10+ coins exist. Forecast = mean of 5 seeds.
Hold the 5 best-ranked coins at 20% each, keep a coin until it leaves the top 15; only while more than half the coins close above their own 20-day average, else cash. Orders fill at the next open."""
import os, functools, warnings, numpy as np, pandas as pd, lightgbm as lgb, coins, feats; warnings.filterwarnings('ignore')
D = coins.load(); T, N = D.C.shape; idx = D.idx; C, H = pd.DataFrame(D.C), pd.DataFrame(D.H); R = np.log(C).diff(); LIVE = np.isfinite(D.C); U1 = LIVE & (D.AGE >= 90) & (D.LQ >= 1e6); TH = int(os.environ.get('LGB_THREADS', 1))
SEL = 'ret1 ret3 ret7 ret14 ret30 ret60 ret120 high14 high28 high60 chan20 chan55 fromhigh365 sm21 sm60 clv clv7 vol30 idvol30 vol7_30 max7 max30 min30 skew30 range7 upwick7 lowick7 vshock1 vshock7 vtrend liq amihud cv_vol nshock7 size7_30 tradesize tbshare1 tbshare7 tbshare30 resid7 resid30 beta60 corrbtc60 downbeta age updays14'.split()
HF = 'conc_1 conc_7 maxhr_7 vwapgap_1 vwapgap_28 tbgap_1 tbgap_7 late6_1 us_1 asia_1 jump_7 tb6_1 acf_7 xsz_7'.split()
def rank(x): return np.nan_to_num(pd.DataFrame(np.where(U1 & np.isfinite(x), x, np.nan)).rank(axis=1, pct=True).values - .5).astype('f4')
def hourly():
    A = pd.read_parquet(os.path.dirname(os.path.normpath(os.environ['COINS_DIR'])) + '/hf/daily.parquet'); A = A[(A.date <= idx[-1]) & (A.date >= idx[0])]; A['row'] = idx.get_indexer(A.date); G = {str(k): g for k, g in A.groupby('pair', observed=True)}; names = sorted({h.rsplit('_', 1)[0] for h in HF} - {'tbgap'}) + ['e1']; F = {k: np.full((T, N), np.nan) for k in names + ['tbgap']}
    for s in np.unique(D.sym):
        m = {}
        for q in ('USDT', 'BTC'):
            if s + q in G: g = G[s + q]; a = np.full((T, len(names) + 2), np.nan); a[g.row] = g[names + ['tbs', 'hours']].values; m[q] = a
        if not m: continue
        u, b = m.get('USDT'), m.get('BTC'); x = b if u is None else u if b is None else np.where((np.nan_to_num(u[:, -1]) >= 20)[:, None], u, b); ok = np.nan_to_num(x[:, -1]) >= 20
        for j in np.flatnonzero(D.sym == s):
            k = ok & LIVE[:, j]
            for i, a in enumerate(names): F[a][k, j] = x[k, i]
            if u is not None and b is not None: F['tbgap'][k, j] = (u[:, -2] - b[:, -2])[k]
    e = F.pop('e1'); Z = {}
    for h in HF: a, w = h.rsplit('_', 1); w = int(w); Z[h] = pd.DataFrame(F[a]).rolling(w, min_periods=max(1, int(.75 * w))).mean().values
    return Z, e
@functools.lru_cache(maxsize=1)
def data():
    X = feats.build(D)
    for k in (14, 28, 60): X[f'high{k}'] = (C / H.rolling(k, min_periods=int(.8 * k)).max()).values
    for k in (21, 60): q = R.rolling(k, min_periods=int(.8 * k)); X[f'sm{k}'] = (q.mean() / q.std()).values
    Z, e = hourly(); di, ci = np.nonzero(U1); M = np.stack([rank(X[k])[di, ci] for k in SEL] + [rank(Z[k])[di, ci] for k in HF], 1); return M, e, di, ci
def params(draw):
    p = dict(h=3, trees=150, leaves=12, k=5, keep=3., bn=20, bth=.5, vol=3e6, age=90, cols=np.arange(len(SEL) + len(HF)), seeds=range(5))
    if draw:                                                                        # everything moves at once
        g = np.random.default_rng(5100 + draw); p = dict(h=int(g.integers(1, 6)), trees=int(g.integers(80, 251)), leaves=int(g.integers(8, 21)), k=int(g.integers(3, 11)), keep=g.uniform(2, 4), bn=int(g.integers(15, 31)), bth=g.uniform(.4, .6), vol=g.uniform(2e6, 1e7), age=int(g.integers(60, 121)), cols=np.sort(g.choice(len(SEL) + len(HF), 42, replace=False)), seeds=[1000 * draw, 1000 * draw + 1])
    return p
EVERY = int(os.environ.get('LEARNED_EVERY', 3)); SHIFT = int(os.environ.get('LEARNED_SHIFT', 0))       # months between refits; label shift is only for the placebo
def forecast(p):
    X, e, di, ci = data(); X = X[:, p['cols']]; P = pd.DataFrame(e).ffill(limit=5); y = (P.shift(-1 - p['h']) / P.shift(-1) - 1).values; y = np.where(U1, y, np.nan); y = np.clip(y - np.nanmean(y, 1, keepdims=True), -.3, .6)
    if SHIFT: y = pd.DataFrame(y).shift(SHIFT).values
    y = y[di, ci]; n = U1.sum(1); w = (1 / np.maximum(n, 1))[di]; k = np.isfinite(y) & (n[di] >= 10); good = np.cumsum(n >= 10); first = [t for t in range(8, T) if idx[t].day == 1 and good[t - 8] >= 365]; first = [t for i, t in enumerate(first) if i == 0 or (idx[t].month - 1) % EVERY == 0]; S = np.full(len(y), np.nan)
    for a, b in zip(first, first[1:] + [T]):
        m = k & (di < a - 1 - p['h']); q = (di >= a) & (di < b)                       # the label of row t ends on day t+1+h, before the refit day
        if q.any(): S[q] = np.mean([lgb.LGBMRegressor(n_estimators=p['trees'], num_leaves=p['leaves'], learning_rate=.05, min_child_samples=400, subsample=.7, subsample_freq=1, colsample_bytree=.6, reg_lambda=10, random_state=s, max_bin=63, num_threads=TH, deterministic=True, verbose=-1, force_col_wise=True).fit(X[m], y[m], sample_weight=w[m] / w[m].mean()).predict(X[q]) for s in p['seeds']], 0)
    M = np.full((T, N), np.nan); M[di, ci] = S; return M
@functools.lru_cache(maxsize=None)
def weights(draw):
    p = params(draw); F = forecast(p); U = LIVE & (D.AGE >= p['age']) & (D.LQ >= p['vol']); up = (C > C.rolling(p['bn'], min_periods=int(.8 * p['bn'])).mean()).values & U; wide = up.sum(1) > p['bth'] * np.maximum(U.sum(1), 1); F = np.where(U & np.isfinite(F), F, -np.inf); W = np.zeros((T, N)); held = []
    for t in range(T):
        n = int(np.isfinite(F[t]).sum())
        if not wide[t] or n == 0: held = []; continue
        o = np.argsort(-F[t], kind='stable')[:n]; stay = set(o[:int(np.ceil(p['keep'] * p['k']))]); held = [j for j in held if j in stay]
        for j in o[:p['k']]:
            if len(held) < p['k'] and j not in held: held.append(j)
        W[t, held] = 1 / p['k']
    return W
def build(start, end, fee_mult=1.0, delay=0, draw=0): return coins.sim(D, weights(draw), start, end, fee=.0015 * fee_mult, delay=delay)
