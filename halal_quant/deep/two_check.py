"""Sceptic's re-implementation of the rules found by the two-era search (families events, winners, ml). Written from the descriptions, not from the code; nothing after 2020-12-31 is read.
load(era)      'old' = the REBUILT 2003-2013 panel (small_old2: splits confirmed by an independent file, steps neutralised), 'old1' = the panel the rules were found on, 'design' unchanged
sim(D, tr, K)  my own cash-account simulator (python loop, dollars); beat(D) / sameday(D) -> daily returns, trades; trend(D) and night(era, ml_edge(era), K) -> trades for sim
ml: two_check.py ml_x old|design (features), ml_fit a|b|c SEED (one tree model, walk-forward by year; repeat until it exits 0), rr SEED (random hinge ridge)"""
import os, sys; HERE = os.path.dirname(os.path.abspath(__file__)); sys.path[:0] = [HERE]
import two as X, numpy as np, pandas as pd, pickle, warnings; warnings.filterwarnings('ignore'); X.FAMILY = 'check'
S = X.K.S; OUT = f'{S}/work/two_check'; os.makedirs(OUT, exist_ok=True)
ANN = {'old': f'{S}/work/deep_filings_earnings_old/ann.parquet', 'old1': f'{S}/work/deep_filings_earnings_old/ann.parquet', 'design': f'{S}/work/deep_filings_earnings/ann.parquet'}
WIN = {'old': X.WIN['old'], 'old1': X.WIN['old'], 'design': X.WIN['design']}
def load(era):
    p = {'old': 'small_old2', 'old1': 'small_old', 'design': 'small_design'}[era]; e = 'design' if era == 'design' else 'old'
    D = {k: np.load(f'{S}/{p}/{k}.npy', mmap_mode='r') for k in X.KEYS[e] + X.K.BOOL}; D.update(pickle.load(open(f'{S}/{p}/small.pkl', 'rb'))); D['era'] = e; D['tag'] = era; assert D['dates'][-1] <= pd.Timestamp('2020-12-31'); return D
def stats(r, n=0):
    e = (1 + r).cumprod(); return dict(day=round(100 * (np.exp(np.log1p(r).mean()) - 1), 3), DD=round(100 * (e / np.maximum(e.cummax(), 1) - 1).min()), sh=round(r.mean() / r.std() * 252 ** .5, 2), n=n, years={int(y): round(100 * (np.exp(np.log1p(k).mean()) - 1), 3) for y, k in r.groupby(r.index.year)})
def sim(D, tr, K, recycle=True, mult=1., start=None, end=None, cash=5e4, part=.01):
    """tr: t_in t_out j px_in px_out c_in c_out score, clock_in / clock_out = minutes (570 open, 575, 950, 960 close). Orders of one day run in clock order, sales first on ties unless the purchase is earlier. Each buy = 1/K of last night's equity (or w), never more than the cash, max 1% of dollar volume"""
    d = D['dates']; a, b = WIN[D['tag']]; t0, t1 = d.searchsorted(pd.Timestamp(start or a)), d.searchsorted(pd.Timestamp(end or b), side='right'); tr = tr.sort_values(['t_in', 'clock_in', 'score'], ascending=[True, True, False], kind='stable'); c = D['c']; adv = D['adv']; last = D['lastidx']; hc = D['haircut']
    pos = {}; eq = cash; E = []; log = []; pend = 0.; by = {t: g.to_dict('records') for t, g in tr[(tr.t_in >= t0) & (tr.t_in < t1)].groupby('t_in')}
    for t in range(t0, t1):
        cash += pend; pend = 0.; ev = [(p['clock_out'], 0, 0., j, None) for j, p in pos.items() if p['t_out'] == t] + [(q['clock_in'], 1, -i, q['j'], q) for i, q in enumerate(by.get(t, []))]; ev.sort(key=lambda z: (z[0], z[1], -z[2]))
        def sell(j, px, cost):
            nonlocal cash, pend
            p = pos.pop(j); g = p['sh'] * px * (1 - cost); log.append(dict(j=j, t_in=p['t_in'], t_out=t, px_in=p['px_in'], px_out=px, gross=px / p['px_in'] - 1, net=g / p['cost'] - 1, pnl=g - p['cost'], w=p['cost'] / eq))
            if recycle: cash += g
            else: pend += g
        done = []
        for clk, kind, _, j, q in ev:
            if kind == 0: sell(j, pos[j]['px_out'], pos[j]['c_out'] * mult); continue
            if j in pos or len(pos) >= K: continue
            ci = q['c_in'] * mult; want = q.get('w', 1 / K) * eq; x = min(want, cash / (1 + ci), part * adv[t - 1, j])
            if x < .25 * want: continue
            pos[j] = dict(q, sh=x / q['px_in'], cost=x * (1 + ci), mark=q['px_in']); cash -= x * (1 + ci)
            if q['t_out'] == t: done.append(j)
        for j in done: sell(j, pos[j]['px_out'], pos[j]['c_out'] * mult)
        for j in [j for j in pos if t > last[j]]: sell(j, pos[j]['mark'] * (1 - hc[j]), 0.)
        v = 0.
        for j, p in pos.items():
            if np.isfinite(c[t, j]): p['mark'] = c[t, j]
            v += p['sh'] * p['mark']
        eq = cash + pend + v; E.append(eq)
    r = pd.Series(E, d[t0:t1]).pct_change(); r.iloc[0] = E[0] / 5e4 - 1; q = pd.DataFrame(log); q['ticker'] = D['meta'].ticker.values[q.j.astype(int)] if len(q) else []; return r, q
