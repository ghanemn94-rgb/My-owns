"""Day-trading sleeve (family 'day'): bought at the opening print or at 09:35, sold at 15:50 of the same day, nothing is held overnight.   import s_day as G; G.day(D) -> trades for account.run
The rule in plain words
  1. Results gap-ups near the high (at most half of the budget each, three a day). Results came out since the last close, the stock closed within 10% of its 252-session high and trades $10M a day.
     first='p0935': it opened 8% or more above the close (vol: and pre-market shares were 1% of a normal day); bought at 09:35.   first='o': last pre-market trade 6% above the close and pre-market shares 1% of a normal day; bought at the opening print (two_events.sameday).
  2. The money that is left buys at 09:35 the K_ = 2 stocks with the best predicted return 09:35 -> 15:50. Only stocks with news of their own (results, a gap that differs from the market's by 3%, or vol: pre-market shares of 2% of a normal day), $10M a day.
     A trade needs: prediction - 1.5 x round-trip cost - half the variance of the day > 0.1%. Size = 2% / daily volatility of the stock (divided by the square root of the number of trades), at most an equal share.
  The prediction uses what is known at the opening print, five minutes before the purchase. It is the return minus the day's average stock in units of the stock's volatility, from boosted trees and ridges on random ReLU features, plus a specialist for results mornings.
  Every calendar year is predicted by models that saw only earlier years (all panels of ERAS that ended before D began + D's own earlier years). vol=False: neither pre-market volume nor anything made of it.
First use on an era builds features and models in W (old + design: about 40 minutes on one core); delete W/<era>_* when a panel changes. A new era: G.day(D). An era BEFORE the training panels: G.day(D, train=['old', 'design']).
python3 s_day.py trunc      no-look-ahead test (scrambles the future, features, predictions and trades must not move)"""
import os, sys; HERE = os.path.dirname(os.path.abspath(__file__)); sys.path[:0] = [HERE, os.path.join(os.path.dirname(HERE), 'deep')]
import sleeves as Z, numpy as np, pandas as pd; V, X, A, P = Z.V, Z.X, Z.A, Z.P; K = X.K
KIN = dict(o='open', p0935='open', p1000='open', p1030='mid', p1200='mid'); KOUT = dict(p1000='open', p1030='mid', p1200='mid', p1530='mid', p1550='close', c='close')
def signals(D):
    """releases public before the open (two_events.ev) with the opening gap and the clock prices of the morning"""
    if '_sd' in D: return D['_sd']
    a = V.ev(D).copy(); R, j = a.R.values, a.j.values; pc = np.asarray(D['pc'])[R, j].astype(float); g = lambda k: np.asarray(D[k])[R, j].astype(float); a['gap'] = g('o') / pc - 1; a['f5'] = g('p0935') / g('o') - 1; a['f30'] = g('p1000') / g('o') - 1; a['gz'] = a.gap / a.vol; D['_sd'] = a; return a
def fills(D, R, j, entry, out, score, w):
    """one round trip inside day R; no print at the exit time (halt) = last price of the day"""
    pi = np.asarray(D[entry])[R, j].astype(float); po = np.asarray(D[out])[R, j].astype(float); c = np.asarray(D['c'])[R, j].astype(float); q = ~np.isfinite(po); po = np.where(q, c, po); so = np.where(q, 7, A.SLOT[out]); x = pd.DataFrame(dict(t_in=R, s_in=A.SLOT[entry], j=j, t_out=R, s_out=so, px_in=pi, px_out=po, k_in=KIN[entry], k_out=np.where(q, 'close', KOUT[out]), score=score, w=w)); return x[np.isfinite(pi) & np.isfinite(po) & (pi > 0)][A.COLS].reset_index(drop=True)
