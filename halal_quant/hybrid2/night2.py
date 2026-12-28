"""THE OVERNIGHT STYLE of the second hybrid.   import lab as B, night2 as N;  D = N.ready(era);  tr = N.night(D, K=3)            careful version  N.night(D, careful=True)      -> trades in account.COLS
Every evening at 15:30 up to K names are chosen, bought at 15:50 with a market order and sold in the next opening print (opening auction for names above $100M a day). w = share of the sleeve's budget; run the account with cap <= .5 per name (lab.alone / lab.score do).
prediction   overnight return 15:50 -> next open minus the average stock of that night, clipped at 10%. Mean of two kinds of models, each with 3 seeds:  trees (small boosted trees, percentiles + levels)  and  waves (1,500 random hinge functions of the same features, ridge on yearly sums).
             A calendar year is predicted by models of every earlier panel (YEARS) plus the era's own earlier years; the panel 'nineties' is used for no other era (its spreads and ticks were different: it made the later eras worse). For nineties itself: models of 2003-2020 ('transfer', default) or of its own past (view='own').
features     the 58 columns of two_ml as they stand at 15:30, plus 33 new ones: the target's own history (last night, means over 5..252 nights, hit rate, same weekday), clock pieces of today (12:00-15:30, distance to today's high ..), absolute volatility, price and dollar volume; state of the market per day.
choice       predicted edge > A = 1.25 x round-trip cost at $25,000 (auction costs of execution.py), dollar volume >= $20M, strict halal screen of the evening before, no night with scheduled results, no company that has already left the market
market       only when the average stock has moved by more than X = -0.25 of a normal day's move since its open (09:30 -> 15:30). After a falling day the chosen names made about nothing after costs in all three eras (-2 / +8 / -8 bp a trade against +143 / +29 / +16): the filter lowers the month a little in nineties and old, and lowers drawdown and raises the month at double cost in old and design. careful=True: only when the average stock stands above its open, and at most a third of the budget in one name
size         in proportion to edge minus cost, K = 3
Average month %, alone in the $50,000 account, strict screen, costs of execution.py (costs x 2), nineties / old / design:   v1 one name 1.7 (1.1) / 2.2 (0.5) / 0.9 (-0.1);   K=3 8.0 (6.5) / 3.5 (2.1) / 2.5 (1.8), drawdown -11 / -16 / -18;   careful 6.2 (5.2) / 2.7 (1.7) / 1.9 (1.4), drawdown -9 / -11 / -14
             design without 2020 is about 1.4 a month; nineties lives on 1999-2000 and its default models learned from later years
Tried without a gain in all eras (rows in results/hybrid2/night2.csv): short volume as feature or veto, target not net of the market or divided by risk, weights by age, by dollar volume or by risk, nineties as training data, linear models, trailing calibration, limit per name or per industry, sizing by risk, weekday / month-end / SPY filters, buying in the closing auction, selling at 09:35, holding through the day, nights with results
python3 night2.py fit ERA [own]   tables and predictions, cached in work/hyb2/night2/t (old and design are needed first; about 25 minutes per era with one thread; oos needs old + design, fresh needs old + design + oos)
python3 night2.py table ERA   final tables (by number of names, by year, without the best five)      trunc | dry   tests: nothing after 15:30 is used; the run path of a later era on a renamed copy of design
mirror      night(B.mirror(era)) works after the lock is open: tables under the name mirror_<era>, no halal mask, models of the same earlier halal years plus the mirror's own past"""
import os, sys, pickle, json, time; os.environ.setdefault('OMP_NUM_THREADS', '1'); HERE = os.path.dirname(os.path.abspath(__file__)); sys.path[:0] = [HERE]
import numpy as np, pandas as pd, numba as nb, warnings, lab as B, execution as E, screen as Q; warnings.filterwarnings('ignore'); A, P, X, M, V = B.A, B.P, B.X, E.M, E.V; W = f'{B.OUT}/night2/t'; os.makedirs(W, exist_ok=True); f4 = 'f4'
YEARS = dict(old=(2003, 2013), design=(2013, 2020), oos=(2021, 2099), fresh=(2023, 2099)); PRIOR = dict(old=(), design=('old',), oos=('old', 'design'), fresh=('old', 'design', 'oos'), nineties=('old', 'design')); SEEDS = (0, 1, 2); LO, CLIP = 2e7, .1; A_, X_, XC, WC = 1.25, -.25, 0., 1 / 3
TREE = dict(max_iter=200, learning_rate=.04, max_leaf_nodes=15, min_samples_leaf=1000, l2_regularization=10., max_features=.3, early_stopping=False, max_bins=128); N_MAX, WAVES, LAM = 600000, 1500, .1; _T = {}
def ready(era): return B.load(era)
def lag(x, n=1): o = np.full_like(x, np.nan); o[n:] = x[:-n]; return o
def roll(x, n, how='mean', mp=None): return getattr(pd.DataFrame(x).rolling(n, min_periods=mp or max(2, int(n * .6))), how)().values.astype(f4)
def whole(D):
    """the panel with the screen of the first version: percentiles and market averages are always taken over the same names, whatever screen the caller has put on D"""
    e = D['era']
    if e not in P.DIR: return D
    q = P.load(e, raw=True); el, d = np.array(q['elig']), D['dates']
    for n, day in P.BAD.get(e, {}).items(): el[d >= day, np.asarray(D['meta'].ticker == n)] = False
    return {**{k: v for k, v in D.items() if isinstance(k, str) and k[0] != '_'}, 'elig': el}