# ================================================= events: my own table of releases
def releases(D):
    """one row per company and first session R that can trade on a results 8-K published outside market hours"""
    if '_rel' in D: return D['_rel']
    a = pd.read_parquet(ANN[D['tag']]); it = a['items'].fillna('').str.split(','); a = a[(a.form == '8-K') & np.array([('2.02' in x) or ('12' in x) for x in it])]; d = D['dates']; a['day'] = pd.to_datetime(a.fts); a = a[(a.day >= d[2]) & (a.day <= d[-1]) & a.cik.notna()]; pos = pd.Series(np.arange(len(d)), d); a['R'] = a.day.map(pos); a = a[a.R.notna()]; a['R'] = a.R.astype(int); a['cik'] = a.cik.astype('int64')
    c, adv = D['c'], D['adv']; cols = {}
    for j, k in enumerate(D['meta'].cik.values.astype('int64')): cols.setdefault(k, []).append(j)
    rows = []
    for k, g in a.sort_values(['cik', 'R', 'announced_date_et', 'tm']).groupby('cik'):
        if k not in cols: continue
        prev = -99
        for R, ses, tm in zip(g.R.values, g.session.values, g.tm.values):
            jj = [j for j in cols[k] if np.isfinite(c[R, j])]
            if not jj: continue
            if R == prev: continue
            near = R - prev <= 20; prev = R                                         # a second results filing within a month is a re-filing
            if near: continue
            j = max(jj, key=lambda j: np.nan_to_num(adv[R - 1, j])); rows.append((k, R, j, ses, tm))
    x = pd.DataFrame(rows, columns='cik R j ses tm'.split()); D['_rel'] = x; return x
def evfeat(D):
    if '_evf' in D: return D['_evf']
    x = releases(D); x = x[x.ses != 'market_hours'].copy(); c = np.asarray(D['c'], 'f4'); f = pd.DataFrame(c).ffill().values; hi = pd.DataFrame(f).rolling(252, min_periods=120).max().values; v50 = pd.DataFrame(np.asarray(D['v'], 'f4')).rolling(50, min_periods=20).mean().values; R, j = x.R.values, x.j.values; p = R - 1
    x['pc'] = f[p, j]; x['hi'] = f[p, j] / hi[p, j]; x['pre'] = np.asarray(D['pre_c'])[R, j] / f[p, j] - 1; x['prv'] = np.nan_to_num(np.asarray(D['pre_v'])[R, j]) / v50[p, j]; adv = np.nan_to_num(np.asarray(D['adv'])); x['adv'] = adv[p, j]; ever = np.maximum.accumulate(adv, 0); x['el'] = np.asarray(D['elig'])[p, j] & (ever[p, j] >= 5e6)
    for k in ('o', 'p0935', 'p1000', 'c'): x[k] = np.asarray(D[k])[R, j].astype(float)
    x['o_fix'] = np.where(np.abs(np.log(x.o / x.p0935)) > .2, x.p0935, x.o); x = x[x.el & (x.pre.abs() < 1)]; D['_evf'] = x; D['_ff'] = f; return x
