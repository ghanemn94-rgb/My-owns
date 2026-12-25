"""Family 'events' of the two-era search: react to earnings releases (8-K item 2.02 / 12 acceptance time) instead of guessing them.
prep(D)   cleaned prices and causal daily features (row t = after the close of t), E = elig AND $5M a day already reached at some time <= t (the 2013+ panel holds only names that reached $5M at some time: without this it is look-ahead)
table(D)  one row per release: j, R = first session that can act on it, ses = 'pm' (after the close of R-1), 'am' (before 09:30 of R), 'in' (during R; tm = minutes after midnight). Features with suffix-free names are known before the open of R (row R-1); gap, r35, r10, r1550, day ... at that clock time of R
beat(D)   THE rule: X.run('beat', beat, 2, recycle=True). Results out before the open, last pre-market trade >= 8% above the close, pre-market shares >= 3% of the 50-day average day, previous close >= 90% of the 252-session high, dollar volume >= $10M: buy the opening print, two equal slots, hold up to 40 sessions; a newer signal pushes out the oldest position
sameday(D) X.run('sameday', sameday, 4): broader gate (6%, 1%), bought at the opening print and sold in the closing print of the same day; loses half of its result if bought at 09:35
a new era needs D['ann'] = path of its release table (columns cik form items session tm announced_date_et fts)
check:    python3 deep/two_events.py final        both rules, both eras, nothing logged
study:    python3 deep/two_events.py table        builds the two event tables with forward returns in the scratch folder"""
import os, sys; HERE = os.path.dirname(os.path.abspath(__file__)); sys.path[:0] = [HERE]
import two as X, numpy as np, pandas as pd, numba as nb, warnings; warnings.filterwarnings('ignore'); K = X.K; X.FAMILY = 'events'
W = f'{K.S}/work/two_events'; os.makedirs(W, exist_ok=True); ANN = {'old': f'{K.S}/work/deep_filings_earnings_old/ann.parquet', 'design': f'{K.S}/work/deep_filings_earnings/ann.parquet'}
BK = np.array([1e6, 5e6, 2e7, 1e8, 1e15]); BN = ['1-5M', '5-20M', '20-100M', '100M+']; ENT = ['o', 'p0935', 'p1000', 'p1550', 'o1']; HS = [0, 1, 3, 5, 10, 20, 40, 60]
def roll(x, n, f, mp=None): return getattr(pd.DataFrame(x).rolling(n, min_periods=mp or int(n * .7)), f)().values.astype('f4')
def lag(x, n=1): o = np.full_like(x, np.nan); o[n:] = x[:-n]; return o
def prep(D):
    if '_p' in D: return D['_p']
    P = {}; c = np.asarray(D['c'], 'f4'); o = np.array(D['o'], 'f4'); p5 = np.asarray(D['p0935'], 'f4'); bad = np.abs(np.log(o / p5)) > .2; o = np.where(bad, p5, o); P['o'], P['c'] = o, c; P['ff'] = pd.DataFrame(c).ffill().values.astype('f4'); f = P['ff']
    adv = np.asarray(D['adv']); P['E'] = np.asarray(D['elig']) & (np.maximum.accumulate(np.nan_to_num(adv), axis=0) >= 5e6); P['b'] = np.where(P['E'], np.digitize(adv, BK) - 1, -1).astype('i1')
    r = np.log(f / lag(f)); P['vol'] = roll(r, 60, 'std', 30); P['v50'] = roll(np.asarray(D['v'], 'f4'), 50, 'mean', 20)
    for n in (5, 21, 63, 126, 252): P[f'm{n}'] = f / lag(f, n) - 1
    P['hi252'] = f / roll(f, 252, 'max', 120); P['s200'] = f / roll(f, 200, 'mean', 120); D['_p'] = P; return P
