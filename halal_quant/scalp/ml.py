"""Group ml: walk-forward machine-learning rules on 2015-2020 only (D5_ML_OPEN_TO_CLOSE, W7_ML_DAILY_RANK, M1 minute-snapshot model).
steps, in order: ml.py leak (look-ahead test) | build | m1fit | m1 | d5 | d5lim | w7 | w7check (seed replicates) | random (random-pick controls, alpha) | report.   Cache files: $WORK/mlg_*.  Results: results/scalp/ml.csv
Columns: univ_bp = mean return of all eligible names bought at the same moments (timing), exc_bp = the part left for stock selection, exc_vol_bp = the same against names of equal ATR%; *_exC = outside 15 Feb - 30 Apr 2020.
Timing: a snapshot at bar m uses bars <= m of the same day plus daily data up to the previous close; the order fills at the open of the next bar that exists.
Bad prints: a bar whose close is >20% from the previous good close is deleted unless the next bar's close is within 10% of it; while the newest bar is such an unconfirmed jump no signal is allowed. Wicks >10% beyond the bar body are clipped."""
import os, sys, time, gc, numpy as np, pandas as pd, numba as nb
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import lib, intra as I
W = f'{lib.ROOT}/work'; OUT = f'{I.HERE}/results/scalp/ml.csv'; MS = np.arange(4, 376, 15); YRS = range(2015, 2021); TEST = range(2017, 2021)
FI = ['r1', 'r5', 'r15', 'r30', 'r60', 'r120', 'dopen', 'dvwap', 'gap', 'dhigh', 'dlow', 'rng', 'relvol', 'vol5', 'vol30', 'streak', 'rv', 'updn', 'or5', 'traded', 'relo5']
FD = ['atrp', 'ladv', 'lmc', 'lpx', 'mom6', 'd20', 'd50', 'd200', 'p1', 'p5', 'p20', 'p60', 'pcl', 'prv', 'pon']; FM = ['m_r15', 'm_r60', 'm_dopen', 'm_gap', 'm_up', 'm_disp', 'x_r15', 'x_r60', 'x_dopen', 'x_gap', 'k_dopen', 'spyup', 's1', 's5', 's20', 'sv20', 'tod']
FN = FI + FD + FM; LB = ['m_in', 'p_in', 'm60', 'x60', 'pcls', 'play', 'f']   # x60 = exit price 60 min after entry (an earlier draft called it p60 and overwrote the 60-day-return feature: a leak, fixed)
assert not set(FN) & set(LB + ['y60', 'yc', 'y2d', 'y5d']) and len(set(FN)) == len(FN)
@nb.njit(cache=True)
def clean(x, pc):
    """returns cleaned copy, jump flag per bar (known at that bar). causal use: a signal at m is void when the newest raw bar <= m is flagged"""
    x = x.copy(); J = np.zeros(390, nb.boolean); last = pc
    for m in range(390):
        if np.isnan(x[m, 0]): continue
        c = x[m, 3]
        if not np.isnan(last) and abs(c / last - 1) > .2:
            J[m] = True; k = m + 1
            while k < 390 and np.isnan(x[k, 0]): k += 1
            if k == 390 or abs(x[k, 3] / c - 1) > .1: x[m, :] = np.nan; continue
        if abs(x[m, 0] / c - 1) > .1 and not np.isnan(last) and abs(x[m, 0] / last - 1) > .2: x[m, 0] = c
        t, b = max(x[m, 0], c), min(x[m, 0], c)
        if x[m, 1] > t * 1.1: x[m, 1] = t
        if x[m, 2] < b * .9: x[m, 2] = b
        last = c
    return x, J
@nb.njit(parallel=True, cache=True)
def feats(X, rows, MS, pc, atr, v50, or5):
    n, k = len(rows), len(MS); F = np.full((n, k, 21), np.nan, np.float32); L = np.full((n, k, 5), np.nan, np.float32); P5 = np.zeros((n, 2), np.float32)
    for i in nb.prange(n):
        r = rows[i]; x, J = clean(X[r], pc[i]); c = np.empty(390); nx = np.full(391, -1); last = np.nan; bad = np.zeros(390, nb.boolean); fl = False
        for m in range(390):
            if not np.isnan(X[r, m, 0]): fl = J[m]
            bad[m] = fl
            if not np.isnan(x[m, 3]): last = x[m, 3]
            c[m] = last
        q = -1
        for m in range(389, -1, -1):
            if not np.isnan(x[m, 0]): q = m
            nx[m] = q
        pv = v = 0.; hi = -1e9; lo = 1e9; op = np.nan; s = 0; up = 0.; nt = 0; rv = 0.; o5h = -1e9; o5l = 1e9; v5a = 0.; cv = np.zeros(391)
        for m in range(376):
            if not np.isnan(x[m, 0]):
                if np.isnan(op): op = x[m, 0]
                w = x[m, 4]; pv += w * (x[m, 1] + x[m, 2] + x[m, 3]) / 3; v += w; hi = max(hi, x[m, 1]); lo = min(lo, x[m, 2]); up += w * np.sign(x[m, 3] - x[m, 0]); nt += 1
                if m < 5: o5h = max(o5h, x[m, 1]); o5l = min(o5l, x[m, 2]); v5a += w
            cv[m + 1] = v
            if m > 0 and not np.isnan(c[m - 1]): s = s + 1 if c[m] > c[m - 1] else (0 if c[m] < c[m - 1] else s); rv += (c[m] / c[m - 1] - 1) ** 2
            if m >= MS[0] and (m - MS[0]) % 15 == 0 and v > 0 and not bad[m] and nx[m + 1] >= 0:
                a = (m - MS[0]) // 15; p = c[m]; e = nx[m + 1]
                for z, b in enumerate((1, 5, 15, 30, 60, 120)): F[i, a, z] = p / c[m - b] - 1 if m >= b and not np.isnan(c[m - b]) else p / op - 1
                g = F[i, a]; g[6] = p / op - 1; g[7] = p / (pv / v) - 1; g[8] = op / pc[i] - 1; g[9] = p / hi - 1; g[10] = p / lo - 1; g[11] = (hi - lo) / atr[i]; g[12] = v / v50[i]; g[13] = (cv[m + 1] - cv[m - 4]) / 5 / (v / (m + 1)); g[14] = (cv[m + 1] - cv[max(m - 29, 0)]) / min(30, m + 1) / (v / (m + 1)); g[15] = s; g[16] = np.sqrt(rv) / (atr[i] / pc[i]); g[17] = up / v
                g[18] = (p - o5l) / (o5h - o5l) if o5h > o5l else np.nan; g[19] = nt / (m + 1); g[20] = v5a / or5[i]
                L[i, a, 0] = e; L[i, a, 1] = x[e, 0]; u = e + 60; w2 = nx[u] if u < 390 else -1
                if w2 >= 0: L[i, a, 2] = w2; L[i, a, 3] = x[w2, 0]
                else: L[i, a, 2] = 389; L[i, a, 3] = c[389]
                L[i, a, 4] = c[389]
        P5[i, 0] = v5a / or5[i]; P5[i, 1] = op / pc[i] - 1
    return F, L, P5