def gapup(D, entry='p0935', out='p1550', gap=.08, hi=.9, adv=1e7, prv=0., pre=-9., f5=None, f30=None, m21=-9., gmax=9., nmax=3, wmax=1., rank='gap', only=False):
    """results gap-ups by the opening print. f5 / f30: the first five / thirty minutes must hold (then the purchase is one clock price later)"""
    a = signals(D); m = (a.gap >= gap) & (a.gap < gmax) & (a.hi252 >= hi) & (a.adv >= adv) & (a.prv >= prv) & (a.pre.fillna(-1) >= pre) & (a.m21 >= m21)
    if f5 is not None: m &= a.f5 > f5; assert entry not in ('o', 'p0935')
    if f30 is not None: m &= a.f30 > f30; assert entry not in ('o', 'p0935', 'p1000')
    s = a[m].sort_values(['R', rank], ascending=[True, False], kind='stable'); s = s[s.groupby('R').cumcount() < nmax]
    if only: return s
    return fills(D, s.R.values, s.j.values, entry, out, s[rank].values, np.minimum(1. / s.groupby('R').j.transform('size').values, wmax))
# ------------------------------------------------ machine learning: rows, features, targets
M = Z.M; W = f'{K.S}/work/hyb_day/r3'; LO = 3e6; os.makedirs(W, exist_ok=True); f4 = 'float32'; lag, roll = M.lag, M.roll; ERAS = ['old', 'design']; NA = 43
F0 = 'pre lprv lpdv pz res age rday nres post5 id35_21 id35_63 ofive_21 id10_21 sd35 y35_1 vol ladv lpx hi20p hi252p'.split()       # known before 09:30
F1 = 'gap gz gp rgap igap mgap dgap hi252o lo20o'.split(); F2 = 'f5 f5z mf5 rf5 d5 p5'.split(); F3 = 'f30 f30z mf30 rf30 d30 f530'.split()  # opening print, 09:35, 10:00
def build(D):
    """one row per stock and day t: passed two_ml.screen after the close of t-1 and traded >= LO dollars a day (trained on; pick trades from $10M). Y: gross returns of day t"""
    e = D['era']; R = M.rows(e, D); s, j = R['t'], R['j']; adv = np.asarray(D['adv'], f4); T, N = adv.shape; ix = np.where((adv[s, j] >= LO) & (s + 1 < T))[0]; s, j = s[ix], j[ix]; t = s + 1; A_ = lambda k: np.asarray(D[k], f4); pc, o, c, p5, p10, p50 = (A_(k) for k in 'pc o c p0935 p1000 p1550'.split()); ex = np.where(np.isfinite(p50), p50, c); n = len(ix); print(e, 'rows', n, flush=True); o = np.where(np.isfinite(o), o, np.nan)
    C = {}; at = lambda a: a[t, j].astype(f4); atl = lambda a: a[s, j].astype(f4); P_ = V.prep(D); E = np.zeros((T, N), bool); E[t, j] = True; mean = lambda a: np.array([np.nanmean(np.clip(a[q][E[q]], -.3, .3)) if E[q].any() else np.nan for q in range(T)], f4)
    vol = roll(np.log(P_['ff'] / lag(P_['ff'])), 60, 'std', 30); vl = np.maximum(atl(vol), .004); C['vol'] = atl(vol); pre = A_('pre_c') / pc - 1; C['pre'] = at(pre); pv = A_('pre_v') if 'pre_v' in D else np.zeros((T, N), f4); C['lprv'] = np.log1p(1000 * np.nan_to_num(at(pv)) / atl(P_['v50'])); C['lpdv'] = np.log1p(np.nan_to_num(at(pv) * at(A_('pre_c')))); C['pz'] = C['pre'] / vl; C['post5'] = atl(A_('post_c') / c - 1); C['ladv'] = np.log(atl(adv)); C['lpx'] = np.log(atl(A_('raw_c')))
    a = V.table(D); a = a[a.ses != 'in']; rs = np.zeros((T, N), 'i1'); rs[a.R.values, a.j.values] = np.where(a.ses == 'pm', 1, 2); C['res'] = at(rs); tt = np.arange(T, dtype=f4)[:, None]; rr = np.where(rs > 0, tt, np.nan); C['age'] = t - at(lag(pd.DataFrame(rr).ffill(limit=80).values.astype(f4))); C['rday'] = at(lag(pd.DataFrame(np.where(rs > 0, c / pc - 1, np.nan)).ffill(limit=80).values.astype(f4))); C['nres'] = ((rs > 0) & E).sum(1).astype(f4)[t]; del rr
    r35 = np.clip(ex / p5 - 1, -.3, .3); C['id35_21'] = atl(roll(r35, 21)); C['id35_63'] = atl(roll(r35, 63)); C['sd35'] = atl(roll(r35, 20, 'std')); C['y35_1'] = atl(r35); C['ofive_21'] = atl(roll(np.clip(p5 / o - 1, -.3, .3), 21)); C['id10_21'] = atl(roll(np.clip(ex / p10 - 1, -.3, .3), 21)); h, l = A_('h'), A_('l'); h20, h252, l20 = roll(h, 20, 'max'), roll(h, 252, 'max', 60), roll(l, 20, 'min'); C['hi20p'] = at(A_('pre_c')) / atl(h20) - 1; C['hi252p'] = at(A_('pre_c')) / atl(h252) - 1
    gap = o / pc - 1; g = at(gap); C['gap'] = g; C['gz'] = g / vl; C['gp'] = at(o) / at(A_('pre_c')) - 1; m = mean(gap); C['mgap'] = m[t]; C['rgap'] = g - m[t]; C['dgap'] = np.array([np.nanstd(np.clip(gap[q][E[q]], -.3, .3)) if E[q].any() else np.nan for q in range(T)], f4)[t]; C['hi252o'] = at(o) / atl(h252) - 1; C['lo20o'] = at(o) / atl(l20) - 1; sic = pd.to_numeric(D['meta'].sic, errors='coerce').fillna(0).values.astype(int) // 100; gr = pd.factorize(sic)[0]; df = pd.DataFrame(dict(t=t, g=gr[j], x=np.clip(g, -.3, .3))); q = df.groupby(['t', 'g']).x; sm, ct = q.transform('sum').values, q.transform('count').values; C['igap'] = np.where(ct >= 5, (sm - np.nan_to_num(df.x.values)) / np.maximum(ct - 1, 1), np.nan)
    for a_, p, k in (('5', p5, 'f5'), ('30', p10, 'f30')): f = p / o - 1; x = at(f); m = mean(f); C[k] = x; C[k + 'z'] = x / vl; C['m' + k] = m[t]; C['r' + k] = x - m[t]; C['d' + a_] = at(p) / at(pc) - 1
    C['p5'] = at(p5) / at(A_('pre_c')) - 1; C['f530'] = at(p10) / at(p5) - 1; F = F0 + F1 + F2 + F3; X_ = np.lib.format.open_memmap(f'{W}/{e}_F.npy', 'w+', 'float16', (len(F), n))
    for i, k in enumerate(F): X_[i] = np.clip(np.where(np.isfinite(C[k]), C[k], np.nan), -6e4, 6e4)
    X_.flush(); Y = {'o': at(ex / o - 1), 'p0935': at(ex / p5 - 1), 'p1000': at(ex / p10 - 1), 'p1030': at(ex / A_('p1030') - 1), 'p1000c': at(c / p10 - 1), 'p0935c': at(c / p5 - 1), 'p0935n': at(A_('p1200') / p5 - 1)}; np.savez(f'{W}/{e}_Y.npz', ix=ix, t=t.astype('i4'), j=j.astype('i4'), **Y)
