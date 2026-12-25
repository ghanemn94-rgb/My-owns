"""Family ml: machine learning with a long memory (walk-forward by year over 2003+). Written against two.py; nothing after 2020-12-31 is read.
python3 deep/two_ml.py build old | build design      features -> W/<era>_*.npy (one row per eligible stock-day)
Rule:   import two as X, two_ml as M; X.run('overnight', lambda D, e: M.overnight(D, K_=1), 1, True)      (K_ must equal the K given to X.run; recycle=True)
        a new era: pass its D (own D['era'] name); features and models are built on first use (about 13 tree fits a year of 20-40 s), trained on every panel in ERAS that ended before D began + D's own earlier years
Row (s, j): stock j passed the screen after the close of day s. 'A' columns = known after the close of s (trade from the open of s+1). 'B' columns = day s+1 up to 15:50 (trade at p1550 of s+1).
A features are stored as the stock's percentile among that day's eligible names (uint8 0..254, 255 = missing); 'S' = market state per day (float).
Screen E: D['elig'] AND dollar volume >= $2M AND raw price >= $3 AND 20-day dollar volume has reached $5M on some earlier row (removes the look-ahead in the design panel, which only holds names that reach $5M at some time)
score(D, target, model) -> [day, stock] matrix of predicted return minus the day's average stock, walk-forward: a year y is predicted by a model that saw every earlier era and this era's rows whose outcome ended before y."""
import os, sys, time, gc; HERE = os.path.dirname(os.path.abspath(__file__)); sys.path[:0] = [HERE]
import two as X, numpy as np, pandas as pd, numba as nb
X.FAMILY = 'ml'; W = f'{X.K.S}/work/two_ml'; os.makedirs(W, exist_ok=True); f4 = 'float32'; df = pd.DataFrame
ERAS = ['old', 'design']                                                          # every panel a model may learn from, oldest first
TG = {'A1': ('o', 1), 'A5': ('o', 5), 'A20': ('o', 20), 'N0': ('n', 1), 'C5': ('c', 5), 'C20': ('c', 20)}; CL = {'A1': .15, 'A5': .25, 'A20': .5, 'N0': .10, 'C5': .25, 'C20': .5}

def lag(x, n=1): o = np.full_like(x, np.nan); o[n:] = x[:-n]; return o
def lead(x, n=1): o = np.full_like(x, np.nan); o[:-n] = x[n:]; return o
def roll(x, n, how='mean', mp=None): r = df(x).rolling(n, min_periods=mp or max(2, int(n * .6))); return getattr(r, how)().values.astype(f4)
def screen(D):
    if '_E' in D: return D['_E']
    a = np.nan_to_num(np.asarray(D['adv'])); E = np.asarray(D['elig']) & (a >= 2e6) & (np.asarray(D['raw_c']) >= 3) & (np.maximum.accumulate(a, axis=0) >= 5e6); E[:45] = False; E[-1] = False; D['_E'] = E; return E
@nb.njit(cache=True)
def _rank(v, st, out):
    for k in range(len(st) - 1):
        a, b = st[k], st[k + 1]; x = v[a:b]; ok = np.isfinite(x); n = ok.sum()
        for i in range(a, b): out[i] = 255
        if n < 20: continue
        ix = np.nonzero(ok)[0]; o = ix[np.argsort(x[ix])]; i = 0
        while i < n:
            e = i
            while e + 1 < n and x[o[e + 1]] == x[o[i]]: e += 1
            r = ((i + e) / 2 + .5) / n
            for q in range(i, e + 1): out[a + o[q]] = np.uint8(min(254, int(r * 255)))
            i = e + 1
def fwd(D, tg):
    """forward return aligned to row s; nan when the entry has no price"""
    kind, h = TG[tg]; c = np.asarray(D['c'], f4); T, N = c.shape; ff = df(c).ffill().values; o = np.asarray(D['o'], f4); m = np.asarray(D['p1550'], f4); oo = np.where(np.isfinite(o), o, ff); mm = np.where(np.isfinite(m), m, ff)
    en, ex, k = {'o': (o, oo, 1 + h), 'n': (m, oo, 2), 'c': (m, mm, 1 + h)}[kind]; e = lead(en); i = np.arange(T) + k; x = np.full((T, N), np.nan, f4); ok = i < T; x[ok] = ex[i[ok]]; dead = i[:, None] > D['lastidx'][None, :]; x = np.where(dead & ok[:, None], x * (1 - np.asarray(D['haircut'], f4)[None, :]), x); return x / e - 1
