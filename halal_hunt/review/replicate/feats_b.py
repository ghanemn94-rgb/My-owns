"""The 73 share facts and the market facts of b1/b2 written again (own rolling loops, own ranks), the labels, the yearly refits, the score and the trading rules."""
from aud import *
from numba import njit
import lightgbm as lgb

@njit(cache=True)
def _roll(x, n, mp, k):
    T, C = x.shape; o = np.full((T, C), np.nan); b = np.empty(n)
    for c in range(C):
        for t in range(T):
            m = 0
            for i in range(max(0, t - n + 1), t + 1):
                if x[i, c] == x[i, c]: b[m] = x[i, c]; m += 1
            if m < mp or m == 0: continue
            if k == 3: o[t, c] = b[:m].max(); continue
            if k == 4: o[t, c] = b[:m].min(); continue
            s = 0.
            for i in range(m): s += b[i]
            if k == 2: o[t, c] = s; continue
            u = s / m
            if k == 0: o[t, c] = u; continue
            v = 0.; w = 0.
            for i in range(m): z = b[i] - u; v += z * z; w += z * z * z
            if k == 1: o[t, c] = np.sqrt(v / (m - 1)) if m > 1 else np.nan
            else:
                if m < 3: continue
                m2 = v / m; m3 = w / m; o[t, c] = np.sqrt(m * (m - 1.)) / (m - 2.) * m3 / m2 ** 1.5 if m2 > 1e-14 else 0.
    return o
KIND = dict(mean=0, std=1, sum=2, max=3, min=4, skew=5)
def R_(x, n, k='mean', mp=None): x = np.asarray(x, float); one = x.ndim == 1; o = _roll(x[:, None] if one else x, n, mp or max(2, int(.6 * n)), KIND[k]); return o[:, 0] if one else o
def back(x, n=1): o = np.full(x.shape, np.nan); o[n:] = x[:-n]; return o

def outside(D, path=ROOT):
    """S&P 500, Brent, VIX: the last bar dated before each session"""
    e = pd.concat([pd.read_csv(path + q, parse_dates=['date']) for q in ('/ext_design.csv', '/_sealed/ext.csv')]).sort_values('date').ffill(); ed = e.date.to_numpy().astype('datetime64[D]'); i = np.array([np.flatnonzero(ed < x)[-1] for x in D.dates]); return {k: e[k].to_numpy()[i] for k in ('spx', 'brent', 'vix')}
def tasi(D, path=ROOT):
    i = pd.concat([pd.read_csv(path + q, parse_dates=['date']) for q in ('/index.csv', '/_sealed/index.csv')]).set_index('date').close; return i.reindex(pd.DatetimeIndex(D.dates)).ffill().to_numpy()

