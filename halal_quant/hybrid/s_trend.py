"""MOMENTUM (weeks to months) and LONG-TERM (a year or more) sleeves with staggered checks.   import s_trend as T; T.momentum(D); T.longterm(D) -> trades for account.run (W column = budget of the sleeve)
momentum   five names, one per weekday slot. Rank of a name = mean percentile, among eligible names with >= $20M a day and price >= $5, of (126-day return of its 3-digit industry, of the ten names that move most like it, of itself).
           On its weekday, after the close, a slot is sold at the next open if its name fell below rank 30, left the eligible set (price, dollar volume) or is no longer halal, and an empty slot buys at 09:35 the best ranked name not yet held (rank <= 5), only while SPY closed above its 200-day mean.
           Any day a name closes 30% under its highest close since purchase it is sold at the next open.
longterm   twelve slots. Buys the largest halal company by 126-day mean dollar volume (among the 100 largest) that beat SPY over the last 12 months and is not held yet; two slots a month are reviewed, so each name is looked at twice a year and sold only
           if it stopped being eligible or halal or fell below rank 48 by dollar volume. No market filter; longterm(D, **CALM) buys only with SPY above its 200-day mean and leaves when SPY is below it and its 20-day volatility is above 25%.
Both functions keep one model book from the first day of the panel. After the last session of every week they offer the held names again (px = 09:35 of the next session, same later exit): an account that starts late or comes back from weight 0 then buys what the book holds, the account ignores what it owns.
Other arguments (mix, nout, cap, vt, scale(), crash_, gate_ ...) were searched and did not help: results/hybrid/trend.csv. In that file _day = all names, _med = median over random 80% subsets of the names, worst = worse era of _med."""
import os, sys; HERE = os.path.dirname(os.path.abspath(__file__)); sys.path[:0] = [HERE, os.path.join(os.path.dirname(HERE), 'deep')]
import numpy as np, pandas as pd, numba as nb, account as A, two_winners as G
X = A.X
@nb.njit(cache=True)
def _book(R, S, O, P, FF, last, hc, sg, chk, fil, rep, buy, out, nb_, nk, ind, cap, trail):
    """R rank (1 = best, inf = not allowed), S keep flag, sg[slot] = group, chk[t, group] = review and fil[t, group] = refill after the close of t, rep[t] = offer the held names again, buy[t] = purchases allowed, out[t] = sell everything.
    returns positions (slot, j, t_in, t_out, px_out, why: 1 trailing stop, 2 rank or screen, 3 crash exit, 5 vanished, 6 end of data) and purchase rows (position, t_in): the first purchase and a repeat on the days rep while the name is kept"""
    T, N = R.shape; K = len(sg); cur = np.full(K, -1); pend = np.zeros(K, np.int64); held = np.zeros(N, np.bool_); hi = np.zeros(K); cnt = np.zeros(ind.max() + 1, np.int64); pos = []; ref = []
    for t in range(T):
        for k in range(K):                                                                                                    # opening print of t
            if cur[k] < 0: continue
            p = pos[cur[k]]; q = int(p[1])
            if t > last[q]: p[3] = t; p[4] = FF[last[q], q] * (1 - hc[q]); p[5] = 5
            elif pend[k] > 0 and not np.isnan(O[t, q]): p[3] = t; p[4] = O[t, q]; p[5] = pend[k]
            else: continue
            held[q] = False; cnt[ind[q]] -= 1; cur[k] = -1; pend[k] = 0
        if t + 1 >= T: break
        for k in range(K):                                                                                                    # close of t: what has to go
            if cur[k] >= 0 and pend[k] == 0:
                q = int(pos[cur[k]][1]); hi[k] = max(hi[k], FF[t, q])
                if out[t]: pend[k] = 3
                elif FF[t, q] < hi[k] * (1 - trail): pend[k] = 1
                elif chk[t, sg[k]] and (R[t, q] > nk or not S[t, q]): pend[k] = 2
        if out[t]: continue
        for k in range(K):
            if not buy[t]: continue
            q = int(pos[cur[k]][1]) if cur[k] >= 0 else -1
            if q >= 0 and pend[k] == 0:
                if rep[t] and not np.isnan(P[t + 1, q]): ref.append((cur[k], t + 1))
                continue
            if not fil[t, sg[k]] or q >= 0 and np.isnan(O[t + 1, q]): continue
            b = -1; br = nb_ + .5
            for i in range(N):
                if R[t, i] < br and not held[i] and cnt[ind[i]] - (q >= 0 and ind[q] == ind[i]) < cap and not np.isnan(P[t + 1, i]): br = R[t, i]; b = i
            if b < 0: continue
            if q >= 0: p = pos[cur[k]]; p[3] = t + 1; p[4] = O[t + 1, q]; p[5] = pend[k]; held[q] = False; cnt[ind[q]] -= 1; pend[k] = 0         # the old name leaves at the open of t+1, the new one comes at 09:35
            pos.append(np.array([float(k), float(b), float(t + 1), -1., 0., 0.])); cur[k] = len(pos) - 1; held[b] = True; cnt[ind[b]] += 1; hi[k] = P[t + 1, b]; ref.append((cur[k], t + 1))
    for k in range(K):
        if cur[k] >= 0: p = pos[cur[k]]; p[3] = T - 1; p[4] = FF[T - 1, int(p[1])]; p[5] = 6
    return pos, ref