def last(D): return np.asarray(D['lastidx']).astype(int)
def table(D):
    """map releases to the panel (same rule as filings_earnings.events: column of the company with a price that day and the largest dollar volume; a second item 2.02 within 20 sessions is a re-filing)"""
    P = prep(D); a = pd.read_parquet(D.get('ann') or ANN[D['era']]); a = a[a.form.eq('8-K') & a['items'].fillna('').str.contains(r'2\.02|(?:^|,)12(?:,|$)')].copy(); d = D['dates']; a['fts'] = pd.to_datetime(a.fts); a = a[(a.fts >= d[0]) & (a.fts <= d[-1])]; a['R'] = d.searchsorted(a.fts); a = a[(d[a.R.values] == a.fts.values) & (a.R > 1)]
    g = pd.DataFrame(dict(cik=D['meta'].cik.values.astype('int64'), j=np.arange(len(D['meta'])))); a = a[['cik', 'R', 'session', 'tm', 'announced_date_et']].dropna(subset=['cik']).merge(g, on='cik'); c = P['c']; a = a[np.isfinite(c[a.R.values, a.j.values])]; a['adv'] = np.nan_to_num(np.asarray(D['adv'])[a.R.values - 1, a.j.values]); a = a.sort_values(['cik', 'R', 'announced_date_et', 'tm', 'adv'], ascending=[True, True, True, True, False], kind='stable').drop_duplicates(['cik', 'R'])
    a['gapR'] = a.groupby('cik').R.diff(); a = a[~(a.gapR <= 20)]; a['ses'] = a.session.map({'after_close': 'pm', 'non_session': 'pm', 'pre_market': 'am', 'market_hours': 'in'}); h = a.tm.astype(str).str.split(':', expand=True); a['tmin'] = h[0].astype(float) * 60 + h[1].astype(float); a = a.drop(columns=['session', 'gapR', 'announced_date_et', 'tm'])
    R, j = a.R.values, a.j.values; p = R - 1; at = lambda M, r: np.asarray(M)[r, j].astype(float); pc = P['ff'][p, j].astype(float)
    a['el'] = P['E'][p, j]; a['px'] = at(D['raw_c'], p); a['bk'] = np.clip(np.digitize(a.adv, BK) - 1, 0, 3)
    for k in ('vol', 'm5', 'm21', 'm63', 'm126', 'm252', 'hi252', 's200'): a[k] = at(P[k], p)
    a['r1'] = pc / P['ff'][R - 2, j] - 1; a['rv1'] = at(D['v'], p) / at(P['v50'], R - 2); a['ah'] = at(D['post_c'], p) / at(D['c'], p) - 1; a['pre'] = at(D['pre_c'], R) / pc - 1; a['prv'] = np.nan_to_num(at(D['pre_v'], R)) / at(P['v50'], p)
    for n, k in dict(gap='o', r35='p0935', r10='p1000', r1550='p1550', day='c').items(): a[n] = (at(P[k], R) if k in P else at(D[k], R)) / pc - 1
    a['rv'] = at(D['v'], R) / at(P['v50'], p); hi, lo = at(D['h'], R), at(D['l'], R); a['loc'] = np.where(hi > lo, (at(D['c'], R) - lo) / np.where(hi > lo, hi - lo, 1), .5); a['year'] = d.year.values[R]; a['sic'] = pd.to_numeric(D['meta'].sic, errors='coerce').values[j]
    a = a.sort_values(['cik', 'R']); G = a.groupby('cik'); a['age'] = a.R - G.R.shift()                                       # sessions since the previous release
    rr = [G.R.shift(k) for k in range(2, 7)]; ly = np.full(len(a), np.nan)                                                   # release a year ago: 235..270 sessions back
    for x in rr: z = (a.R - x).values; ok = np.isnan(ly) & (z >= 235) & (z <= 275); ly[ok] = z[ok]
    a['late'] = ly - 252; return a.sort_values(['R', 'j']).reset_index(drop=True)
def exitpx(D, t, j, kind):
    """price and row at which a position is sold on row t ('c' closing print, 'o' open): no price that day -> next day with a price; vanished -> last close less the haircut on the row after the last one"""
    P = prep(D); T = len(P['c']); L = last(D)[j]; M = P[kind]; t = np.minimum(t, T - 1).astype(int); to = t.copy(); px = M[t, j].astype(float)
    for k in range(1, 11): m = ~np.isfinite(px) & (t + k < T); px[m] = M[t[m] + k, j[m]]; to[m] = np.where(np.isfinite(px[m]), t[m] + k, to[m])
    dead = to > L; q = np.minimum(L, T - 1); lp = P['ff'][q, j] * (1 - np.asarray(D['haircut'])[j]); px = np.where(dead, lp, px); to = np.where(dead, np.minimum(q + 1, T - 1), to); nx = ~np.isfinite(px); px = np.where(nx, P['ff'][np.minimum(to, T - 1), j], px); return px, to
