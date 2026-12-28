"""EXECUTION of the second hybrid: which orders go into the opening / closing auction, what they cost, and which v1 clock times change.   import execution as E   (importing it sets lab.AUC to the values below)
AUC        share of the half-spread charged on top of the auction price ('moo' 1.0, 'moc' 0.5; impact, commission and VAT as before). ADV_OPEN: names under $100M a day keep the v1 cost at the open (2 half-spreads)
upgrade(D, trades)           dict of v1 trades (lab.v1) -> the same dict with everything recommended below
auction(D, trades, style)    trades of a style -> auction orders where the decision was final before the cut-offs (market-on-open 09:28, market-on-close 15:50, whole shares only)
night(D, K, breadth)         the overnight sleeve chosen at 15:30 (v1: at 15:50, too late for a closing-auction order), bought at 15:50 with a market order, sold in the opening auction. K=1, breadth=None = v1 'night'; K=2, breadth=.5 = v1 'calm'. entry='moc': closing auction instead (worse in every era)
scalp32(D, trades)           the panic purchases of v1 'scalp' at 09:32 instead of 09:35, signal rebuilt from names that traded in the first minute only; needs the minute matrices of minutes2.py
sooner(D, trades, style)     day / swing / burst purchases at 09:31-09:33: research only, no proven gain (v1's repair of odd opening prints looks at 09:35)
python3 execution.py fit ERA   predictions at 15:30 (cached, 5-17 min)      python3 execution.py table ERA   before / after per style and for the whole account      python3 execution.py trunc   no-look-ahead tests"""
import os, sys; HERE = os.path.dirname(os.path.abspath(__file__)); sys.path[:0] = [HERE]
import numpy as np, pandas as pd, lab as B, sleeves as Z, s_swing as W, s_scalp as SC, two_events as V; A, P, X, M = B.A, B.P, B.X, Z.M; S = A.SLOT; W30 = f'{B.OUT}/exec/ml'; CL = f'{B.OUT}/exec/mm_'
AUC = dict(moo=1., moc=.5); ADV_OPEN = 1e8; B.AUC.update(AUC); EVENING = ('night', 'calm', 'momentum', 'long')                 # styles whose sale at the open is decided the evening before
# ------------------------------------------------ orders
def auction(D, trades, style, early=False, adv_open=ADV_OPEN, hold=40):
    """night calm momentum long   sale in the opening print: 'moo' if the name trades >= adv_open a day (known the evening before)
    day     sold in the closing auction instead of at 15:50: the money of a 15:50 sale could not buy in the closing auction either      scalp   its 15:30-to-close leg leaves in the closing auction
    swing   only the scheduled sale after `hold` sessions; its stop is seen at 15:50, its sale at the open is triggered by a pre-market signal that may come after 09:28: both keep the v1 kind      burst   nothing: its 15:30 money pays for the overnight purchase
    early=True: the PURCHASE at the close was decided by 15:45 at the latest -> 'moc'. Never set it for trades chosen on the 15:50 price"""
    x = trades.copy()
    if not len(x): return x
    T = len(D['dates']); j = x.j.values.astype(int); to = np.minimum(x.t_out.values.astype(int), T - 1); so, ko = x.s_out.values.copy(), x.k_out.values.copy()
    if style in EVENING: q = (so == 0) & (ko == 'open') & (np.nan_to_num(np.asarray(D['adv'])[to - 1, j]) >= adv_open); x.loc[q, 'k_out'] = 'moo'
    if style in ('scalp', 'day'): q = (so == 7) & (ko == 'close'); x.loc[q, 'k_out'] = 'moc'
    if style == 'day': p = np.asarray(D['c'])[to, j].astype(float); q = (so == 6) & np.isfinite(p) & (x.t_out.values < T); x.loc[q, 'px_out'] = p[q]; x.loc[q, 's_out'] = 7; x.loc[q, 'k_out'] = 'moc'
    if style == 'swing': q = (so == 7) & (ko == 'close') & (x.t_out - x.t_in >= hold).values; x.loc[q, 'k_out'] = 'moc'
    if early: q = (x.s_in == 7).values & (x.k_in == 'close').values; x.loc[q, 'k_in'] = 'moc'
    return x