# ------------------------------------------------ features at 15:30 of day x = t + 1 for row (t, j)
def feats(D, t, j):
    """F {name: value per row}, G [day, 19] state of the market; row t of G = decision day t + 1"""
    c = lambda k: np.asarray(D[k], f4); T, N = np.asarray(D['c']).shape; dt = D['dates']; tx = t + 1; F, G = {}, {}; o, cl, h, l, v, pc, p30, p50, p12, p10, p35, raw, adv, p103 = [c(k) for k in 'o c h l v pc p1530 p1550 p1200 p1000 p0935 raw_c adv p1030'.split()]; p50 = c('fill1550') if 'fill1550' in D else p50
    sd = np.clip(pd.DataFrame(np.log(np.asarray(D['c']) / np.asarray(D['pc']))).rolling(20, min_periods=10).std().values, 0, 1).astype(f4); el = np.asarray(D['elig']) & (np.nan_to_num(adv) >= 1e7); Y = np.clip(o / lag(p50) - 1, -.25, .25)      # Y[d] = 15:50 of d-1 -> open of d
    for n in (1, 5, 10, 21, 63, 126, 252): F[f'y{n}'] = (Y if n == 1 else roll(Y, n, mp=max(2, n // 3)))[tx, j]
    F['yewm'] = pd.DataFrame(Y).ewm(halflife=10, min_periods=10).mean().values.astype(f4)[tx, j]; F['ysd63'] = roll(Y, 63, 'std', 20)[tx, j]; F['yt126'] = (roll(Y, 126, mp=40) / roll(Y, 126, 'std', 40))[tx, j]; F['yhit63'] = roll(np.where(np.isfinite(Y), Y > 0, np.nan).astype(f4), 63, mp=20)[tx, j]; F['yweek'] = np.nanmean(np.stack([lag(Y, k)[tx, j] for k in (4, 9, 14, 19)]), 0).astype(f4)
    m = pd.DataFrame(Y); wd = np.array(dt.dayofweek); Z = np.full((T, N), np.nan, f4); z = Z.copy(); nx = np.r_[wd[1:], 0]; last = {}                             # mean of the last 26 nights that ended on the weekday on which tonight ends
    for d in range(5): q = np.where(wd == d)[0]; Z[q] = m.iloc[q].rolling(26, min_periods=8).mean().values
    for x in range(T):
        k = last.get(nx[x]); z[x] = Z[k] if k is not None else np.nan; last[wd[x]] = x
    F['ywd26'] = z[tx, j]; del Z, z, m; a = lambda p, q: np.clip(p / q - 1, -.5, .5)[tx, j].astype(f4)
    for n, p, q in (('r12_1530', p30, p12), ('r1030_12', p12, p103), ('r1000_1030', p103, p10), ('r935', p35, o), ('gap', o, pc), ('sofar', p30, pc), ('intra', p30, o)): F[n] = a(p, q)
    F['fromhi'] = a(p30, np.fmax.reduce([o, p35, p10, p103, p12, p30])); F['fromlo'] = a(p30, np.fmin.reduce([o, p35, p10, p103, p12, p30])); F['pre'] = np.clip(np.nan_to_num(c('pre_c') / pc - 1), -.5, .5)[tx, j]; F['prev'] = np.log1p(np.nan_to_num(c('pre_v')) / np.maximum(roll(v, 20), 1)[np.r_[0, np.arange(T - 1)]])[tx, j].astype(f4); F['post0'] = np.clip(np.nan_to_num(c('post_c') / cl - 1), -.5, .5)[t, j]
    F['lvol'] = np.log(sd[t, j]); F['lpx'] = np.log(raw[t, j]); F['ladv'] = np.log(adv[t, j]); F['rv'] = np.log(v[t, j] / np.maximum(roll(v, 60, mp=20)[t, j], 1)); F['zsofar'] = (F['sofar'] / np.exp(F['lvol'])).astype(f4); iy = np.log(cl / o); F['id21'] = roll(iy, 21)[t, j]; F['id126'] = roll(iy, 126, mp=40)[t, j]; rg = (h - l) / cl; F['rng5'] = (roll(rg, 5)[t, j] / roll(rg, 60, mp=20)[t, j]).astype(f4)
    ok = np.vstack([np.zeros((1, N), bool), el[:-1]]); dm = lambda q: np.nanmean(np.where(ok, np.clip(q, -.25, .25), np.nan), 1); s1 = lag(sd); o21 = roll(Y, 21); S = lambda q: pd.Series(np.nan_to_num(q)); my = S(dm(Y)); hv, lv, wm, md = np.full((4, T), np.nan)
    for d in range(T):
        if ok[d].sum() <= 50: md[d] = np.nanmedian(s1[d][ok[d]]) if ok[d].any() else np.nan; continue
        q = s1[d]; r = np.where(ok[d], q, np.nan); hv[d] = np.nanmean(Y[d][ok[d] & (q >= np.nanquantile(r, .8))]); lv[d] = np.nanmean(Y[d][ok[d] & (q <= np.nanquantile(r, .5))]); md[d] = np.nanmedian(r)
        if d > 30: u = o21[d - 1]; wm[d] = np.nanmean(Y[d][ok[d] & (u >= np.nanquantile(np.where(ok[d], u, np.nan), .8))]) - my[d]
    vp, wm = S(hv - lv), S(wm); sp = pd.Series(np.asarray(D['SPY'], float)).ffill(); mr = pd.Series(dm(cl / pc - 1)); nxt = np.r_[dt[1:].values, (dt[-1:] + pd.offsets.BDay(1)).values].astype('datetime64[D]'); mo = np.array(dt.month)
    G = pd.DataFrame(dict(my1=my, my5=my.rolling(5).mean(), my21=my.rolling(21).mean(), my63=my.rolling(63).mean(), vp21=vp.rolling(21).mean(), vp63=vp.rolling(63).mean(), wm21=wm.rolling(21).mean(), wm63=wm.rolling(63).mean(), mgap=dm(o / pc - 1), mintra=dm(p30 / o - 1), m12=dm(p30 / p12 - 1), sp5=(sp / sp.shift(5) - 1).shift(1), sp21=(sp / sp.shift(21) - 1).shift(1), mvol=np.log(mr.rolling(20).std().shift(1) + 1e-4), xvol=np.log(md), gapd=(nxt - dt.values.astype('datetime64[D]')).astype(int), wd=wd, eom=(pd.DatetimeIndex(nxt).month != mo).astype(int), dom=pd.Series(1, index=range(T)).groupby(np.array(dt.year) * 100 + mo).cumsum().values))
    return F, G.shift(-1).values.astype(f4)
@nb.njit(cache=True)
def _rk(v, st, out):
    for k in range(len(st) - 1):
        a, b = st[k], st[k + 1]; x = v[a:b]; ix = np.nonzero(np.isfinite(x))[0]; n = len(ix); out[a:b] = 255
        if n < 20: continue
        o = ix[np.argsort(x[ix])]; r = 0
        while r < n:
            s = r
            while s + 1 < n and x[o[s + 1]] == x[o[r]]: s += 1
            if s - r + 1 < n:
                for q in range(r, s + 1): out[a + o[q]] = np.uint8(min(254, int(((r + s) / 2 + .5) / n * 255)))     # ties share their middle rank; a column that is the same for everybody (a missing source) counts as missing
            r = s + 1
def build(D, w=None):
    """table of an era: one row per stock-day of two_ml.rows with dollar volume >= $10M"""
    w = w or W; e = D['era']; D = whole(D); R = M.rows(e, D); D = {**D, 'era': e}; t, j = R['t'], R['j']; adv = np.asarray(D['adv'], f4); T = len(D['dates']); k = (adv[t, j] >= 1e7) & (t + 2 < T + 1); ix = np.where(k)[0]; t, j = t[ix], j[ix]; x30, S30 = E.features30(D, M.W); x2 = np.load(f'{M.W}/{e}_X2.npy', mmap_mode='r'); Z = np.empty((len(ix), 91), 'uint8')
    for c in range(52): Z[:, c] = np.asarray(x30[c])[ix]
    for c in range(6): Z[:, 52 + c] = np.asarray(x2[c])[ix]
    F, G = feats(D, t, j); s = adv[t, j] >= LO; i = np.where(s)[0]; st = np.searchsorted(t[i], np.arange(T + 1)); b = np.empty(len(i), 'uint8'); Z[:, 58:] = 255; L = np.stack([np.asarray(F[q], f4) for q in F], 1)
    for c in range(L.shape[1]): _rk(L[i, c].astype('f8'), st, b); Z[i, 58 + c] = b
    ent = np.asarray(D['fill1550'] if 'fill1550' in D else D['p1550'], f4); y = np.clip(M.fwd({**D, 'p1550': ent}, 'N0')[t, j], -1, 5).astype(f4); yy = D['dates'].year.values; vol = np.nan_to_num(np.exp(F['lvol']), nan=.03)
    np.savez(f'{w}/{e}_q.npz', t=t.astype('i4'), j=j.astype('i4'), y=y, adv=adv[t, j], yr=yy[np.minimum(t + 1, T - 1)].astype('i2'), yout=np.where(t + 2 < T, yy[np.minimum(t + 2, T - 1)], 9999).astype('i2'), vol=vol); np.save(f'{w}/{e}_F.npy', L); np.save(f'{w}/{e}_G.npy', np.hstack([S30[:, :9], G]).astype(f4)); np.save(f'{w}/{e}_Z.npy', Z)
def table(e, D=None):
    if e not in _T:
        if not os.path.exists(f'{W}/{e}_Z.npy'): build(D if D is not None else B.load(e))
        q = dict(np.load(f'{W}/{e}_q.npz')); q.update(Z=np.load(f'{W}/{e}_Z.npy', mmap_mode='r'), F=np.load(f'{W}/{e}_F.npy', mmap_mode='r'), G=np.load(f'{W}/{e}_G.npy')); y = np.clip(q['y'], -CLIP, CLIP).astype('f8'); ok = np.isfinite(y) & (q['adv'] >= LO); t = q['t']; n = int(t.max()) + 1; q['rel'] = np.where(ok, y - (np.bincount(t[ok], y[ok], n) / np.maximum(np.bincount(t[ok], minlength=n), 1))[t], np.nan).astype(f4); _T[e] = q
    return _T[e]
# ------------------------------------------------ models
def tree_x(q, ix): z = q['Z'][ix][:, :58].astype(f4); z[z == 255] = np.nan; return np.hstack([z, q['F'][ix], q['G'][q['t'][ix]]])
MU = np.array([0, 0, 0, 0, .01, .03, .5, 0, 0] + [0] * 13 + [-4.7, -3.8, 1.4, 2, .05, 11], f4); SC = np.array([.01, .02, .04, .1, .01, .03, .25, .05, .01, .01, .004, .002, .001, .002, .001, .002, .001, .01, .01, .005, .03, .05, .5, .4, 1., 1.4, .22, 6], f4)
def wave_x(q, ix, seed, m=None):
    m = m or WAVES; z = q['Z'][ix]; h = z == 255; z = (z.astype(f4) / 254 - .5) * 3.46; z[h] = 0; L = np.nan_to_num((q['F'][ix][:, 25:28] - np.array([-3.7, 3.3, 18.2], f4)) / np.array([.5, .8, 1.1], f4)); z = np.hstack([z, L, np.nan_to_num(np.clip((q['G'][q['t'][ix]] - MU) / SC, -3, 3))]).astype(f4); d = z.shape[1]; g = np.random.default_rng(seed); U = (g.normal(size=(d, m)) * (g.random((d, m)) < 9. / d) / 3).astype(f4); c = (g.random(m) * 2 - 1).astype(f4); return np.hstack([z, np.maximum(z @ U + c, 0) - .4, np.ones((len(z), 1), f4)])
def sums(e, seed):
    """X'X, X'y and count per calendar year (outcomes that end in the next year are left out)"""
    f = f'{W}/{e}_g{seed}.pkl'
    if not os.path.exists(f):
        q = table(e); O = {}
        for y in np.unique(q['yr']):
            ix = np.where((q['yr'] == y) & (q['yout'] <= y) & np.isfinite(q['rel']))[0]; G = b = 0.
            if not len(ix): continue
            for k in np.array_split(ix, max(1, len(ix) // 40000)): x = wave_x(q, k, seed); G = G + (x.T @ x).astype('f8'); b = b + (x.T @ q['rel'][k]).astype('f8')
            O[int(y)] = (G.astype(f4), b, len(ix))
        pickle.dump(O, open(f, 'wb'))
    return pickle.load(open(f, 'rb'))
def wave_fit(parts, seed, C):
    G = b = 0.; n = 0
    for e, ys in parts:
        for y in ys:
            if y in C[e]: G = G + C[e][y][0].astype('f8'); b = b + C[e][y][1]; n += C[e][y][2]
    return np.linalg.solve(G + LAM * n * np.eye(len(b)), b).astype(f4)
def tree_fit(parts, seed):
    from sklearn.ensemble import HistGradientBoostingRegressor as H
    g = np.random.default_rng(seed); L = []
    for e, ys in parts: q = table(e); L.append((e, np.isfinite(q['rel']) & np.isin(q['yr'], ys) & (q['yout'] <= max(ys))))
    f = min(1., N_MAX / sum(o.sum() for _, o in L)); x, y = [], []
    for e, o in L: q = table(e); k = g.random(int(q['t'].max()) + 1) < f; ix = np.where(o & k[q['t']])[0]; x.append(tree_x(q, ix)); y.append(q['rel'][ix])                 # whole days are drawn
    return H(random_state=seed, **TREE).fit(np.vstack(x), np.concatenate(y))
def plan(e, view='all', D=None):
    """[(years to predict, [(panel, years to learn from)])]: only years before the predicted one, except the transfer view of nineties"""
    z = e.split('_')[-1]; own = sorted(set(table(e, D)['yr'].tolist())); y0 = YEARS.get(z, (0,))[0]; own = [y for y in own if y >= y0]; a, b = [pd.Timestamp(k).year for k in X.WIN[e]]
    def yrs(q): lo, hi = YEARS[q]; hi = min(hi, own[0] - 1 if q != 'old' and z != 'nineties' else hi); return [y for y in sorted(set(table(q)['yr'].tolist())) if lo <= y <= hi]
    pr = [] if view == 'own' else [(q, yrs(q)) for q in PRIOR.get(z, PRIOR['oos'])]
    if z == 'nineties' and view != 'own': return [(own, pr)]
    L = [([y], pr + ([(e, [k for k in own if k < y])] if own[0] < y else [])) for y in own if a <= y <= b and (pr or own[0] < y)]; assert all(max(k) < y[0] for y, z in L for _, k in z); return L
def predict(D, view='all', kinds=('tree', 'wave'), seeds=SEEDS, show=False):
    """prediction per row of table(era), mean of the kinds; cached per kind and seed"""
    e = D['era']; q = table(e, D); o = {k: 0. for k in kinds}; t0 = time.time()
    for k in kinds:
        for s in seeds:
            f = f"{W}/{e}_P_{k}{s}{'' if view != 'own' else '_own'}.npy"
            if not os.path.exists(f):
                p = np.full(len(q['t']), np.nan, f4); L = plan(e, view, D); C = {n: sums(n, s) for n in {n for _, z in L for n, _ in z}} if k == 'wave' else None
                for ys, z in L:
                    m = wave_fit(z, s, C) if k == 'wave' else tree_fit(z, s); ix = np.where(np.isin(q['yr'], ys) & (q['adv'] >= LO))[0]
                    for i in np.array_split(ix, max(1, len(ix) // 40000)): p[i] = wave_x(q, i, s) @ m if k == 'wave' else m.predict(tree_x(q, i))
                    if show: print(e, k, s, ys, 'learned from', {n: (min(y), max(y)) for n, y in z}, round(time.time() - t0), 's', flush=True)
                np.save(f, p)
            o[k] = o[k] + np.load(f) / len(seeds)
    return sum(o.values()) / len(kinds)
# ------------------------------------------------ the rule
def mood(e): """[day] row t: move of the average stock from its open to 15:30 of day t + 1 over a normal day's move"""; G = table(e)['G']; return G[:, 18] / np.exp(G[:, 22])
def cost(D, t, j, usd=2.5e4):
    """round trip: 15:50 market order + opening auction (>= $100M a day) or opening market order"""
    a, b, c = (X.costs(D, t, j, k, usd) for k in ('close', 'open', 'limit')); hs = b - a; return a + np.where(np.asarray(D['adv'])[t, j] >= E.ADV_OPEN, b - hs * (2 - E.AUC['moo']), b)
def night(D, K=3, careful=False, a=A_, x=None, b=0., lo=LO, power=1., wmax=None, skip=True, veto=None, screen=True, view='all', p=None, usd=2.5e4):
    """a = margin on the cost, x = lowest market move since the open, b = extra edge wanted, power = tilt to the best net edge, wmax = most a single name may take of the sleeve's budget, screen = the strict halal mask on top of whatever D carries, p = predictions per row of table(era)"""
    e = D['era']; x = (XC if careful else X_) if x is None else x; wmax = (WC if careful else 1.) if wmax is None else wmax; q = table(e, D); p = predict(D, view) if p is None else p; t, j = q['t'], q['j']; T = len(D['dates']); L = V.last(D); ok = np.isfinite(p) & (p > 0) & (q['adv'] >= lo) & (t + 2 < T) & (t + 1 <= L[j]) & np.asarray(D['elig'])[t, j]
    if x is not None and x > -9: ok &= mood(e)[t] > x
    if screen and e in P.DIR: ok &= np.asarray(Q.mask(e)[:T])[t, j]
    if veto is not None: ok &= ~veto[t, j]
    ix = np.where(ok)[0]; t, j = t[ix], j[ix]; s = p[ix].astype(float) - a * cost(D, t, j, usd); k = s > b; t, j, s = t[k], j[k], s[k]
    if skip and D.get('ann') and os.path.exists(D['ann']): v = V.table(D); v = v[v.ses != 'in']; k = ~np.isin((t + 2) * 10**6 + j, v.R.values * 10**6 + v.j.values); t, j, s = t[k], j[k], s[k]
    o = np.lexsort((-s, t)); t, j, s = t[o], j[o], s[o]; k = np.arange(len(t)) - np.searchsorted(t, t) < K; t, j, s = t[k] + 1, j[k], s[k]; o = np.asarray(D['o']); pi = np.asarray(D['fill1550'] if 'fill1550' in D else D['p1550'])[t, j].astype(float); po, to = V.exitpx(D, t + 1, j, 'o'); r = o[np.minimum(to, T - 1), j].astype(float); po = np.where(np.isfinite(r) & (to <= L[j]), r, po)
    y = pd.DataFrame(dict(t_in=t, s_in=6, j=j, t_out=to, s_out=0, px_in=pi, px_out=po, k_in='close', k_out='open', score=s)); g = np.maximum(y.score, 1e-6) ** power; y['w'] = np.minimum(g / g.groupby(y.t_in).transform('sum'), wmax); return E.auction(D, y[np.isfinite(y.px_in) & np.isfinite(y.px_out)][A.COLS].reset_index(drop=True), 'night')
if __name__ == '__main__' and sys.argv[1] == 'fit': D = ready(sys.argv[2]); predict(D, sys.argv[3] if len(sys.argv) > 3 else 'all', show=True)
def without5(D, tr, **k): r = B.alone(D, tr, **k)['tr']; return B.alone(D, tr, drop=r.groupby('j').pnl.sum().nlargest(5).index, **k)['s']['month'] if len(r) else np.nan
def report(era, log='night2'):
    """v1 and v2 on one footing: same strict screen, same costs, $50,000, at most half of the account per name"""
    D = ready(era); v = Q.v1(era); L = [('v1 night (K 1, as frozen)', v['night']), ('v1 careful (K 2)', v['calm'])] + [(f'night2 K={k}', night(D, K=k)) for k in (1, 2, 3, 4, 5)] + [('night2 careful', night(D, careful=True)), ('night2 K=3, at most 1/3 a name', night(D, K=3, wmax=1 / 3)), ('night2 without the market filter', night(D, x=-99))] + ([('night2 K=3, models of its own past', night(D, view='own'))] if era == 'nineties' and os.path.exists(f'{W}/nineties_P_wave0_own.npy') else [])
    for n, t in L:
        r = B.score(f'FINAL {n}', lambda D: t, eras=(era,), log=log); q = B.alone(D, t); z = q['tr']; y = D['dates'].year.values[z.t_in]; g = (1 + q['r']).groupby([q['r'].index.year, q['r'].index.month]).prod() - 1; q2 = B.alone(D, t, mult=2.); g2 = (1 + q2['r']).groupby([q2['r'].index.year, q2['r'].index.month]).prod() - 1
        print('     without its best five', without5(D, t), '| net bp a trade', round(z.net.mean() * 1e4, 1), '| nights in the market', round(z.t_in.nunique() / len(q['r']), 2), '| average month by year', {int(k): round(100 * x.mean(), 1) for k, x in g.groupby(level=0)}, '| at double cost', {int(k): round(100 * x.mean(), 1) for k, x in g2.groupby(level=0)}, '| trades', pd.Series(y).value_counts().sort_index().to_dict(), flush=True)
def trunc(n=1000, cut=880, names=1500):
    """first n days of the old panel; everything after 15:30 of day `cut` is scrambled (15:50 price, close, high, low, volume, dollar volume, screen of that day, all later days): features, predictions and choices up to and including that evening must not move"""
    import shutil; global W; D = P.load('old'); jx = np.sort(np.argsort(-np.nan_to_num(np.asarray(D['adv'][:n])).sum(0))[:names]); g = np.random.default_rng(3); keep = W, E.W30, M.W, M.ERAS; M.ERAS = []; root = f'{B.OUT}/night2/trunc'; shutil.rmtree(root, ignore_errors=True); out = []
    for era in ('ta', 'tb'):
        C = {}
        for k, v in D.items():
            if not isinstance(k, str) or k[0] == '_': continue
            a = v.iloc[jx].reset_index(drop=True) if k == 'meta' else np.array(v[:n][:, jx]) if getattr(v, 'ndim', 0) == 2 else np.asarray(v)[jx] if k in ('lastidx', 'haircut') else v.iloc[:n].copy() if k in ('SPY', 'SPUS', 'QQQ') else v[:n] if k == 'dates' else v
            if era == 'tb' and getattr(a, 'ndim', 0) == 2 and k != 'meta': s = cut + 1 if k in 'o pc pre_c pre_v p0935 p1000 p1030 p1200 p1530'.split() else cut; z = a[s:]; a[s:] = g.permuted(z, axis=1) if z.dtype == bool else z * np.exp(g.normal(0, .2, z.shape))
            if era == 'tb' and k in ('SPY', 'QQQ'): a.iloc[cut:] *= 1.3
            C[k] = a
        C['era'] = era; P._C[era] = C; X.WIN[era] = ('2005-01-01', '2006-12-31'); W = f'{root}/{era}/t'; E.W30 = f'{root}/{era}/x'; M.W = f'{root}/{era}/m'; [os.makedirs(q) for q in (W, E.W30, M.W)]; q = table(era, C); p = predict(C, 'own', seeds=(0,)); m = q['t'] < cut; y = night(C, view='own', p=p, x=-.25, a=.5); out.append((q['Z'][m], np.nan_to_num(q['F'][m]), np.nan_to_num(q['G'][:cut]), q['t'][m], q['j'][m], p[m], y[y.t_in <= cut]))
    W, E.W30, M.W, M.ERAS = keep; shutil.rmtree(root); a, b = out; k = np.isfinite(a[5])
    for i, w in enumerate(('percentiles', 'levels', 'market state', 'days', 'names')): assert np.array_equal(a[i], b[i]), w
    df = float(np.nanmax(np.abs(a[5] - b[5]))); assert np.array_equal(k, np.isfinite(b[5])) and df < 1e-7, f'predictions {df}'      # rounding only: the matrix products run in blocks of another length
    y, z = [u[6].reset_index(drop=True) for u in (a, b)]; assert len(y) == len(z) > 0 and all(y[c].equals(z[c]) for c in ('t_in', 's_in', 'j', 'k_in')) and np.allclose(y[['score', 'w']], z[['score', 'w']], atol=1e-5), 'choices'; e = y.t_out <= cut; assert np.allclose(y[e][['px_in', 'px_out', 't_out']], z[e][['px_in', 'px_out', 't_out']]), 'fills'
    print('truncation test passed: rows', len(a[3]), 'predicted', int(k.sum()), 'on the last evening', int(k[a[3] == cut - 1].sum()), 'largest difference', df, 'trades', len(y), 'on the last evening', int((y.t_in == cut).sum()))
if __name__ == '__main__' and sys.argv[1] == 'table': report(sys.argv[2])
if __name__ == '__main__' and sys.argv[1] == 'trunc': trunc()
def dry():
    """run path of a later era without a locked price: the design panel under a new name, own years from 2019 on. It learns from old and design up to 2018 plus its own past and must give the predictions and trades of design for 2019-2020"""
    import shutil; global W; D = ready('design'); root = f'{B.OUT}/night2/dry'; shutil.rmtree(root, ignore_errors=True); os.makedirs(f'{root}/m'); os.makedirs(f'{root}/x'); keep = E.W30, M.W; E.W30, M.W = f'{root}/x', f'{root}/m'; C = {k: v for k, v in D.items() if isinstance(k, str) and k[0] != '_'}; C['era'] = 'dry'; P._C['dry'] = C; X.WIN['dry'] = ('2019-01-01', '2020-12-31'); YEARS['dry'] = (2019, 2099)
    try: b = {k: predict(C, kinds=(k,), seeds=(0,), show=True) for k in ('wave', 'tree')}; y = night(C, p=b['wave'], screen=False)
    finally: E.W30, M.W = keep; shutil.rmtree(root); [os.remove(f'{W}/{k}') for k in os.listdir(W) if k.startswith('dry_')]
    q = table('design')
    for k in b:
        a = predict(D, kinds=(k,), seeds=(0,)); m = np.isfinite(b[k]); assert np.array_equal(m, np.isfinite(a) & (q['yr'] >= 2019)); print(k, 'rows', int(m.sum()), {n: (round(float(np.corrcoef(a[m & (q['yr'] == n)], b[k][m & (q['yr'] == n)])[0, 1]), 6), float(np.abs(a - b[k])[m & (q['yr'] == n)].max())) for n in (2019, 2020)}, 'correlation and largest difference')
        if k == 'wave': z = night(D, p=np.where(q['yr'] >= 2019, a, np.nan), screen=False); print('trades', len(y), 'of design', len(z), 'in common', len(y.merge(z, on=['t_in', 'j'])))
if __name__ == '__main__' and sys.argv[1] == 'dry': dry()