def forward(D, a):
    """adds g_<entry>_<h> (gross return entry -> close of R+h) and x_... (minus the mean of eligible names of the same liquidity bucket, same clock)"""
    P = prep(D); T, N = P['c'].shape; R, j, bk = a.R.values, a.j.values, a.bk.values; hc = np.asarray(D['haircut']); L = last(D); b = np.vstack([np.full((1, N), -1, 'i1'), P['b'][:-1]]); out = {}
    for e in ENT:
        M = P['o'] if e == 'o' else lag(P['o'], -1) if False else None
        if e == 'o': M = P['o']
        elif e == 'o1': M = np.vstack([P['o'][1:], np.full((1, N), np.nan, 'f4')])
        else: M = np.asarray(D[e], 'f4')
        for h in HS:
            if e == 'o1' and h == 0: continue
            i = np.arange(T) + h; ok = i < T; F = np.full((T, N), np.nan, 'f4'); F[ok] = P['ff'][i[ok]]; dead = i[:, None] > L[None]; F = np.where(dead, F * (1 - hc[None]), F) / M - 1; F[~np.isfinite(F)] = np.nan; F = np.clip(F, -1, 3); m = np.full((T, 4), np.nan)
            for q in range(4): w = (b == q) & np.isfinite(F); s = np.where(w, F, 0).sum(1); n = w.sum(1); m[:, q] = np.where(n > 5, s / np.maximum(n, 1), np.nan)
            out[f'g_{e}_{h}'] = F[R, j]; out[f'x_{e}_{h}'] = F[R, j] - m[R, bk]
    return pd.concat([a, pd.DataFrame(out, index=a.index)], axis=1)
# ---------------------------------------------------------------- event table with trailing ranks, trades
def trank(v, R, w=252):
    """percentile of each event's value among the events of the previous w sessions (strictly before its own session)"""
    o = np.argsort(R, kind='stable'); v = np.asarray(v, float)[o]; r = np.asarray(R)[o]; out = np.full(len(v), np.nan)
    for t in np.unique(r):
        a, b, i1 = np.searchsorted(r, t - w), np.searchsorted(r, t), np.searchsorted(r, t + 1); p = v[a:b]; p = np.sort(p[np.isfinite(p)])
        if len(p) >= 100: x = v[b:i1]; out[b:i1] = np.where(np.isfinite(x), (np.searchsorted(p, x, 'left') + np.searchsorted(p, x, 'right')) / 2 / len(p), np.nan)
    res = np.full(len(v), np.nan); res[o] = out; return res
RK = ['pre', 'prv', 'm5', 'm21', 'm63', 'm126', 'm252', 'hi252', 's200', 'vol', 'rv1', 'r1', 'pday', 'ladv', 'lpx', 'pz']
def ev(D):
    """releases public before the open of R, eligible names only, with trailing ranks k_*; every column in RK is known before 09:30 of R"""
    if '_ev' in D: return D['_ev']
    a = table(D); a = a.sort_values(['cik', 'R']); a['pday'] = a.groupby('cik').day.shift(); a = a[a.el & (a.ses != 'in') & (a.pre.isna() | (a.pre.abs() < 1))].sort_values(['R', 'j']).reset_index(drop=True); a['ladv'] = np.log(a.adv); a['lpx'] = np.log(a.px); a['pz'] = a.pre / a.vol
    for f in RK: a['k_' + f] = trank(a[f], a.R)
    D['_ev'] = a; return a