def sig(D, pre, prv, hi, adv): x = evfeat(D); return x[(x.pre >= pre) & (x.prv >= prv) & (x.hi >= hi) & (x.adv >= adv)].sort_values(['R', 'pre'], ascending=[True, False], kind='stable')
def beat(D, K=2, pre=.08, prv=.03, hi=.9, adv=1e7, hmax=40, entry='o', swap='p0935', mult=1., level='base', start=None, end=None, recycle=True, drop=(), cash=5e4, N=None):
    """signal and account in one loop: a full book gives up its oldest name at the open and buys the new one at 09:35"""
    s = sig(D, pre, prv, hi, adv); f = D['_ff']; c = D['c']; O = np.asarray(D['o'], 'f4'); P5 = np.asarray(D['p0935'], 'f4'); fix = lambda t, j: float(P5[t, j]) if np.isfinite(P5[t, j]) and abs(np.log(O[t, j] / P5[t, j])) > .2 else float(O[t, j]); d = D['dates']; a, b = WIN[D['tag']]; t0, t1 = d.searchsorted(pd.Timestamp(start or a)), d.searchsorted(pd.Timestamp(end or b), side='right'); last = D['lastidx']; hc = D['haircut']; N = N or 5e4 / K; adv_ = D['adv']; T = len(d); eq = cash; pos = []; E = []; log = []; by = {t: g for t, g in s.groupby('R')}; cst = lambda t, j, k: float(X.costs(D, np.array([t]), np.array([j]), k, N, level)[0]) * mult
    for t in range(t0, t1):
        g = by.get(t); pend = 0.
        def sell(p, px, k, tag):
            nonlocal cash, pend
            m = p['sh'] * px * (1 - (cst(t, p['j'], k) if k else 0.)); log.append(dict(j=p['j'], t_in=p['t'], t_out=t, px_in=p['px'], px_out=px, gross=px / p['px'] - 1, net=m / p['cost'] - 1, pnl=m - p['cost'], why=tag)); pos.remove(p)
            if recycle or k == 'close': cash += m                            # money of a closing sale is used next morning at the earliest
            else: pend += m
        if g is not None:
            for j in g.j.values:
                if j in drop or any(p['j'] == j for p in pos): continue
                px = fix(t, j) if entry == 'o' else float(np.asarray(D[entry])[t, j])
                if not np.isfinite(px): continue
                if len(pos) >= K:
                    old = [p for p in pos if p['t'] < t and np.isfinite(O[t, p['j']])]; px = float(np.asarray(D[swap])[t, j]) if swap != 'o' else px
                    if not old or not np.isfinite(px): continue
                    q = min(old, key=lambda p: (p['t'], p['s'])); sell(q, fix(t, q['j']), 'open', 'swap')
                ci = cst(t, j, 'open'); x = min(eq / K, cash / (1 + ci), .01 * adv_[t - 1, j])
                if x < .25 * eq / K: continue
                pos.append(dict(j=j, t=t, px=px, sh=x / px, cost=x * (1 + ci), mark=px, s=float(g.pre[g.j == j].iloc[0]))); cash -= x * (1 + ci)
        for p in list(pos):
            if t > last[p['j']]: sell(p, p['mark'] * (1 - hc[p['j']]), None, 'gone'); continue
            if np.isfinite(c[t, p['j']]): p['mark'] = float(c[t, p['j']])
            if t - p['t'] >= hmax and np.isfinite(c[t, p['j']]): sell(p, p['mark'], 'close', 'time')
        cash += pend; eq = cash + sum(p['sh'] * p['mark'] for p in pos); E.append(eq)
    r = pd.Series(E, d[t0:t1]).pct_change(); r.iloc[0] = E[0] / 5e4 - 1; q = pd.DataFrame(log); q['ticker'] = D['meta'].ticker.values[q.j]; return r, q
def sameday(D, pre=.06, prv=.01, hi=.9, adv=1e7, nmax=3, wmax=1., entry='o', out='c', mult=1., level='base', start=None, end=None, drop=(), slip=0., detail=False):
    """account return of a day = mean net return of the (at most nmax) signals; nothing is held overnight, so no portfolio is needed"""
    s = sig(D, pre, prv, hi, adv); s = s[~s.j.isin(drop)]; s = s[s.groupby('R').cumcount() < nmax].copy(); s['w'] = np.minimum(1 / s.groupby('R').j.transform('size'), wmax); s['pi'] = (s.o_fix if entry == 'o' else s[entry]) * (1 + slip); s['po'] = s[out]; s = s[np.isfinite(s.pi) & np.isfinite(s.po)]; R, j = s.R.values, s.j.values; ci, co = X.costs(D, R, j, 'open', 5e4 * s.w.values, level) * mult, X.costs(D, R, j, 'close', 5e4 * s.w.values, level) * mult; s['gross'] = s.po / s.pi - 1; s['net'] = s.po * (1 - co) / (s.pi * (1 + ci)) - 1; d = D['dates']; a, b = WIN[D['tag']]; r = (s.net * s.w).groupby(s.R).sum().reindex(np.arange(d.searchsorted(pd.Timestamp(start or a)), d.searchsorted(pd.Timestamp(end or b), side='right')), fill_value=0.); r.index = d[r.index]; s['day'] = d[R]; s = s[(s.day >= pd.Timestamp(start or a)) & (s.day <= pd.Timestamp(end or b))]; s['ticker'] = D['meta'].ticker.values[s.j]; return r, s
# ================================================= winners: monthly rotation into the strongest groups
SPL = [('ARNA', '2017-06-19', 10), ('AYTU', '2020-12-09', 10), ('BIOC', '2020-09-08', 10)]
def tctx(D):
    if '_t' in D: return D['_t']
    adv = np.nan_to_num(np.asarray(D['adv'])); E = np.asarray(D['elig']) & (np.maximum.accumulate(adv, 0) >= 5e6); ix = np.where((E & (adv >= 5e6)).any(0))[0]; c, o, raw, p5 = [np.array(np.asarray(D[k])[:, ix], float) for k in ('c', 'o', 'raw_c', 'p0935')]; tk = D['meta'].ticker.values[ix]; d = D['dates']
    for a, day, r in SPL:
        i = d.searchsorted(pd.Timestamp(day))
        for q in np.where(tk == a)[0]:
            if 0 < i < len(d) and c[i, q] / np.nanmax(c[max(0, i - 5):i, q]) > 3: c[:i, q] *= r; o[:i, q] *= r; p5[:i, q] *= r
    bad = np.abs(np.log(o / p5)) > .3; o[bad] = p5[bad]; f = pd.DataFrame(c).ffill().values; r = np.full_like(f, np.nan); r[1:] = f[1:] / f[:-1] - 1
    F = dict(ix=ix, c=c, o=o, f=f, r=r, raw=raw, adv=adv[:, ix], E=E[:, ix], halal=np.asarray(D['halal'])[:, ix], sic=np.nan_to_num(D['meta'].sic.values[ix].astype(float)).astype(int), last=np.asarray(D['lastidx'])[ix], hc=np.asarray(D['haircut'])[ix], spy=pd.Series(np.asarray(D['SPY'], float)).ffill()); cc = np.array(D['c'], float); cc[:, ix] = c; D['c'] = cc; D.pop('_vol', None); D['_t'] = F; return F