def build(y, D, cut=None, ndays=None):
    """cut = m: test mode, every bar after m is replaced by nonsense and the table is returned instead of saved"""
    Y = I.year(y, D); rows = np.where(Y.el & (Y.pc > 0) & (Y.atr > 0) & (Y.v50 > 0))[0]
    if ndays: u = np.unique(Y.t[rows]); rows = rows[np.isin(Y.t[rows], u[60:60 + ndays])]
    X = Y.X[:] if ndays is None else np.array(Y.X[rows[0]:rows[-1] + 1]); base = 0 if ndays is None else rows[0]
    if cut is not None: X[:, cut + 1:, :4] *= np.random.default_rng(0).uniform(.9, 1.1, (len(X), 389 - cut, 1)); X[:, cut + 1:, 4] *= 3
    F, L, P5 = feats(X, rows - base, MS, Y.pc[rows], Y.atr[rows], Y.v50[rows], Y.or5[rows]); del X; n, k = len(rows), len(MS); t, j = Y.t[rows], Y.j[rows]
    if '_p1' not in D:
        c = D['c']; hl = D['h'] - D['l']
        for nme, a in dict(_p1=lib.ret(c, 1), _p5=lib.ret(c, 5), _p20=lib.ret(c, 20), _p60=lib.ret(c, 60), _pcl=np.where(hl > 0, (c - D['l']) / hl, .5), _prv=D['v'] / D['_v50'], _pon=D['o'] / D['pc'] - 1).items(): D[nme] = a
    g = lambda a: a[t - 1, j]; dd = dict(atrp=Y.atr[rows] / Y.pc[rows], ladv=np.log(Y.adv[rows]), lmc=np.log(Y.mc[rows]), lpx=np.log(Y.pc[rows]), mom6=Y.mom6[rows], d20=Y.pc[rows] / Y.s20[rows] - 1, d50=Y.pc[rows] / Y.s50[rows] - 1, d200=Y.pc[rows] / Y.s200[rows] - 1, p1=g(D['_p1']), p5=g(D['_p5']), p20=g(D['_p20']), p60=g(D['_p60']), pcl=g(D['_pcl']), prv=g(D['_prv']), pon=g(D['_pon']))
    df = pd.DataFrame(F.reshape(n * k, -1), columns=FI); z = L.reshape(n * k, -1)
    for q, a in dd.items(): df[q] = np.repeat(a.astype('float32'), k)
    df['tod'] = np.tile(MS, n).astype('float32'); df['t'] = np.repeat(t, k).astype('int32'); df['j'] = np.repeat(j, k).astype('int32')
    for q, a in enumerate(['m_in', 'p_in', 'm60', 'x60', 'pcls']): df[a] = z[:, q]
    df['play'] = np.repeat((np.abs(P5[:, 1]) >= .04) | (P5[:, 0] >= 2), k); df['f'] = np.repeat((D['raw_c'][t, j] / D['c'][t, j]).astype('float32'), k); df['adv'] = np.repeat(Y.adv[rows].astype('float32'), k); df['mc'] = np.repeat(Y.mc[rows].astype('float32'), k)
    df = df[np.isfinite(df.p_in) & np.isfinite(df.dopen)].reset_index(drop=True); gb = df.groupby(['t', 'tod'])
    for a in ['r15', 'r60', 'dopen', 'gap']: df['m_' + a] = gb[a].transform('mean').astype('float32'); df['x_' + a] = df[a] - df['m_' + a]
    df['m_up'] = (df.dopen > 0).astype('float32').groupby([df.t, df.tod]).transform('mean').astype('float32'); df['m_disp'] = gb.dopen.transform('std').astype('float32'); df['k_dopen'] = gb.dopen.rank(pct=True).astype('float32')
    s = D['SPY'].values; ls = pd.Series(s); q = {'spyup': (ls > ls.rolling(200).mean()).astype(float), 's1': ls.pct_change(1), 's5': ls.pct_change(5), 's20': ls.pct_change(20), 'sv20': ls.pct_change().rolling(20).std()}
    for a, b in q.items(): df[a] = b.values[df.t.values - 1].astype('float32')
    C = pd.DataFrame(D['c']).ffill().values; T = len(C); tt, jj = df.t.values, df.j.values; pc = df.pcls.values / df.p_in.values; hc = D['haircut'][jj]; la = D['lastidx'][jj]
    df['y60'] = df.x60 / df.p_in - 1; df['yc'] = (pc - 1).astype('float32')
    for h in (2, 5): e = np.minimum(tt + h - 1, T - 1); df[f'y{h}d'] = ((pc * C[e, jj] / C[tt, jj] * np.where(e > la, 1 - hc, 1)) - 1).astype('float32'); df.loc[tt + h - 1 > T - 1, f'y{h}d'] = np.nan
    if ndays: return df
    df.to_parquet(f'{W}/mlg_f{y}.parquet', index=False); print(y, df.shape, 'days', df.t.nunique(), 'max |yc|', df.yc.abs().max(), 'universe mean bp y60 yc y2d y5d', (1e4 * df[['y60', 'yc', 'y2d', 'y5d']].mean()).round(1).tolist(), flush=True)
# ---------- models ----------
LBL = {'60r': ('y60', 0, .03), '60x': ('y60', 1, .03), 'cr': ('yc', 0, .05), 'cx': ('yc', 1, .05), '2r': ('y2d', 0, .08), '2x': ('y2d', 1, .08), '5r': ('y5d', 0, .12), '5x': ('y5d', 1, .12)}; QS = [.9, .95, .98, .99, .995, .999]
def label(df, k):
    a, rel, cl = LBL[k]; y = df[a].clip(-cl, cl); return (y - y.groupby([df.t, df.tod]).transform('mean')) if rel else y