def trades(D, s, score, hold=1, entry='o', out='c', N=2.5e4, level='base', w=None):
    """buy row R of table s at `entry` ('o' or a clock price of R; 'o1' next open), sell the closing print ('c') or the open ('o') of row R+hold"""
    P = prep(D); R, j = s.R.values, s.j.values; t = R + (entry == 'o1'); ok = t < len(P['c']) - 1; R, j, t, sc = R[ok], j[ok], t[ok], np.asarray(score)[ok]; pin = (P['o'] if entry in ('o', 'o1') else np.asarray(D[entry]))[t, j].astype(float); px, to = exitpx(D, R + hold, j, out); ok = np.isfinite(pin) & (pin > 0) & (to >= t) & np.isfinite(px); R, j, t, sc, pin, px, to = [z[ok] for z in (R, j, t, sc, pin, px, to)]; L = np.minimum(last(D)[j], len(P['c']) - 1); dead = to > last(D)[j]
    x = pd.DataFrame(dict(t_in=t, j=j, t_out=to, px_in=pin, px_out=px, ph_in=int(entry == 'p1550'), ph_out=np.where(dead, 0, int(out == 'c')), score=sc)); x['c_in'] = X.costs(D, t, j, 'close' if entry == 'p1550' else 'open', N, level); x['c_out'] = np.where(dead, 0., X.costs(D, np.minimum(to, L), j, 'close' if out == 'c' else 'open', N, level))
    if w is not None: x['w'] = w
    return x
def gapup(D, era=None, level='base', pre=.08, prv=.8, mom='m63', mq=.5, hold=1, entry='o', out='c', N=2.5e4, rank='pre', bk=(0, 3), only=False):
    """results are out before the open, last pre-market trade >= `pre` above the previous close, pre-market volume (in units of the 50-day average volume) in the top (1-prv) of all releases of the last year, prior trend rank above mq. Buy the opening print, sell the closing print of the hold-th next session"""
    a = ev(D); m = (a.pre >= pre) & (a.k_prv >= prv) & a.bk.between(*bk)
    if mom: m &= a['k_' + mom] >= mq
    s = a[m]; return s if only else trades(D, s, s['k_' + rank] if rank != 'sum' else s.k_pre + s.k_prv + s.k_m63, hold, entry, out, N, level)
def slots(D, s, score, K_=2, hmin=1, hmax=20, level='base', swap='p0935', N=None, cut=None, bear=None, entry='o', drop=None):
    """K_ equal slots. New signals (row R, known before the open, best score first) take a free slot at the opening print; when no slot is free the position held longest (at least hmin overnight sessions) is sold at the open of R and its money buys the new name at the `swap` clock price of the same morning (the sale has to be filled first). Otherwise every position is sold in the closing print of its hmax-th session.
    cut: sell at the next open after a close below (1+cut) x the last close before the results; bear: shorter holding time for signals that arrive while SPY closed under its 200-day mean"""
    P = prep(D); N = N or 5e4 / K_; s = s.assign(sc=np.asarray(score, float)).sort_values(['R', 'sc'], ascending=[True, False], kind='stable'); T = len(P['c']); L = last(D); live = []; out = []; O = P['o']; EN = O if entry == 'o' else np.asarray(D[entry]); SW = np.asarray(D[swap]) if swap != 'o' else O; R_, J_ = s.R.values, s.j.values
    h = np.full(len(s), hmax)
    if bear is not None: spy = pd.Series(np.asarray(D['SPY'], float)); up = (spy > spy.rolling(200, min_periods=100).mean()).values; h = np.where(up[R_ - 1], hmax, bear)
    pe, te = exitpx(D, R_ + h, J_, 'c'); kd = np.full(len(s), 'c')
    if cut is not None:
        for i, (R, j) in enumerate(zip(R_, J_)):
            z = np.where(P['ff'][R + 1:te[i], j] < P['ff'][R - 1, j] * (1 + cut))[0]
            if len(z) and R + 2 + z[0] < te[i]: p, t = exitpx(D, np.array([R + 2 + z[0]]), np.array([j]), 'o'); pe[i], te[i], kd[i] = p[0], t[0], 'o'
    for R, j, sc, px, to, k in zip(R_, J_, s.sc.values, pe, te, kd):
        if R >= T - 1 or not np.isfinite(EN[R, j]) or (drop is not None and j in drop): continue
        live = [q for q in live if q['to'] >= R and not (q['to'] == R and q['dead'])]                                 # a sale in the closing print of R-1 is settled money at R
        if any(q['j'] == j for q in live): continue
        z = dict(R=R, j=j, sc=sc, px=px, to=to, dead=to > L[j], ent='o', kind=k); mor = [q for q in live if q['to'] == R and q['kind'] == 'o']; n = len(live) - len(mor)
        if n >= K_:
            old = [q for q in live if R - q['R'] >= hmin and np.isfinite(O[R, q['j']]) and q not in mor]
            if not old or not np.isfinite(SW[R, j]): continue
            q = min(old, key=lambda q: (q['R'], q['sc'])); q.update(to=R, px=float(O[R, q['j']]), kind='o', dead=False); z['ent'] = swap
        elif len(live) >= K_:
            if not np.isfinite(SW[R, j]): continue
            z['ent'] = swap
        live.append(z); out.append(z)
    x = pd.DataFrame(out); t, jj, to = x.R.values, x.j.values, x.to.values; pin = np.where(x.ent == 'o', EN[t, jj], SW[t, jj]).astype(float); y = pd.DataFrame(dict(t_in=t, j=jj, t_out=to, px_in=pin, px_out=x.px.values, ph_in=0, ph_out=np.where(x.dead | (x.kind == 'o'), 0, 1), score=np.where(x.ent == 'o', 1000, 0) + x.sc.values))
    cl = np.minimum(to, np.minimum(L[jj], T - 1)); y['c_in'] = X.costs(D, t, jj, 'open', N, level); y['c_out'] = np.where(x.dead, 0., np.where(x.kind == 'o', X.costs(D, cl, jj, 'open', N, level), X.costs(D, cl, jj, 'close', N, level))); return y[(y.t_out > y.t_in) & np.isfinite(y.px_in) & np.isfinite(y.px_out)]