def clock(D, k): return np.load(f"{CL}{D['era']}/{k}.npy", mmap_mode='r')
def scalp32(D, trades, k='p0932', kind='stop', mk=-.02):
    """v1 'scalp' with its morning leg bought at 09:32 (cost 3 half-spreads: the first minutes are wider). Average opening gap and the ranking use only names with a trade in the 09:30 minute and the raw opening print (v1 repairs odd prints with the 09:35 price, here with the 09:30 close); the afternoon leg stays, sold in the closing auction"""
    P_ = V.prep(D); o, c0 = np.asarray(D['o'], 'f4'), np.asarray(clock(D, 'c0')); o = np.where(np.abs(np.log(o / c0)) > .2, c0, o); o = np.where(np.isfinite(np.asarray(clock(D, 'v0'))), o, np.nan); T, N = o.shape; g = np.full((T, N), np.nan, 'f4'); g[1:] = np.where(P_['E'][:-1] & (np.asarray(D['raw_c'], 'f4')[:-1] >= 3), o[1:] / P_['ff'][:-1] - 1, np.nan); a = np.zeros((T, N), 'f4'); a[1:] = np.nan_to_num(np.asarray(D['adv'], 'f4')[:-1]); q = np.where(a >= 2e7, np.clip(g, -.2, .2), np.nan); m = np.array([np.nanmean(x) if np.isfinite(x).sum() >= 50 else 0. for x in q]); y = SC.panic({**D, '_sg': (g, a, m)}, mk=mk); y = y[y.t_in >= D['dates'].searchsorted(pd.Timestamp(X.WIN[D['era']][0]))].copy()
    if len(y): p = np.asarray(clock(D, k))[y.t_in.values.astype(int), y.j.values.astype(int)].astype(float); z = np.isfinite(p); y.loc[z, 'px_in'] = p[z]; y.loc[z, 'k_in'] = kind
    return pd.concat([y, auction(D, trades[trades.s_in != 1], 'scalp')], ignore_index=True).sort_values(['t_in', 's_in'], kind='stable').reset_index(drop=True)
def sooner(D, trades, style, k='p0932', kind='open'):
    """purchase at clock price k instead of 09:35 (these rules need nothing later than the opening print). A name without a trade in the first minute keeps 09:35"""
    x = trades.copy()
    if not len(x) or style not in ('day', 'swing', 'burst'): return x
    t, j = x.t_in.values.astype(int), x.j.values.astype(int); p, v = np.asarray(clock(D, k))[t, j].astype(float), np.asarray(clock(D, 'v0'))[t, j]; q = (x.s_in == 1).values & np.isfinite(p) & np.isfinite(v); x.loc[q, 'px_in'] = p[q]; x.loc[q, 'k_in'] = kind; return x
# ------------------------------------------------ the overnight choice at 15:30
def panel30(D):
    """the panel as it looks to a rule that decides at 15:30: the 15:50 price is replaced by the 15:30 price"""
    if '_D30' not in D: Q = {k: v for k, v in D.items() if isinstance(k, str) and k[0] != '_'}; Q['p1550'] = np.asarray(D['p1530']); D['_D30'] = Q
    return D['_D30']
