"""Sceptic's independent re-code of group "ml": W7 (daily rank, forest) and M1 (minute snapshot, market-relative 60-minute model). Written from the exact_rule text, not from ml.py.
usage: check_ml.py w7fit | w7 | w7x | w7fill | w7late | w7var | scramble | m1build | m1fit | m1 | m1opt | ci | d5   (2015-2020 only). w7x also reads the audited group's cached seed predictions; m1 needs snap files = last price at the snapshot"""
import sys, os, time, numpy as np, pandas as pd, numba as nb
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import lib, intra as I, swing
W = f'{lib.ROOT}/work/chkml_'; YRS = [2017, 2018, 2019, 2020]
LAGS = list(range(1, 21)) + list(range(40, 241, 20))

# ------------------------------------------------ W7 ------------------------------------------------
def w7_univ(D): return D['elig'] & (D['raw_c'] >= 20) & ((D['adv'] >= 1e9) | ((D['mc'] >= 1e10) & (D['adv'] >= 1e8)))
def w7_feats(c, skip=0):
    f = pd.DataFrame(c).ffill(limit=5).values; T = len(f); F = np.full(f.shape + (len(LAGS),), np.nan, np.float32)
    for k, m in enumerate(LAGS):
        a = m + skip; F[a:, :, k] = f[m:T - skip] / f[:T - a] - 1                         # F[t] = f[t-skip] / f[t-skip-m] - 1
    return F
def w7_scores(D, H=5, seed=0, skip=0, names=None):
    """probability matrix [t, j]; decision at the close of t"""
    from sklearn.ensemble import RandomForestClassifier as RF
    fn = f'{W}w7p_H{H}_s{seed}_k{skip}.npy'
    if os.path.exists(fn): return np.load(fn)
    U = w7_univ(D); F = w7_feats(D['c'], skip); o = D['o']; T, N = o.shape; L = np.full((T, N), np.nan); L[:T - 1 - H] = o[1 + H:] / o[1:T - H] - 1
    LU = np.where(U, L, np.nan); med = np.nanmedian(np.where(U.any(1)[:, None], LU, 0), axis=1); good = U & np.isfinite(F).all(2); yr = D['dates'].year.values; P = np.full((T, N), np.nan)
    for y in YRS:
        t1 = np.where(yr == y)[0][0]; tr = np.zeros(T, bool); tr[(yr >= y - 3) & (yr < y)] = True; tr[t1 - (H + 1):] = False
        t, j = np.where(good & np.isfinite(L) & tr[:, None]); X = F[t, j]; z = (L[t, j] > med[t]).astype(int); s = time.time()
        m = RF(n_estimators=500, max_depth=10, max_features='sqrt', random_state=seed, n_jobs=3).fit(X, z); m.n_jobs = 3
        te = (yr == y); te[t1 - 1] = True                                                # the last close of the old year decides the first trade of the new one
        t, j = np.where(good & te[:, None]); p = m.predict_proba(F[t, j])[:, 1]; k = np.isnan(P[t, j]) | (yr[t] == y); P[t[k], j[k]] = p[k]; print(y, 'train rows', len(X), 'from', D['dates'][np.where(tr)[0][0]].date(), 'first row used', 'test rows', len(t), f'{time.time() - s:.0f}s', flush=True)
    np.save(fn, P); return P
def pick(P, N, H, order=None):
    """each day the N best not picked in the previous H decision days"""
    S = np.full(P.shape, np.nan); lastp = np.full(P.shape[1], -999)
    for t in range(len(P)):
        i = np.where(np.isfinite(P[t]) & (t - lastp > H))[0]
        if not len(i): continue
        i = i[np.argsort(-P[t, i], kind='stable')][:N]; S[t, i] = P[t, i]; lastp[i] = t
    return S
def mysim(D, S, K, H, level='base', mult=1., t0=None, t1=None, cash0=5e4):
    """own plain-python simulator, own costs: open order = max(2 x half-spread, 5/10 bp floor) + commission in base; 1.5 x half-spread + commission in opt. Sale proceeds usable the next session."""
    o, c, raw, adv, mc = D['o'], D['c'], D['raw_c'], D['adv'], D['mc']; pos = {}; settled = cash0; pending = 0.; eq = []; tr = []; eprev = cash0; n = cash0 / K; dep = []
    def cost(t, j):
        t = t - 1; b = level == 'base'; a = 0 if adv[t, j] >= 1e9 else 1 if (mc[t, j] >= 1e10 and adv[t, j] >= 1e8) else 2 if adv[t, j] >= 1e8 else 3; px = raw[t, j] if raw[t, j] > 0 else 50.
        h = max((1.5, 3, 5, 10)[a] / 1e4, .005 / px) if b else max((.7, 1, 2.5, 5)[a] / 1e4, .0018 / px); q = n / px; k = max(.015 * q, 1.89) * 1.15 / n if b else max(.005 * q, 1.) / n
        return mult * ((max(2 * h, 5e-4 if a < 2 else 1e-3) if b else 1.5 * h) + k)
    for t in range(t0, t1):
        settled += pending; pending = 0.; slots = K - len(pos)
        for j in [j for j, p in pos.items() if t - p[0] >= H and np.isfinite(o[t, j])]:
            p = pos.pop(j); g = p[2] * o[t, j] * (1 - cost(t, j)); pending += g; tr.append((p[0], t, j, p[1], o[t, j], g / p[3] - 1))
        i = np.where(np.isfinite(S[t - 1]))[0]; i = i[np.argsort(-S[t - 1, i], kind='stable')]
        for j in i:
            if slots <= 0: break
            if j in pos or not np.isfinite(o[t, j]): continue
            k = cost(t, j); a = min(eprev / K, settled / (1 + k), .01 * adv[t - 1, j])
            if a < .25 * eprev / K: continue
            pos[j] = [t, o[t, j], a / o[t, j], a * (1 + k), o[t, j]]; settled -= a * (1 + k); slots -= 1
        v = 0.
        for j, p in pos.items():
            if np.isfinite(c[t, j]): p[4] = c[t, j]
            v += p[2] * p[4]
        eprev = settled + pending + v; eq.append(eprev); dep.append(v / eprev)
    r = pd.Series(eq, D['dates'][t0:t1]).pct_change(); r.iloc[0] = eq[0] / cash0 - 1; return r, pd.DataFrame(tr, columns=['t_in', 't_out', 'j', 'p_in', 'p_out', 'net']), np.mean(dep)