def build(era, D=None):
    D = D or X.load(era); E = screen(D); T, N = E.shape; ti, ji = np.where(E); n = len(ti); st = np.searchsorted(ti, np.arange(T + 1)); print(era, 'rows', n, flush=True); t0 = time.time()
    cols = []; F = np.lib.format.open_memmap(f'{W}/{era}_X.npy', 'w+', 'uint8', (52, n)); buf = np.empty(n, 'uint8')
    def put(k, a): _rank(a[ti, ji].astype(f4), st, buf); F[len(cols)] = buf; cols.append(k)
    A = lambda k: np.asarray(D[k], f4); c, o, h, l, v, pc = (A(k) for k in ('c', 'o', 'h', 'l', 'v', 'pc')); cf = df(c).ffill(limit=5).values.astype(f4); R = lambda k: cf / lag(cf, k) - 1
    r1 = c / pc - 1; put('r1', r1); r5 = R(5); r21 = R(21); put('r5', r5); put('r10', R(10)); put('r21', r21); put('r63', R(63)); put('r126', R(126))
    x = np.full_like(cf, np.nan); x[252:] = cf[231:-21] / cf[:-252] - 1; put('m12_1', x); x = np.full_like(cf, np.nan); x[252:] = cf[21:T - 231] / cf[:-252] - 1; put('seas', x)
    on = np.log(o / pc); idd = np.log(c / o); put('on1', on); put('id1', idd); on21 = roll(on, 21, 'sum'); put('on5', roll(on, 5, 'sum')); put('id5', roll(idd, 5, 'sum')); put('on21', on21); put('id21', roll(idd, 21, 'sum')); put('on126', roll(on, 126, 'sum')); del on21
    put('first30', A('p1000') / o - 1); put('mid', A('p1550') / A('p1000') - 1); lt = c / A('p1550') - 1; put('last10', lt); put('last10_21', roll(lt, 21, 'mean')); del lt
    pt = np.nan_to_num(A('post_c') / c - 1); put('post', np.clip(pt, -.3, .3)); lr = np.log1p(np.clip(r1, -.6, 1.5)); vol = roll(lr, 20, 'std', 10); put('vol20', vol); put('vol5r', roll(lr, 5, 'std', 3) / vol); put('vol120', roll(lr, 120, 'std', 40))
    mk = np.array([np.nanmean(np.where(E[t], np.clip(r1[t], -.3, .3), np.nan)) if E[t].any() else 0. for t in range(T)], f4); D['_mk'] = mk; m_ = np.repeat(mk[:, None], N, 1); xy = roll(m_ * np.clip(r1, -.3, .3), 120, 'mean', 40) - roll(m_, 120, 'mean', 40) * roll(np.clip(r1, -.3, .3), 120, 'mean', 40); beta = xy / roll(m_, 120, 'var', 40); put('beta', beta); del m_, xy, beta
    put('clv', (c - l) / np.where(h > l, h - l, np.nan)); put('rng', (h - l) / A('atr')); m20 = roll(v, 20); m60 = roll(v, 60, 'mean', 20); rv = v / lag(m20); put('rv1', rv); put('rv5', roll(v, 5) / m60); del m20
    adv = A('adv'); put('ladv', adv); put('lpx', A('raw_c')); put('illiq', roll(np.abs(r1) / np.maximum(A('dv'), 1e4) * 1e6, 20)); put('hi20', cf / roll(h, 20, 'max')); put('hi252', cf / roll(h, 252, 'max', 60)); put('lo252', cf / roll(l, 252, 'min', 60)); put('max21', roll(r1, 21, 'max')); put('min21', roll(r1, 21, 'min')); put('skew', roll(lr, 60, 'skew', 30))
    ev = (np.abs(on) > .04) & (v > 1.8 * lag(m60)); tt = np.arange(T, dtype=f4)[:, None]; put('ev_age', tt - df(np.where(ev, tt, np.nan)).ffill(limit=70).values.astype(f4)); put('ev_ret', df(np.where(ev, r1, np.nan)).ffill(limit=70).values); put('ev_drift', cf / df(np.where(ev, c, np.nan)).ffill(limit=70).values); del ev
    sic = pd.to_numeric(D['meta'].sic, errors='coerce').fillna(0).values.astype(int) // 100; grp = pd.factorize(sic)[0]; G = np.zeros((N, grp.max() + 1), f4); G[np.arange(N), grp] = 1
    def ind(a, E_): ok = E_ & np.isfinite(a); q = np.where(ok, np.clip(a, -.5, .5), 0).astype(f4); k = ok.astype(f4) @ G; s_ = q @ G; own_k = ok.astype(f4); k = k[:, grp] - own_k; return np.where(k >= 4, (s_[:, grp] - q) / np.maximum(k, 1), np.nan).astype(f4)     # the stock itself is left out
    for k, a in (('r1', r1), ('r5', r5), ('r21', r21)): put('ind_' + k, ind(a, E))
    nA = len(cols); print('A', nA, round(time.time() - t0), 's', flush=True)
    # ---- B: day s+1 up to 15:50, aligned to row s
    p, p10, p5 = A('p1550'), A('p1000'), A('p0935'); lo = np.fmin(np.fmin(o, p5), np.fmin(p10, p)); hi = np.fmax(np.fmax(o, p5), np.fmax(p10, p)); sofar = p / pc - 1
    put('b_gap', lead(o / pc)); put('b_sofar', lead(sofar)); put('b_first30', lead(p10 / o)); put('b_mid', lead(p / p10)); put('b_loc', lead((p - lo) / np.where(hi > lo, hi - lo, np.nan)))
    put('b_r5', lead(p / lag(cf, 5))); put('b_ind', ind(lead(sofar), E)); put('b_hi', lead(p) / roll(h, 252, 'max', 60)); put('b_z', lead(sofar) / vol)
    S = np.zeros((T, 9), f4); spy = pd.Series(np.asarray(D['SPY'], float)).ffill(); lm = pd.Series(np.log1p(mk)); S[:, 0] = mk; S[:, 1] = lm.rolling(5).sum(); S[:, 2] = lm.rolling(21).sum(); S[:, 3] = lm.rolling(126).sum(); S[:, 4] = lm.rolling(20).std(); r_ = np.where(E, r1, np.nan); S[:, 5] = np.nanstd(np.clip(r_, -.3, .3), axis=1); S[:, 6] = np.nanmean(np.where(E, cf > roll(cf, 50), np.nan), 1); S[:, 7] = (spy / spy.rolling(200, min_periods=60).mean() - 1).values; sb = np.where(np.isfinite(lead(sofar)) & E, np.clip(lead(sofar), -.3, .3), np.nan); S[:, 8] = np.nanmean(sb, 1)
    np.save(f'{W}/{era}_S.npy', S); np.save(f'{W}/{era}_t.npy', ti.astype('int16')); np.save(f'{W}/{era}_j.npy', ji.astype('int16'))
    pd.to_pickle((cols, nA), f'{W}/cols.pkl'); print(era, len(cols), cols, round(time.time() - t0), 's'); F.flush()