def m1fit(D, labels=tuple(LBL), test=TEST, tag='p'):
    """walk-forward: test year ty uses a model trained on every earlier year from 2015. Of the n earlier years one stock-day in n is kept (about 2M snapshots each time, a memory cap). Thresholds = quantiles of the model's predictions on its own training rows."""
    from sklearn.ensemble import HistGradientBoostingRegressor as GB
    yr = pd.DatetimeIndex(pd.read_parquet(f'{lib.ROOT}/panel_design/dates.parquet').d).year.values; YL = ['y60', 'yc', 'y2d', 'y5d']; import pyarrow.parquet as pq
    for y in range(2015, max(test) + 1):                              # memory-mapped float32 feature matrices
        if os.path.exists(f'{W}/mlg_X{y}.npy'): continue
        pf = pq.ParquetFile(f'{W}/mlg_f{y}.parquet'); X = np.lib.format.open_memmap(f'{W}/mlg_Xtmp.npy', mode='w+', dtype='float32', shape=(pf.metadata.num_rows, len(FN))); i = 0
        for b in pf.iter_batches(200000, columns=FN): b = b.to_pandas()[FN].values.astype('float32'); X[i:i + len(b)] = b; i += len(b)
        X.flush(); del X; os.rename(f'{W}/mlg_Xtmp.npy', f'{W}/mlg_X{y}.npy')
    pred = lambda g, A: np.concatenate([g.predict(A[i:i + 250000]) for i in range(0, len(A), 250000)]).astype('float32'); pt = lambda ty, k: f'{W}/mlg_{tag}{ty}_{k}.npz'
    for ty in test:
        if os.path.exists(f'{W}/mlg_{tag}{ty}.parquet'): continue
        ys = list(range(2015, ty)); n = len(ys); A, t, Yt = [], [], {k: [] for k in labels}
        for y in ys:
            z = pd.read_parquet(f'{W}/mlg_f{y}.parquet', columns=['t', 'j', 'tod'] + YL); X = np.load(f'{W}/mlg_X{y}.npy', mmap_mode='r'); m = (z.t.values.astype('int64') * 7919 + z.j.values.astype('int64') * 104729) % n == 0; A.append(np.array(X[np.where(m)[0]])); del X; t.append(z.t.values[m]); [Yt[k].append(label(z, k).values[m].astype('float32')) for k in labels]; del z; gc.collect()
        A = np.concatenate(A); t = np.concatenate(t); Yt = {k: np.concatenate(v) for k, v in Yt.items()}; tmax = np.where(yr < ty)[0].max(); te = pd.read_parquet(f'{W}/mlg_f{ty}.parquet', columns=['t', 'j', 'tod'] + YL); Xt = np.load(f'{W}/mlg_X{ty}.npy', mmap_mode='r'); gc.collect()
        for k in labels:
            if os.path.exists(pt(ty, k)): continue
            y = Yt[k]; hd = int(k[0]) if k[0] in '25' else 0; ok = np.isfinite(y) & (t <= tmax - hd - (1 if hd else 0)); t0 = time.time()
            g = GB(max_iter=150, learning_rate=.05, max_leaf_nodes=31, min_samples_leaf=2000, l2_regularization=10, random_state=0, early_stopping=False).fit(A[ok], y[ok]); gc.collect(); pin = pred(g, A)[ok]; p = pred(g, Xt); x = te[LBL[k][0]].values; un = te.groupby(['t', 'tod'])[LBL[k][0]].transform('mean').values; qs = np.quantile(pin, QS); np.savez(pt(ty, k), p=p, qs=qs)
            v = np.isfinite(x); s = [f'{ty} {k:3s} n {ok.sum()} fit {time.time()-t0:.0f}s ic {np.corrcoef(p[v], x[v])[0,1]:.4f} ic_excess {np.corrcoef(p[v], (x-un)[v])[0,1]:.4f}']
            for q, h in zip(QS, qs): z = v & (p > h); s.append(f'>{q}: n/day {z.sum()/te.t.nunique():.1f} days {len(np.unique(te.t.values[z]))} gross {1e4*x[z].mean():.1f} univ {1e4*un[z].mean():.1f}')
            print(' | '.join(s), flush=True); del g; gc.collect()
        P = te[['t', 'j', 'tod']].copy(); info = pd.read_csv(f'{W}/mlg_{tag}_thr.csv').query('year!=@ty').to_dict('records') if os.path.exists(f'{W}/mlg_{tag}_thr.csv') else []
        for k in labels: b = np.load(pt(ty, k)); P['p_' + k] = b['p']; info.append(dict(label=k, year=ty, **{f'q{q}': v for q, v in zip(QS, b['qs'])}))
        pd.DataFrame(info).to_csv(f'{W}/mlg_{tag}_thr.csv', index=False); P.to_parquet(f'{W}/mlg_{tag}{ty}.parquet', index=False); [os.remove(pt(ty, k)) for k in labels]; del te, Xt, A; gc.collect()
LAGS = list(range(1, 21)) + list(range(40, 241, 20))
def clf(kind, seed=0):
    from sklearn.ensemble import RandomForestClassifier as RF, HistGradientBoostingClassifier as HG
    return RF(500, max_depth=10, max_features='sqrt', random_state=seed, n_jobs=2) if kind == 'forest' else HG(max_iter=150, learning_rate=.05, max_leaf_nodes=31, min_samples_leaf=2000, random_state=seed, early_stopping=False)
@nb.njit(parallel=True, cache=True)
def bars_at(X, rows, pc, bs):
    n = len(rows); o = np.full((n, len(bs) + 2, 2), np.nan)
    for i in nb.prange(n):
        x, J = clean(X[rows[i]], pc[i]); o[i, 0, 0] = x[0, 0]; v = 0.
        for m in range(390):
            if not np.isnan(x[m, 0]):
                o[i, 1, 0] = x[m, 3]; o[i, 1, 1] = m
                if m < 5: v += x[m, 4]
        o[i, 0, 1] = v
        for b in range(len(bs)):
            for m in range(bs[b], 390):
                if not np.isnan(x[m, 0]): o[i, b + 2, 0] = x[m, 0]; o[i, b + 2, 1] = m; break
    return o
AB = lambda adv, mc: (adv >= 1e9) | ((mc >= 1e10) & (adv >= 1e8))
def d5data(D):
    f = f'{W}/mlg_d5.parquet'
    if os.path.exists(f): return pd.read_parquet(f)
    c = pd.DataFrame(D['c']).ffill(limit=5).values; oc = D['c'] / D['o'] - 1; R = []
    for y in YRS:
        Y = I.year(y, D); r = np.where(Y.el & AB(Y.adv, Y.mc) & (Y.pc >= 20) & (Y.t > 241))[0]; X = Y.X[:]; o = bars_at(X, r, Y.pc[r], np.array([1, 5, 30])); del X; t, j = Y.t[r], Y.j[r]; fa = D['raw_c'][t, j] / D['c'][t, j]; z = {}
        for m in LAGS: z[f'a{m}'] = oc[t - m, j]; z[f'b{m}'] = c[t - 1, j] / c[t - 1 - m, j] - 1; z[f'c{m}'] = o[:, 0, 0] / fa / c[t - m, j] - 1
        z.update(t=t, j=j, op=o[:, 0, 0], cl=o[:, 1, 0], p1=o[:, 2, 0], m1=o[:, 2, 1], p5=o[:, 3, 0], m5=o[:, 3, 1], p30=o[:, 4, 0], m30=o[:, 4, 1], adv=Y.adv[r], mc=Y.mc[r], pc=Y.pc[r], play=(np.abs(o[:, 0, 0] / Y.pc[r] - 1) >= .04) | (o[:, 0, 1] / Y.or5[r] >= 2)); R.append(pd.DataFrame(z))
    q = pd.concat(R, ignore_index=True); q = q[np.isfinite(q.p1) & np.isfinite(q.op)].reset_index(drop=True); q.to_parquet(f); print('d5 rows', len(q), q.groupby(D['dates'][q.t].year).size().to_dict(), flush=True); return q
def wf(q, feat, y, kind, D, purge=0, yrs=3, seed=0):
    """yearly walk-forward: train on the prior `yrs` calendar years (expanding while fewer exist), predict the next year."""
    yr = D['dates'].year.values[q.t.values]; p = np.full(len(q), np.nan); ok = np.isfinite(q[feat]).all(axis=1).values
    for ty in TEST:
        last = np.where(D['dates'].year < ty)[0].max(); a = ok & (yr < ty) & (yr >= ty - yrs) & (q.t.values <= last - purge) & np.isfinite(y); b = ok & (yr == ty); g = clf(kind, seed).fit(q.loc[a, feat].values, (y[a] > 0).astype(int)); p[b] = g.predict_proba(q.loc[b, feat].values)[:, 1]
    return p
# ---------- bookkeeping ----------
ROWS = []
def tday(x, t, lag=0):
    z = pd.Series(np.asarray(x)).groupby(np.asarray(t)).mean().values; n = len(z)
    if n < 5: return np.nan
    e = z - z.mean(); s = (e @ e) / n
    for k in range(1, lag + 1): s += 2 * (1 - k / (lag + 1)) * (e[k:] @ e[:-k]) / n
    return z.mean() / np.sqrt(max(s, 1e-18) / n)
