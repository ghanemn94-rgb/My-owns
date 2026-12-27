"""The ALLOCATOR of the hybrid: which kind of trading gets how much of the one cash account.   import s_alloc as L; q = L.hybrid(D) -> result of account.run plus q['W'] (weights)      L.hybrid(D, 'calm')   L.hybrid(D, 'simple')
Sleeves (sleeves_for)   scalp = panic open (09:35-10:30) and rally afternoon (15:30-close); day = results gap-ups + machine learning, 09:35 to 15:50 (nothing is bought in the opening auction: its orders close before the last pre-market trade that the rule needs); swing = results gaps held up to 40 sessions; burst = the two-day version of swing; night = best predicted name, close to next open; momentum = five leaders; long = twelve large halal names.
universal (the one to run)   Cover's universal portfolio. Take all 210 ways to split the money between the sleeves in steps of 25%. On the first session of every month each split counts in proportion to (what $1 would have become with it so far) ^ eta, eta = 2; the weights are the average of all splits.
        No sleeve is ever switched off for good, none gets much more than the evidence of several years supports. The past = the paper return of every sleeve alone (at its real costs, its unused money lent to the night sleeve), of D up to yesterday and of the eras that ended before D. Rows without history are neutral.
calm    the same with the careful night sleeve (two names, only when more than half of the stocks stand above their 50-day average): less return, about half of the drawdown.
simple  a quarter each for day, swing, momentum and the careful night sleeve, never changed: the sceptic's suggestion after the search (the lead of the learned weights over fixed ones comes mostly from burst).
state   (not a final) growth-optimal weights per market state (SPY above / below its 200-day mean x its 20-day volatility below / above 15%), means shrunk by ten years of the average sleeve; changes monthly or when the state changes. Highest average month, but it puts half and more of the money on one name; no name limit.
Money   what no sleeve uses in the evening goes to the night sleeve (idle = 1), except the budget of the same-day sleeves, which must be settled the next morning (reserve = 1). Risk rule kept: at most 50% of the account in one name (cap). Volatility target, drawdown brake, daily loss rule, limit per sleeve: tested, not used (results/hybrid/alloc.csv); vt = .2 switches the first one on.
Other methods for comparison: equal, ivol, trail, growth.   Sleeves without trades in an era (no results calendar, no pre-market volume) get no weight and the others share the money.
python3 s_alloc.py final | trunc | missing        the three finals; no-look-ahead test; an era without calendar and without pre-market volume"""
import os, sys; HERE = os.path.dirname(os.path.abspath(__file__)); sys.path[:0] = [HERE, os.path.join(os.path.dirname(HERE), 'deep')]
import glob, hashlib, inspect, itertools, pickle, numpy as np, pandas as pd, panel as P, account as A; X = P.X; NONE = pd.DataFrame(columns=A.COLS); CACHE = f'{X.K.S}/work/hyb_alloc'; os.makedirs(CACHE, exist_ok=True)
KIND = ['scalp', 'day', 'swing', 'burst', 'night', 'momentum', 'long']; N0 = 2520; CAP = dict(state=1.); SIMPLE = ('day', 'swing', 'night', 'momentum')                                                             # N0 = ten years; CAP: default .5
# ------------------------------------------------ the sleeves
def sleeves_for(D, level='base', calm=False, train=None, only=KIND):
    """dict of trades. What an era cannot feed is empty (pv: is there pre-market volume in the scored window?). train: see s_day.day (only for an era older than the training panels)"""
    import s_day as G, s_swing as W, s_scalp as S, s_trend as T; cal = not W.nocal(D); z = D['dates'].searchsorted(pd.Timestamp(X.WIN.get(D['era'], ('1900-01-01',))[0])); pv = 'pre_v' in D and bool((np.nan_to_num(np.asarray(D['pre_v'][z::5])) > 0).any(axis=1).mean() > .5); k = dict(level=level, **({'train': train} if train else {}))
    day = lambda: (G.day(D, **k) if pv else G.day(D, vol=False, **k)) if cal else no_calendar(D, pv, level, train)
    F = dict(scalp=lambda: S.scalp(D, 'BC'), day=day, swing=lambda: W.swing(D), burst=lambda: W.burst(D) if cal and pv else NONE, night=lambda: W.night(D) if calm else W.night(D, K=1, breadth=None), momentum=lambda: T.momentum(D), long=lambda: T.longterm(D)); return {n: F[n]().copy() for n in only}