def tscore(D, look=126, npeer=10, peerlook=126, lo=2e7, raw=5., pstep=5, plo=1e7, parts=('ind', 'th', 'm')):
    F = tctx(D); key = ('_s', look, npeer, peerlook, lo, raw, pstep, parts)
    if key in F: return F[key]
    f, E = F['f'], F['E']; T, N = f.shape; m = np.full_like(f, np.nan); m[look:] = f[look:] / f[:-look] - 1; U = E & (F['adv'] >= lo) & (F['raw'] >= raw) & np.isfinite(f); g = F['sic'] // 10; ind = np.full_like(m, np.nan)
    for s in np.unique(g):
        q = np.where(g == s)[0]
        if len(q) < 4: continue
        z = np.where(E[:, q], m[:, q], np.nan); n = np.isfinite(z).sum(1); ind[:, q] = np.where(n >= 4, np.nanmean(z, 1), np.nan)[:, None]
    th = np.full_like(m, np.nan); R = np.nan_to_num(F['r'])
    if 'th' in parts:
        for t in range(peerlook + 5, T, pstep):
            q = np.where(E[t] & (F['adv'][t] >= plo) & np.isfinite(f[t]) & np.isfinite(f[t - peerlook]))[0]
            if len(q) < 60: continue
            x = np.clip(R[t - peerlook + 1:t + 1, q], -.15, .15); x = x - x.mean(1, keepdims=True); C = np.corrcoef(x.T); np.fill_diagonal(C, -9); p = np.argsort(-C, axis=1, kind='stable')[:, :npeer]
            for s in range(t, min(T, t + pstep)): th[s, q] = np.nanmean(m[s][q[p]], 1)
    pc = lambda x: pd.DataFrame(np.where(U & np.isfinite(x), x, np.nan)).rank(axis=1, pct=True).values; s = sum(pc(dict(ind=ind, th=th, m=m)[k]) for k in parts); F[key] = pd.DataFrame(s).rank(axis=1, ascending=False, method='first').values, s; return F[key]
def trend(D, K=5, nout=6, ma=200, check=('month', -1), entry='o', level='base', drop=(), **k):
    """check: ('month', k) = k-th session of each month (-1 last), ('n', n, off) = every n sessions"""
    F = tctx(D); rk, s = tscore(D, **k); T, N = rk.shape; d = D['dates']; g = (F['spy'] > F['spy'].rolling(ma).mean()).values if ma else np.ones(T, bool)
    if check[0] == 'month': z = pd.Series(np.arange(T)).groupby([d.year, d.month]).apply(lambda x: x.iloc[max(-len(x), min(check[1], len(x) - 1))]).values; z = z if check[1] >= 0 else z[:-1]
    else: z = np.arange(check[2], T, check[1])
    O, f = F['o'], F['f']; out = []
    for t in z:
        if not g[t] or t + 1 >= T: continue
        for j in np.where(rk[t] <= K)[0]:
            if j in drop or not np.isfinite(O[t + 1, j]) or t + 1 > F['last'][j]: continue
            x = None
            for u in z[z > t]:                                                    # first later check at which it is no longer in the wide list
                if u > F['last'][j]: break
                if not (rk[u, j] <= K * nout) or not F['halal'][u, j]: x = u + 1; break
            if x is not None:
                while x < T and not np.isfinite(O[x, j]) and x <= F['last'][j]: x += 1
            if x is None or x > F['last'][j] or x >= T:
                if F['last'][j] < T - 1: to, px, ck, kd = F['last'][j] + 1, f[-1, j] * (1 - F['hc'][j]), 570, 0
                else: to, px, ck, kd = T - 1, f[-1, j], 960, 1
            else: to, px, ck, kd = x, O[x, j], 570, 0
            out.append((t + 1, F['ix'][j], to, O[t + 1, j], px, 570, ck, s[t, j]))
    x = pd.DataFrame(out, columns='t_in j t_out px_in px_out clock_in clock_out score'.split()); x = x[x.t_out > x.t_in]; n = 5e4 / K; x['c_in'] = X.costs(D, x.t_in.values, x.j.values, 'open', n, level); te = np.minimum(np.minimum(x.t_out.values, np.asarray(D['lastidx'])[x.j.values]), T - 1).astype(int); x['c_out'] = np.where(x.clock_out == 960, X.costs(D, te, x.j.values, 'close', n, level), X.costs(D, te, x.j.values, 'open', n, level)); return x.reset_index(drop=True)