def beat(D, era=None, level='base', pre=.08, prv=.03, hi=.9, m21=-9., m63=-9., m252=-9., adv=1e7, K_=2, hmin=1, hmax=40, swap='p0935', rank='pre', cut=None, bear=None, entry='o', drop=None, only=False):
    """THE rule: results released after the close or before the open; last pre-market trade >= `pre` above the close; pre-market shares >= `prv` of the 50-day average day; previous close >= `hi` of the 252-session high (closes)"""
    a = ev(D); s = a[(a.pre >= pre) & (a.prv >= prv) & (a.hi252 >= hi) & (a.m21 >= m21) & (a.m63 >= m63) & (a.m252.fillna(0) >= m252) & (a.adv >= adv)]; return s if only else slots(D, s, s[rank].values, K_, hmin, hmax, level, swap, cut=cut, bear=bear, entry=entry, drop=drop)
def sameday(D, era=None, level='base', pre=.06, prv=.01, hi=.9, m21=-9., adv=1e7, nmax=3, wmax=1., rank='pre', entry='o', out='c', drop=None):
    """same signal, no overnight risk: the whole account (split equally over at most nmax signals of the morning, at most wmax each) buys the opening print and sells the closing print of the same day; the account is in cash every night"""
    s = beat(D, pre=pre, prv=prv, hi=hi, m21=m21, adv=adv, only=True); s = s[~s.j.isin(drop)] if drop is not None else s; s = s.sort_values(['R', rank], ascending=[True, False], kind='stable'); s = s[s.groupby('R').cumcount() < nmax]; w = np.minimum(1. / s.groupby('R').j.transform('size').values, wmax); P = prep(D); R, j = s.R.values, s.j.values
    x = pd.DataFrame(dict(t_in=R, j=j, t_out=R, px_in=(P['o'] if entry == 'o' else np.asarray(D[entry]))[R, j].astype(float), px_out=np.asarray(P['c'] if out == 'c' else D[out])[R, j].astype(float), ph_in=0, ph_out=1, score=s[rank].values, w=w)); x['c_in'] = X.costs(D, R, j, 'open', 5e4 * w, level); x['c_out'] = X.costs(D, R, j, 'close', 5e4 * w, level); return x[np.isfinite(x.px_in) & np.isfinite(x.px_out)]
if __name__ == '__main__' and sys.argv[1] == 'table':
    for e in ('old', 'design'): D = X.load(e); a = forward(D, table(D)); a.to_parquet(f'{W}/ev_{e}.parquet'); print(e, len(a), a.el.sum(), a.groupby('ses').size().to_dict(), a.late.notna().mean(), flush=True)
if __name__ == '__main__' and sys.argv[1] == 'final': [X.run(n, f, k, recycle=c, log=False, **m) for n, f, k, c in (('beat', beat, 2, True), ('sameday', sameday, 4, False)) for m in ({}, dict(mult=2.), dict(level='opt'))]