def build2(era, D=None):
    """five more A columns about the overnight leg: 252-day overnight return, volatility of overnight and of intraday returns, overnight return per unit of risk, overnight market beta, growth of dollar volume"""
    D = D or X.load(era); E = screen(D); T, N = E.shape; ti, ji = np.where(E); st = np.searchsorted(ti, np.arange(T + 1)); F = np.empty((6, len(ti)), 'uint8'); buf = np.empty(len(ti), 'uint8'); A = lambda k: np.asarray(D[k], f4); i = 0
    def put(a): nonlocal i; _rank(a[ti, ji].astype(f4), st, buf); F[i] = buf; i += 1
    on = np.clip(np.log(A('o') / A('pc')), -.3, .3); s2 = roll(on, 252, 'sum', 120); put(s2); sd = roll(on, 60, 'std', 30); put(sd); put(roll(np.clip(np.log(A('c') / A('o')), -.3, .3), 60, 'std', 30)); put(roll(on, 126, 'mean', 40) / roll(on, 126, 'std', 40)); del s2, sd
    m = np.array([np.nanmean(on[t][E[t]]) if E[t].any() else 0. for t in range(T)], f4); m_ = np.repeat(m[:, None], N, 1); put((roll(m_ * on, 120, 'mean', 40) - roll(m_, 120, 'mean', 40) * roll(on, 120, 'mean', 40)) / roll(m_, 120, 'var', 40)); del m_
    dv = A('dv'); put(roll(dv, 20) / roll(dv, 120, 'mean', 40)); np.save(f'{W}/{era}_X2.npy', F)