def g(r): return 100 * (np.exp(np.log1p(r).mean()) - 1)
def summ(r):
    cr = (r.index >= '2020-02-15') & (r.index <= '2020-04-30'); e = (1 + r).cumprod(); top = r.sort_values().index[-5:]
    return dict(day=round(g(r), 4), exC=round(g(r[~cr]), 4), ex5=round(g(r.drop(top)), 4), CAGR=round(100 * (e.iloc[-1] ** (252 / len(r)) - 1), 1), DD=round(100 * (e / e.cummax() - 1).min(), 1), by={y: round(100 * ((1 + q).prod() - 1), 1) for y, q in r.groupby(r.index.year)})
def w7fit():
    D = lib.load(design=True)
    for h, s, k in ((5, 0, 0), (5, 0, 1), (10, 0, 0), (5, 11, 0)): w7_scores(D, h, s, k)
def w7():
    D = lib.load(design=True); d = D['dates']; t0, t1 = d.searchsorted(pd.Timestamp('2017-01-01')), len(d); U = w7_univ(D); print('universe/day', U[t0:t1].sum(1).mean())
    for (H, N, s, k) in ((5, 2, 0, 0), (5, 2, 11, 0), (5, 2, 0, 1), (5, 5, 0, 0), (10, 2, 0, 0)):
        fn = f'{W}w7p_H{H}_s{s}_k{k}.npy'
        if not os.path.exists(fn): continue
        P = np.load(fn); S = pick(P, N, H)
        for lv, mu in (('base', 1), ('opt', 1), ('base', 2), ('base', 0)):
            r, tr, dep = mysim(D, S, N * H, H, lv, mu, t0, t1); x = swing.run(D, S, K=N * H, hold=H, entry='open', level=lv, mult=max(mu, 1e-9), start='2017-01-01')
            print(f'H{H} N{N} seed{s} skip{k} {lv} x{mu}', summ(r), 'n', len(tr), 'gross bp', round(1e4 * (tr.p_out / tr.p_in - 1).mean(), 1), 'dep', round(dep, 3), '| swing.run day', round(g(x['r']), 4), 'n', x['s']['trades'], flush=True)
# ------------------------------------------------ M1 ------------------------------------------------
MS = np.arange(4, 376, 15)
FI = ['r1', 'r5', 'r15', 'r30', 'r60', 'r120', 'dopen', 'dvwap', 'gap', 'dhigh', 'dlow', 'rng', 'relvol', 'vol5', 'vol30', 'streak', 'rv', 'updn', 'or5', 'traded', 'relo5']
FD = ['atrp', 'ladv', 'lmc', 'lpx', 'mom6', 'd20', 'd50', 'd200', 'p1', 'p5', 'p20', 'p60', 'pcl', 'prv', 'pon']; FM = ['m_r15', 'm_r60', 'm_dopen', 'm_gap', 'm_up', 'm_disp', 'x_r15', 'x_r60', 'x_dopen', 'x_gap', 'k_dopen', 'spyup', 's1', 's5', 's20', 'sv20', 'tod']
FN = FI + FD + FM
@nb.njit(cache=True)
def tidy(x, pc):
    """own bad-print rule. ok[m]: bar m usable (nan rows = no trade). hot[m]: newest bar at m is a >20% jump, not yet confirmed -> no signal at m. A jump whose next bar closes within 10% of it is real."""
    y = x.copy(); hot = np.zeros(390, nb.boolean); ref = pc; state = False
    idx = np.where(~np.isnan(x[:, 3]))[0]; n = len(idx)
    for a in range(n):
        m = idx[a]; c = x[m, 3]; state = abs(c / ref - 1) > .2 if ref > 0 else False; hot[m] = state
        if state:
            real = a + 1 < n and abs(x[idx[a + 1], 3] / c - 1) <= .1
            if not real: y[m, :] = np.nan; continue
        o = x[m, 0]
        if ref > 0 and abs(o / ref - 1) > .2 and abs(o / c - 1) > .1: y[m, 0] = c; o = c
        y[m, 1] = min(x[m, 1], 1.1 * max(o, c)) if x[m, 1] <= 1.1 * max(o, c) else max(o, c); y[m, 2] = x[m, 2] if x[m, 2] >= .9 * min(o, c) else min(o, c); ref = c
    for m in range(1, 390):
        if np.isnan(x[m, 3]): hot[m] = hot[m - 1]
    return y, hot