def no_calendar(D, vol, level='base', train=None):
    """day sleeve of an era without release dates: only the general machine-learning model trades (own news = gap or pre-market volume); no results rule, no specialist for results mornings"""
    import s_day as G; V = G.V; t0 = V.table; V.table = lambda D: pd.DataFrame(dict(ses=pd.Series(dtype=object), R=pd.Series(dtype=int), j=pd.Series(dtype=int)))
    try:
        k = dict(sub=G.own1 if vol else G.own0, tag='o3' if vol else 'o3nv', vol=vol); tr = [(q, sorted(set(G.rows(P.load(q))['yr'].tolist()))) for q in train] if train else None
        D['_edge', vol, str(train)] = (sum(G.predict(D, z=True, seeds=(0, 1), train=tr, **k, **c) for c in ({}, G.SM)) / 4 + G.predict_relu(D, lam=.1, train=train, **k) / 2).astype('float32'); return G.ml(D, vol=vol, level=level, train=train)
    finally: V.table = t0
def state(D):
    """market state at the close: 0 SPY above its 200-day mean and calm, 1 above and volatile, 2 below and calm, 3 below and volatile (20-day volatility above 15% a year); -1 unknown"""
    s = D['SPY'].astype(float).ffill(); m = s.rolling(200).mean(); v = s.pct_change().rolling(20).std() * 252 ** .5; return pd.Series(np.where(m.isna() | v.isna(), -1, 2 * (s < m) + (v > .15)), D['dates'])
def paper(D, tr, level='base', mult=1., idle=1.):
    """daily return of every sleeve alone at weight 1 from the first session of the panel (nan before its first trade), unused money lent to the night sleeve, and the state of the market at the close"""
    d = D['dates']; R = {}; nt = tr.get('night', NONE)
    for n in tr:
        if not len(tr[n]): R[n] = pd.Series(np.nan, d[1:]); continue
        two = idle > 0 and n != 'night' and len(nt) > 0; r = A.run(D, {n: tr[n], 'night': nt} if two else {n: tr[n]}, A.flat(D, [n, 'night'], [1., 0.]) if two else A.flat(D, [n], 1.), start=d[1], end=d[-1], level=level, mult=mult, idle=idle if two else 0.)['r']; r[r.index < d[int(tr[n].t_in.min())]] = np.nan; R[n] = r
    R = pd.DataFrame(R); R['_state'] = state(D).reindex(R.index).astype(float); return R
def past(D, level='base', mult=1., calm=False):
    """paper returns of the eras that ended before the first scored day of D; cached under a key made of the source files"""
    a = pd.Timestamp(X.WIN[D['era']][0]) if D['era'] in X.WIN else D['dates'][0]; L = []; sig = hashlib.md5(b''.join(open(f, 'rb').read() for f in sorted(glob.glob(f'{HERE}/s_*.py')) + [f'{HERE}/{k}.py' for k in ('account', 'sleeves', 'panel')])).hexdigest()[:8]
    for e in ('old', 'design', 'oos'):
        if e == D['era'] or pd.Timestamp(X.WIN[e][1]) >= a or (e in P.LOCKED and not os.path.exists(P.FROZEN)): continue
        f = f'{CACHE}/past_{e}_{level}_{mult}_{"calm" if calm else "base"}_{sig}.pkl'
        if not os.path.exists(f): Q = P.load(e); r = paper(Q, sleeves_for(Q, level, calm), level, mult); pickle.dump(r, open(f, 'wb')); [Q.pop(k) for k in [k for k in Q if not isinstance(k, str) or k[0] == '_']]
        L.append(pickle.load(open(f, 'rb')).loc[:X.WIN[e][1]])
    return L
def history(D, tr, level='base', mult=1., calm=False): L = past(D, level, mult, calm); r = paper(D, tr, level, mult); return pd.concat(L + [r[r.index > L[-1].index[-1]] if L else r])
# ------------------------------------------------ the weights
def mixes(n, st=4): return np.array([v for v in itertools.product(range(st + 1), repeat=n) if sum(v) == st]) / st
def simplex(v, u):
    """nearest point to v with 0 <= w <= u, sum = 1"""
    a, b = (v - u).min() - 1, v.max()
    for _ in range(60): m = (a + b) / 2; a, b = (m, b) if np.clip(v - m, 0, u).sum() > 1 else (a, m)
    return np.clip(v - (a + b) / 2, 0, u)
def best(mu, C, u):
    """weights >= 0 with sum 1 of the largest expected log growth mu'w - w'Cw / 2"""
    w = np.full(len(mu), 1. / len(mu)); st = 1. / np.linalg.eigvalsh(C)[-1]
    for _ in range(3000):
        z = simplex(w + st * (mu - C @ w), u)
        if np.abs(z - w).max() < 1e-7: break
        w = z
    return z
def moments(H, n0=N0):
    """shrunk daily moments: mean of a sleeve = (its sum + n0 x mean of all sleeves) / (its days + n0), covariances x .8"""
    n = H.notna().sum().values; m = H.mean().fillna(0).values; g = (m * n).sum() / max(n.sum(), 1); Z = H.fillna(0).values; Z = Z - Z.mean(0); C = Z.T @ Z / len(Z); v = np.diag(C).copy(); C = C * .8; np.fill_diagonal(C, np.maximum(np.where(n >= 250, v, np.maximum(v.max(), 4e-4)), 1e-5)); return (n * m + n0 * g) / (n + n0), C