def facts(D):
    T, C = D.T, D.C; c = D.last; F = {}; M = {}; r = np.full((T, C), np.nan); r[1:] = (c[1:] + D.div[1:]) / c[:-1] - 1; l = np.log1p(r); lz = np.where(np.isfinite(l), l, 0.); S = np.cumsum(lz, 0); have = np.isfinite(c)
    def past(n, skip=0):
        o = np.full((T, C), np.nan)
        for t in range(n, T): o[t] = np.where(have[t - n], S[t - skip] - S[t - n], np.nan)
        return o
    for n in (1, 2, 3, 5, 10, 20, 40, 60, 120, 250): F[f'r{n}'] = past(n)
    F['mom12_1'] = past(250, 20); F['mom6_1'] = past(120, 20); F['r5_10'] = past(10, 5)
    ov = np.log(D.open / D.ref); it = np.log(D.close / D.open); F['gap'] = ov; F['intra'] = it; F['cl_vwap'] = np.log(D.close / D.vwap); ra = np.log(D.high / D.low); F['range'] = ra
    pl = np.where(D.high > D.low, np.clip((D.close - D.low) / np.where(D.high > D.low, D.high - D.low, 1) - .5, -.5, .5), 0.); F['clv'] = np.where(D.ok, pl, np.nan)
    for n in (5, 20, 60): F[f'ov{n}'] = R_(ov, n); F[f'in{n}'] = R_(it, n)
    F['cv5'] = R_(F['cl_vwap'], 5)
    for n in (20, 60, 250): F[f'hi{n}'] = np.log(c / R_(D.high, n, 'max', 10)); F[f'lo{n}'] = np.log(c / R_(D.low, n, 'min', 10))
    lim = D.up / D.ref - 1; band = np.where(lim > .25, .3, np.where(lim > .15, .2, .1)); e = .35 * D.tick
    LU = np.isfinite(D.up) & ((D.close >= D.up - e) | (D.close >= D.ref * (1 + .97 * band))); LD = np.isfinite(D.dn) & ((D.close <= D.dn + e) | (D.close <= D.ref * (1 - .97 * band)))
    F['lu'] = np.where(D.ok, LU * 1. - LD, np.nan)
    for n in (5, 20): F[f'lu{n}'] = R_(LU * 1., n, 'sum', n); F[f'ld{n}'] = R_(LD * 1., n, 'sum', n)
    F['to_up'] = np.log(D.up / D.close); F['hit_up'] = np.where(D.ok, ((D.high >= D.up - e) & (D.up > 0)) * 1., np.nan)
    v = D.val0; m20 = R_(v, 20); F['vr1'] = np.log((v + 1e4) / (back(D.med) + 1e4)); F['vr5'] = np.log((R_(v, 5) + 1e4) / (m20 + 1e4)); F['vr20'] = np.log((m20 + 1e4) / (R_(v, 120) + 1e4)); F['lval'] = np.log(m20 + 1e4)
    F['amihud'] = np.log(R_(np.abs(r) / (v + 1e4), 20) * 1e9 + 1e-3); F['vvol'] = R_(np.log(v + 1e4), 20, 'std')
    for n in (5, 20, 60): F[f'sd{n}'] = R_(l, n, 'std')
    F['sdr'] = np.log((F['sd5'] + 1e-4) / (F['sd60'] + 1e-4)); F['rng20'] = R_(ra, 20); F['max20'] = R_(r, 20, 'max'); F['min20'] = R_(r, 20, 'min'); F['skew60'] = R_(l, 60, 'skew')
    F['price'] = np.log(D.raw); F['tick'] = D.tick / D.close; F['age'] = np.log1p(np.maximum(D.age, 0.)); y = D.div / back(c); F['dy'] = R_(y, 250, 'sum', 60); F['ex5'] = R_(y, 5, 'sum', 1)
    H = D.ok & D.halal & (D.age >= 20); nh = np.maximum(H.sum(1), 1); mk = np.array([np.nanmean(r[t][H[t]]) if (H[t] & np.isfinite(r[t])).any() else 0. for t in range(T)]); lm = np.log1p(mk); K = np.cumsum(lm)
    for n in (1, 5, 20, 60, 250): z = np.full(T, np.nan); z[n:] = K[n:] - K[:-n]; M[f'm_r{n}'] = z
    M['m_sd20'] = R_(lm, 20, 'std', 20); M['m_sd60'] = R_(lm, 60, 'std', 60); M['m_up'] = ((r > 0) & H).sum(1) / nh; M['m_lu'] = (LU & H).sum(1) / nh; M['m_ld'] = (LD & H).sum(1) / nh
    M['m_disp'] = np.array([np.nanstd(r[t][H[t]]) if H[t].any() else np.nan for t in range(T)]); a50 = c > R_(c, 50); M['m_ma'] = np.array([a50[t][H[t]].mean() if H[t].any() else np.nan for t in range(T)])
    w = np.where(D.u.halal.to_numpy(bool), np.nan_to_num(v), 0).sum(1); M['m_tv'] = np.log((R_(w, 5, 'mean', 5) + 1) / (R_(w, 60, 'mean', 60) + 1)); ix = np.log(tasi(D)); M['m_tasi200'] = ix - R_(ix, 200, 'mean', 60)
    X = outside(D)
    for k in ('spx', 'brent'):
        a = np.log(X[k])
        for n in (1, 5, 20, 60): z = np.full(T, np.nan); z[n:] = a[n:] - a[:-n]; M[f'm_{k}{n}'] = z
    M['m_vix'] = np.log(X['vix']); G = {n: np.full((T, C), np.nan) for n in (1, 5, 20, 60)}
    for s in set(D.sector):
        q = D.sector == s; g = np.array([np.nansum(r[t][q & H[t]]) / (q & H[t]).sum() if (q & H[t]).sum() >= 2 else mk[t] for t in range(T)]); g = np.cumsum(np.log1p(g))
        for n in G: G[n][n:, q] = (g[n:] - g[:-n])[:, None]
    for n in G: F[f's{n}'] = G[n] - M[f'm_r{n}'][:, None]; F[f'rs{n}'] = F[f'r{n}'] - G[n]
    def beta(x, n): x = np.repeat(np.nan_to_num(np.asarray(x, float))[:, None], C, 1); a = R_(x, n); return (R_(x * l, n) - a * R_(l, n)) / (R_(x * x, n) - a * a + 1e-12)
    F['b60'] = beta(lm, 60); F['blag'] = beta(back(lm), 120); F['boil'] = beta(M['m_brent1'], 120); F['bspx'] = beta(M['m_spx1'], 120); F['iv60'] = np.sqrt(np.maximum(F['sd60'] ** 2 - F['b60'] ** 2 * M['m_sd60'][:, None] ** 2, 0)); F['lagmkt'] = F['blag'] * lm[:, None]
    F['ac60'] = R_(l * back(l), 60) / (R_(l * l, 60) + 1e-9); z = np.full((T, C), np.nan)
    for t in range(250, T): z[t] = np.where(have[t - 250], S[t - 230] - S[t - 250], np.nan)
    F['seas'] = z; f32 = lambda a: np.where(np.isfinite(a), a, np.nan).astype(np.float32); return {k: f32(a) for k, a in F.items()}, {k: f32(a) for k, a in M.items()}