@nb.njit(parallel=True, cache=True)
def mfeat(X, rows, pc, atr, v50, or5v, delay):
    n = len(rows); F = np.full((n, len(MS), 21), np.nan, np.float32); Z = np.full((n, len(MS), 7), np.nan, np.float32)      # Z: entry bar, entry px, exit bar 60, exit px 60, last close, entry bar dollar volume, exit bar $ volume
    for i in nb.prange(n):
        x, hot = tidy(X[rows[i]], pc[i]); cl = np.full(390, np.nan); q = np.nan
        for m in range(390):
            if not np.isnan(x[m, 3]): q = x[m, 3]
            cl[m] = q
        def_open = np.nan; vol = np.zeros(390); pvv = np.zeros(390); hi = np.full(390, np.nan); lo = np.full(390, np.nan); sv = np.zeros(390); cnt = np.zeros(390); rv = np.zeros(390); stk = np.zeros(390); a = b = d = e = r2 = 0.; h = -np.inf; l = np.inf; s = 0
        for m in range(390):
            if not np.isnan(x[m, 3]):
                if np.isnan(def_open): def_open = x[m, 0]
                w = x[m, 4]; a += w; b += w * (x[m, 1] + x[m, 2] + x[m, 3]) / 3; h = max(h, x[m, 1]); l = min(l, x[m, 2]); d += w * np.sign(x[m, 3] - x[m, 0]); e += 1
            if m and not np.isnan(cl[m - 1]):
                z = cl[m] - cl[m - 1]; s = s + 1 if z > 0 else (0 if z < 0 else s); r2 += (z / cl[m - 1]) ** 2
            vol[m] = a; pvv[m] = b; hi[m] = h; lo[m] = l; sv[m] = d; cnt[m] = e; rv[m] = r2; stk[m] = s
        for k in range(len(MS)):
            m = MS[k]
            if vol[m] <= 0 or hot[m]: continue
            u = m + 1 + delay
            while u < 390 and np.isnan(x[u, 0]): u += 1
            if u >= 390: continue
            p = cl[m]; f = F[i, k]
            for z, lag in enumerate((1, 5, 15, 30, 60, 120)): f[z] = p / cl[m - lag] - 1 if m >= lag and not np.isnan(cl[m - lag]) else p / def_open - 1
            v = vol[m]; per = v / (m + 1); f[6] = p / def_open - 1; f[7] = p / (pvv[m] / v) - 1; f[8] = def_open / pc[i] - 1; f[9] = p / hi[m] - 1; f[10] = p / lo[m] - 1; f[11] = (hi[m] - lo[m]) / atr[i]; f[12] = v / v50[i]
            f[13] = (v - (vol[m - 5] if m >= 5 else 0.)) / 5 / per; f[14] = (v - (vol[m - 30] if m >= 30 else 0.)) / min(30, m + 1) / per; f[15] = stk[m]; f[16] = np.sqrt(rv[m]) / (atr[i] / pc[i]); f[17] = sv[m] / v; f[18] = (p - lo[4]) / (hi[4] - lo[4]) if hi[4] > lo[4] else np.nan; f[19] = cnt[m] / (m + 1); f[20] = vol[4] / or5v[i]
            g = Z[i, k]; g[0] = u; g[1] = x[u, 0]; g[5] = x[u, 4] * x[u, 3]; w2 = u + 60
            while w2 < 390 and np.isnan(x[w2, 0]): w2 += 1
            if w2 < 390: g[2] = w2; g[3] = x[w2, 0]; g[6] = x[w2, 4] * x[w2, 3]
            else: g[2] = 389; g[3] = cl[389]
            g[4] = cl[389]
    return F, Z
def mtable(y, D, delay=0, X=None, rows=None):
    Y = I.year(y, D); rows = np.where(Y.el & (Y.pc > 0) & (Y.atr > 0) & (Y.v50 > 0))[0] if rows is None else rows; X = Y.X[:] if X is None else X; F, Z = mfeat(X, rows, Y.pc[rows], Y.atr[rows], Y.v50[rows], Y.or5[rows], delay); del X; n, k = len(rows), len(MS); t, j = Y.t[rows], Y.j[rows]; c = D['c']; sp = D['SPY']
    df = pd.DataFrame(F.reshape(n * k, 21), columns=FI); z = Z.reshape(n * k, 7); rp = lambda a: np.repeat(np.asarray(a, 'float32'), k); L = lambda a: a[t - 1, j]; hl = D['h'] - D['l']
    day = dict(atrp=Y.atr[rows] / Y.pc[rows], ladv=np.log(Y.adv[rows]), lmc=np.log(Y.mc[rows]), lpx=np.log(Y.pc[rows]), mom6=Y.mom6[rows], d20=Y.pc[rows] / Y.s20[rows] - 1, d50=Y.pc[rows] / Y.s50[rows] - 1, d200=Y.pc[rows] / Y.s200[rows] - 1, p1=L(lib.ret(c, 1)), p5=L(lib.ret(c, 5)), p20=L(lib.ret(c, 20)), p60=L(lib.ret(c, 60)), pcl=L(np.where(hl > 0, (c - D['l']) / np.where(hl > 0, hl, 1), .5)), prv=L(D['v'] / D['_v50']), pon=L(D['o'] / D['pc'] - 1))
    for q, a in day.items(): df[q] = rp(a)
    df['t'] = np.repeat(t, k).astype('int32'); df['j'] = np.repeat(j, k).astype('int32'); df['tod'] = np.tile(MS, n).astype('float32')
    for q, a in enumerate(['m_in', 'p_in', 'm60', 'x60', 'pcls', 'dv_in', 'dv_out']): df[a] = z[:, q]
    gap = df.gap.values.reshape(n, k); r5 = df.relo5.values.reshape(n, k); play = (np.nanmax(np.abs(gap), 1) >= .04) | (np.nanmax(r5, 1) >= 2); df['play'] = np.repeat(play, k)
    for q in ('adv', 'mc'): df[q] = rp(getattr(Y, q)[rows])
    df['px'] = df.p_in; df = df[df.p_in.notna()].reset_index(drop=True); G = df.groupby(['t', 'tod'], sort=False)
    for a in ('r15', 'r60', 'dopen', 'gap'): df['m_' + a] = G[a].transform('mean'); df['x_' + a] = df[a] - df['m_' + a]
    df['m_up'] = (df.dopen > 0).astype('float32').groupby([df.t, df.tod]).transform('mean'); df['m_disp'] = G.dopen.transform('std'); df['k_dopen'] = G.dopen.rank(pct=True)
    for q, a in dict(spyup=(sp > sp.rolling(200).mean()).astype(float), s1=sp.pct_change(), s5=sp.pct_change(5), s20=sp.pct_change(20), sv20=sp.pct_change().rolling(20).std()).items(): df[q] = a.values[df.t.values - 1]
    df['y60'] = df.x60 / df.p_in - 1; df['yc'] = df.pcls / df.p_in - 1; df['u60'] = df.y60.groupby([df.t, df.tod]).transform('mean'); return df