# ================================================= ml: my own features, targets, models
FN = 'r1 r5 r10 r21 r63 r126 m12_1 seas on1 id1 on5 id5 on21 id21 on126 first30 mid last10 last10_21 post vol20 vol5r vol120 beta clv rng rv1 rv5 ladv lpx illiq hi20 hi252 lo252 max21 min21 skew ev_age ev_ret ev_drift ind_r1 ind_r5 ind_r21 b_gap b_sofar b_first30 b_mid b_loc b_r5 b_ind b_hi b_z on252 onsd idsd onsharpe onbeta dvgrow'.split()
def ml_features(era, keep_adv=1e7, cut=None, dirty=False):
    """percentiles (0..254, 255 missing) of 58 features among the screened names of day s, written from their descriptions with pandas. 'b_' = day s+1 up to 15:50. cut / dirty: truncation test"""
    D = load(era); T0 = len(D['dates']); sl = slice(0, cut or T0); G = lambda k: np.asarray(D[k][sl], 'f4'); adv = np.nan_to_num(np.asarray(D['adv'][sl])); E = np.asarray(D['elig'][sl]) & (adv >= 2e6) & (np.asarray(D['raw_c'][sl]) >= 3) & (np.maximum.accumulate(adv, 0) >= 5e6); E[:45] = False; E[-1] = False; nx = np.where(E.any(0))[0]; A = lambda k: G(k)[:, nx]; E = E[:, nx]; adv = adv[:, nx].astype('f4'); T, N = E.shape
    rng_ = np.random.default_rng(5)
    def A(k, _G=G):
        m = _G(k)[:, nx]
        if dirty and k in ('h', 'l', 'c', 'v', 'dv', 'raw_c', 'post_c', 'atr'): m[-1] *= rng_.uniform(.4, 2.5, N).astype('f4')   # what is not known at 15:50 of the last day must not matter
        return m
    sel = E & (adv >= keep_adv); ti, ji = np.where(sel); F = np.lib.format.open_memmap(f'{OUT}/ml_{era}{"_cut" if cut else ""}.npy', 'w+', 'uint8', (len(FN), len(ti))); used = []
    def put(name, x):
        assert name == FN[len(used)], (name, FN[len(used)]); z = pd.DataFrame(np.where(E & np.isfinite(x), x, np.nan)); n = z.notna().sum(axis=1).values[:, None]; q = (z.rank(axis=1).values - .5) / np.maximum(n, 1); q = np.where(np.isfinite(q) & (n >= 20), np.minimum(254, np.floor(q * 255)), 255); F[len(used)] = q[ti, ji].astype('uint8'); used.append(name)
    ro = lambda x, n, how, mp: getattr(pd.DataFrame(x).rolling(n, min_periods=mp), how)().values.astype('f4'); sh = lambda x, k: pd.DataFrame(x).shift(k).values.astype('f4')
    c, o, v, pc = A('c'), A('o'), A('v'), A('pc'); f = pd.DataFrame(c).ffill(limit=5).values.astype('f4'); ret = lambda k: f / sh(f, k) - 1; r1 = c / pc - 1
    put('r1', r1); r5 = ret(5); r21 = ret(21); put('r5', r5); put('r10', ret(10)); put('r21', r21); put('r63', ret(63)); put('r126', ret(126)); put('m12_1', sh(f, 21) / sh(f, 252) - 1); put('seas', sh(f, 231) / sh(f, 252) - 1)
    on, idd = np.log(o / pc), np.log(c / o); put('on1', on); put('id1', idd); put('on5', ro(on, 5, 'sum', 3)); put('id5', ro(idd, 5, 'sum', 3)); put('on21', ro(on, 21, 'sum', 12)); put('id21', ro(idd, 21, 'sum', 12)); put('on126', ro(on, 126, 'sum', 75))
    p10, p = A('p1000'), A('p1550'); put('first30', p10 / o - 1); put('mid', p / p10 - 1); l10 = c / p - 1; put('last10', l10); put('last10_21', ro(l10, 21, 'mean', 12)); put('post', np.clip(np.nan_to_num(A('post_c') / c - 1), -.3, .3)); del l10
    lr = np.log1p(np.clip(r1, -.6, 1.5)); vol = ro(lr, 20, 'std', 10); put('vol20', vol); put('vol5r', ro(lr, 5, 'std', 3) / vol); put('vol120', ro(lr, 120, 'std', 40)); rc = np.clip(r1, -.3, .3); mk = np.nan_to_num(np.nanmean(np.where(E, rc, np.nan), 1)).astype('f4'); M_ = np.repeat(mk[:, None], N, 1)
    put('beta', (ro(M_ * rc, 120, 'mean', 40) - ro(M_, 120, 'mean', 40) * ro(rc, 120, 'mean', 40)) / ro(M_, 120, 'var', 40)); h, l = A('h'), A('l'); put('clv', (c - l) / np.where(h > l, h - l, np.nan)); put('rng', (h - l) / A('atr')); m60 = ro(v, 60, 'mean', 20); put('rv1', v / sh(ro(v, 20, 'mean', 12), 1)); put('rv5', ro(v, 5, 'mean', 3) / m60); put('ladv', adv); put('lpx', A('raw_c')); dv = A('dv'); put('illiq', ro(np.abs(r1) / np.maximum(dv, 1e4) * 1e6, 20, 'mean', 12))
    hi252 = ro(h, 252, 'max', 60); put('hi20', f / ro(h, 20, 'max', 12)); put('hi252', f / hi252); put('lo252', f / ro(l, 252, 'min', 60)); put('max21', ro(r1, 21, 'max', 12)); put('min21', ro(r1, 21, 'min', 12)); put('skew', ro(lr, 60, 'skew', 30)); del h, l, lr
    ev = (np.abs(on) > .04) & (v > 1.8 * sh(m60, 1)); tt = np.arange(T, dtype='f4')[:, None]; ff = lambda x: pd.DataFrame(np.where(ev, x, np.nan)).ffill(limit=70).values.astype('f4'); put('ev_age', tt - ff(np.repeat(tt, N, 1))); put('ev_ret', ff(r1)); put('ev_drift', f / ff(c)); del ev, m60
    grp = pd.to_numeric(D['meta'].sic, errors='coerce').fillna(0).values[nx].astype(int) // 100
    def ind(x):
        ok = E & np.isfinite(x); z = np.where(ok, np.clip(x, -.5, .5), 0.); y = np.full_like(z, np.nan, dtype='f4')
        for g in np.unique(grp): q = np.where(grp == g)[0]; s_, n = z[:, q].sum(1, keepdims=True), ok[:, q].sum(1, keepdims=True); k = n - ok[:, q]; y[:, q] = np.where(k >= 4, (s_ - z[:, q]) / np.maximum(k, 1), np.nan)
        return y
    put('ind_r1', ind(r1)); put('ind_r5', ind(r5)); put('ind_r21', ind(r21)); del r5, r21
    p9 = A('p0935'); st = np.stack([o, p9, p10, p]); lo, hi = np.nanmin(st, 0), np.nanmax(st, 0); del st; so = p / pc - 1; nx1 = lambda x: sh(x, -1); put('b_gap', nx1(o / pc)); put('b_sofar', nx1(so)); put('b_first30', nx1(p10 / o)); put('b_mid', nx1(p / p10)); put('b_loc', nx1((p - lo) / np.where(hi > lo, hi - lo, np.nan))); put('b_r5', nx1(p) / sh(f, 4)); put('b_ind', ind(nx1(so))); put('b_hi', nx1(p) / hi252); put('b_z', nx1(so) / vol)
    oc = np.clip(on, -.3, .3); put('on252', ro(oc, 252, 'sum', 120)); put('onsd', ro(oc, 60, 'std', 30)); put('idsd', ro(np.clip(idd, -.3, .3), 60, 'std', 30)); put('onsharpe', ro(oc, 126, 'mean', 40) / ro(oc, 126, 'std', 40)); m = np.nan_to_num(np.nanmean(np.where(E, oc, np.nan), 1)).astype('f4'); M_ = np.repeat(m[:, None], N, 1); put('onbeta', (ro(M_ * oc, 120, 'mean', 40) - ro(M_, 120, 'mean', 40) * ro(oc, 120, 'mean', 40)) / ro(M_, 120, 'var', 40)); put('dvgrow', ro(dv, 20, 'mean', 12) / ro(dv, 120, 'mean', 40))
    Z = np.zeros((T, 9), 'f4'); L = pd.Series(np.log1p(mk)); spy = pd.Series(np.asarray(D['SPY'], float)[sl]).ffill(); Z[:, 0] = mk
    if dirty: spy.iloc[-1] *= 1.5
    for k, n in ((1, 5), (2, 21), (3, 126)): Z[:, k] = L.rolling(n).sum()
    Z[:, 4] = L.rolling(20).std(); Z[:, 5] = np.nanstd(np.where(E, rc, np.nan), 1); Z[:, 6] = np.nanmean(np.where(E, f > ro(f, 50, 'mean', 30), np.nan), 1); Z[:, 7] = spy / spy.rolling(200, min_periods=60).mean() - 1; q = nx1(so); Z[:, 8] = np.nanmean(np.where(E & np.isfinite(q), np.clip(q, -.3, .3), np.nan), 1)
    if cut: return F, ti, nx[ji], Z
    # target: buy p1550 of s+1, sell the open of s+2 (last price if there is no print; haircut when the name is gone)
    fo = pd.DataFrame(c).ffill().values; ex = np.where(np.isfinite(o), o, fo); y = np.full((T, N), np.nan, 'f4'); y[:-2] = ex[2:] / p[1:-1] - 1; gone = np.arange(T)[:, None] + 2 > np.asarray(D['lastidx'])[nx][None]; w = np.zeros((T, N), 'f4'); w[:-2] = fo[2:] * (1 - np.asarray(D['haircut'])[nx][None]) / p[1:-1] - 1; y = np.where(gone, w, y); y[-2:] = np.nan
    np.savez(f'{OUT}/ml_{era}.npz', t=ti.astype('i4'), j=nx[ji].astype('i4'), y=np.clip(y[ti, ji], -1, 5), adv=adv[ti, ji], Z=Z, yr=D['dates'].year.values[ti]); F.flush(); print(era, F.shape, used == FN)