def crank(x, U):
    p = pctrank(x.astype(float), U); n = (np.isfinite(x) & U).sum(1); return p - .5 - .5 / np.maximum(n, 1)[:, None]
def table(D, F, M, U, order):
    """order: list of names, the columns of the tree model (the trees draw columns by position)"""
    t, c = np.nonzero(U); return t, c, np.column_stack([M[k][t] if k in M else crank(F[k], U)[t, c] for k in order]).astype(np.float32)
def outcome(D, h, late=10):
    """from the open of t+1 to the open of t+1+h, the first tradable open when the share is suspended (at most 10 sessions later), dividends added, minus the mean of the universe, clipped"""
    o = np.where(D.ok, D.open, np.nan); nx = o.copy()
    for i in range(late): z = np.full_like(o, np.nan); z[:-1] = nx[1:]; nx = np.where(np.isfinite(nx), nx, z)
    q = np.cumsum(np.nan_to_num(D.div / D.last), 0); y = np.full_like(o, np.nan)
    for t in range(D.T - 1 - h): y[t] = np.where(D.ok[t + 1], nx[t + 1 + h] / o[t + 1] - 1 + q[t + 1 + h] - q[t + 1], np.nan)
    return y
PAR = dict(objective='l2', learning_rate=.03, num_leaves=31, min_data_in_leaf=1000, feature_fraction=.3, bagging_fraction=.5, bagging_freq=1, lambda_l2=10., verbose=-1, num_threads=2, max_bin=63, deterministic=True, force_row_wise=True)
def learn(D, U, t, c, X, seed=11, hs=(1, 3, 5, 10), gap=12, first=90, start=None, Y=None):
    yr = D.dates.astype('datetime64[Y]').astype(int) + 1970; s0 = D.i0 if start is None else start; cut = [s0] + [i for i in range(s0 + 1, D.T) if yr[i] != yr[i - 1]] + [D.T]; tot = np.zeros((D.T, D.C)); 
    for h in hs:
        y = np.where(U, outcome(D, h), np.nan) if Y is None else Y[h]; y = y - np.array([np.nanmean(a) if np.isfinite(a).any() else np.nan for a in y])[:, None]; lim = .15 * np.sqrt(h); y = np.clip(y, -lim, lim)[t, c]; o = np.full((D.T, D.C), np.nan)
        for a, b in zip(cut[:-1], cut[1:]):
            tr = (t >= first) & (t <= a - h - gap) & np.isfinite(y); te = (t >= a) & (t < b)
            if te.any(): g = lgb.train({**PAR, 'seed': seed}, lgb.Dataset(X[tr], y[tr]), 300); o[t[te], c[te]] = g.predict(X[te], num_threads=2)
        tot += o / h
    return tot / len(hs)
def rule_b(D, score, k=5, buffer=.001, minval=3.75e6, state=None, mu=.0008, enter=.001):
    s = score if state is None else score + mu * state; s = np.where(univ(D, minval), s, np.nan); x = np.zeros(s.shape, bool)
    for t in range(D.T):
        v = np.sort(s[t][np.isfinite(s[t])])[::-1]; bar = v[k - 1] - buffer if len(v) >= k else -np.inf; x[t] = ~(s[t] >= bar)
        if state is not None: x[t] |= ~(s[t] >= 0)
    x &= D.ok; return (s if state is None else np.where(s > enter, s, np.nan)), x
def state_b(D, F, M):
    m = np.cumsum(np.log1p(np.nan_to_num(np.expm1(M['m_r1'].astype(float))))); up = np.array([1. if t >= 9 and m[t] > m[t - 9:t + 1].mean() else -1. for t in range(D.T)]); return up[:, None] * np.clip(np.nan_to_num(F['b60'].astype(float), nan=1.), .3, 2.)