KEEP = ['t', 'j', 'tod', 'm_in', 'p_in', 'm60', 'x60', 'pcls', 'dv_in', 'dv_out', 'play', 'adv', 'mc', 'atrp', 'y60', 'yc', 'u60']
def m1build():
    D = lib.load(design=True)
    for y in range(2015, 2021):
        if os.path.exists(f'{W}k{y}.parquet'): continue
        df = mtable(y, D); np.save(f'{W}X{y}.npy', df[FN].values.astype('float32')); df[KEEP].to_parquet(f'{W}k{y}.parquet'); print(y, len(df), 'days', df.t.nunique(), 'mean y60 bp', 1e4 * df.y60.mean(), 'max', df.y60.max(), flush=True); del df
        d2 = mtable(y, D, delay=1)[['t', 'j', 'tod', 'm_in', 'p_in', 'm60', 'x60']]; d2.to_parquet(f'{W}d{y}.parquet'); del d2
def scramble():
    """signals must not move when every later bar is replaced by nonsense"""
    D = lib.load(design=True); Y = I.year(2018, D); u = np.unique(Y.t[Y.el]); rows = np.where(Y.el & (Y.pc > 0) & (Y.atr > 0) & (Y.v50 > 0) & np.isin(Y.t, u[100:104]))[0]; X = np.array(Y.X[rows[0]:rows[-1] + 1]); I0 = I.year
    class Y2:
        pass
    import types
    def tab(Xa): 
        Z = types.SimpleNamespace(**{k: getattr(Y, k) for k in ('el', 'pc', 'atr', 'v50', 'or5', 't', 'j', 'adv', 'mc', 'mom6', 's20', 's50', 's200')}); Z.X = None
        for k, v in Z.__dict__.items():
            if isinstance(v, np.ndarray): setattr(Z, k, v[rows[0]:rows[-1] + 1])
        I.year = lambda y, D: Z; r = mtable(2018, D, X=Xa, rows=rows - rows[0]); I.year = I0; return r
    A = tab(X)
    for cut in (4, 49, 199, 349):
        Xa = X.copy(); Xa[:, cut + 1:, :4] *= np.random.default_rng(1).uniform(.92, 1.08, (len(X), 389 - cut, 1)); Xa[:, cut + 1:, 4] *= 5; B = tab(Xa); a, b = A[A.tod <= cut], B[B.tod <= cut]; m = a[['t', 'j'] + FN].merge(b[['t', 'j'] + FN], on=['t', 'j', 'tod'], suffixes=('', '_b')); bad = [f for f in FN if f != 'tod' and not np.allclose(m[f].astype(float), m[f + '_b'].astype(float), atol=1e-6, equal_nan=True)]; print('cut', cut, 'rows', len(a), len(b), 'common', len(m), 'features that moved:', bad, 'play same', (a.play.values == b.play.values).mean() if len(a) == len(b) else None)
def m1fit():
    from sklearn.ensemble import HistGradientBoostingRegressor as GB
    K = {}
    for ty in YRS:
        if os.path.exists(f'{W}pred{ty}.npy'): continue
        ys = list(range(2015, ty)); n = len(ys); A, B = [], []
        for y in ys:
            k = pd.read_parquet(f'{W}k{y}.parquet', columns=['t', 'j', 'tod', 'y60']); z = k.y60.clip(-.03, .03); z = z - z.groupby([k.t, k.tod]).transform('mean'); m = (k.t.values.astype('int64') * 7919 + k.j.values.astype('int64') * 104729) % n == 0; A.append(np.load(f'{W}X{y}.npy', mmap_mode='r')[m]); B.append(z.values[m])
        A = np.concatenate(A); B = np.concatenate(B); s = time.time(); g_ = GB(max_iter=150, learning_rate=.05, max_leaf_nodes=31, min_samples_leaf=2000, l2_regularization=10, random_state=0, early_stopping=False).fit(A, B); X = np.load(f'{W}X{ty}.npy', mmap_mode='r'); p = np.concatenate([g_.predict(X[i:i + 300000]) for i in range(0, len(X), 300000)]); np.save(f'{W}pred{ty}.npy', p.astype('float32')); np.save(f'{W}snap{ty}.npy', (np.exp(X[:, FN.index('lpx')]) * (1 + X[:, FN.index('gap')]) * (1 + X[:, FN.index('dopen')])).astype('float32')); k = pd.read_parquet(f'{W}k{ty}.parquet'); print(ty, 'train', len(A), f'{time.time() - s:.0f}s ic', np.corrcoef(p, k.y60)[0, 1], 'ic excess', np.corrcoef(p, k.y60 - k.u60)[0, 1], flush=True)
def daycl(x, t):
    z = pd.Series(np.asarray(x)).groupby(np.asarray(t)).mean(); return z.mean() / z.std() * len(z) ** .5
def m1trades(thr=1.0, first=True, delay=0, flip=None, K=5, rank='score'):
    """signals: prediction > thr x 2 x base side cost at the snapshot price; first K a day in time order, one per name; own costs from the shared cost model"""
    R = []
    for ty in YRS:
        k = pd.read_parquet(f'{W}k{ty}.parquet'); k['p'] = np.load(f'{W}pred{ty}.npy')
        if delay: d = pd.read_parquet(f'{W}d{ty}.parquet').rename(columns=dict(m_in='m_in1', p_in='p_in1', m60='m601', x60='x601')); k = k.merge(d, on=['t', 'j', 'tod'], how='left')
        k['snap'] = np.load(f'{W}snap{ty}.npy'); k['rt'] = 2 * I.side_cost(k.snap, k.adv, k.mc, k.tod + 1, 'market', 'base', 1e4, k.play); k['vd'] = (k.groupby(['t', 'tod']).atrp.rank(pct=True) * 9.999).fillna(0).astype(int); k['v60'] = k.y60.groupby([k.t, k.tod, k.vd]).transform('mean'); q = k[k.p > thr * k.rt].copy(); q['score'] = q.p - q.rt; R.append(q); del k
    q = pd.concat(R); q = q.sort_values(['t', 'tod', 'score'], ascending=[True, True, False]).drop_duplicates(['t', 'j']) if first else pd.concat(R); return q