def rec(D, id, params, mode, level, r, rg, G, dep, extra=None, lag=0):
    """r, rg = daily account returns net / gross over all test days (index = day row)"""
    d = D['dates'][r.index]; f = lambda x: 100 * (np.exp(np.log1p(x).mean()) - 1); e = (1 + r).cumprod(); crash = (d >= '2020-02-15') & (d <= '2020-04-30'); a = dict(id=id, params=params, mode=mode, level=level, day_net=f(r), day_gross=f(rg), CAGR=100 * (np.exp(252 * np.log1p(r).mean()) - 1), DD=100 * (e / np.maximum(e.cummax(), 1) - 1).min(), sharpe=r.mean() / r.std() * 252 ** .5 if r.std() > 0 else 0, trades=len(G), per_day=len(G) / len(r), win=100 * (G.net > 0).mean(), gross_bp=1e4 * G.gross.mean(), net_bp=1e4 * G.net.mean(), t_stat=tday(G.gross, G.t, lag), breakeven_bp_side=5e3 * G.gross.mean(), deployment=dep)
    for y in range(2015, 2021): a[f'y{y}'] = 100 * ((1 + r[d.year == y]).prod() - 1) if (d.year == y).any() else np.nan
    a['ex_crash'] = f(r[~crash]); a['ex_top5'] = f(r.drop(r.nlargest(5).index)); a['ex_top5_stocks'] = np.nan
    if len(G): b = G.groupby('j').net.sum().nlargest(5).index; K = max(1e-9, G.net.sum() / r.sum()) if r.sum() != 0 else np.nan; a['ex_top5_stocks'] = 100 * (r.sum() - G[G.j.isin(b)].net.sum() / K) / len(r) if np.isfinite(K) else np.nan
    if level == 'base': os.makedirs(f'{W}/mlg_tr', exist_ok=True); nm = f'{id[:2]}_{params}_{mode}'.replace(' ', '_'); G.to_parquet(f'{W}/mlg_tr/{nm}.parquet'); r.rename('r').to_frame().to_parquet(f'{W}/mlg_tr/{nm}.r.parquet')
    a.update(extra or {}); ROWS.append(a); return a
def show(a): print(f"{a['id'][:4]} {a['params']:58s} {a['mode']:7s} {a['level']:5s} net {a['day_net']:+.3f} gross {a['day_gross']:+.3f} DD {a['DD']:6.1f} n {a['trades']:5d} gbp {a['gross_bp']:6.1f} t {a['t_stat']:5.2f} dep {a['deployment']:.2f} exC {a['ex_crash']:+.3f} ex5d {a['ex_top5']:+.3f} | " + ' '.join(f"{a[f'y{y}']:.0f}" for y in range(2017, 2021)) + (f" | univ {a['univ_bp']:.1f} exc {a['exc_bp']:.1f} (t {a['exc_t']:.1f}) volm {a['exc_vol_bp']:.1f}" if 'univ_bp' in a else ''), flush=True)
def save(ids):
    n = pd.DataFrame(ROWS)
    if os.path.exists(OUT): o = pd.read_csv(OUT); n = pd.concat([o[~o.id.isin(ids)], n])
    n.round(4).to_csv(OUT, index=False)
LV = [('base', 'base', 1.), ('opt', 'opt', 1.), ('base2x', 'base', 2.)]
def intraday(D, id, params, T, K, days, mode='cash', out='close', extra=None, verbose=True):
    """T: t j m_in m_out p_in p_out score adv mc play. market in, 'close' or market out"""
    a = []
    for nm, lv, mu in LV:
        T = T.copy(); T['c_in'] = mu * I.side_cost(T.p_in, T.adv, T.mc, T.m_in, 'market', lv, 5e4 / K, T.play); cm = I.side_cost(T.p_out, T.adv, T.mc, T.m_out, 'market', lv, 5e4 / K, T.play); cc = I.side_cost(T.p_out, T.adv, T.mc, T.m_out, 'close', lv, 5e4 / K); T['c_out'] = mu * (cc if out == 'close' else np.where(T.m_out >= 389, cc, cm)); b = I.book(T, K=K, mode=mode, days=days); G = b['G']; rg = (G.groupby('t').gross.sum() / K).reindex(days, fill_value=0.)
        x = dict(extra(G)) if extra else {}; a.append(rec(D, id, params, mode, nm, b['r'], rg, G, len(G) / K / len(days), x)); 
        if verbose and (nm != 'base2x'): show(a[-1])
    return a, b
def d5(D):
    q = d5data(D); y = q.cl / q.p1 - 1; y = (y - y.groupby(q.t).transform('median')).values; feat = [f'{a}{m}' for a in 'abc' for m in LAGS]; days = np.where(np.isin(D['dates'].year, list(TEST)))[0]
    q['vd'] = ((D['atr'][q.t - 1, q.j] / D['c'][q.t - 1, q.j]) * pd.Series(1., q.index)).groupby(q.t).rank(pct=True).mul(9.999).fillna(0).astype(int); print('d5 names a day', round(len(q) / q.t.nunique()), flush=True)
    for kind in ('boosting', 'forest'):
        if have('D5_ML_OPEN_TO_CLOSE', kind, 6): continue
        t0 = time.time(); q['p'] = wf(q, feat, y, kind, D); q[['t', 'j', 'p']].to_parquet(f'{W}/mlg_d5p_{kind}.parquet'); ok = np.isfinite(q.p); print(kind, round(time.time() - t0), 's  AUC', auc(q.p[ok], y[ok] > 0), 'per year', {t: round(auc(g.p, g.y > 0), 4) for t, g in q.assign(y=y)[ok].groupby(D['dates'].year.values[q.t[ok]])}, flush=True)
        for N in (5, 10):
            for b in (1, 5, 30):
                z = q[ok & np.isfinite(q[f'p{b}'])].copy(); z['m_in'] = z[f'm{b}'].astype(int); z['p_in'] = z[f'p{b}']; z['p_out'] = z.cl; z['m_out'] = 389; z['score'] = z.p; g_ = z.p_out / z.p_in - 1; z['u'] = g_.groupby(z.t).transform('mean'); z['vm'] = g_.groupby([z.t, z.vd]).transform('mean'); z = z.sort_values(['t', 'p'], ascending=[True, False]).groupby('t').head(N)
                n0 = len(ROWS); intraday(D, 'D5_ML_OPEN_TO_CLOSE', f'{kind} N={N} bar={b}', z[['t', 'j', 'm_in', 'm_out', 'p_in', 'p_out', 'score', 'adv', 'mc', 'play', 'u', 'vm']], N, days, extra=lambda G: ctl(D, G)); append(ROWS[n0:])
@nb.njit(cache=True)
def restfill(X, pc, tick, m1):
    """buy limit at the close of bar 0, working in bars 1..m1; not filled -> market at the next bar. returns bar, price, limit, kind (0 = marketable on arrival, 1 = passive fill, 2 = market fallback)"""
    n = len(X); o = np.full((n, 4), np.nan)
    for i in range(n):
        x, J = clean(X[i], pc[i]); l = x[0, 3]
        if np.isnan(l): l = x[0, 0]
        k = -1
        for m in range(1, 390):
            if np.isnan(x[m, 0]): continue
            if m > m1: o[i, 0] = m; o[i, 1] = x[m, 0]; o[i, 3] = 2; break
            if k < 0 and x[m, 0] <= l: o[i, 0] = m; o[i, 1] = x[m, 0]; o[i, 3] = 0; break          # already at or below the limit when the order arrives: pays the spread like a market order
            k = m
            if np.isnan(l): continue
            if x[m, 2] <= l - tick[i]: o[i, 0] = m; o[i, 1] = min(x[m, 0], l); o[i, 3] = 1; break
        o[i, 2] = l
    return o
