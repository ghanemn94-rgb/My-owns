"""Cross-section features, all known at the close of row t."""
from common import *
def features(P, U):
    r = cc(P); T, C = r.shape; c = P.close_ff; v = np.where(P.main, np.nan_to_num(P.value), np.nan); lr = np.log1p(np.where(np.isfinite(r), r, 0)); K = np.cumsum(lr, 0); X = {}
    tc = np.exp(K)                                                           # total return index at closes
    hi = pd.DataFrame(P.high).fillna(pd.DataFrame(c)).values * tc / c; lo = pd.DataFrame(P.low).fillna(pd.DataFrame(c)).values * tc / c
    ok = lambda n: np.where(P.age >= n, 1., np.nan)
    for n in (1, 2, 3, 5, 10, 20, 60, 120, 250): X[f'mom{n}'] = (tc / lag(tc, n) - 1) * ok(n)
    X['mom120_20'] = lag(X['mom120'], 20); X['mom250_20'] = lag(X['mom250'], 20)
    sd = lambda n: roll(np.where(np.isfinite(r), r, 0), n, 'std')
    X['vol20'] = sd(20) * ok(20); X['vol60'] = sd(60) * ok(60); X['volratio'] = sd(10) / sd(60) * ok(60)
    X['max20'] = roll(np.where(np.isfinite(r), r, 0), 20, 'max'); X['min20'] = roll(np.where(np.isfinite(r), r, 0), 20, 'min')
    X['medval'] = P.med20; X['value5_60'] = roll(v, 5) / roll(v, 60); X['value1_20'] = v / lag(P.med20); X['value20_120'] = roll(v, 20) / roll(v, 120)
    X['price'] = P.raw_close; X['age'] = np.where(P.age > 0, P.age, np.nan).astype(float)
    for n in (20, 60, 120, 250): X[f'near_high{n}'] = tc / roll(hi, n, 'max') * ok(n); X[f'above_low{n}'] = tc / roll(lo, n, 'min') * ok(n)
    X['range20'] = (roll(hi, 20, 'max') / roll(lo, 20, 'min')) * ok(20); X['range60'] = (roll(hi, 60, 'max') / roll(lo, 60, 'min')) * ok(60)
    clv = (P.close - P.low) / np.where(P.high > P.low, P.high - P.low, np.nan); X['clv'] = clv; X['clv10'] = pd.DataFrame(clv).rolling(10, min_periods=5).mean().values
    illq = np.abs(r) / np.where(v > 0, v / 1e6, np.nan); X['illiq60'] = pd.DataFrame(illq).rolling(60, min_periods=40).mean().values
    on = P.open / P.ref - 1; X['overnight20'] = pd.DataFrame(on).rolling(20, min_periods=15).sum().values; X['intraday20'] = pd.DataFrame(P.close / P.open - 1).rolling(20, min_periods=15).sum().values
    X['gap_vwap'] = P.close / P.vwap - 1; X['gapvwap5'] = pd.DataFrame(X['gap_vwap']).rolling(5, min_periods=3).sum().values
    m = np.nanmean(np.where(U, r, np.nan), 1); m = np.nan_to_num(m); R = np.where(np.isfinite(r), r, 0.); n = 60; M = m[:, None]
    cov = roll(R * M, n) - roll(R, n) * roll(np.repeat(M, C, 1), n); var = roll(M * M, n) - roll(M, n) ** 2; X['beta60'] = cov / var * ok(60); X['idio60'] = np.sqrt(np.maximum(sd(60) ** 2 - X['beta60'] ** 2 * var, 0))
    e = R - np.nan_to_num(X['beta60']) * M; X['resid5'] = roll(e, 5, 'sum') * ok(65); X['resid20'] = roll(e, 20, 'sum') * ok(80); X['resid60'] = roll(e, 60, 'sum') * ok(120)
    s = np.array([str(x) for x in P.sector]); 
    for n in (1, 5, 20, 60):
        Y = np.where(U, X[f'mom{n}'], np.nan); Z = np.full((T, C), np.nan)
        for k in np.unique(s):
            j = np.flatnonzero(s == k); cnt = np.isfinite(Y[:, j]).sum(1); q = np.where(cnt >= 3, np.nanmean(Y[:, j], 1), np.nan); Z[:, j] = q[:, None]
        X[f'sector{n}'] = Z
    dv = pd.DataFrame(P.div / np.where(lag(c) > 0, lag(c), np.nan)).fillna(0).rolling(250, min_periods=200).sum().values; X['divy'] = dv
    k = np.arange(T)[:, None] * 1.; h20 = pd.DataFrame(tc).rolling(20, min_periods=20).max().values; X['newhigh_count60'] = roll((tc >= roll(tc, 60, 'max')).astype(float), 20, 'sum')
    # same calendar month in earlier years (seasonality) and the average return of the share in the last months
    return X, m