def m1book(q, K, days, level='base', mult=1., cap=None, maxpart=None, delay=0):
    a, b, c, d = ('m_in1', 'p_in1', 'm601', 'x601') if delay else ('m_in', 'p_in', 'm60', 'x60'); z = q[q[b].notna()].copy(); z['rk'] = z.groupby('t').cumcount(); z = z[z.rk < K]
    n = 5e4 / K; w = np.ones(len(z)) / K
    if maxpart: z = z[(n <= maxpart * z.dv_in)]; w = np.ones(len(z)) / K
    if cap: w = np.minimum(1 / K, cap * z.dv_in.values / 5e4); 
    ex = np.where((z[c] == 389), 'close', 'market'); no = w * 5e4; ci = np.zeros(len(z)); co = np.zeros(len(z))
    ci = np.array(I.side_cost(z[b].values, z.adv.values, z.mc.values, z[a].values, 'market', level, np.maximum(no, 1.), z.play.values)); co = np.where(ex == 'close', I.side_cost(z[d].values, z.adv.values, z.mc.values, 389, 'close', level, np.maximum(no, 1.)), I.side_cost(z[d].values, z.adv.values, z.mc.values, z[c].values, 'market', level, np.maximum(no, 1.), z.play.values))
    z['gross'] = z[d] / z[b] - 1; z['net'] = z[d] * (1 - mult * co) / (z[b] * (1 + mult * ci)) - 1; z['w'] = w; r = (z.net * z.w).groupby(z.t).sum().reindex(days, fill_value=0.); return r, z
def m1():
    D = lib.load(design=True); dt = D['dates']; days = np.where(np.isin(dt.year, YRS))[0]; q = m1trades(delay=1); q.to_parquet(f'{W}m1sig.parquet'); print('signals first-per-name', len(q))
    def line(tag, r, z):
        s = summ(pd.Series(r.values, dt[days])); e = z.gross - z.u60; v = z.gross - z.v60; print(f"{tag:34s} net {s['day']:+.4f} exC {s['exC']:+.4f} ex5 {s['ex5']:+.4f} DD {s['DD']} n {len(z)} dep {z.w.sum() / len(days):.3f} gbp {1e4 * z.gross.mean():.1f} (t {daycl(z.gross, z.t):.1f}) nbp {1e4 * z.net.mean():.1f} exc {1e4 * e.mean():.1f} (t {daycl(e, z.t):.1f}) volm {1e4 * v.mean():.1f} (t {daycl(v, z.t):.1f}) | {({k: float(x) for k, x in s['by'].items()})}", flush=True)
    for K in (5, 3, 2, 1, 10):
        for lv, mu in (('base', 1), ('opt', 1), ('base', 2), ('base', 0)): line(f'K={K} {lv} x{mu}', *m1book(q, K, days, lv, mu))
    for lv in ('base', 'opt'):
        r, z = m1book(q, 5, days, lv, 1, delay=1); z['u60'] = np.nan; line(f'K=5 one more bar late {lv}', r, z); line(f'K=5 size<=1% of entry bar {lv}', *m1book(q, 5, days, lv, 1, cap=.01)); line(f'K=5 size<=5% of entry bar {lv}', *m1book(q, 5, days, lv, 1, cap=.05)); line(f'K=5 skip if >10% of entry bar {lv}', *m1book(q, 5, days, lv, 1, maxpart=.10))
    r, z = m1book(q, 5, days); z['ticker'] = D['meta'].ticker.values[z.j]; z['date'] = dt[z.t]; z.to_parquet(f'{W}m1tr.parquet'); print(z.sort_values('gross', ascending=False)[['date', 'ticker', 'tod', 'm_in', 'p_in', 'm60', 'x60', 'gross', 'p', 'dv_in', 'play']].head(20).to_string()); print('share of net profit by top 5 names', z.groupby('ticker').net.sum().nlargest(5).round(3).to_dict(), 'total', z.net.sum())
# ------------------------------------------------ D5 ------------------------------------------------
@nb.njit(parallel=True, cache=True)
def d5bars(X, rows, pc):
    n = len(rows); o = np.full((n, 9), np.nan)                                            # bar-0 open, first open at/after bar 1, bar, bar 2, bar, last close, 5-minute volume, bar 30 open, bar
    for i in nb.prange(n):
        x, hot = tidy(X[rows[i]], pc[i]); o[i, 0] = x[0, 0]; v = 0.
        for a, b in ((1, 1), (3, 2), (7, 30)):
            for m in range(b, 390):
                if not np.isnan(x[m, 0]): o[i, a] = x[m, 0]; o[i, a + 1] = m; break
        for m in range(390):
            if not np.isnan(x[m, 3]):
                o[i, 5] = x[m, 3]
                if m < 5: v += x[m, 4]
        o[i, 6] = v
    return o
