"""Walk-forward learning model. One refit at the first session of each calendar year (and at the first scored session). A model that predicts from row s on
is trained on rows t <= s - h - 12: their outcomes end at the latest 10 sessions (late reopening) before row s, so no outcome touches the predicted rows."""
from feat import *
import lightgbm as lgb
from sklearn.linear_model import Ridge
FIRST = 90                                            # first training row (May 2009)
SKIP = {'m_dom', 'm_month', 'm_hm', 'm_dow'}          # calendar columns: only a handful of independent years, left out by default

def matrix(P, X, U, ranks=True, market=True, skip=SKIP):
    """stacked rows (t, c) of the universe, float32: stock features as daily ranks (or raw), market features raw"""
    t, c = np.nonzero(U); cols = []; names = []
    for k, a in X.items():
        if k in skip: continue
        if k.startswith('m_'):
            if market: cols.append(a[t, c]); names.append(k)
        else:
            if ranks: cols.append(xrank(a, U)[t, c].astype(np.float32)); names.append('R_' + k)
            else: cols.append(a[t, c]); names.append(k)
    return t, c, np.column_stack(cols).astype(np.float32), names

def labels(P, h, U, kind):
    y = np.where(U, target(P, h), np.nan); lim = .10 * np.sqrt(h) * 1.5
    if kind == 'raw': return np.clip(y, -lim, lim)
    m = np.nanmean(y, 1, keepdims=True)
    if kind == 'dem': return np.clip(y - m, -lim, lim)
    if kind == 'rank': return xrank(y, U & np.isfinite(y))
    if kind == 'top': r = xrank(y, U & np.isfinite(y)); return np.where(np.isfinite(r), (r > .4).astype(float), np.nan)
    if kind == 'z': s = np.nanstd(y, 1, keepdims=True); return np.clip((y - m) / s, -3, 3)
    raise ValueError(kind)

def refits(P, i0=None):
    y = pd.DatetimeIndex(P.dates).year.values; T = len(y); i0 = P.i0 if i0 is None else i0; return [i0] + [t for t in range(i0 + 1, T) if y[t] != y[t - 1]] + [T]

LGB = dict(objective='l2', learning_rate=.03, num_leaves=31, min_data_in_leaf=1000, feature_fraction=.3, bagging_fraction=.5, bagging_freq=1, lambda_l2=10., verbose=-1, num_threads=2, max_bin=63)

def wf(P, t, c, M, Y, h, algo='gbm', rounds=300, params=None, window=None, seeds=1, ridge=3e3, blocks=None, keep=None):
    """walk-forward predictions T x C. M: matrix rows (t, c); Y: T x C labels; window: number of most recent sessions to train on (None = all)"""
    T, C = P.close.shape; out = np.full((T, C), np.nan); y = Y[t, c]; blocks = blocks or refits(P)
    for s, e in zip(blocks[:-1], blocks[1:]):
        last = s - h - 12; first = FIRST if window is None else max(FIRST, last - window); tr = (t >= first) & (t <= last) & np.isfinite(y); te = (t >= s) & (t < e)
        if tr.sum() < 5000 or not te.any(): continue
        if algo == 'gbm':
            p = {**LGB, **(params or {})}; f = 0.
            for sd in range(seeds):
                b = lgb.train({**p, 'seed': 11 + sd}, lgb.Dataset(M[tr], y[tr], free_raw_data=True), rounds); f = f + b.predict(M[te], num_threads=2)
                if keep is not None: keep.append((s, b))
            out[t[te], c[te]] = f / seeds
        else:
            mu = np.nanmean(M[tr], 0); sd = np.nanstd(M[tr], 0) + 1e-9; Z = lambda A: np.nan_to_num(np.clip((A - mu) / sd, -4, 4)); g = Ridge(alpha=ridge).fit(Z(M[tr]), y[tr]); out[t[te], c[te]] = g.predict(Z(M[te]))
    return out