def features30(D, base):
    """feature matrix of two_ml with the nine same-day columns and the market's move so far taken at 15:30 instead of 15:50"""
    e = D['era']; n = f'{W30}/new_{e}'; os.makedirs(n, exist_ok=True); f = f'{W30}/{e}_X30.npy'
    if not os.path.exists(f):
        w = M.W; M.W = n
        try: M.build(e, panel30(D))
        finally: M.W = w
        x, y, s, q = np.load(f'{base}/{e}_X.npy', mmap_mode='r'), np.load(f'{n}/{e}_X.npy', mmap_mode='r'), np.load(f'{base}/{e}_S.npy'), np.load(f'{n}/{e}_S.npy'); assert y.shape == x.shape and np.allclose(s[:, :8], q[:, :8], equal_nan=True); z = np.array(x); z[43:] = y[43:]; np.save(f'{W30}/{e}_S30.npy', q); np.save(f, z)
        for k in os.listdir(n): os.remove(f'{n}/{k}')
    return np.load(f, mmap_mode='r'), np.load(f'{W30}/{e}_S30.npy')
def edge30(D):
    """two_ml.edge from what is known at 15:30: the v1 models (same training rows, seeds and target 15:50 -> next open, fitted on 15:50 features) read the features of 15:30. Obeys the walk-forward changes that lock_hybrid.models makes"""
    e = D['era']; base = M.W; d = f'{W30}/same'; os.makedirs(d, exist_ok=True); keep = M.W, M.gb_pred, M.relu_pred, dict(M._R), dict(M._RG); eras = [q for q in M.ERAS if q != e] + [e]
    for f in os.listdir(base):
        if any(f.startswith(f'{q}_') for q in eras) and '_P_' not in f and not f.endswith('_G.pkl') and not os.path.lexists(f'{d}/{f}'): os.symlink(f'{base}/{f}', f'{d}/{f}')
    def sw(fn):
        def g(era, *a, **k):
            R = M.rows(era); o = R['X'], R['S']; R['X'], R['S'] = features30(R['D'], base)
            try: return fn(era, *a, **k)
            finally: R['X'], R['S'] = o
        return g
    try: M.W = d; M._R.clear(); M._RG.clear(); M.rows(e, D); M.gb_pred, M.relu_pred = sw(keep[1]), sw(keep[2]); return M.edge(D)
    finally: M.W, M.gb_pred, M.relu_pred = keep[:3]; M._R.clear(); M._R.update(keep[3]); M._RG.clear(); M._RG.update(keep[4])
def night(D, K=1, breadth=None, entry='p1550', p=None, **k):
    """s_swing.night (same filters, same ranking cost) on the 15:30 predictions; sold in the opening auction where auction() allows it. k: a lo lim win skip power of s_swing.night"""
    p = edge30(D) if p is None else p; Q = panel30(D); e0 = M.edge; M.edge = lambda D: p
    try: x = W.night(Q, K=K, breadth=breadth, entry='c', **k)
    finally: M.edge = e0
    x = auction(D, x, 'night', early=entry == 'moc')
    if entry == 'p1550': q = np.asarray(D['p1550'])[x.t_in, x.j].astype(float); z = np.isfinite(q); x.loc[z, 'px_in'] = q[z]; x.loc[z, 's_in'] = 6
    return x
def upgrade(D, t, p=None):
    p = edge30(D) if p is None else p; q = {n: auction(D, x, n) for n, x in t.items()}; q['night'] = night(D, 1, None, p=p); q['calm'] = night(D, 2, .5, p=p)
    if len(t['scalp']):
        if os.path.exists(f"{CL}{D['era']}/c0.npy"): q['scalp'] = scalp32(D, t['scalp'])
        else: print(f"WARNING {D['era']}: no minute matrices (minutes2.py get / map), the scalp purchases stay at 09:35", flush=True)
    return q