def weights(D, R, method='universal', eta=2., steps=4, umax=1., n0=N0, L=252, lam=.5):
    """target share of every sleeve for every day of D. R = history(): paper returns up to any day; the row of day t uses R before t only. Changes on the first session of a month (state: also when the state of the market changed)"""
    d = D['dates']; names = [k for k in KIND if k in R and R[k].loc[d[0]:].notna().any()]; H = R[names]; sg = R['_state'].shift(1); mo = d.year * 12 + d.month; out = pd.DataFrame(0., d, KIND); n = len(names); eq = np.full(n, 1. / n); u = np.full(n, max(umax, 1. / n)); w = eq; last = None
    if method == 'universal': V = mixes(n, steps); V = V[V.max(1) <= max(umax, 1. / steps) + 1e-9]; z = H.values; ok = np.isfinite(z); z = np.where(ok, z, (np.where(ok, z, 0.).sum(1) / np.maximum(ok.sum(1), 1))[:, None]); lw = np.vstack([np.zeros(len(V)), np.cumsum(np.log1p(z @ V.T), 0)])
    for i, t in enumerate(d):
        s = sg.get(t, -1.) if method == 'state' else 0; key = mo[i], s
        if key != last:
            last = key; k = R.index.searchsorted(t); h = H.iloc[:k]; h = h[h.notna().any(axis=1)]
            if method == 'simple': w = np.isin(names, SIMPLE) / max(np.isin(names, SIMPLE).sum(), 1)
            elif method == 'equal' or (len(h) < 60 and method != 'universal'): w = eq
            elif method == 'universal': x = eta * lw[k]; x = np.exp(x - x.max()); w = (x / x.sum()) @ V
            elif method == 'ivol': v = h.std().values; v = np.where(h.notna().sum() >= 60, v, np.nanmax(v)); w = simplex((1 / v) / (1 / v).sum(), u)
            elif method == 'trail': q = h.iloc[-L:]; z = np.nan_to_num((q.mean() / q.std().clip(lower=1e-4)).values).clip(0); w = simplex((1 - lam) * eq + lam * (z / z.sum() if z.sum() > 0 else eq), u)
            else:
                mu, C = moments(h, n0)
                if method == 'state' and s >= 0: g = h[sg.reindex(h.index).values == s]; j = g.notna().sum().values; Z = g.fillna(0).values; C = (Z.T @ Z + n0 * C) / (len(g) + n0); mu = (j * g.mean().fillna(0).values + n0 * mu) / (j + n0)
                w = best(mu, C, u)
        out.iloc[i, [KIND.index(k) for k in names]] = w
    return out
# ------------------------------------------------ the hybrid
def vol_target(target, n=60, lo=.25):
    """overlay: target / realised volatility of the account over the last n sessions, in tenths, never above 1"""
    return lambda t, eq, c0: 1. if len(eq) < 21 else float(np.clip(np.round(target / max(np.diff(np.log(eq[-n - 1:])).std() * 252 ** .5, 1e-6), 1), lo, 1.))
def runner(overlay):
    """account.run lends idle money to the night sleeve without looking at the overlay; with an overlay m the share 1 - m has to stay in cash"""
    if overlay is None: return A.run
    a = 'idle * max(0., settled_ + uns_ - res[t - a] * m * E0 - bud)'; s = inspect.getsource(A.run)
    if a not in s: return A.run
    g = dict(A.__dict__); exec(s.replace(a, a[:-1] + ' - (1 - m) * E0)'), g); return g['run']
def hybrid(D, method='universal', level='base', mult=1., trades=None, R=None, W=None, cap=None, idle=1., reserve=1., vt=None, learn_mult=None, train=None, eta=2., **k):
    """method: universal, calm, state, growth, trail, ivol, equal. trades / R / W: pass them when they exist already (sleeves_for, history, weights). learn_mult: costs of the paper returns the weights are learned on (default = mult). k goes to account.run (start, end, drop, cash0, part ...)"""
    calm = method in ('calm', 'simple'); tr = trades or sleeves_for(D, level, calm, train); R = history(D, tr, level, mult if learn_mult is None else learn_mult, calm) if R is None and W is None else R; W = weights(D, R, 'universal' if method == 'calm' else method, eta=eta) if W is None else W; o = k.pop('overlay', None) or (vol_target(vt) if vt else None)
    q = runner(o)(D, {n: x for n, x in tr.items() if len(x)}, W, level=level, mult=mult, cap=cap or CAP.get(method, .5), idle=idle, reserve=reserve, overlay=o, **k); q['W'] = W.loc[q['r'].index]; q['R'] = R; q['trades'] = tr; return q