def d5lim(D, kind='boosting', N=5, m1=30):
    """execution variant of the D5 market rule: same names (ranked before bar 1), entry by a resting limit at the last price, market order at the first bar after m1 if it did not fill"""
    q = d5data(D); q['p'] = pd.read_parquet(f'{W}/mlg_d5p_{kind}.parquet').p; q['vd'] = pd.Series(D['atr'][q.t - 1, q.j] / D['c'][q.t - 1, q.j]).groupby(q.t).rank(pct=True).mul(9.999).fillna(0).astype(int); g = q.cl / q.p1 - 1; q['u'] = g.groupby(q.t).transform('mean'); q['vm'] = g.groupby([q.t, q.vd]).transform('mean'); days = np.where(np.isin(D['dates'].year, list(TEST)))[0]
    z = q[np.isfinite(q.p)].sort_values(['t', 'p'], ascending=[True, False]).groupby('t').head(N).reset_index(drop=True); XX = np.full((len(z), 390, 5), np.nan)
    for y in TEST: Y = I.year(y, D); e_ = np.where(Y.el)[0]; mp = pd.Series(e_, index=pd.MultiIndex.from_arrays([Y.t[e_], Y.j[e_]])); a = np.where(D['dates'].year.values[z.t] == y)[0]; XX[a] = Y.X[mp.reindex(pd.MultiIndex.from_arrays([z.t[a], z.j[a]])).values.astype(int)]
    n0 = len(ROWS)
    for nm, lv, mu in LV:
        o = restfill(XX, z.pc.values, I.pen(z.op, z.adv, z.mc, lv), m1); T = z.copy(); T['m_in'] = o[:, 0]; T['p_in'] = o[:, 1]; T['kd'] = o[:, 3]; T = T[np.isfinite(T.p_in)]; T['m_in'] = T.m_in.astype(int); T['m_out'] = 389; T['p_out'] = T.cl; T['score'] = T.p; nt = 5e4 / N
        T['c_in'] = mu * np.where(T.kd == 1, I.side_cost(T.p_in, T.adv, T.mc, T.m_in, 'limit', lv, nt), I.side_cost(T.p_in, T.adv, T.mc, T.m_in, 'market', lv, nt, T.play)); T['c_out'] = mu * I.side_cost(T.p_out, T.adv, T.mc, 389, 'close', lv, nt); b = I.book(T, K=N, days=days); G = b['G']; rg = (G.groupby('t').gross.sum() / N).reindex(days, fill_value=0.)
        a = rec(D, 'D5_ML_OPEN_TO_CLOSE', f'{kind} N={N} limit_bar1-{m1}_then_market', 'cash', nm, b['r'], rg, G, len(G) / N / len(days), ctl(D, G)); show(a); print('   entry kind share / gross bp / excess bp:', {int(k): (round(len(g) / len(G), 2), round(1e4 * g.gross.mean(), 1), round(1e4 * (g.gross - g.u).mean(), 1)) for k, g in G.groupby('kd')})
    append(ROWS[n0:])
def auc(p, y): r = pd.Series(np.asarray(p)).rank().values; y = np.asarray(y); n1 = y.sum(); return round((r[y].sum() - n1 * (n1 + 1) / 2) / n1 / (len(y) - n1), 4)
def w7(D):
    import swing
    c = pd.DataFrame(D['c']).ffill(limit=5).values; o = D['o']; T, N_ = c.shape; U = D['elig'] & AB(D['adv'], D['mc']) & (D['raw_c'] >= 20); U[:242] = False; t, j = np.where(U); days = np.where(np.isin(D['dates'].year, list(TEST)))[0]
    vd = pd.Series(D['atr'][t, j] / D['c'][t, j]).groupby(t).rank(pct=True).mul(9.999).fillna(0).astype(int).values; VD = np.full((T, N_), -1); VD[t, j] = vd
    F0 = pd.DataFrame({f'b{m}': c[t, j] / c[t - m, j] - 1 for m in LAGS}); F1 = pd.DataFrame({f'b{m}': c[t - 1, j] / c[t - 1 - m, j] - 1 for m in LAGS}); fe = list(F0)
    for skip, F in ((0, F0), (1, F1)):
        for H in (1, 5, 10):
            if skip and H != 5: continue
            y = np.full(len(t), np.nan); a = t + 1 + H < T; y[a] = o[t[a] + 1 + H, j[a]] / o[t[a] + 1, j[a]] - 1; raw = y.copy(); y = (pd.Series(y) - pd.Series(y).groupby(t).transform('median')).values; q = F.copy(); q['t'] = t; q['j'] = j
            for kind in ('boosting', 'forest'):
                if have('W7_ML_DAILY_RANK', f'{kind} H={H}', 2, ' skip1' if skip else ''): continue
                p = wf(q, fe, y, kind, D, purge=H + 1); ok = np.isfinite(p) & np.isfinite(y); S = np.full((T, N_), np.nan); v = np.isfinite(p); S[t[v], j[v]] = p[v]; print(f'W7 H={H} {kind} skip={skip} AUC', auc(p[ok], y[ok] > 0), flush=True)
                for N in (2, 5):
                    M = np.full((T, N_), np.nan); rec_ = []                                     # top N per day among names not picked in the last H decision days
                    for s in range(days[0] - 1, days[-1]):
                        x = S[s].copy(); [x.__setitem__(z, np.nan) for z in rec_[-H:]]; k = np.where(np.isfinite(x))[0]; k = k[np.argsort(-x[k])][:N]; rec_.append(k); M[s, k] = x[k]
                    um = pd.Series(raw).groupby(t).mean(); vm = pd.Series(raw).groupby([t, vd]).mean(); n0 = len(ROWS)
                    for nm, lv, mu in LV:
                        b = swing.run(D, M, K=N * H, hold=H, level=lv, mult=mu, start='2017-01-01'); b0 = swing.run(D, M, K=N * H, hold=H, level='opt', mult=0., start='2017-01-01') if nm == 'base' else b0; r = pd.Series(b['r'].values, days); rg = pd.Series(b0['r'].values, days); G = b['tr'].rename(columns={'t_in': 't'}); G = G[G.why != 8].copy(); G['gross'] = G.p_out / G.p_in - 1; G['u'] = um.reindex(G.t - 1).values; G['vm'] = vm.reindex(pd.MultiIndex.from_arrays([G.t - 1, VD[G.t - 1, G.j.astype(int)]])).values; G = G[np.isfinite(G.u) & np.isfinite(G.vm)]
                        show(rec(D, 'W7_ML_DAILY_RANK', f'{kind} H={H} N={N}' + (' skip1' if skip else ''), 'cash', nm, r, rg, G, b['s']['expo'], ctl(D, G, H), lag=H))
                    append(ROWS[n0:])