# ------------------------------------------------ rows, targets, models
_R = {}
def rows(era, D=None):
    """D: pass the panel of a new era once (features are built and cached under D['era']); known eras are loaded by name. dict: X (columns x rows, uint8, memory-mapped), t j day/stock of each row, yr calendar year of each row, st first row of each day"""
    if era not in _R:
        D = D or X.load(era)
        if not os.path.exists(f'{W}/{era}_X.npy'): build(era, D)
        if not os.path.exists(f'{W}/{era}_X2.npy'): build2(era, D)
        t = np.load(f'{W}/{era}_t.npy').astype('int32'); _R[era] = dict(D=D, X=np.load(f'{W}/{era}_X.npy', mmap_mode='r'), t=t, j=np.load(f'{W}/{era}_j.npy').astype('int32'), S=np.load(f'{W}/{era}_S.npy'), yr=D['dates'].year.values[t], st=np.searchsorted(t, np.arange(len(D['dates']) + 1)), Y={})
    return _R[era]
def raw_y(era, tg):
    R = rows(era)
    if tg not in R['Y']: R['Y'][tg] = np.clip(fwd(R['D'], tg)[R['t'], R['j']], -1, 5).astype(f4)
    return R['Y'][tg]
def day_mean(y, st): c = np.concatenate([[0.], np.cumsum(np.nan_to_num(y), dtype=float)]); k = np.concatenate([[0], np.cumsum(np.isfinite(y))]); return ((c[st[1:]] - c[st[:-1]]) / np.maximum(k[st[1:]] - k[st[:-1]], 1)).astype(f4)
def label(era, tg):
    """clipped return minus the day's average"""
    R = rows(era); y = np.clip(raw_y(era, tg), -CL[tg], CL[tg]); return y - day_mean(y, R['st'])[R['t']]
def ncol(tg): return 43 if tg[0] == 'A' else 52
def design(XB):
    """uint8 percentiles -> centred rank and its square (missing = 0)"""
    x = XB.T.astype(f4); m = x == 255; x = x / 254 - .5; x[m] = 0; q = x * x - 1 / 12; q[m] = 0; return np.hstack([x, q]).astype(f4)