def table(era):
    D = ready(era); t = B.v1(era); u = upgrade(D, t); w = pd.read_parquet(f'{B.S}/work/hyb_alloc/lock_{era}_universal_W.parquet').reindex(D['dates']).fillna(0.); g = lambda x: ({n: v for n, v in x.items() if n != 'calm' and len(v)}, w)
    for n in t:
        if len(t[n]): B.score(f'{n} v1', lambda D: t[n], eras=(era,), log='exec'); B.score(f'{n} FINAL execution', lambda D: u[n], eras=(era,), log='exec')
    B.score('hybrid v1', lambda D: g(t), eras=(era,), log='exec', idle=1., reserve=1.); B.score('hybrid FINAL execution', lambda D: g(u), eras=(era,), log='exec', idle=1., reserve=1.)
_RD = {}
def ready(era):
    """panel of an era with the walk-forward rules of the first version's locked runs (nineties: models of 2003-2020)"""
    if era in ('old', 'design'): assert 'nineties' not in _RD, 'one era per process: the nineties change the model code'; return B.load(era)
    if era in _RD: return _RD[era]
    a = sys.argv; sys.argv = ['x', era]
    try: import lock_hybrid as L; D = L.load(); L.models(D); _RD[era] = D; return D
    finally: sys.argv = a