_R = {}
def rows(D):
    e = D['era']
    if e not in _R:
        if not os.path.exists(f'{W}/{e}_Y.npz'): build(D)
        z = np.load(f'{W}/{e}_Y.npz'); R = M.rows(e, D); _R[e] = dict(D=D, F=np.load(f'{W}/{e}_F.npy', mmap_mode='r'), S=R['S'], X=R['X'], X2=np.load(f'{M.W}/{e}_X2.npy', mmap_mode='r'), **{k: z[k] for k in z.files}); r = _R[e]; r['yr'] = D['dates'].year.values[r['t']]
    return _R[e]
FE = dict(o=F0, p0935=F0 + F1, p1000=F0 + F1 + F2, p1030=F0 + F1 + F2 + F3); ALLF = F0 + F1 + F2 + F3; NOVOL = {'lprv', 'lpdv'}
def own(D, entry='p0935', vol=True, g0=.03, lo=0.):
    """stocks with news of their own, known at the opening print: results today, a gap that differs from the market's by g0 or more, or pre-market shares of 2% of a normal day"""
    R = rows(D); g = lambda k: np.nan_to_num(np.asarray(R['F'][ALLF.index(k)], f4)); m = (g('res') > 0) | (np.abs(g('rgap' if entry != 'o' else 'pre')) >= g0); m = m | (g('lprv') >= np.log1p(20.)) if vol else m; return m & (g('ladv') >= np.log(lo)) if lo else m