def grams(era):
    """per calendar year: G (104+1 square) and b per target; rows whose outcome runs into the next year are left out"""
    f = f'{W}/{era}_G.pkl'
    if os.path.exists(f): return pd.read_pickle(f)
    R = rows(era); Q = {}; L = {k: label(era, k) for k in TG}; T = len(R['D']['dates']); dy = R['D']['dates'].year.values
    for y in np.unique(R['yr']):
        ix = np.where(R['yr'] == y)[0]; last = np.where(dy == y)[0][-1]; G = {k: np.zeros((104, 104)) for k in (2, 6, 21)}; b = {k: np.zeros(104) for k in TG}; n = {k: 0 for k in TG}
        for q in np.array_split(ix, max(1, len(ix) // 100000)):
            Z = design(np.asarray(R['X'][:, q[0]:q[-1] + 1])); t = R['t'][q]
            for h in G: ok = t + h <= last; G[h] += Z[ok].T @ Z[ok]
            for k in TG: h = {1: 2, 5: 6, 20: 21}[TG[k][1]]; ok = (t + h <= last) & np.isfinite(L[k][q]); b[k] += Z[ok].T @ L[k][q][ok]; n[k] += ok.sum()
        Q[int(y)] = (G, b, n)
    pd.to_pickle(Q, f); return Q
def ridge_fit(parts, tg, lam=.003):
    """parts: list of (era, years)"""
    p = ncol(tg); c = np.r_[np.arange(p), 52 + np.arange(p)]; h = {1: 2, 5: 6, 20: 21}[TG[tg][1]]; G = 0; b = 0; n = 0
    for e, ys in parts:
        Q = grams(e)
        for y in ys: G = G + Q[y][0][h][np.ix_(c, c)]; b = b + Q[y][1][tg][c]; n += Q[y][2][tg]
    return np.linalg.solve(G + lam * n * np.eye(len(c)), b)
def ridge_pred(era, ys, w, tg):
    R = rows(era); ix = np.where(np.isin(R['yr'], ys))[0]; p = ncol(tg); o = np.empty(len(ix), f4)
    for q in np.array_split(np.arange(len(ix)), max(1, len(ix) // 100000)): o[q] = design(np.asarray(R['X'][:p, ix[q[0]]:ix[q[-1]] + 1])) @ w
    return ix, o
@nb.njit(cache=True)
def _ic(p, y, st):
    o = np.full(len(st) - 1, np.nan)
    for k in range(len(st) - 1):
        a, b = st[k], st[k + 1]; ok = np.isfinite(y[a:b]) & np.isfinite(p[a:b])
        if ok.sum() < 30: continue
        u = np.argsort(np.argsort(p[a:b][ok])).astype(np.float64); v = np.argsort(np.argsort(y[a:b][ok])).astype(np.float64); o[k] = np.corrcoef(u, v)[0, 1]
    return o
def ic(era, p, tg, by=True):
    R = rows(era); d = R['D']['dates']; s = pd.Series(_ic(p.astype(f4), raw_y(era, tg), R['st']), d).dropna(); return s.groupby(s.index.year).mean().round(4)
def block(era, ix, tg, state, ext=False):
    """float32 matrix for boosted trees: percentiles (missing = nan) + market state of the day"""
    R = rows(era); lo = ix[0]; x = np.asarray(R['X'][:ncol(tg), lo:ix[-1] + 1])[:, ix - lo].T.astype(f4); x[x == 255] = np.nan
    if ext:
        if 'X2' not in R: R['X2'] = np.load(f'{W}/{era}_X2.npy', mmap_mode='r')
        z = np.asarray(R['X2'][:, lo:ix[-1] + 1])[:, ix - lo].T.astype(f4); z[z == 255] = np.nan; x = np.hstack([x, z])
    return np.hstack([x, R['S'][R['t'][ix]][:, :9 if tg[0] != 'A' else 8]]) if state else x
def sample(parts, tg, n_max, lo_adv, seed):
    """whole days are drawn (outcomes inside one day are correlated); outcome must end inside the same calendar year"""
    h = {1: 2, 5: 6, 20: 21}[TG[tg][1]]; L = []
    for e, ys in parts:
        R = rows(e); dy = R['D']['dates'].year.values; last = {y: np.where(dy == y)[0][-1] for y in ys}; ok = np.isin(R['yr'], ys); ok &= R['t'] + h <= np.array([last.get(y, -1) for y in dy])[R['t']]; ok &= np.isfinite(raw_y(e, tg))
        if lo_adv: ok &= np.asarray(R['D']['adv'])[R['t'], R['j']] >= lo_adv
        L.append((e, ok))
    tot = sum(o.sum() for _, o in L); f = min(1., n_max / tot); g = np.random.default_rng(seed); XX = []; YY = []
    for e, ok in L:
        R = rows(e); keep = g.random(len(R['D']['dates'])) < f; ix = np.where(ok & keep[R['t']])[0]
        if len(ix): XX.append((e, ix)); YY.append(label_adv(e, tg, lo_adv)[ix])
    return XX, np.concatenate(YY)
def label_adv(era, tg, lo_adv):
    """clipped return minus the day's average over the names the model is trained on"""
    R = rows(era); y = np.clip(raw_y(era, tg), -CL[tg], CL[tg])
    if lo_adv: z = np.where(np.asarray(R['D']['adv'])[R['t'], R['j']] >= lo_adv, y, np.nan); return y - day_mean(z, R['st'])[R['t']]
    return y - day_mean(y, R['st'])[R['t']]
def gb_fit(parts, tg, n_max=400000, lo_adv=0, state=False, seed=0, iters=150, lr=.05, leaves=31, leaf=500, l2=10., ext=False):
    from sklearn.ensemble import HistGradientBoostingRegressor as H
    XX, y = sample(parts, tg, n_max, lo_adv, seed); x = np.vstack([block(e, ix, tg, state, ext) for e, ix in XX]); m = H(max_iter=iters, learning_rate=lr, max_leaf_nodes=leaves, min_samples_leaf=leaf, l2_regularization=l2, max_features=.4, early_stopping=False, random_state=seed, max_bins=128); m.fit(x, y); return m
def gb_pred(era, ys, m, tg, state=False, lo_adv=0, ext=False):
    R = rows(era); ok = np.isin(R['yr'], ys)
    if lo_adv: ok &= np.asarray(R['D']['adv'])[R['t'], R['j']] >= lo_adv
    ix = np.where(ok)[0]; o = np.empty(len(ix), f4)
    for q in np.array_split(np.arange(len(ix)), max(1, len(ix) // 100000)): o[q] = m.predict(block(era, ix[q], tg, state, ext))
    return ix, o
# ---- one hidden layer of random ReLU units, only the output layer is fitted (ridge): non-linear, and every training window comes from sums of yearly matrices
SC = np.array([.01, .02, .04, .1, .01, .03, .25, .05, .01], f4); MU = np.array([0, 0, 0, 0, .01, .03, .5, 0, 0], f4)
def relu_x(era, ix, tg, seed, m=500):
    R = rows(era); p = ncol(tg); lo = ix[0]
    if 'X2' not in R: R['X2'] = np.load(f'{W}/{era}_X2.npy', mmap_mode='r')
    z = np.vstack([np.asarray(R['X'][:p, lo:ix[-1] + 1])[:, ix - lo], np.asarray(R['X2'][:, lo:ix[-1] + 1])[:, ix - lo]]).T.astype(f4); q = z == 255; z = (z / 254 - .5) * 3.46; z[q] = 0; k = 9 if tg[0] != 'A' else 8; z = np.hstack([z, np.nan_to_num(np.clip((R['S'][R['t'][ix]][:, :k] - MU[:k]) / SC[:k], -3, 3))]); g = np.random.default_rng(seed); d = z.shape[1]; V = g.normal(size=(d, m)) * (g.random((d, m)) < .15) / 3; V = V.astype(f4); c = (g.random(m) * 2 - 1).astype(f4); return np.hstack([z, np.maximum(z @ V + c, 0) - .4, np.ones((len(z), 1), f4)])
_RG = {}
def relu_grams(era, tg, seed, lo_adv):
    k = era, tg, seed, lo_adv
    if k in _RG: return _RG[k]
    R = rows(era); y = label_adv(era, tg, lo_adv); a = np.asarray(R['D']['adv'])[R['t'], R['j']]; dy = R['D']['dates'].year.values; h = {1: 2, 5: 6, 20: 21}[TG[tg][1]]; Q = {}
    for yy in np.unique(R['yr']):
        last = np.where(dy == yy)[0][-1]; ix = np.where((R['yr'] == yy) & (a >= lo_adv) & np.isfinite(y) & (R['t'] + h <= last))[0]; G = b = 0.
        if not len(ix): continue
        for q in np.array_split(ix, max(1, len(ix) // 40000)): Z = relu_x(era, q, tg, seed); G = G + (Z.T @ Z).astype(float); b = b + (Z.T @ y[q]).astype(float)
        Q[int(yy)] = (G, b, len(ix))
    _RG[k] = Q; return Q
def relu_fit(parts, tg, seed, lo_adv, lam=.01):
    G = b = 0.; n = 0
    for e, ys in parts:
        Q = relu_grams(e, tg, seed, lo_adv)
        for y in ys:
            if y in Q: G = G + Q[y][0]; b = b + Q[y][1]; n += Q[y][2]
    return np.linalg.solve(G + lam * n * np.eye(len(b)), b).astype(f4)
def relu_pred(era, ys, w, tg, seed, lo_adv):
    R = rows(era); ix = np.where(np.isin(R['yr'], ys) & (np.asarray(R['D']['adv'])[R['t'], R['j']] >= lo_adv))[0]; o = np.empty(len(ix), f4)
    for q in np.array_split(np.arange(len(ix)), max(1, len(ix) // 40000)): o[q] = relu_x(era, ix[q], tg, seed) @ w
    return ix, o
# ------------------------------------------------ walk-forward prediction (cached per era) and trades
def predict(D, tg, kind='gb', lo_adv=0., state=False, seeds=(0,), **kw):
    """prediction per row of rows(D['era']). Each calendar year of D is predicted by models trained on all panels that ended before D began plus D's own earlier years (outcomes finished before the year begins)."""
    e = D['era']; R = rows(e, D); out = 0
    for sd in seeds:
        tag = f"{kind}{int(lo_adv / 1e6)}{'s' if state else ''}{''.join(k[0] + str(v) for k, v in sorted(kw.items()))}_{sd}"; f = f'{W}/{e}_P_{tag}_{tg}.npy'
        if not os.path.exists(f):
            from threadpoolctl import threadpool_limits
            prior = [(q, sorted(set(rows(q)['yr'].tolist()))) for q in ERAS if q != e and rows(q)['D']['dates'][-1] < R['D']['dates'][0]]; own = sorted(set(R['yr'].tolist())); P = np.full(len(R['t']), np.nan, f4)
            with threadpool_limits(1):
                for y in own:
                    parts = prior + [(e, [k for k in own if k < y])]; parts = [(a, b) for a, b in parts if b]
                    if sum(len(b) for _, b in parts) < 2: continue                # at least two calendar years of history
                    if kind == 'ridge': ix, o = ridge_pred(e, [y], ridge_fit(parts, tg), tg)
                    elif kind == 'relu': ix, o = relu_pred(e, [y], relu_fit(parts, tg, sd, lo_adv, **kw), tg, sd, lo_adv)
                    else: m = gb_fit(parts, tg, lo_adv=lo_adv, state=state, seed=sd, **kw); ix, o = gb_pred(e, [y], m, tg, state, lo_adv, kw.get('ext', False))
                    P[ix] = o
            np.save(f, P.astype('float16'))
        out = out + np.load(f).astype(f4)
    return out / len(seeds)
def onvar(D):
    """variance of the overnight return over 60 sessions"""
    if '_onv' not in D: D['_onv'] = np.nan_to_num(roll(np.clip(np.log(np.asarray(D['o'], f4) / np.asarray(D['pc'], f4)), -.3, .3), 60, 'var', 20), nan=9e-4)
    return D['_onv']
def make_trades(D, p, tg, K_, level='base', a=1., b=0., lo=1e7, hi=1e15, keep=4, gate=None, w=None, risk=0., dyn=False, dip=0.):
    """p: predicted edge per row. Take a stock when p > a x round-trip cost + b; order by p - a x cost; only the best keep x K names of a day are listed. gate: bool per day s (known after the close of s)."""
    R = rows(D['era']); t, j = R['t'], R['j']; kind, h = TG[tg]; A = np.asarray(D['adv'])[t, j]; m = np.isfinite(p) & (A >= lo) & (A < hi) & (p > b)
    if gate is not None: m &= gate[t]
    ix = np.where(m)[0]; t, j, p = t[ix], j[ix], p[ix]; nt = 5e4 / K_; ka, kb = {'o': ('open', 'open'), 'n': ('close', 'open'), 'c': ('close', 'close')}[kind]; ca = X.costs(D, t, j, ka, nt, level); cb = ca if ka == kb else X.costs(D, t, j, kb, nt, level); s = p - a * (ca + cb) - (risk / 2 * onvar(D)[t, j] if risk else 0); m = s > b; t, j, s = t[m], j[m], s[m]
    o = np.lexsort((-s, t)); t, j, s = t[o], j[o], s[o]; r = np.arange(len(t)) - np.searchsorted(t, t); m = r < keep * K_; t, j, s = t[m], j[m], s[m]; T = len(D['dates']); px = np.asarray(D['o'] if kind == 'o' else D['p1550']); po = np.asarray(D['p1550'] if kind == 'c' else D['o']); ti = t + 1; to = ti + h; m = (to < T) & (ti <= D['lastidx'][j]); t, j, s, ti, to = [z[m] for z in (t, j, s, ti, to)]
    pi = px[ti, j].astype(float); out = po[to, j].astype(float)
    for _ in range(15):                                                           # no print that day: wait for the next one
        q = ~np.isfinite(out) & (to < np.minimum(D['lastidx'][j], T - 1))
        if not q.any(): break
        to = to + q; out[q] = po[to[q], j[q]]
    gone = ~np.isfinite(out); lc = np.asarray(D['c']); last = np.minimum(D['lastidx'][j], T - 1).astype(int); out[gone] = lc[last[gone], j[gone]] * (1 - D['haircut'][j[gone]]); te = np.minimum(to, last)
    x = pd.DataFrame(dict(t_in=ti, j=j, t_out=to, px_in=pi, px_out=out, score=s, ph_in=0 if kind == 'o' else 1, ph_out=1 if kind == 'c' else 0)); x['c_in'] = X.costs(D, ti, j, ka, nt, level); x['c_out'] = X.costs(D, te, j, kb, nt, level)
    if dip and kind == 'n':                                                       # opened more than `dip` below the purchase: wait for 10:00 (known at the open, sold at a later clock price)
        k = np.minimum(x.t_out.values, T - 1); z = np.asarray(D['p1000'])[k, x.j.values].astype(float); q = (x.px_out / x.px_in - 1 <= -dip).values & np.isfinite(z) & (x.t_out.values <= D['lastidx'][x.j.values]); x['px_out'] = np.where(q, z, x.px_out)
    if w: x['w'] = w
    if dyn: x['w'] = 1 / np.minimum(K_, x.groupby('t_in').j.transform('size'))              # fewer candidates than slots: bigger positions
    return x[np.isfinite(x.px_in) & np.isfinite(x.px_out)].reset_index(drop=True)
# ------------------------------------------------ the rule
GBM = [dict(lo_adv=1e7, state=True, seeds=(0, 1)), dict(lo_adv=2e7, state=True, seeds=(4, 5), ext=True, n_max=600000, iters=200, lr=.04), dict(lo_adv=5e7, state=True, seeds=(2,), ext=True)]; RLU = (0, 1, 2)
def edge(D, gbm=None, relu=RLU):
    """predicted overnight return (15:50 of s+1 -> open of s+2) minus the day's average stock: half = mean of the boosted-tree models (every model fitted in this search from the first good result on, none left out), half = mean of the random-ReLU ridges"""
    G = []; gbm = GBM if gbm is None else gbm
    for m in gbm: m = dict(m); G += [predict(D, 'N0', 'gb', m['lo_adv'], m['state'], (sd,), **{k: v for k, v in m.items() if k not in ('lo_adv', 'state', 'seeds')}) for sd in m['seeds']]
    L = ([np.nanmean(np.stack(G), axis=0)] if G else []) + ([predict(D, 'N0', 'relu', 2e7, False, relu, lam=.03)] if relu else []); return sum(L) / len(L)
def overnight(D, era=None, K_=1, a=1., b=0., lo=2e7, level='base', gbm=None, relu=RLU, **kw):
    """buy at 15:50 the K_ stocks whose predicted overnight edge exceeds a x round-trip cost + b by most, sell all at the next open. Needs recycle=True in X.run (the money of the morning sale buys again at 15:50).
    X.run('overnight', lambda D, e: overnight(D), 1, True)"""
    return make_trades(D, edge(D, gbm, relu), 'N0', K_, level, a, b, lo, **kw)
if __name__ == '__main__' and sys.argv[1] == 'build': build(sys.argv[2])