def groups(d, n, how, off=0):
    """[day, group] check days (sessions after whose close a group is looked at).
    'W' group g once every max(1, n // 5) weeks on weekday g % 5     'F' all groups at the last session of every n-th week     'M' group g at the end of every n-th month, one group a month     'E' all groups at the end of every n-th month"""
    T = len(d); i = np.arange(T); wk = (d - pd.Timestamp('1990-01-01')).days.values // 7; mo = d.year.values * 12 + d.month.values; c = np.zeros((T, n), bool)
    if how == 'W':
        for w in np.unique(wk):
            z = i[wk == w]; y = d.weekday.values[z]
            for g in range(n):
                if (w + g // 5) % max(1, n // 5) == 0: c[z[min(np.searchsorted(y, (g + off) % 5), len(z) - 1)], g] = True
    elif how == 'F': c[:] = (np.r_[wk[1:] != wk[:-1], False] & ((wk + off) % n == 0))[:, None]
    else:
        e = np.r_[mo[1:] != mo[:-1], False]
        for g in range(n): c[:, g] = e & ((mo + (g if how == 'M' else 0) + off) % n == 0)
    return c
def spy(F): s = pd.Series(F['spy']); m = s.rolling(200).mean(); return s, m
def crash(F, k):
    """days after whose close everything is sold (and nothing bought)"""
    s, m = spy(F); v = s.pct_change().rolling(20).std() * 252 ** .5
    return {'none': s < 0, 'below': s < m, 'fall': (s < m) & (m < m.shift(20)), 'fall3': (s < .97 * m) & (m < m.shift(20)), 'drop': (s < m) & (s < s.shift(20)), 'storm': (s < m) & (v > .25)}[k].values
def gate(F, k):
    if k in ('none', 'spy200', 'br50', 'both', 'rise'): return G.gate(F, k)
    return ~crash(F, k[1:]) if k[0] == '!' else G.gate(F, k)
@nb.njit(cache=True)
def _rank(x):
    T, N = x.shape; r = np.full((T, N), np.inf, np.float32)
    for t in range(T):
        i = np.where(np.isfinite(x[t]))[0]; o = i[np.argsort(-x[t][i], kind='mergesort')]
        for a in range(len(o)): r[t, o[a]] = a + 1
    return r
def memo(F, key, f):
    c = F.setdefault('_m', {})
    if key not in c:
        while len(c) > 24: c.pop(next(iter(c)))
        c[key] = f()
    return c[key]
def univ(F, lo, raw): return memo(F, ('U', lo, raw), lambda: F['E'] & (F['adv'] >= lo) & (F['raw'] >= raw) & np.isfinite(F['ff']))
def pct(F, k, lo, raw): return memo(F, (k, lo, raw), lambda: G.rk(feat(F, k), univ(F, lo, raw)))
def feat(F, k):
    """features of two_winners plus: dv126 / dv252 mean dollar volume, up252 share of the last 12 months (21-session blocks) in which the name beat SPY, m504 two-year return, ra252 12-month return / volatility"""
    f = F.setdefault('_f', {})
    if k in f: return f[k]
    if k[:2] == 'dv' and k[2:].isdigit(): x = G.roll(F['dv'], int(k[2:]), 'mean', int(k[2:]) // 2)
    elif k == 'up252': r = G.feat(F, 'm21') - pd.Series(F['spy']).pct_change(21).values[:, None].astype('float32'); x = sum(np.nan_to_num((G.lag(r, 21 * i) if i else r) > 0).astype('float32') for i in range(12)) / 12; x = np.where(np.isfinite(G.feat(F, 'm252')), x, np.nan)
    elif k == 'ra252': x = G.feat(F, 'm252') / np.maximum(G.feat(F, 'vol'), .005)
    else: return G.feat(F, k)
    f[k] = x.astype('float32'); return f[k]
def large(F, top, n=126, lo=2e7, raw=5.): return memo(F, ('L', top, n, lo, raw), lambda: _rank(np.where(univ(F, lo, raw), feat(F, f'dv{n}'), np.nan).astype('float32')) <= top)
def score(F, mix, lo, raw):
    """mean percentile, inside the universe, of the features joined by + (a minus sign reverses one)"""
    return memo(F, ('S', mix, lo, raw), lambda: sum(1 - pct(F, k[1:], lo, raw) if k[0] == '-' else pct(F, k, lo, raw) for k in mix.split('+')).astype('float32'))
def groups(d, n, how, off=0):
    """[day, group] check days (sessions after whose close a group is looked at).
    'W' group g once every max(1, n // 5) weeks on weekday g % 5     'F' all groups at the last session of every n-th week     'M' group g at the end of every n-th month, one group a month     'E' all groups at the end of every n-th month"""
    T = len(d); i = np.arange(T); wk = (d - pd.Timestamp('1990-01-01')).days.values // 7; mo = d.year.values * 12 + d.month.values; c = np.zeros((T, n), bool)
    if how == 'W':
        for w in np.unique(wk):
            z = i[wk == w]; y = d.weekday.values[z]
            for g in range(n):
                if (w + g // 5) % max(1, n // 5) == 0: c[z[min(np.searchsorted(y, (g + off) % 5), len(z) - 1)], g] = True
    elif how == 'F': c[:] = (np.r_[wk[1:] != wk[:-1], False] & ((wk + off) % n == 0))[:, None]
    else:
        e = np.r_[mo[1:] != mo[:-1], False]
        for g in range(n): c[:, g] = e & ((mo + (g if how == 'M' else 0) + off) % n == 0)
    return c
def spy(F): s = pd.Series(F['spy']); m = s.rolling(200).mean(); return s, m
def crash(F, k):
    """days after whose close everything is sold (and nothing bought)"""
    s, m = spy(F); v = s.pct_change().rolling(20).std() * 252 ** .5
    return {'none': s < 0, 'below': s < m, 'fall': (s < m) & (m < m.shift(20)), 'fall3': (s < .97 * m) & (m < m.shift(20)), 'drop': (s < m) & (s < s.shift(20)), 'storm': (s < m) & (v > .25)}[k].values
def gate(F, k):
    if k in ('none', 'spy200', 'br50', 'both', 'rise'): return G.gate(F, k)
    return ~crash(F, k[1:]) if k[0] == '!' else G.gate(F, k)
@nb.njit(cache=True)
def _rank(x):
    T, N = x.shape; r = np.full((T, N), np.inf, np.float32)
    for t in range(T):
        i = np.where(np.isfinite(x[t]))[0]; o = i[np.argsort(-x[t][i], kind='mergesort')]
        for a in range(len(o)): r[t, o[a]] = a + 1
    return r
def memo(F, key, f):
    c = F.setdefault('_m', {})
    if key not in c:
        while len(c) > 24: c.pop(next(iter(c)))
        c[key] = f()
    return c[key]
def univ(F, lo, raw): return memo(F, ('U', lo, raw), lambda: F['E'] & (F['adv'] >= lo) & (F['raw'] >= raw) & np.isfinite(F['ff']))
def pct(F, k, lo, raw): return memo(F, (k, lo, raw), lambda: G.rk(feat(F, k), univ(F, lo, raw)))
def score(F, mix, lo, raw):
    """mean percentile, inside the universe, of the features joined by + (a minus sign reverses one)"""
    return memo(F, ('S', mix, lo, raw), lambda: sum(1 - pct(F, k[1:], lo, raw) if k[0] == '-' else pct(F, k, lo, raw) for k in mix.split('+')).astype('float32'))
def book(D, R, S, sg, chk, buy, out, nbuy, nkeep, w=None, cap=99, trail=1., fil=None):
    """positions of the model book and the trades for account.run (rows repeat after the last session of every week so that an account that joins late, or was at weight 0, buys what the book holds; the account ignores what it already owns)"""
    F = G.ctx(D); ix = F['ix']; T = len(F['d']); K = len(sg)
    if '_p35' not in F: p = np.asarray(D['p0935'])[:, ix].astype('float32'); p = np.where(np.isfinite(p), p, F['o']); F['_p35'] = np.where(np.isfinite(F['o']) | np.isfinite(F['c']), p, np.nan).astype('float32')
    P = F['_p35']; pos, ref = _book(R, S, F['o'], P, F['ff'], F['last'], F['hc'], np.asarray(sg, 'int64'), chk, chk if fil is None else fil, groups(F['d'], 1, 'F')[:, 0], np.asarray(buy), np.asarray(out), nbuy, nkeep, np.unique(F['sic'] // 10, return_inverse=True)[1].astype('int64'), cap, trail)
    z = np.array(pos).reshape(-1, 6); r = np.array(ref, 'int64').reshape(-1, 2); q = z[r[:, 0]]; j = q[:, 1].astype(int); t = r[:, 1]; to = q[:, 3].astype(int); end = q[:, 5] == 6
    x = pd.DataFrame(dict(t_in=t, s_in=1, j=ix[j], t_out=to, s_out=np.where(end, 7, 0), px_in=P[t, j].astype(float), px_out=q[:, 4], k_in='open', k_out=np.where(q[:, 5] >= 5, 'close', 'open'), score=-R[t - 1, j].astype(float).clip(max=1e6), w=1. / K))
    if w is not None: x['w'] = np.clip(np.nan_to_num(w[t - 1, j], nan=.5), .2, 1.).astype(float) / K
    b = pd.DataFrame(z, columns='slot jl t_in t_out px_out why'.split()); b[['slot', 'jl', 't_in', 't_out', 'why']] = b[['slot', 'jl', 't_in', 't_out', 'why']].astype(int); b['px_in'] = P[b.t_in, b.jl]; b['j'] = ix[b.jl]; return x[x.t_out > x.t_in][A.COLS].reset_index(drop=True), b
MOM = dict(K_=5, n=5, how='W', mix='ind126+th126+m126', gate_='spy200', crash_='none', nout=6, lo=2e7, raw=5., off=0, vt=None, cap=99, trail=.3, nbuy=1)
def momentum(D, level='base', parts=False, mask=None, **k):
    p = {**MOM, **k}; F = G.ctx(D); K = p['K_']; n = p['n']; s = score(F, p['mix'], p['lo'], p['raw']); R = _rank(s if mask is None else np.where(mask[F['ix']], s, np.nan).astype('float32'))
    x, b = book(D, R, F['halal'], np.arange(K) % n, memo(F, ('g', n, p['how'], p['off']), lambda: groups(F['d'], n, p['how'], p['off'])), gate(F, p['gate_']), crash(F, p['crash_']), K * p['nbuy'], K * p['nout'], None if p['vt'] is None else p['vt'] / np.maximum(G.feat(F, 'vol') * 252 ** .5, .05), p['cap'], p['trail']); return (x, b) if parts else x
def scale(D, target=.3, n=126, fn=None, floor=.25, **k):
    """share of its budget that the sleeve should hold on day t (known before the open of t): target / realised volatility of the equally weighted model book over the last n sessions, at most 1"""
    F = G.ctx(D); _, b = (fn or momentum)(D, parts=True, **k); T = len(F['d']); s = np.zeros(T); m = np.zeros(T); r = np.nan_to_num(F['r'])
    for q in b.itertuples(): a, z = q.t_in, min(q.t_out, T - 1); s[a:z] += r[a:z, q.jl]; m[a:z] += 1
    v = pd.Series(np.where(m > 0, s / np.maximum(m, 1), np.nan)).rolling(n, min_periods=20).std() * 252 ** .5; return (target / v).clip(floor, 1.).fillna(1.).shift(1).fillna(1.).set_axis(F['d'])
LONG = dict(K_=12, n=6, how='M', top=100, dvn=126, mix='dv126', flt='m252>spy', keep_top=2., nout=4, keep_flt='', gate_='none', crash_='none', lo=2e7, raw=5., off=0, cap=99, trail=1.)
CALM = dict(gate_='spy200', crash_='storm')
def cond(F, flt):
    """'m252>0,vol<.03' -> all conditions true; 'spy' as the right side = SPY's own 12-month return"""
    ok = np.ones(F['ff'].shape, bool)
    for c in filter(None, flt.split(',')):
        o = '>' if '>' in c else '<'; k, v = c.split(o); v = pd.Series(F['spy']).pct_change(252).values[:, None] if v == 'spy' else float(v); x = feat(F, k); ok &= (x > v) if o == '>' else (x < v)
    return ok
def longterm(D, level='base', parts=False, mask=None, **k):
    p = {**LONG, **k}; F = G.ctx(D); K = p['K_']; n = p['n']; U = large(F, p['top'], p['dvn'], p['lo'], p['raw']); s = score(F, p['mix'], p['lo'], p['raw']); keep = large(F, int(p['top'] * p['keep_top']), p['dvn'], p['lo'], p['raw'])
    V = keep if mask is None else keep & mask[F['ix']][None]; R0 = _rank(np.where(V, s, np.nan).astype('float32')); R = R0 if p['nout'] else np.where(V, 1., np.inf).astype('float32')           # rank among the wide set, so that buying and keeping use one scale
    buyable = U & cond(F, p['flt']); B = _rank(np.where(V & buyable, s, np.nan).astype('float32')); S = F['halal'] & keep & (cond(F, p['keep_flt']) if p['keep_flt'] else True)
    x, b = book(D, B, S & (R0 <= (K * p['nout'] if p['nout'] else 1e9)), np.arange(K) % n, memo(F, ('g', n, p['how'], p['off']), lambda: groups(F['d'], n, p['how'], p['off'])), gate(F, p['gate_']), crash(F, p['crash_']), 1e6, np.inf, None, p['cap'], p['trail'], groups(F['d'], 1, 'E').repeat(n, 1)); return (x, b) if parts else x
def selftest(era, cuts=('2008-10-10', '2012-06-15') , seed=0):
    """truncation test: everything after the close of a day is scrambled (prices, volume, screen, SPY); the purchases offered up to the next morning and the sales up to the next open must not change"""
    import panel as P; D = P.load(era); ix = np.where(np.asarray(D['elig']).any(0))[0]; B = {k: np.array(np.asarray(D[k])[:, ix]) for k in 'o h l c pc p0935 p1550 p1200 raw_c adv mc dv elig halal'.split()}; B.update(dates=D['dates'], era=era, lastidx=np.asarray(D['lastidx'])[ix], haircut=np.asarray(D['haircut'])[ix], meta=D['meta'].iloc[ix].reset_index(drop=True), SPY=D['SPY'])
    F0 = {n: f({k: v for k, v in B.items()}) for n, f in RULES.items()}; g = np.random.default_rng(seed)
    for day in cuts:
        t = B['dates'].searchsorted(pd.Timestamp(day)); Z = dict(B); m = len(B['dates']) - t - 1; e = np.exp(np.cumsum(g.normal(0, .05, (m, len(ix))), 0))
        for k in 'o h l c pc p0935 p1550 p1200'.split(): Z[k] = B[k].copy(); Z[k][t + 1:] = np.where(np.isfinite(B[k][t + 1:]), B[k][t:t + 1] * e, np.nan)
        for k in ('adv', 'dv', 'raw_c', 'mc'): Z[k] = B[k].copy(); Z[k][t + 1:] *= g.lognormal(0, 1, (m, 1))
        for k in ('elig', 'halal'): Z[k] = B[k].copy(); Z[k][t + 1:] &= g.random((m, len(ix))) > .3
        s = D['SPY'].astype(float).copy(); s.iloc[t + 1:] = s.iloc[t] * np.exp(np.cumsum(g.normal(0, .03, m))); Z['SPY'] = s
        for n, f in RULES.items():
            a, b = [(set(zip(x.t_in[x.t_in <= t + 1], x.j[x.t_in <= t + 1])), set(zip(x.j[x.t_out <= t + 1], x.t_out[x.t_out <= t + 1]))) for x in (F0[n], f(dict(Z)))]
            print(era, n, day, 'purchases', len(a[0]), 'same' if a[0] == b[0] else f'DIFFERENT {sorted(a[0] ^ b[0])[-6:]}', '| sales', len(a[1]), 'same' if a[1] == b[1] else f'DIFFERENT {sorted(a[1] ^ b[1])[-6:]}', flush=True)
RULES = dict(momentum=momentum, longterm=longterm, calm=lambda D: longterm(D, **CALM))
if __name__ == '__main__': selftest('design', ('2016-01-20', '2018-11-14', '2020-03-06')); selftest('old')