def d5():
    from sklearn.ensemble import HistGradientBoostingClassifier as HC
    D = lib.load(design=True); dt = D['dates']; c = pd.DataFrame(D['c']).ffill(limit=5).values; oc = D['c'] / D['o'] - 1; R = []
    if not os.path.exists(f'{W}d5.parquet'):
        for y in range(2015, 2021):
            Y = I.year(y, D); r = np.where(Y.el & (Y.pc >= 20) & ((Y.adv >= 1e9) | ((Y.mc >= 1e10) & (Y.adv >= 1e8))) & (Y.t > 241))[0]; X = Y.X[:]; b = d5bars(X, r, Y.pc[r]); del X; t, j = Y.t[r], Y.j[r]; f = D['raw_c'][t, j] / D['c'][t, j]; z = {}
            for m in LAGS: z[f'a{m}'] = oc[t - m, j]; z[f'b{m}'] = c[t - 1, j] / c[t - 1 - m, j] - 1; z[f'c{m}'] = b[:, 0] / f / c[t - m, j] - 1
            z.update(t=t, j=j, o0=b[:, 0], p1=b[:, 1], m1=b[:, 2], p2=b[:, 3], m2=b[:, 4], cl=b[:, 5], p30=b[:, 7], m30=b[:, 8], adv=Y.adv[r], mc=Y.mc[r], play=(np.abs(b[:, 0] / Y.pc[r] - 1) >= .04) | (b[:, 6] / Y.or5[r] >= 2)); R.append(pd.DataFrame(z))
        pd.concat(R, ignore_index=True).to_parquet(f'{W}d5.parquet')
    q = pd.read_parquet(f'{W}d5.parquet'); q = q[q.p1.notna() & q.o0.notna()].reset_index(drop=True); fe = [f'{a}{m}' for a in 'abc' for m in LAGS]; q['ret'] = q.cl / q.p1 - 1; y = q.ret > q.groupby('t').ret.transform('median'); yr = dt[q.t].year.values; ok = np.isfinite(q[fe]).all(axis=1).values; q['p'] = np.nan
    for ty in YRS: tr = ok & (yr < ty) & (yr >= ty - 3); te = ok & (yr == ty); g_ = HC(max_iter=150, learning_rate=.05, max_leaf_nodes=31, min_samples_leaf=2000, random_state=0, early_stopping=False).fit(q.loc[tr, fe].values, y[tr]); q.loc[te, 'p'] = g_.predict_proba(q.loc[te, fe].values)[:, 1]
    q['u'] = q.groupby('t').ret.transform('mean'); z = q[q.p.notna()].sort_values(['t', 'p'], ascending=[True, False]).groupby('t').head(5); days = np.where(np.isin(dt.year, YRS))[0]
    for tag, a, b in (('bar 1', 'p1', 'm1'), ('bar 2 (one more bar)', 'p2', 'm2'), ('bar 30', 'p30', 'm30')):
        for lv, mu in (('base', 1), ('opt', 1), ('base', 2), ('base', 0)):
            ci = I.side_cost(z[a], z.adv, z.mc, z[b], 'market', lv, 1e4, z.play); co = I.side_cost(z.cl, z.adv, z.mc, 389, 'close', lv, 1e4); net = z.cl * (1 - mu * co) / (z[a] * (1 + mu * ci)) - 1; r = (net.groupby(z.t).sum() / 5).reindex(days, fill_value=0.); print('D5 boosting N=5', tag, lv, f'x{mu}', summ(pd.Series(r.values, dt[days])), 'gross bp', round(1e4 * (z.cl / z[a] - 1).mean(), 1), 'excess bp', round(1e4 * (z.ret - z.u).mean(), 1), 't', round(daycl(z.ret - z.u, z.t), 1), 'round-trip cost bp', round(1e4 * float(np.mean(ci + co)) * mu, 1), 'n', len(z), flush=True)
def shift(S, k): return np.vstack([np.full((k, S.shape[1]), np.nan), S[:-k]]) if k else S
def ols(r, b):
    X = np.c_[np.ones(len(r)), b]; q = np.linalg.lstsq(X, r, rcond=None)[0]; e = r - X @ q; Vi = np.linalg.inv(X.T @ X); u = X * e[:, None]; S = u.T @ u
    for l in range(1, 6): g_ = u[l:].T @ u[:-l]; S += (1 - l / 6) * (g_ + g_.T)
    return q[1], 100 * q[0], q[0] / np.sqrt((Vi @ S @ Vi)[0, 0])