def w7check(D, H=5, kind='forest', seeds=(0, 1, 2, 3)):
    """replicates of ONE already chosen W7 cell with other random seeds, the seed average, and the edge by daily rank. Not used for selection; printed, not added to the grid."""
    import swing
    c = pd.DataFrame(D['c']).ffill(limit=5).values; o = D['o']; T, N_ = c.shape; U = D['elig'] & AB(D['adv'], D['mc']) & (D['raw_c'] >= 20); U[:242] = False; t, j = np.where(U); days = np.where(np.isin(D['dates'].year, list(TEST)))[0]; q = pd.DataFrame({f'b{m}': c[t, j] / c[t - m, j] - 1 for m in LAGS}); fe = list(q); y = np.full(len(t), np.nan); a = t + 1 + H < T; y[a] = o[t[a] + 1 + H, j[a]] / o[t[a] + 1, j[a]] - 1; ex = y - pd.Series(y).groupby(t).transform('mean').values; lab = y - pd.Series(y).groupby(t).transform('median').values; q['t'] = t; q['j'] = j; P = []
    for sd in list(seeds) + ['avg']:
        if sd == 'avg': p = np.mean(P, axis=0)
        else:
            fn = f'{W}/mlg_w7seed_{kind}{H}_{sd}.npy'; p = np.load(fn) if os.path.exists(fn) else wf(q, fe, lab, kind, D, purge=H + 1, seed=sd); np.save(fn, p); P.append(p)
        v = np.isfinite(p); S = np.full((T, N_), np.nan); S[t[v], j[v]] = p[v]; rk = pd.Series(p[v]).groupby(t[v]).rank(ascending=False).values; e_ = 1e4 * ex[v]; print('seed', sd, 'excess bp by daily rank', {b: round(np.nanmean(e_[(rk > a) & (rk <= b)]), 1) for a, b in ((0, 1), (1, 2), (2, 3), (3, 5), (5, 10), (10, 20), (20, 50))}, flush=True)
        for N in (2, 5):
            M = np.full((T, N_), np.nan); rec_ = []
            for s in range(days[0] - 1, days[-1]):
                x = S[s].copy(); [x.__setitem__(z, np.nan) for z in rec_[-H:]]; k = np.where(np.isfinite(x))[0]; k = k[np.argsort(-x[k])][:N]; rec_.append(k); M[s, k] = x[k]
            out = []
            for lv in ('base', 'opt'): b = swing.run(D, M, K=N * H, hold=H, level=lv, start='2017-01-01'); r = pd.Series(b['r'].values, D['dates'][days]); out.append((lv, round(100 * (np.exp(np.log1p(r).mean()) - 1), 3), b['s']['by_year']))
            print('   N', N, out, 'gross bp', round(b['s']['gross_bp'], 1), flush=True)
# ---------- M1: trade the minute-snapshot model ----------
YC = {'60': 'y60', 'c': 'yc', '2': 'y2d', '5': 'y5d'}; HOLD = {'60': 0, 'c': 1, '2': 2, '5': 5}; hz = lambda k: '60' if k.startswith('60') else k[0]
FIX = (4, 34, 64)
def m1cand(D):
    """keeps, for every test year, the snapshots any rule could trade (p above the loosest training quantile, p above cost, or top 15 at a fixed time) plus three benchmarks measured on ALL eligible names at the same moment: um = mean, vm = mean of names in the same ATR% decile"""
    f = f'{W}/mlg_cand.parquet'
    if os.path.exists(f): return pd.read_parquet(f)
    th = pd.read_csv(f'{W}/mlg_p_thr.csv').set_index(['label', 'year']); R = []
    for ty in TEST:
        q = pd.read_parquet(f'{W}/mlg_f{ty}.parquet', columns=['t', 'j', 'tod', 'm_in', 'p_in', 'm60', 'x60', 'pcls', 'play', 'adv', 'mc', 'atrp', 'lpx', 'gap', 'dopen', 'y60', 'yc', 'y2d', 'y5d']); P = pd.read_parquet(f'{W}/mlg_p{ty}.parquet'); assert (P.t.values == q.t.values).all() and (P.j.values == q.j.values).all() and (P.tod.values == q.tod.values).all()
        q['pxm'] = np.exp(q.lpx) * (1 + q.gap) * (1 + q.dopen); q['rt'] = (I.side_cost(q.pxm, q.adv, q.mc, q.tod + 1, 'market', 'base', 1e4, q.play) * 2).astype('float32'); q['vd'] = (q.groupby(['t', 'tod']).atrp.rank(pct=True) * 9.999).fillna(0).astype('int8'); g1, g2 = q.groupby(['t', 'tod']), q.groupby(['t', 'tod', 'vd']); q['nu'] = g1.p_in.transform('size').astype('int32'); keep = np.zeros(len(q), bool)
        for a in YC.values(): q['um_' + a] = g1[a].transform('mean').astype('float32'); q['vm_' + a] = g2[a].transform('mean').astype('float32')
        for k in LBL:
            p = P['p_' + k]; q['p_' + k] = p; keep |= (p > th.loc[(k, ty), 'q0.95' if k.endswith('r') else 'q0.99']).values; q['z_' + k] = sum((p > th.loc[(k, ty), f'q{x}']).astype('int8') for x in QS).astype('int8')
            if (k, ('cost', 0), 5, 'cash') in M1GRID: keep |= (p > q.rt).values
            if k.endswith('x'): fx = q.tod.isin(FIX).values; rk = p[fx].groupby([q.t[fx], q.tod[fx]]).rank(ascending=False); z = np.zeros(len(q), bool); z[np.where(fx)[0]] = rk.values <= 15; keep |= z
        R.append(q[keep]); print('cand', ty, keep.sum(), 'of', len(q), flush=True); del q, P; gc.collect()
    q = pd.concat(R, ignore_index=True); q.to_parquet(f); return q
def pick(z, K, H):
    """z = signals sorted by (t, tod, -score). first signal per name and day; at most K a day in time order; a name still held from an earlier day is skipped"""
    t, j = z.t.values, z.j.values; out = np.zeros(len(z), bool); held = {}; cur = -1; n = 0
    for i in range(len(z)):
        if t[i] != cur: cur = t[i]; n = 0
        if n < K and held.get(j[i], -1) < t[i]: out[i] = True; n += 1; held[j[i]] = t[i] + max(H, 1) - 1
    return z[out]