_M = {}
def ml_rows(era):
    if era not in _M: z = np.load(f'{OUT}/ml_{era}.npz'); _M[era] = dict({k: z[k] for k in z.files}, X=np.load(f'{OUT}/ml_{era}.npy', mmap_mode='r'), D=load(era)); 
    return _M[era]
def ml_sets(era, y, lo, n_max, seed):
    """training rows for calendar year y of an era: every earlier year (and the whole 'old' panel for 'design'), whole days drawn at random; the outcome must lie inside its calendar year. Label = clipped return less the day's mean over names with dollar volume >= lo"""
    L = []; g = np.random.default_rng(seed)
    for e in (['old'] if era == 'design' else []) + [era]:
        R = ml_rows(e); dy = R['D']['dates'].year.values; end = np.array([np.where(dy == q)[0][-1] for q in dy]); ok = np.isfinite(R['y']) & (R['adv'] >= lo) & (R['t'] + 2 <= end[R['t']])
        if e == era: ok &= R['yr'] < y
        yy = np.clip(R['y'], -.1, .1); m = np.isfinite(R['y']) & (R['adv'] >= lo); mu = np.bincount(R['t'][m], yy[m], len(dy)) / np.maximum(np.bincount(R['t'][m], minlength=len(dy)), 1); L.append((e, ok, yy - mu[R['t']]))
    fr = min(1., n_max / max(1, sum(o.sum() for _, o, _ in L))); out = []
    for e, ok, lab in L: R = ml_rows(e); d = g.random(len(R['D']['dates'])) < fr; ix = np.where(ok & d[R['t']])[0]; out.append((e, ix, lab[ix].astype('f4')))
    return out