def matrix(D, ix, entry, vol=True, A_=True):
    R = rows(D); q = [ALLF.index(k) for k in FE[entry] if vol or k not in NOVOL]; lo, hi = ix[0], ix[-1] + 1; b = [np.asarray(R['F'][q, lo:hi], f4)[:, ix - lo].T, R['S'][R['t'][ix] - 1, :8]]
    if A_: rx = R['ix'][ix]; l2, h2 = rx[0], rx[-1] + 1; z = np.vstack([np.asarray(R['X'][:NA, l2:h2])[:, rx - l2], np.asarray(R['X2'][:, l2:h2])[:, rx - l2]]).T.astype(f4); z[z == 255] = np.nan; b.append(z)
    return np.hstack(b)
def vol_(D): R = rows(D); return np.clip(np.nan_to_num(np.asarray(R['F'][ALLF.index('vol')], f4), nan=.03), .008, .08)
def target(D, tg, clip=.12, mk=True, z=False):
    """return of the day leg minus the day's average over all rows (the market part is noise for the choice of stocks). z: in units of the stock's daily volatility (x .025)"""
    R = rows(D); y = np.clip(R[tg], -clip, clip).astype(f4); T = len(D['dates']); ok = np.isfinite(y); s = np.bincount(R['t'][ok], y[ok], T); n = np.bincount(R['t'][ok], minlength=T); k = (s / np.maximum(n, 1))[R['t']].astype(f4)
    if mk == 'b': v = vol_(D); q = np.bincount(R['t'], v, T) / np.maximum(np.bincount(R['t'], minlength=T), 1); k = k * np.clip(v / q[R['t']].astype(f4), .3, 3)      # the market part grows with the stock's volatility
    y = y - k if mk else y; return np.clip(y / vol_(D), -3, 3) * .025 if z else y