def multi(D, id, params, G0, K, H, days, key):
    """H-day hold: each day may spend 1/H of equity on K names (1/(K*H) each) from settled cash; sold at the closing print of session t+H-1, proceeds usable the next session"""
    if '_ff' not in D: D['_ff'] = pd.DataFrame(D['c']).ffill().values
    C = D['_ff']; dmax = days[-1]; out = []; byt = {t: g for t, g in G0.groupby('t')}; RG = None
    for nm, lv, mu in [('gross', 'base', 0.)] + LV:
        cash = E = 5e4; pos = []; r = []; TR = []; dep = []
        for d in days:
            E0 = E; settled = cash; new = 0.
            if d in byt:
                g = byt[d]; ci = mu * I.side_cost(g.p_in, g.adv, g.mc, g.m_in, 'market', lv, 5e4 / K / H, g.play)
                for (t, j, pin, pc, adv, mc, u, vm), c in zip(g[['t', 'j', 'p_in', 'pcls', 'adv', 'mc', 'u', 'vm']].values, ci):
                    no = min(E0 / K / H, settled / (1 + c))
                    if no < .25 * E0 / K / H: continue
                    settled -= no * (1 + c); pos.append([int(t), int(j), no, pc / pin, c, adv, mc, u, vm])
            v = 0.; keep = []
            for p in pos:
                t, j, no, x, c = p[:5]; q = no * x * C[d, j] / C[t, j]
                if d > D['lastidx'][j]: q *= 1 - D['haircut'][j]
                if d >= t + H - 1:
                    co = mu * float(I.side_cost(D['raw_c'][d, j] if np.isfinite(D['raw_c'][d, j]) else 20., p[5], p[6], 389, 'close', lv, 5e4 / K / H)); new += q * (1 - co); TR.append((t, d, j, q / no - 1, q * (1 - co) / (no * (1 + c)) - 1, p[7], p[8]))
                else: v += q; keep.append(p)
            pos = keep; dep.append(sum(p[2] for p in pos) / E0 if H > 1 else 0); cash = settled + new; E = cash + v; r.append(E / E0 - 1)
        r = pd.Series(r, days)
        if nm == 'gross': RG = r; continue
        G = pd.DataFrame(TR, columns=['t', 't_out', 'j', 'gross', 'net', 'u', 'vm']); a = rec(D, id, params, 'cash', nm, r, RG, G, len(G) / K / len(days), ctl(D, G, H - 1), lag=H - 1); out.append(a); nm != 'base2x' and show(a)
    return out, G
def recyc(D, z, k, nme, K, days):
    """60-minute exits with proceeds reusable from the next minute (margin-type account, no borrowing): at most K open, a name is not bought again before its last exit"""
    z = z.sort_values(['t', 'tod', 'p_' + k], ascending=[True, True, False]); t, j, e, x = z.t.values, z.j.values, z.m_in.values, z.m60.values; ok = np.zeros(len(z), bool); op = []; cur = -1
    for i in range(len(z)):
        if t[i] != cur: cur = t[i]; op = []
        op = [o for o in op if o[1] >= e[i]]
        if len(op) < K and all(o[0] != j[i] for o in op): ok[i] = True; op.append((j[i], x[i]))
    z = z[ok].copy(); z['score'] = z['p_' + k]; z['u'] = z.um_y60; z['vm'] = z.vm_y60; z['m_in'] = z.m_in.astype(int); z['m_out'] = z.m60.astype(int); z['p_out'] = z.x60
    return intraday(D, 'M1_MINUTE_SNAPSHOT', nme, z[['t', 'j', 'm_in', 'm_out', 'p_in', 'p_out', 'score', 'adv', 'mc', 'play', 'u', 'vm']], K, days, mode='recycle', out='market', extra=lambda G: ctl(D, G))
def ctl(D, G, lag=0):
    """what random eligible names bought at the same moments earned (univ), and the part left for stock selection (exc), also against names of the same volatility (exc_vol); the same outside 15 Feb - 30 Apr 2020"""
    if not len(G): return {}
    dt = D['dates'][G.t.values]; o = ~((dt >= '2020-02-15') & (dt <= '2020-04-30')); e, w = G.gross - G.u, G.gross - G.vm; return dict(univ_bp=1e4 * G.u.mean(), exc_bp=1e4 * e.mean(), exc_t=tday(e, G.t, lag), exc_vol_bp=1e4 * w.mean(), exc_vol_t=tday(w, G.t, lag), days_traded=G.t.nunique(), crash_share=1 - o.mean(), gross_bp_exC=1e4 * G.gross[o].mean(), univ_bp_exC=1e4 * G.u[o].mean(), exc_bp_exC=1e4 * e[o].mean(), exc_t_exC=tday(e[o], G.t[o], lag), exc_vol_bp_exC=1e4 * w[o].mean(), exc_vol_t_exC=tday(w[o], G.t[o], lag))
def m1cell(D, q, k, rule, K, days, mode='cash'):
    """k label, rule ('q', quantile) | ('cost', 0) | ('at', bar)"""
    h = hz(k); a = YC[h]; H = HOLD[h]; p = 'p_' + k; s = q[p] > q.rt if rule[0] == 'cost' else (q.tod == rule[1]) if rule[0] == 'at' else q['z_' + k] > QS.index(rule[1]); z = q[s & np.isfinite(q[a])].copy(); z['score'] = z[p] - (z.rt if rule[0] == 'cost' else 0); z['u'] = z['um_' + a]; z['vm'] = z['vm_' + a]; z = pick(z.sort_values(['t', 'tod', 'score'], ascending=[True, True, False]), K, H); nme = f'{k} {rule[0]}={rule[1]} K={K}'
    if mode == 'recycle': return recyc(D, q[s & np.isfinite(q[a])], k, nme, K, days)
    if H > 1: return multi(D, 'M1_MINUTE_SNAPSHOT', nme, z, K, H, days, k)
    z['m_in'] = z.m_in.astype(int); z['m_out'] = (z.m60 if h == '60' else 0 * z.m60 + 389).astype(int); z['p_out'] = z.x60 if h == '60' else z.pcls
    return intraday(D, 'M1_MINUTE_SNAPSHOT', nme, z[['t', 'j', 'm_in', 'm_out', 'p_in', 'p_out', 'score', 'adv', 'mc', 'play', 'u', 'vm']], K, days, out='market' if h == '60' else 'close', extra=lambda G: ctl(D, G))
M1GRID = [(k, ('q', x), 5, 'cash') for k in LBL for x in ((.95, .99) if k.endswith('r') else (.99, .999))] + [(k, ('q', .99), 10, 'cash') for k in ('60r', '60x', 'cr', 'cx')] + [(k, ('cost', 0), 5, 'cash') for k in ('60r', 'cr', '60x', 'cx', '2x', '5x')] + [('cx', ('at', 4), 5, 'cash'), ('cx', ('at', 34), 5, 'cash'), ('2x', ('at', 34), 5, 'cash'), ('5x', ('at', 34), 5, 'cash'), ('60x', ('cost', 0), 5, 'recycle')]
def m1(D):
    q = m1cand(D); days = np.where(np.isin(D['dates'].year, list(TEST)))[0]; done = pd.read_csv(OUT).query("id=='M1_MINUTE_SNAPSHOT'") if os.path.exists(OUT) else pd.DataFrame(dict(params=[], mode=[])); done = set(zip(done.params, done['mode']))
    for k, rule, K, mode in M1GRID:
        if (f'{k} {rule[0]}={rule[1]} K={K}', mode) in done: continue
        n0 = len(ROWS); m1cell(D, q, k, rule, K, days, mode); append(ROWS[n0:])
def have(id, head, n, tail=''):
    if not os.path.exists(OUT): return False
    p = pd.read_csv(OUT).query('id==@id').params.unique(); return sum(x.startswith(head + ' ') and x.endswith(tail or '') and ('skip1' in x) == bool(tail) for x in p) >= n