def w7x():
    """attacks on W7: their own predictions against mine, start-day phase, late entry, random books, beta, single names, crash"""
    D = lib.load(design=True); d = D['dates']; t0, t1 = d.searchsorted(pd.Timestamp('2017-01-01')), len(d); U = w7_univ(D); T, N_ = U.shape; H, N = 5, 2; P = {'mine s0': np.load(f'{W}w7p_H5_s0_k0.npy')}
    if os.path.exists(f'{W}w7p_H5_s11_k0.npy'): P['mine s11'] = np.load(f'{W}w7p_H5_s11_k0.npy')
    if os.path.exists(f'{W}w7p_H5_s12_k0.npy'): P['mine s12'] = np.load(f'{W}w7p_H5_s12_k0.npy')
    U2 = U.copy(); U2[:242] = False; tt, jj = np.where(U2)
    for s in range(4):
        p = np.load(f'{lib.ROOT}/work/mlg_w7seed_forest5_{s}.npy'); M = np.full((T, N_), np.nan); M[tt, jj] = p; P[f'theirs s{s}'] = M
    a, b = P['mine s0'], P['theirs s0']
    for y in YRS: m = (d.year.values == y)[:, None] & np.isfinite(a) & np.isfinite(b); print(y, 'mine vs theirs seed 0: rows', m.sum(), 'corr', round(np.corrcoef(a[m], b[m])[0, 1], 5), 'max diff', np.abs(a[m] - b[m]).max(), 'only one finite', int(((d.year.values == y)[:, None] & (np.isfinite(a) != np.isfinite(b))).sum()))
    run = lambda S, lv='base', K=N * H, mu=1.: swing.run(D, S, K=K, hold=H, level=lv, mult=mu, start='2017-01-01'); c = pd.DataFrame(D['c']).ffill(limit=5).values; ew = np.array([np.nanmean(c[t, U[t - 1]] / c[t - 1, U[t - 1]] - 1) for t in range(t0, t1)]); allp = []
    print('hold universe equal weight, no cost', round(g(pd.Series(ew)), 4))
    for nm, Q in P.items():
        S = pick(Q, N, H); S[:t0 - 1] = np.nan; row = []
        for ph in range(6): Z = S.copy(); Z[:t0 - 1 + ph] = np.nan; row.append(g(run(Z)['r']))
        x = run(S, K=12); y_ = run(S, 'opt', K=12); late = run(shift(S, 1)); allp += row; o = D['o']; L = np.full((T, N_), np.nan); L[:T - 6] = o[6:] / o[1:T - 5] - 1; ex = L - np.nanmean(np.where(U, L, np.nan), axis=1, keepdims=True); v = np.isfinite(S) & np.isfinite(ex); tdx = np.where(v)[0]; e = pd.Series(ex[v]).groupby(tdx).mean(); nw = e.mean() / np.sqrt(sum((1 - abs(l) / 6) * np.mean((e.values[max(0, l):len(e) + min(0, l)] - e.mean()) * (e.values[max(0, -l):len(e) - max(0, l)] - e.mean())) for l in range(-5, 6)) / len(e))
        print(f'{nm:10s} base by start phase', np.round(row, 3), 'mean', round(np.mean(row), 4), '| 12 slots of 1/12 (no phase): base', round(g(x['r']), 4), 'opt', round(g(y_['r']), 4), 'DD', round(100 * (x['r'].add(1).cumprod() / x['r'].add(1).cumprod().cummax() - 1).min(), 1), x['s']['by_year'], '| signal 1 day late', round(g(late['r']), 4), '| ALL picks gross', round(1e4 * np.nanmean(L[v]), 1), 'excess bp', round(1e4 * e.mean(), 1), 'NW t', round(nw, 2), 'beta/alpha/t', tuple(round(float(z), 3) for z in ols(x['r'].values, ew)), flush=True)
    print('mean over all seeds and phases', round(np.mean(allp), 4), 'sd', round(np.std(allp), 4), 'min', round(min(allp), 4), 'max', round(max(allp), 4))
    S = pick(P['mine s0'], N, H); S[:t0 - 1] = np.nan; tk = D['meta'].ticker.values
    for lab, bad in (('without TSLA', ['TSLA']), ('without TSLA ZM APTV ULTA ALGN', ['TSLA', 'ZM', 'APTV', 'ULTA', 'ALGN'])): Q = P['mine s0'].copy(); Q[:, np.isin(tk, bad)] = np.nan; Z = pick(Q, N, H); Z[:t0 - 1] = np.nan; print(lab, 'base', round(g(run(Z, K=12)['r']), 4), 'opt', round(g(run(Z, 'opt', K=12)['r']), 4))
    r = run(S, K=12)['r']; print('mine s0, 12 slots:', summ(r)); rng = np.random.default_rng(5); out = {'any': [], 'same vol decile': []}; vd = np.floor(pd.DataFrame(np.where(U, D['atr'] / D['c'], np.nan)).rank(axis=1, pct=True).values * 9.999); by = {t: np.where(np.isfinite(S[t]))[0] for t in range(t0 - 1, t1 - 1)}
    for k in out:
        for _ in range(200):
            Z = np.full((T, N_), np.nan)
            for t, js in by.items():
                for j in js: z = np.where(U[t] & ((vd[t] == vd[t, j]) if k != 'any' else True))[0]; Z[t, rng.choice(z)] = 1.
            out[k].append(g(run(Z, K=12)['r']))
        o_ = np.array(out[k]); print('random books,', k, 'mean', round(o_.mean(), 4), 'sd', round(o_.std(), 4), 'max', round(o_.max(), 4), 'share >= mine', np.mean(o_ >= g(r)), flush=True)