def fit(parts, entry, tg, sub, seed=0, vol=True, A_=True, iters=200, lr=.03, leaves=15, leaf=400, l2=50., n_max=500000, clip=.12, mf=.4, mk=True, z=False):
    from sklearn.ensemble import HistGradientBoostingRegressor as H
    g = np.random.default_rng(seed); L = []
    for e, ys in parts: D = P.load(e); R = rows(D); y = target(D, tg, clip, mk, z); L.append((D, np.where(np.isin(R['yr'], ys) & sub(D) & np.isfinite(y))[0], y))
    f = min(1., n_max / sum(len(q) for _, q, _ in L)); XX = []; yy = []
    for D, ix, y in L:
        if f < 1: ix = ix[(g.random(len(D['dates'])) < f)[rows(D)['t'][ix]]]
        for q in np.array_split(ix, max(1, len(ix) // 100000)): XX.append(matrix(D, q, entry, vol, A_)); yy.append(y[q])
    m = H(max_iter=iters, learning_rate=lr, max_leaf_nodes=leaves, min_samples_leaf=leaf, l2_regularization=l2, max_features=mf, early_stopping=False, random_state=seed, max_bins=255); m.fit(np.vstack(XX), np.concatenate(yy)); return m
def predict(D, entry='p0935', tg=None, sub=None, tag='own', seeds=(0,), vol=True, train=None, **kw):
    """walk-forward: a calendar year of D is predicted by a model that saw every panel that ended before D began and D's own earlier years. Cached per row of rows(D). train = list of (era, years) for a fixed cross-era test (predict_relu: list of eras)"""
    from threadpoolctl import threadpool_limits
    e = D['era']; tg = tg or entry; R = rows(D); sub = sub or (lambda D: own(D, entry, vol)); out = 0; yrs = sorted(set(R['yr'].tolist()))
    for sd in seeds:
        f = f"{W}/{e}_P_{tag}_{entry}_{tg}{'' if vol else '_nv'}{''.join('_' + k + str(v) for k, v in sorted(kw.items()))}{'_x' + '+'.join(q for q, _ in train) if train else ''}_{sd}.npy"
        if not os.path.exists(f):
            pr = [(q, sorted(set(rows(P.load(q))['yr'].tolist()))) for q in ERAS if q != e and P.load(q)['dates'][-1] < D['dates'][0]]; p = np.full(len(R['t']), np.nan, f4); ok = sub(D); m = None
            with threadpool_limits(1):
                for y in yrs:
                    pt = train or [(a, b) for a, b in pr + [(e, [k for k in yrs if k < y])] if b]
                    if sum(len(b) for _, b in pt) < 2: continue
                    if not (train and m is not None): m = fit(pt, entry, tg, sub, sd, vol, **kw)
                    for q in np.array_split(np.where(ok & (R['yr'] == y))[0], 4): p[q] = m.predict(matrix(D, q, entry, vol, kw.get('A_', True)))
            np.save(f, (p * vol_(D) / .025 if kw.get('z') else p).astype('float16'))
        out = out + np.load(f).astype(f4)
    return out / len(seeds)
def pick(D, p, entry='p0935', out='p1550', K_=2, wmax=1., b=0., a=1., mult=1., adv=1e7, dyn=True, level='base', risk=0., vt=0.):
    """trade the K_ rows of a day with the best predicted return after the round-trip cost, if it is above b"""
    R = rows(D); t, j = R['t'], R['j']; ok = np.isfinite(p) & (p > b) & (np.asarray(D['adv'])[t - 1, j] >= adv); ix = np.where(ok)[0]; t, j, p = t[ix], j[ix], p[ix]; nt = 5e4 / K_; c = X.costs(D, t - 1, j, 'open', nt, level) + X.costs(D, t - 1, j, 'close', nt, level); v = vol_(D)[ix]; s = p - a * mult * c - risk / 2 * v ** 2; m = s > b; t, j, s, v = t[m], j[m], s[m], v[m]; o = np.lexsort((-s, t)); t, j, s, v = t[o], j[o], s[o], v[o]; r = np.arange(len(t)) - np.searchsorted(t, t); m = r < K_; t, j, s, v = t[m], j[m], s[m], v[m]
    n = pd.Series(t).groupby(t).transform('size').values if dyn else np.full(len(t), K_); w = np.minimum(1. / np.maximum(n, 1), wmax); w = np.minimum(w, vt / v / np.sqrt(np.maximum(n, 1))) if vt else w; return fills(D, t, j, entry, out, s, w)
# ---- second model: ridge on robustly scaled features plus random ReLU units (two_ml.relu for the day leg); different errors than the trees
SCALE = dict(pre=.03, lprv=1.5, lpdv=6., pz=1.5, res=.5, age=30., rday=.06, nres=20., post5=.01, id35_21=.004, id35_63=.002, ofive_21=.002, id10_21=.004, sd35=.012, y35_1=.02, vol=.015, ladv=1., lpx=.8, hi20p=.1, hi252p=.2, gap=.03, gz=1.5, gp=.01, rgap=.03, igap=.01, mgap=.007, dgap=.005, hi252o=.2, lo20o=.12, f5=.008, f5z=.35, mf5=.002, rf5=.008, d5=.035, p5=.015, f30=.014, f30z=.6, mf30=.005, rf30=.013, d30=.035, f530=.01)
CEN = dict(lprv=1.5, lpdv=6., age=35., nres=20., sd35=.02, vol=.028, ladv=17.5, lpx=3.7, dgap=.011, hi252p=-.2, hi252o=-.2, lo20o=.1, hi20p=-.08)
def zmat(D, ix, entry, vol, seed, m, A_=True):
    x = matrix(D, ix, entry, vol, A_); fs = [k for k in FE[entry] if vol or k not in NOVOL]; nf = len(fs); f = x[:, :nf]; miss = np.isnan(f[:, [fs.index('pre'), fs.index('age')]]).astype(f4); f = np.clip((f - np.array([CEN.get(k, 0) for k in fs], f4)) / np.array([SCALE[k] for k in fs], f4), -3, 3); s = np.clip((x[:, nf:nf + 8] - M.MU[:8]) / M.SC[:8], -3, 3); z = [np.nan_to_num(f), miss, np.nan_to_num(s)]
    if A_: z.append(np.nan_to_num((x[:, nf + 8:] / 254 - .5) * 3.46))
    z = np.hstack(z); g = np.random.default_rng(seed); d = z.shape[1]; V_ = (g.normal(size=(d, m)) * (g.random((d, m)) < min(.15, 8 / d * 1.5)) / 2.5).astype(f4); c = (g.random(m) * 2 - 1).astype(f4); return np.hstack([z, np.maximum(z @ V_ + c, 0) - .4, np.ones((len(z), 1), f4)])
def predict_relu(D, entry='p0935', tg=None, sub=None, tag='own', seeds=(0, 1, 2), vol=True, lam=.03, m=600, clip=.12, mk=True, z=True, A_=True, train=None):
    e = D['era']; tg = tg or entry; R = rows(D); sub = sub or (lambda D: own(D, entry, vol)); out = 0; yrs = sorted(set(R['yr'].tolist()))
    for sd in seeds:
        f = f"{W}/{e}_R_{tag}_{entry}_{tg}{'' if vol else '_nv'}_l{lam}_m{m}_c{clip}_k{mk}_z{z}_a{A_}{'_x' + '+'.join(train) if train else ''}_{sd}.npy"
        if not os.path.exists(f):
            from threadpoolctl import threadpool_limits
            with threadpool_limits(1):
                G_ = {}; pr = [q for q in ERAS if q != e and P.load(q)['dates'][-1] < D['dates'][0]]
                for q in (train or pr + [e]):
                    Q = P.load(q); r = rows(Q); y = target(Q, tg, clip, mk, z); ok = sub(Q) & np.isfinite(y)
                    for yy in sorted(set(r['yr'].tolist())):
                        ix = np.where(ok & (r['yr'] == yy))[0]; A2 = b = 0.
                        for i in np.array_split(ix, max(1, len(ix) // 30000)): Z_ = zmat(Q, i, entry, vol, sd, m, A_); A2 = A2 + (Z_.T @ Z_).astype(float); b = b + (Z_.T @ y[i]).astype(float)
                        G_[q, yy] = A2, b, len(ix)
                p = np.full(len(R['t']), np.nan, f4); ok = sub(D)
                for y in yrs:
                    k = list(G_) if train else [q for q in G_ if q[0] != e or q[1] < y]
                    if len(k) < 2: continue
                    A2 = sum(G_[q][0] for q in k); b = sum(G_[q][1] for q in k); n = sum(G_[q][2] for q in k); w = np.linalg.solve(A2 + lam * n * np.eye(len(b)), b).astype(f4)
                    for i in np.array_split(np.where(ok & (R['yr'] == y))[0], 4): p[i] = zmat(D, i, entry, vol, sd, m, A_) @ w
            np.save(f, (p * vol_(D) / .025 if z else p).astype('float16'))
        out = out + np.load(f).astype(f4)
    return out / len(seeds)
# ------------------------------------------------ the sleeves
SM = dict(leaves=7, leaf=1000, iters=300); SR = dict(leaves=5, leaf=300, iters=300)
def results(D):
    """results released since the last close, and a move of 2% or more in the pre-market or at the opening print"""
    R = rows(D); g = lambda k: np.nan_to_num(np.asarray(R['F'][ALLF.index(k)], f4)); return (g('res') > 0) & ((np.abs(g('pre')) >= .02) | (np.abs(g('gap')) >= .02))
def own1(D): return own(D)
def own0(D): return own(D, vol=False)
def edge(D, vol=True, train=None):
    """predicted return 09:35 -> 15:50 minus the day's average stock. General model (stocks with news of their own): half = four boosted-tree models (two sizes x two seeds), half = three random-ReLU ridges. Results mornings: mean of the general model and a specialist trained on results mornings only (half two boosted trees, half three ridges)
    vol=False: nothing uses pre-market volume. train = [other era]: fixed models of that era (cross-era test)"""
    e = D['era']; key = '_edge', vol, str(train)
    if key in D: return D[key]
    x = '' if vol else 'nv'; k = dict(vol=vol); tr = [(q, sorted(set(rows(P.load(q))['yr'].tolist()))) for q in train] if train else None; f = lambda sub, tag, n, *cf: sum(predict(D, z=True, seeds=(0, 1), sub=sub, tag=tag + x, train=tr, **k, **c) for c in cf) / len(cf) / 2 + predict_relu(D, lam=.1, sub=sub, tag=tag + x, train=train, **k) / 2
    g = f(own1 if vol else own0, 'o3', 4, {}, SM); r = f(results, 'resq', 2, SR); D[key] = np.where(np.isfinite(r), (np.where(np.isfinite(g), g, r) + r) / 2, g).astype(f4); return D[key]
def ml(D, K_=2, a=1.5, b=.001, risk=1., vt=.02, vol=True, level='base', train=None, **k): return pick(D, edge(D, vol, train), 'p0935', K_=K_, a=a, b=b, risk=risk, vt=vt, level=level, **k)
def events(D, first='p0935', vol=True, level='base', **k): return Z.day(D, level, **k) if first == 'o' else gapup(D, **{**dict(prv=.01 if vol else 0.), **k})
def day(D, first='p0935', we=.5, vol=True, level='base', K_=2, ev={}, **k):
    """THE rule. we = largest share of the budget for one results gap-up, ev = options of the results rule, k = options of ml / pick (K_ a b risk vt adv out train)"""
    a = events(D, first, vol, level, **ev); a['w'] = np.minimum(a.w, we); x = ml(D, K_, vol=vol, level=level, **k); s = set(zip(a.t_in, a.j)); x = x[[q not in s for q in zip(x.t_in, x.j)]]; a['score'] = a.score + 10.; return pd.concat([a, x], ignore_index=True)[A.COLS]
def trunc(n=900, cut=800, names=1500):
    """no-look-ahead test on the first n days of the old panel: everything after day `cut`, and everything of day `cut` that is not known at 09:30:xx, is scrambled; features, predictions and trades up to `cut` must not move"""
    import shutil
    D = P.load('old'); jx = np.sort(np.argsort(-np.nan_to_num(np.asarray(D['adv'][:n])).sum(0))[:names]); g = np.random.default_rng(1); out = []; w0 = globals()['W'], M.W; base = f'{W}/trunc'; shutil.rmtree(base, ignore_errors=True)
    for era in ('ta', 'tb'):
        Q = {}
        for k, v in D.items():
            if isinstance(k, str) and k[0] == '_': continue
            if getattr(v, 'ndim', 0) == 2 and k != 'meta': a = np.array(v[:n][:, jx])
            elif k == 'meta': a = v.iloc[jx].reset_index(drop=True)
            elif k in ('lastidx', 'haircut'): a = np.asarray(v)[jx]
            elif k in ('SPY', 'SPUS', 'QQQ'): a = v.iloc[:n].copy()
            elif k == 'dates': a = v[:n]
            else: a = v
            if era == 'tb' and getattr(a, 'ndim', 0) == 2 and k != 'meta':
                s = cut + 1 if k in ('o', 'pc', 'pre_c', 'pre_v') else cut; z = a[s:]; a[s:] = g.permuted(z, axis=1) if z.dtype == bool else z * np.exp(g.normal(0, .2, z.shape))
            if era == 'tb' and k in ('SPY', 'QQQ'): a.iloc[cut:] *= 1.3
            Q[k] = a
        Q['era'] = era; P._C[era] = Q; globals()['W'] = f'{base}/{era}'; M.W = f'{base}/{era}'; os.makedirs(M.W); e = edge(Q); r = rows(Q); m = r['t'] <= cut; k = pd.MultiIndex.from_arrays([r['t'][m], r['j'][m]]); F = pd.DataFrame(np.asarray(r['F'][:len(F0 + F1)][:, m], f4).T, k); x = pd.concat([ml(Q), events(Q).assign(score=0.)]); x = x[x.t_in <= cut]; out.append((F, pd.Series(e[m], k), x[['t_in', 'j', 'score', 'w']].sort_values(['t_in', 'j', 'score']).reset_index(drop=True)))
    globals()['W'], M.W = w0; shutil.rmtree(base); a, b = out; print('rows', len(a[0]), 'last day', a[0].index[-1][0], 'trades', len(a[2]), 'of them on the last day', int((a[2].t_in == cut).sum())); assert a[0].index.equals(b[0].index) and np.array_equal(a[0].values, b[0].values, equal_nan=True), 'features'; assert np.array_equal(a[1].values, b[1].values, equal_nan=True), 'predictions'; assert len(a[2]) == len(b[2]) and np.allclose(a[2].values, b[2].values), 'trades'; print('truncation test passed')
if __name__ == '__main__' and sys.argv[1] == 'trunc': trunc()