def random_control(D, n=200):
    """same simulator, same costs, same number of names, but names drawn at random from the same universe (and from the same ATR% decile as the model's picks). W7 forest H=5 N=2 and D5 boosting N=5 bar=1"""
    import swing
    rng = np.random.default_rng(0); T, N_ = D['c'].shape; U = D['elig'] & AB(D['adv'], D['mc']) & (D['raw_c'] >= 20); U[:242] = False; days = np.where(np.isin(D['dates'].year, list(TEST)))[0]; f = lambda x: 100 * (np.exp(np.log1p(x).mean()) - 1); at = np.where(U, D['atr'] / D['c'], np.nan); vd = np.floor(pd.DataFrame(at).rank(axis=1, pct=True).values * 9.999); G = pd.read_parquet(f'{W}/mlg_tr/W7_forest_H=5_N=2_cash.parquet'); R0 = pd.read_parquet(f'{W}/mlg_tr/W7_forest_H=5_N=2_cash.r.parquet').r; act = f(R0); by = {t: g.j.values.astype(int) for t, g in G.groupby('t')}
    for nm in ('any name', 'same volatility decile'):
        o = []
        for _ in range(n):
            M = np.full((T, N_), np.nan)
            for t, js in by.items():
                for j in js:
                    c = np.where(U[t - 1] & (True if nm == 'any name' else vd[t - 1] == vd[t - 1, j]))[0]; M[t - 1, rng.choice(c)] = 1.
            o.append(f(swing.run(D, M, K=10, hold=5, level='base', start='2017-01-01')['r']))
        o = np.array(o); print(f'W7 forest H=5 N=2 net {act:+.3f} | random {nm}: mean {o.mean():+.3f} sd {o.std():.3f} max {o.max():+.3f} share of random books >= model {np.mean(o >= act):.3f}', flush=True)
    c = pd.DataFrame(D['c']).ffill(limit=5).values; ew = pd.Series([np.nanmean(c[t, U[t - 1]] / c[t - 1, U[t - 1]] - 1) for t in days], days); spy = pd.Series(D['SPY'].pct_change().values[days], days); print(f'hold the whole A/B universe equal weight, no cost: {f(ew):+.3f} a day | SPY {f(spy):+.3f}')
    for nm in ('W7_forest_H=5_N=2_cash', 'W7_forest_H=5_N=2_skip1_cash', 'W7_boosting_H=5_N=2_cash', 'W7_forest_H=10_N=2_cash', 'M1_60x_cost=0_K=5_cash', 'M1_60x_cost=0_K=5_recycle', 'M1_60r_q=0.99_K=5_cash'):
        x = pd.read_parquet(f'{W}/mlg_tr/{nm}.r.parquet').r; X = np.c_[np.ones(len(x)), ew.values]; b = np.linalg.lstsq(X, x.values, rcond=None)[0]; e = x.values - X @ b; V = np.linalg.inv(X.T @ X); S = (X * e[:, None]).T @ (X * e[:, None]); print(f'{nm}: beta to universe {b[1]:.2f}, daily alpha net {100*b[0]:+.3f}% (t {b[0]/np.sqrt((V @ S @ V)[0,0]):.2f})', flush=True)
    q = d5data(D); q['p'] = pd.read_parquet(f'{W}/mlg_d5p_boosting.parquet').p; q = q[np.isfinite(q.p)].copy(); q['c'] = I.side_cost(q.p1, q.adv, q.mc, q.m1, 'market', 'base', 1e4, q.play) + I.side_cost(q.p1, q.adv, q.mc, 389, 'close', 'base', 1e4); q['n'] = q.cl / q.p1 - 1 - q.c; a = q.sort_values(['t', 'p'], ascending=[True, False]).groupby('t').head(5).groupby('t').n.mean(); o = []
    for _ in range(n): q['z'] = rng.random(len(q)); o.append(f(q.sort_values(['t', 'z']).groupby('t').head(5).groupby('t').n.mean()))
    o = np.array(o); print(f'D5 boosting N=5 bar=1 net {f(a):+.3f} | random 5 names: mean {o.mean():+.3f} sd {o.std():.3f} max {o.max():+.3f} share >= model {np.mean(o >= f(a)):.3f}')
def report(D):
    x = pd.read_csv(OUT); x['gap_to_030'] = x.day_net - .30; x['gap_to_016'] = x.day_net - .16; x.round(4).to_csv(OUT, index=False); pd.set_option('display.width', 250); c = x[x['mode'] == 'cash']; print('cells', x.drop_duplicates(['id', 'params', 'mode']).shape[0])
    for i, g in c.groupby('id'):
        b, o, b2 = (g[g.level == l].set_index('params') for l in ('base', 'opt', 'base2x')); k = b.day_net.idxmax(); ys = [f'y{y}' for y in range(2017, 2021)]; print(f"== {i}: cells {len(b)} median net base {b.day_net.median():+.3f} opt {o.day_net.median():+.3f} base2x {b2.day_net.median():+.3f} gross {b.day_gross.median():+.3f} | share net>0 base {(b.day_net > 0).mean():.2f} opt {(o.day_net > 0).mean():.2f} base2x {(b2.day_net > 0).mean():.2f} | cells >=0.16: base {(b.day_net >= .16).sum()} opt {(o.day_net >= .16).sum()} | best opt {o.day_net.idxmax()} {o.day_net.max():+.3f} best gross {b.day_gross.max():+.3f}")
        print('   best base', k, b.loc[k, ['day_net', 'day_gross', 'CAGR', 'DD', 'sharpe', 'trades', 'per_day', 'win', 'gross_bp', 'net_bp', 't_stat', 'breakeven_bp_side', 'deployment', 'ex_crash', 'ex_top5', 'ex_top5_stocks', 'univ_bp', 'exc_bp', 'exc_t', 'exc_vol_bp', 'exc_vol_t', 'exc_bp_exC', 'exc_t_exC', 'exc_vol_bp_exC', 'exc_vol_t_exC'] + ys].to_dict(), 'opt', o.day_net[k], '2x', b2.day_net[k])
    b = c[c.level == 'base']; print('all cells: excess over universe > 0 in', (b.exc_bp > 0).mean().round(2), 'of cells; exc_t>3 in', (b.exc_t > 3).sum(), '| excess over same-volatility names >0 in', (b.exc_vol_bp > 0).mean().round(2))
def append(rows):
    n = pd.DataFrame(rows)
    if os.path.exists(OUT): n = pd.concat([pd.read_csv(OUT), n])
    n.drop_duplicates(['id', 'params', 'mode', 'level'], keep='last').round(4).to_csv(OUT, index=False)
if __name__ == '__main__':
    S = sys.argv[1]; D = lib.load(design=True) if S != 'm1fit' else None
    if S == 'leak':
        for y in (2016, 2020):
            a = build(y, D, None, 6)
            for cut in (4, 34, 154, 304):
                b = build(y, D, cut, 6); m1_, m2_ = a[a.tod == cut], b[b.tod == cut]; q = m1_.merge(m2_, on=['t', 'j', 'tod'], suffixes=('', '_b')); d = {k: float(np.nanmax(np.abs(q[k] - q[k + '_b']))) for k in FN if k != 'tod'}; nn = max(int((q[k].isna() != q[k + '_b'].isna()).sum()) for k in FN if k != 'tod'); print(y, cut, 'rows', len(m1_), len(m2_), len(q), 'max feature change', max(d.values()), max(d, key=d.get), 'nan mismatches', nn, '| label change', float(np.nanmean(np.abs(q.yc - q.yc_b))), flush=True)
    if S == 'build':
        for y in YRS: t0 = time.time(); build(y, D); gc.collect(); print(' sec', round(time.time() - t0), flush=True)
    if S == 'm1fit': m1fit(D)
    if S == 'd5': d5(D)
    if S == 'w7': w7(D)
    if S == 'm1': m1(D)
    if S == 'd5lim': d5lim(D)
    if S == 'w7check': w7check(D)
    if S == 'random': random_control(D)
    if S == 'report': report(D)