def ml_mat(e, ix, ncol):
    R = ml_rows(e); x = np.empty((len(ix), ncol + 9), 'f4')
    for c in range(ncol): x[:, c] = R['X'][c][ix]
    x[:, :ncol][x[:, :ncol] == 255] = np.nan; x[:, ncol:] = R['Z'][R['t'][ix]]; return x
CFG = {'a': dict(lo=1e7, ncol=52, n=400000, it=150, lr=.05), 'b': dict(lo=2e7, ncol=58, n=600000, it=200, lr=.04), 'c': dict(lo=5e7, ncol=58, n=400000, it=150, lr=.05)}
def ml_fit(cfg, seed, jobs, tmax=780):
    from sklearn.ensemble import HistGradientBoostingRegressor as H; import time; t0 = time.time(); C = CFG[cfg]
    for era, y in jobs:
        f = f'{OUT}/P_{cfg}{seed}_{era}_{y}.npy'
        if os.path.exists(f): continue
        if time.time() - t0 > tmax: print('time'); return False
        S_ = ml_sets(era, y, C['lo'], C['n'], seed); m = H(max_iter=C['it'], learning_rate=C['lr'], max_leaf_nodes=31, min_samples_leaf=500, l2_regularization=10., max_features=.4, early_stopping=False, random_state=seed, max_bins=128); X_ = np.vstack([ml_mat(e, ix, C['ncol']) for e, ix, _ in S_ if len(ix)]); m.fit(X_, np.concatenate([l for _, _, l in S_])); del X_; R = ml_rows(era); ix = np.where((R['yr'] == y) & (R['adv'] >= C['lo']))[0]; np.save(f, np.concatenate([m.predict(ml_mat(era, q, C['ncol'])) for q in np.array_split(ix, max(1, len(ix) // 60000))]).astype('f4')); print(cfg, seed, era, y, len(ix), round(time.time() - t0), flush=True)
    return True
JOBS = [('old', y) for y in range(2005, 2014)] + [('design', y) for y in range(2014, 2021)]
if __name__ == '__main__' and sys.argv[1] == 'ml_x': ml_features(sys.argv[2])
if __name__ == '__main__' and sys.argv[1] == 'ml_fit':
    from threadpoolctl import threadpool_limits
    with threadpool_limits(1): sys.exit(0 if ml_fit(sys.argv[2], int(sys.argv[3]), JOBS) else 3)
def rr_mat(e, ix, seed, m=500):
    """linear terms + m random hinge units of the 58 centred percentiles and 9 market-state columns (scaled with the first two years of the 'old' panel)"""
    x = ml_mat(e, ix, 58); x[:, :58] = (np.nan_to_num(x[:, :58], nan=127.) / 254 - .5) * 3.46; O = ml_rows('old'); w = O['Z'][:500]; w = w[60:]; mu, sd = np.nanmean(w, 0), np.nanstd(w, 0) + 1e-6; mu[[0, 1, 2, 3, 7, 8]] = 0; x[:, 58:] = np.nan_to_num(np.clip((x[:, 58:] - mu) / sd, -3, 3)); g = np.random.default_rng(seed); V = (g.normal(size=(67, m)) * (g.random((67, m)) < .15) / 3).astype('f4'); return np.hstack([x, np.maximum(x @ V + (g.random(m) * 2 - 1).astype('f4'), 0) - .4, np.ones((len(x), 1), 'f4')])
def rr_fit(seed, lo=2e7, lam=.03):
    Q = {}
    for e in ('old', 'design'):
        R = ml_rows(e); dy = R['D']['dates'].year.values; end = np.array([np.where(dy == q)[0][-1] for q in dy]); m = np.isfinite(R['y']) & (R['adv'] >= lo); yy = np.clip(R['y'], -.1, .1); mu = np.bincount(R['t'][m], yy[m], len(dy)) / np.maximum(np.bincount(R['t'][m], minlength=len(dy)), 1); lab = (yy - mu[R['t']]).astype('f4'); m &= R['t'] + 2 <= end[R['t']]
        for y in np.unique(dy):
            ix = np.where(m & (R['yr'] == y))[0]; G = b = 0.
            for q in np.array_split(ix, max(1, len(ix) // 40000)):
                if len(q): Z = rr_mat(e, q, seed); G = G + (Z.T @ Z).astype(float); b = b + (Z.T @ lab[q]).astype(float)
            Q[e, y] = G, b, len(ix)
    for e, y in JOBS:
        k = [q for q in Q if Q[q][2] and ((q[0] == e and q[1] < y) or (q[0] == 'old' and e == 'design'))]; G, b, n = sum(Q[q][0] for q in k), sum(Q[q][1] for q in k), sum(Q[q][2] for q in k); w = np.linalg.solve(G + lam * n * np.eye(len(b)), b).astype('f4'); R = ml_rows(e); ix = np.where((R['yr'] == y) & (R['adv'] >= lo))[0]; np.save(f'{OUT}/P_r{seed}_{e}_{y}.npy', np.concatenate([rr_mat(e, q, seed) @ w for q in np.array_split(ix, max(1, len(ix) // 40000))]).astype('f4'))
def ml_edge(era, gb=('a10', 'a11', 'b14', 'b15', 'c12'), rr=(21, 22, 23)):
    """predicted edge per row (nan outside a model's universe): half the mean of the tree models, half the mean of the hinge ridges"""
    R = ml_rows(era); lo = {'a': 1e7, 'b': 2e7, 'c': 5e7, 'r': 2e7}
    def one(k):
        p = np.full(len(R['t']), np.nan, 'f4')
        for e, y in JOBS:
            f = f'{OUT}/P_{k}_{e}_{y}.npy'
            if e == era and os.path.exists(f): p[(R['yr'] == y) & (R['adv'] >= lo[k[0]])] = np.load(f)
        return p
    L = [np.nanmean(np.stack([one(k) for k in gb]), 0)] if len(gb) else []; L += [np.mean([one(f'r{k}') for k in rr], 0)] if len(rr) else []; return sum(L) / len(L)
def night(era, p, K=1, a=1., b=0., lo=2e7, minpx=3., en='p1550', ex='o', drop=(), level='base', selcost=1.):
    """each day the K names with the largest predicted edge above a x round-trip cost + b: buy at 15:50, sell the next opening print (no print: the next one; vanished: last close less the haircut)"""
    R = ml_rows(era); D = R['D']; m = np.isfinite(p) & (R['adv'] >= lo) & (p > b); t, j, p = R['t'][m], R['j'][m], p[m]; n = 5e4 / K; cost = X.costs(D, t, j, 'close', n, level) + X.costs(D, t, j, 'open', n, level); s = p - a * selcost * cost; m = (s > b) & (np.asarray(D['raw_c'])[t, j] >= minpx) & ~np.isin(j, list(drop)); x = pd.DataFrame(dict(s=t[m], j=j[m], score=s[m])).sort_values(['s', 'score'], ascending=[True, False]); x = x[x.groupby('s').cumcount() < 4 * K]; T = len(D['dates']); x = x[x.s + 2 < T]; last = np.asarray(D['lastidx']); ti = x.s.values + 1; j = x.j.values; P, O = np.asarray(D[en]), np.asarray(D[ex]); pi = P[ti, j].astype(float); to = ti + 1; po = O[to, j].astype(float)
    for _ in range(15): q = ~np.isfinite(po) & (to < np.minimum(last[j], T - 1)); to = to + q; po[q] = O[to[q], j[q]]
    dead = ~np.isfinite(po); L = np.minimum(last[j], T - 1).astype(int); po[dead] = np.asarray(D['c'])[L[dead], j[dead]] * (1 - np.asarray(D['haircut'])[j[dead]]); te = np.minimum(to, L); x = pd.DataFrame(dict(t_in=ti, j=j, t_out=to, px_in=pi, px_out=po, clock_in=950 if en != 'c' else 960, clock_out=570 if ex == 'o' else 575, score=x.score.values, c_in=X.costs(D, ti, j, 'close', n, level), c_out=X.costs(D, te, j, 'open', n, level))); return x[np.isfinite(x.px_in) & np.isfinite(x.px_out) & (x.t_in <= last[x.j.values])].reset_index(drop=True)
if __name__ == '__main__' and sys.argv[1] == 'rr': rr_fit(int(sys.argv[2])); print('rr', sys.argv[2])