# ------------------------------------------------ no-look-ahead tests
def trunc_orders():
    """auction() and sooner(): scramble what is unknown at the decision (dollar volume from the day of the sale on; closing print and 15:50 price of the purchase day) -> kinds, slots, days and names stay"""
    c = ['t_in', 's_in', 'j', 't_out', 's_out', 'k_in', 'k_out', 'score', 'w']; g = np.random.default_rng(5)
    for e in ('nineties', 'old', 'design'):
        D = B.load(e); t = B.v1(e); Q = {k: v for k, v in D.items() if isinstance(k, str) and k[0] != '_'}; n = 0; a = np.array(D['adv'], 'f4'); r = a * np.exp(g.normal(0, 2, a.shape)).astype('f4')
        for st, x in t.items():
            if not len(x): continue
            for d in np.unique(x.t_out)[::max(1, x.t_out.nunique() // 25)]:
                z = x[x.t_out == d]; b = a.copy(); d_ = min(int(d), len(a) - 1); b[d_:] = r[d_:]; Q['adv'] = b; u, v = auction(D, z, st), auction(Q, z, st); assert u[c].equals(v[c]), (e, st, d); n += len(z)
            if st in ('day', 'swing', 'burst') and os.path.exists(f'{CL}{e}'): y = sooner(D, x, st); k = [q for q in c if q != 'k_in']; assert y[k].equals(x[k]) and (y.px_in[x.s_in != 1] == x.px_in[x.s_in != 1]).all(), (e, st)
        print(e, 'orders: truncation test passed on', n, 'trades')
def trunc_scalp(days=4):
    """scalp32: on sample panic days the opening print of every name that had not traded in the first minute, and everything after 09:32 of that day and all later days, is scrambled -> same purchases at the same price"""
    g = np.random.default_rng(9)
    for e in ('nineties', 'old', 'design'):
        D = B.load(e); t = B.v1(e)['scalp']; a = scalp32(D, t); a = a[a.s_in == 1]; d = np.unique(a.t_in); v0 = np.isfinite(np.asarray(clock(D, 'v0')))
        for q in d[np.linspace(0, len(d) - 1, days).astype(int)]:
            q = int(q); C = {k: v for k, v in D.items() if isinstance(k, str) and k[0] != '_'}
            for k in 'o h l c v dv raw_c p0935 p1000 p1030 p1200 p1530 p1550 adv'.split(): z = np.array(D[k], 'f8' if k in ('o', 'c') else 'f4'); s = z[q:] * np.exp(g.normal(0, .2, z[q:].shape)); s[0] = np.where(v0[q], z[q], s[0]) if k == 'o' else s[0]; z[q:] = s; C[k] = z
            b = scalp32(C, t); b = b[(b.s_in == 1) & (b.t_in == q)]; u = a[a.t_in == q]; assert list(u.j) == list(b.j) and np.allclose(u.px_in, b.px_in) and np.allclose(u.w, b.w), (e, q, list(u.j), list(b.j))
        print(e, 'scalp32: truncation test passed on', days, 'panic days of', len(d))
def trunc(n=900, cut=800, names=1500):
    """first n days of the old panel; from 15:30 of day `cut` on everything is scrambled (15:50 price, close, high, low, volume, dollar volume, screen, all later days). 15:30 features, predictions and overnight choices up to `cut` must not move; the sale of day `cut`'s open must stay"""
    import shutil; global W30; D = P.load('old'); jx = np.sort(np.argsort(-np.nan_to_num(np.asarray(D['adv'][:n])).sum(0))[:names]); g = np.random.default_rng(1); keep = W30, M.W, M.ERAS; M.ERAS = []; root = f'{B.OUT}/exec/trunc'; shutil.rmtree(root, ignore_errors=True); out = []
    for era in ('ta', 'tb'):
        Q = {}
        for k, v in D.items():
            if not isinstance(k, str) or k[0] == '_': continue
            a = v.iloc[jx].reset_index(drop=True) if k == 'meta' else np.array(v[:n][:, jx]) if getattr(v, 'ndim', 0) == 2 else np.asarray(v)[jx] if k in ('lastidx', 'haircut') else v.iloc[:n].copy() if k in ('SPY', 'SPUS', 'QQQ') else v[:n] if k == 'dates' else v
            if era == 'tb' and getattr(a, 'ndim', 0) == 2 and k != 'meta': s = cut + 1 if k in 'o pc pre_c pre_v p0935 p1000 p1030 p1200 p1530'.split() else cut; z = a[s:]; a[s:] = g.permuted(z, axis=1) if z.dtype == bool else z * np.exp(g.normal(0, .2, z.shape))
            if era == 'tb' and k in ('SPY', 'QQQ'): a.iloc[cut:] *= 1.3
            Q[k] = a
        Q['era'] = era; P._C[era] = Q; W30 = f'{root}/{era}/x'; M.W = f'{root}/{era}/m'; os.makedirs(M.W); os.makedirs(W30); r = M.rows(era, Q); p = edge30(Q); m = r['t'] < cut; F = features30(Q, M.W)[0][:, m]; x = night(Q, K=2, p=p); x = x[x.t_in <= cut]; out.append((np.array(F), r['t'][m], r['j'][m], p[m], x))
    W30, M.W, M.ERAS = keep; shutil.rmtree(root); a, b = out; assert np.array_equal(a[1], b[1]) and np.array_equal(a[2], b[2]) and np.array_equal(a[0], b[0]), 'features'; assert np.array_equal(a[3], b[3], equal_nan=True), 'predictions'; c = ['t_in', 's_in', 'j', 'k_in', 'score', 'w']; assert a[4][c].reset_index(drop=True).equals(b[4][c].reset_index(drop=True)), 'choices'
    e = a[4].t_out <= cut; assert np.allclose(a[4][e][['px_out', 't_out']], b[4][e.values][['px_out', 't_out']]), 'sales'; print('truncation test passed: rows', len(a[3]), 'predicted on the last day', int(np.isfinite(a[3][a[1] == cut - 1]).sum()), 'trades', len(a[4]), 'on the last day', int((a[4].t_in == cut).sum()))
if __name__ == '__main__' and sys.argv[1] == 'fit':
    import time; t0 = time.time(); D = ready(sys.argv[2]); p0 = M.edge(D); p = edge30(D); k = np.isfinite(p) & np.isfinite(p0); print(sys.argv[2:], 'rows', len(p), 'correlation of the predicted edges 15:30 / 15:50', round(np.corrcoef(p[k], p0[k])[0, 1], 4), 'seconds', round(time.time() - t0), flush=True)
if __name__ == '__main__' and sys.argv[1] == 'trunc': trunc_orders(); trunc_scalp(); trunc()
if __name__ == '__main__' and sys.argv[1] == 'table': table(sys.argv[2])