def m1opt():
    """was M1 judged too harshly? threshold at the optimistic cost, concentrated books with a liquidity cap; plus same-moment random books and the confidence interval"""
    D = lib.load(design=True); dt = D['dates']; days = np.where(np.isin(dt.year, YRS))[0]; q0 = pd.read_parquet(f'{W}m1sig.parquet')
    def line(tag, r, z): s = summ(pd.Series(r.values, dt[days])); print(f"{tag:46s} net {s['day']:+.4f} exC {s['exC']:+.4f} ex5 {s['ex5']:+.4f} DD {float(s['DD'])} n {len(z)} dep {z.w.sum() / len(days):.3f} gbp {1e4 * z.gross.mean():.1f} exc {1e4 * (z.gross - z.u60).mean():.1f} (t {daycl(z.gross - z.u60, z.t):.1f}) | {({k: float(x) for k, x in s['by'].items()})}", flush=True)
    for K in (1, 2, 3):
        for lv in ('base', 'opt'): line(f'K={K} size<=1% of entry bar {lv}', *m1book(q0, K, days, lv, 1, cap=.01)); line(f'K={K} size<=5% of entry bar {lv}', *m1book(q0, K, days, lv, 1, cap=.05))
    R = []
    for ty in YRS:
        k = pd.read_parquet(f'{W}k{ty}.parquet'); k['p'] = np.load(f'{W}pred{ty}.npy'); k['snap'] = np.load(f'{W}snap{ty}.npy'); k['rt'] = 2 * I.side_cost(k.snap, k.adv, k.mc, k.tod + 1, 'market', 'opt', 1e4, k.play); k['v60'] = k.u60; h = k[k.p > k.rt].copy(); h['score'] = h.p - h.rt; R.append(h)
        for m in (1.5, 2.): z = k[k.p > m * k.rt]; print(ty, f'p > {m} x opt cost: n/day', round(len(z) / k.t.nunique(), 1), 'gross', round(1e4 * z.y60.mean(), 1), 'universe', round(1e4 * z.u60.mean(), 1))
        del k
    q = pd.concat(R); 
    for m in (1., 1.5, 2., 3.):
        z = q[q.p > m * q.rt].sort_values(['t', 'tod', 'score'], ascending=[True, True, False]).drop_duplicates(['t', 'j'])
        for K in (5, 2): line(f'threshold {m} x OPT cost K={K} at opt', *m1book(z, K, days, 'opt')); line(f'threshold {m} x OPT cost K={K} at base', *m1book(z, K, days, 'base'))
    r, z = m1book(q0, 5, days); z = z.copy(); rng = np.random.default_rng(3); tab = {}                                  # random eligible names at the same snapshot, held the same way
    for ty in YRS:
        k = pd.read_parquet(f'{W}k{ty}.parquet'); s = z[np.isin(z.t, k.t.unique())]; G = k.groupby(['t', 'tod']).indices
        for (t, m), n in s.groupby(['t', 'tod']).size().items(): tab[(t, m)] = (k.iloc[G[(t, m)]], n)
    o = []
    A = [(kk, v) for (kk, v), n in tab.items()] if False else None
    big = pd.concat([v.sample(min(len(v), 60 * n), replace=False, random_state=1).assign(b=np.arange(min(len(v), 60 * n)) // n) for (v, n) in tab.values()]); big = big[big.b < 60]
    for b, x in big.groupby('b'): x = x.copy(); x['v60'] = x.u60; x['m_in'] = x.m_in; o.append(g(m1book(x.sort_values(['t', 'tod']), 5, days)[0]))
    print('random names at the same moments, 60 books: mean net', round(np.mean(o), 4), 'sd', round(np.std(o), 4), 'max', round(np.max(o), 4), 'model', round(g(r), 4))
def ci():
    """block bootstrap (10-day blocks) of net per day"""
    D = lib.load(design=True); d = D['dates']; t0 = d.searchsorted(pd.Timestamp('2017-01-01')); days = np.where(np.isin(d.year, YRS))[0]; S = pick(np.load(f'{W}w7p_H5_s0_k0.npy'), 2, 5); S[:t0 - 1] = np.nan; rng = np.random.default_rng(0); q0 = pd.read_parquet(f'{W}m1sig.parquet')
    for nm, r in (('W7 12 slots base', swing.run(D, S, K=12, hold=5, start='2017-01-01')['r'].values), ('W7 12 slots opt', swing.run(D, S, K=12, hold=5, level='opt', start='2017-01-01')['r'].values), ('M1 K=5 base', m1book(q0, 5, days)[0].values), ('M1 K=5 opt', m1book(q0, 5, days, 'opt')[0].values)):
        n = len(r); b = np.array([g(pd.Series(r[(rng.integers(0, n, n // 10 + 1)[:, None] + np.arange(10)).ravel()[:n] % n])) for _ in range(4000)]); print(nm, 'net', round(g(pd.Series(r)), 4), '90% interval', np.percentile(b, [5, 95]).round(3), 'P(>=0.16)', np.mean(b >= .16), 'P(>=0.30)', np.mean(b >= .30), 'P(<=0)', np.mean(b <= 0))
def w7fill():
    """are the 09:30 opens too good to be true? same picks filled at 09:35 or 10:00 prices, both sides"""
    D = lib.load(design=True); d = D['dates']; t0 = d.searchsorted(pd.Timestamp('2017-01-01')); S = pick(np.load(f'{W}w7p_H5_s0_k0.npy'), 2, 5); S[:t0 - 1] = np.nan; o = D['o'].copy(); f = D['raw_c'] / D['c']; swing.cost_mats(D, 'base', 5e4 / 12); swing.cost_mats(D, 'opt', 5e4 / 12)
    for k in ('o', 'p0935', 'p1000', 'p1550'):
        a = o if k == 'o' else D[k]; r_ = np.nanmedian(a / o); a = np.where(np.isfinite(a) & (np.abs(a / o - 1) < .4), a, o); D['o'] = a; print(k, 'median ratio to open', round(r_, 5), [(lv, round(g(swing.run(D, S, K=12, hold=5, level=lv, start='2017-01-01')['r']), 4)) for lv in ('base', 'opt')]); D['o'] = o
def w7late():
    """same picks, filled at the 10:00 or 15:50 price with the market-order spread of that minute instead of the 2 x half-spread charged at the open"""
    D = lib.load(design=True); d = D['dates']; t0 = d.searchsorted(pd.Timestamp('2017-01-01')); n = 5e4 / 12; o = D['o'].copy()
    for nm, fn, K, N, H in (('mine s0', 'w7p_H5_s0_k0', 12, 2, 5),):
        S = pick(np.load(f'{W}{fn}.npy'), N, H); S[:t0 - 1] = np.nan
        for k, m in (('p1000', 30), ('p1550', 380)):
            a = D[k]; D['o'] = np.where(np.isfinite(a) & (np.abs(a / o - 1) < .4), a, o)
            for lv in ('base', 'opt'):
                key = ('_cm', lv, n); D.pop(key, None); _ = swing.cost_mats(D, lv, n); old = D[key]; op = I.side_cost(D['raw_c'], D['adv'], D['mc'], m, 'market', lv, n); D[key] = (op, old[1], op, old[3]); r = swing.run(D, S, K=K, hold=H, level=lv, start='2017-01-01'); print(nm, k, lv, summ(r['r']), 'mean side cost bp of traded', flush=True); D[key] = old
            D['o'] = o
def w7var():
    """the other two W7 cells that claim more than 0.05% a day: skip1 (H=5) and H=10, N=2"""
    D = lib.load(design=True); d = D['dates']; t0, t1 = d.searchsorted(pd.Timestamp('2017-01-01')), len(d); U = w7_univ(D); c = pd.DataFrame(D['c']).ffill(limit=5).values; ew = np.array([np.nanmean(c[t, U[t - 1]] / c[t - 1, U[t - 1]] - 1) for t in range(t0, t1)])
    for nm, fn, H in (('skip1 H=5 N=2', 'w7p_H5_s0_k1', 5), ('H=10 N=2', 'w7p_H10_s0_k0', 10)):
        if not os.path.exists(f'{W}{fn}.npy'): continue
        S = pick(np.load(f'{W}{fn}.npy'), 2, H); S[:t0 - 1] = np.nan; ph = []
        for k in range(H + 1): Z = S.copy(); Z[:t0 - 1 + k] = np.nan; ph.append(g(swing.run(D, Z, K=2 * H, hold=H, start='2017-01-01')['r']))
        for lv, mu in (('base', 1.), ('opt', 1.), ('base', 2.)): r = swing.run(D, S, K=2 * H + 2, hold=H, level=lv, mult=mu, start='2017-01-01')['r']; print(nm, lv, mu, summ(r), 'beta/alpha/t', tuple(round(float(x), 3) for x in ols(r.values, ew)))
        print(nm, 'base by start phase', np.round(ph, 3), 'mean', round(np.mean(ph), 4), flush=True)
if __name__ == '__main__': globals()[sys.argv[1]]()