FINAL = ['universal', 'calm', 'simple']
def trunc(eras=('old', 'design'), names=1200):
    """no-look-ahead test of allocator + account: everything after a day is scrambled (prices, SPY, exits of open trades), later purchases are replaced by random ones; weights up to the next session and the equity curve up to that day must not move. The sleeves have their own tests"""
    g = np.random.default_rng(3)
    for e, days in dict(old=('2006-05-10', '2009-03-20', '2012-08-31'), design=('2015-06-30', '2018-10-10', '2020-03-18')).items():
        if e not in eras: continue
        D = P.load(e); tr = sleeves_for(D); R = history(D, tr); T = len(D['dates'])
        for day in days:
            c = int(D['dates'].searchsorted(pd.Timestamp(day))); C = {k: v for k, v in D.items() if not (isinstance(k, str) and k[0] == '_') and isinstance(k, str)}
            for k in ('c', 'o', 'p0935', 'pc'): z = np.array(D[k], 'f8'); z[c + 1:] *= np.exp(g.normal(0, .2, z[c + 1:].shape)); C[k] = z
            s = D['SPY'].astype(float).copy(); s.iloc[c + 1:] *= np.exp(np.cumsum(g.normal(0, .03, T - c - 1))); C['SPY'] = s; C['_vol'] = np.array(D['_vol']); C['_vol'][c + 1:] *= g.lognormal(0, .5, C['_vol'][c + 1:].shape); t2 = {}
            for n, x in tr.items(): x = x.copy(); f = x.t_out > c; x['px_out'] = np.where(f, x.px_out * np.exp(g.normal(0, .3, len(x))), x.px_out); f = x.t_in > c; x['px_in'] = np.where(f, x.px_in * np.exp(g.normal(0, .3, len(x))), x.px_in); x = x[~f | (g.random(len(x)) < .5)]; t2[n] = x
            pr = R[R.index < D['dates'][1]] if e == 'design' else R.iloc[:0]; pr = pr if len(pr) else R.iloc[:0]; r2 = paper(C, t2); R2 = pd.concat([pr, r2[r2.index > pr.index[-1]] if len(pr) else r2])
            for m in ('universal', 'state', 'growth'): a, b = weights(D, R, m), weights(C, R2, m); assert np.allclose(a.values[:c + 2], b.values[:c + 2], atol=1e-9), (e, day, m); q, z = hybrid(D, m, trades=tr, R=R), hybrid(C, m, trades=t2, R=R2); y = q['eq'].index[q['eq'].index <= D['dates'][c]]; assert np.allclose(q['eq'][y], z['eq'][y], rtol=1e-9), (e, day, m, 'equity'); print(e, day, m, 'weights and equity unchanged,', 'later weights differ by', round(float(np.abs(a.values[c + 40:] - b.values[c + 40:]).max()), 3), flush=True)
def missing():
    """design era under another name, without results calendar and / or without pre-market volume; the finished models are read through links"""
    import s_day as G, sleeves as Z; D = P.load('design'); w = f'{CACHE}/fake'; os.makedirs(w, exist_ok=True); G0, M0 = G.W, Z.M.W
    for q in (G0, M0): [os.path.lexists(f'{w}/{b}') or os.symlink(f, f'{w}/{b}') for f in glob.glob(f'{q}/*') if os.path.isfile(f) for b in [os.path.basename(f).replace('design_', 'fake_')]]
    G.W = Z.M.W = w; X.WIN['fake'] = X.WIN['design']
    for t, drop in (('no pre-market volume', ['pre_v']), ('no calendar', ['ann']), ('neither', ['pre_v', 'ann'])):
        C = {k: v for k, v in D.items() if isinstance(k, str) and k[0] != '_' and k not in drop}; C['era'] = 'fake'; C['ann'] = C.get('ann')
        if 'pre_v' in drop: C['pre_v'] = np.full(np.asarray(D['c']).shape, np.nan, 'f4')
        P._C['fake'] = X._C['fake', False] = C; Z.M._R.pop('fake', None); G._R.pop('fake', None); q = hybrid(C); A.show(t, q); print({n: len(x) for n, x in q['trades'].items()}, q['W'].mean().round(2).to_dict(), flush=True)
    G.W, Z.M.W = G0, M0
if __name__ == '__main__' and sys.argv[1] == 'final':
    for m in FINAL:
        for e in ('old', 'design'): D = P.load(e); q = hybrid(D, m); A.show(f'{e} {m}', q); print('   weights', q['W'].mean().round(2).to_dict(), 'invested', q['ex'].mean().round(2).to_dict(), flush=True)
if __name__ == '__main__' and sys.argv[1] == 'trunc': trunc()
if __name__ == '__main__' and sys.argv[1] == 'missing': missing()
