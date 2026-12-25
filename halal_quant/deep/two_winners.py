"""Family 'winners' of the fourth search: a few concentrated long holds that try to own the giant winners.   Data <= 2020-12-31 only.
import two_winners as W; F = W.ctx(D)          pruned, repaired, float32 context of an era (names that ever passed the screen); all rows t = known after the close of t
Repairs (data only, no rule content): one-print bad opens / closes that the clock prices of the same day contradict, including the fake split that the panel inferred from such a print; three missed reverse splits of the 2013+ panel (small_momentum.SPLIT).
E = elig AND 20-day dollar volume has already reached $5M once on or before t (the 2013+ panel only holds names that reached it at some time, so this removes that look-ahead)."""
import os, sys; HERE = os.path.dirname(os.path.abspath(__file__)); sys.path[:0] = [os.path.dirname(HERE), HERE]
import two as X, numpy as np, pandas as pd, numba as nb, small_momentum as M
X.FAMILY = 'winners'
def roll(x, n, f, mp=None): return getattr(pd.DataFrame(x).rolling(n, min_periods=mp or int(n * .8)), f)().values.astype('float32')
def lag(x, n=1): o = np.full_like(x, np.nan); o[n:] = x[:-n]; return o
def ctx(D):
    if '_w' in D: return D['_w']
    A = lambda k: np.asarray(D[k]); adv = np.nan_to_num(A('adv')); E = A('elig') & (np.maximum.accumulate(adv, axis=0) >= 5e6); ix = np.where(E.any(0))[0]; d = D['dates']; tk = D['meta'].ticker.values
    P = {k: np.array(A(k)[:, ix], 'float64') for k in 'o h l c p0935 p1550 p1200'.split() if k in D}; o, h, l, c, p9, pe = [P[k] for k in 'o h l c p0935 p1550'.split()]; T, N = c.shape
    for a, day, r in M.SPLIT:                                                        # present in the 2013+ panel only
        i = d.searchsorted(pd.Timestamp(day))
        for q in np.where(tk[ix] == a)[0]:
            if 0 < i < T and np.isfinite(c[i, q]) and c[i, q] / np.nanmax(c[max(0, i - 5):i, q], initial=np.nan if 0 else 0.) > 3:
                for m in P.values(): m[:i, q] *= r
    n1 = n2 = 0; far = lambda a, b: np.abs(np.log(a / b)); raw = np.array(A('raw_c')[:, ix], 'float64'); fr = pd.DataFrame(raw).ffill().values; f0 = pd.DataFrame(c).ffill().values
    for t, q in zip(*np.where(far(f0[1:], f0[:-1]) > .5)):                            # adjusted price jumps, unadjusted price does not: the split was invented by a bad opening print
        t += 1
        if np.isfinite(c[t, q]) and far(fr[t, q], fr[t - 1, q]) < .2:
            r = (f0[t, q] / f0[t - 1, q]) / (fr[t, q] / fr[t - 1, q]); n2 += 1
            for m in P.values(): m[:t, q] *= r
    for t, q in zip(*np.where((far(c, pe) > .3))):                                    # closing print contradicted by 15:50
        nx = t + 1
        while nx < min(T, t + 6) and not np.isfinite(o[nx, q]): nx += 1
        r = c[t, q] / pe[t, q]
        if nx >= min(T, t + 6):
            if abs(np.log(r)) > .7: c[t, q] = pe[t, q]; n1 += 1
            continue
        if far(o[nx, q], c[t, q]) < .18 and far(o[nx, q], pe[t, q]) > .3:              # the panel turned the bad print into a split: undo it on the history
            if far(pe[t, q], p9[t, q]) < .3 or far(c[t, q], p9[t, q]) > .3:
                for m in P.values(): m[:t + 1, q] *= r
                c[t, q] /= r; n2 += 1
        elif far(o[nx, q], pe[t, q]) < .18: c[t, q] = pe[t, q]; n1 += 1
    ff = pd.DataFrame(c).ffill().values; pc = np.vstack([np.full(N, np.nan), ff[:-1]])
    for t, q in zip(*np.where((far(o, p9) > .3))):                                    # opening print contradicted by 09:35
        if far(o[t, q], pc[t, q]) < .18 and far(p9[t, q], pc[t, q]) > .5 and far(p9[t, q], c[t, q]) < .3:
            r = p9[t, q] / o[t, q]
            for m in P.values(): m[:t, q] *= r
            n2 += 1
        o[t, q] = p9[t, q]; n1 += 1
    lo, hi = np.fmin(np.fmin(o, c), np.fmin(p9, pe)), np.fmax(np.fmax(o, c), np.fmax(p9, pe)); h = np.where(np.isfinite(hi), np.clip(h, hi, hi * 1.25), h); l = np.where(np.isfinite(lo), np.clip(l, lo * .8, lo), l)
    ff = pd.DataFrame(c).ffill().values; pc = np.vstack([np.full(N, np.nan), ff[:-1]]); f4 = lambda a: a.astype('float32')
    tr = np.fmax(h, pc) - np.fmin(l, pc); F = dict(ix=ix, o=f4(o), h=f4(h), l=f4(l), c=f4(c), ff=f4(ff), adv=f4(adv[:, ix]), E=E[:, ix], halal=A('halal')[:, ix], mc=f4(A('mc')[:, ix]), raw=f4(A('raw_c')[:, ix]), atrp=roll(tr / np.fmax(pc, 1e-9), 20, 'mean', 10), last=np.asarray(D['lastidx'])[ix].astype('int64'), hc=np.asarray(D['haircut'])[ix].astype(float), sic=np.nan_to_num(D['meta'].sic.values[ix].astype(float)).astype(int), tk=tk[ix], d=d, dv=f4(A('dv')[:, ix]), n_repair=(n1, n2))
    F['spy'] = np.asarray(D['SPY'].ffill(), float); F['age'] = np.cumsum(np.isfinite(c), 0).astype('float32'); F['r'] = f4(ff / pc - 1); D['_w'] = F; D.pop('_vol', None)
    for k, m in (('c', c), ('pc', pc)): a = np.array(D[k], 'float64'); a[:, ix] = m; D[k] = a                                    # equity is marked with the repaired closes
    return F
def ret(F, n, skip=0): f = F['ff']; o = np.full_like(f, np.nan); o[n + skip:] = f[n:len(f) - skip] / f[:len(f) - n - skip] - 1; return o
def rk(x, m): return pd.DataFrame(np.where(m & np.isfinite(x), x, np.nan)).rank(axis=1, pct=True).values.astype('float32')
def fwd(F, h):
    """return from the open of t+1 to the open of t+1+h, vanished names at the last price less the haircut"""
    f = F['ff']; T, N = f.shape; p = np.where(np.isfinite(F['o']), F['o'], f); en = np.full_like(f, np.nan); en[:-1] = F['o'][1:]; i = np.arange(T) + 1 + h; ok = i < T; x = np.full_like(f, np.nan); x[ok] = p[i[ok]]; dead = i[:, None] > F['last'][None]
    last = f[-1][None] * (1 - F['hc'][None]); x = np.where(dead & (i[:, None] < T + 0), last, x); return (x / en - 1).astype('float32')
# ------------------------------------------------ features, gates (row t = known after the close of t)
def feat(F, k):
    C_ = F.setdefault('_f', {})
    if k in C_: return C_[k]
    if k == 'vol': x = roll(F['r'], 126, 'std', 100)
    elif k == 'smooth': x = roll((F['r'] > 0).astype('float32'), 126, 'mean', 100)
    elif k == 'm252_21': x = ret(F, 231, 21)
    elif k == 'm126_21': x = ret(F, 105, 21)
    elif k == 'acc': x = feat(F, 'm63') - lag(feat(F, 'm63'), 63)
    elif k[0] == 'm' and k[1:].isdigit(): x = ret(F, int(k[1:]))
    elif k[:2] == 'hi': n = int(k[2:]); x = F['ff'] / roll(F['ff'], n, 'max', int(n * .8))
    elif k[:2] == 'ma': n = int(k[2:]); x = roll(F['ff'], n, 'mean', int(n * .8))
    elif k == 'dvgr': x = roll(F['dv'], 21, 'mean', 15) / roll(F['dv'], 252, 'mean', 150)
    elif k[:3] in ('ind', 'grp', 'exi'):                                              # mean return of the eligible names of the same industry (ind: 3-digit SIC, grp: 2-digit; at least 4 names); exi = own return less that of the industry
        if k[:3] == 'exi': x = feat(F, 'm' + k[3:]) - feat(F, 'ind' + k[3:]); C_[k] = x; return x
        m = feat(F, 'm' + k[3:]); g = F['sic'] // (10 if k[:3] == 'ind' else 100); x = np.full_like(m, np.nan)
        for s in np.unique(g):
            q = np.where(g == s)[0]; z = np.where(F['E'][:, q], m[:, q], np.nan); n = np.isfinite(z).sum(1); x[:, q] = np.where(n >= 4, np.nansum(z, 1) / np.maximum(n, 1), np.nan)[:, None]
    elif k[:2] == 'th': a = k[2:].split('n'); b = a[-1].split('w'); x = theme(F, 'm' + a[0].split('w')[0], int(b[1]) if len(b) > 1 else 126, int(b[0]) if len(a) > 1 else 10)      # e.g. th126, th126n15, th126n10w90                                   # momentum of the ten names that trade most like it
    elif k[:2] == 'tl': x = theme(F, 'm' + k[2:]) - feat(F, 'm' + k[2:])              # peers' return less the own return: laggard inside a moving theme
    C_[k] = x; return x
def peers(F, look=126, n=10, step=5, lo=1e7):
    """[check row][n] = the n eligible names whose daily returns (less the market mean) moved most like the name's own over the last `look` sessions; refreshed every `step` rows, known after the close of that row"""
    k = '_peers', look, n, step, lo
    if k in F: return F[k]
    T, N = F['ff'].shape; out = {}; U = F['E'] & (F['adv'] >= lo); R = np.where(np.isfinite(F['r']), F['r'], 0.)
    for t in range(look + 5, T, step):
        q = np.where(U[t] & np.isfinite(F['ff'][t - look]))[0]
        if len(q) < 60: continue
        x = np.clip(R[t - look + 1:t + 1, q], -.15, .15); x = x - x.mean(1, keepdims=True); x = x - x.mean(0); x /= np.sqrt((x ** 2).sum(0)) + 1e-9; c = x.T @ x; np.fill_diagonal(c, -9); p = np.argpartition(-c, n, axis=1)[:, :n]; out[t] = q, q[p], np.take_along_axis(c, p, 1).mean(1)
    F[k] = out; return out
def theme(F, m, look=126, n=10):
    """mean of feature m over the closest peers of each name (own value excluded), carried forward between refreshes"""
    x = feat(F, m); o = np.full_like(x, np.nan); P = peers(F, look, n); ks = sorted(P)
    for a, t in enumerate(ks):
        q, p, _ = P[t]; e = ks[a + 1] if a + 1 < len(ks) else len(x); e = min(e, t + 5)
        for s in range(t, e): o[s, q] = np.nanmean(x[s][p], axis=1)
    return o
def gate(F, k):
    G = F.setdefault('_g', {})
    if k in G: return G[k]
    s = pd.Series(F['spy']); E = F['E']
    if k == 'none': g = np.ones(len(s), bool)
    elif k[:3] == 'spy' and k[3:].isdigit(): g = (s > s.rolling(int(k[3:])).mean()).values
    elif k[:2] == 'br': g = breadth(F, int(k[2:]) if k[2:] else 50) > .5              # share of eligible names above their own n-day average
    elif k == 'both': g = gate(F, 'spy200') & gate(F, 'br50')
    elif k == 'lowvol': v = s.pct_change().rolling(20).std(); g = (v < v.rolling(504, min_periods=200).quantile(.8)).values
    elif k == 'calm': v = s.pct_change().rolling(20).std() * 252 ** .5; g = (v < .2).values
    elif k == 'rise': g = gate(F, 'spy200') | (breadth(F, 50) > .7)
    G[k] = g; return g
def breadth(F, n): m = feat(F, f'ma{n}'); E = F['E'] & np.isfinite(m); return (E & (F['ff'] > m)).sum(1) / np.maximum(E.sum(1), 1)
def checks(F, every):
    d = F['d']; T = len(d); k = np.zeros(T, bool)
    if every == 'M': k[:-1] = d.month[1:] != d.month[:-1]
    elif every == 'W': k[:-1] = d.isocalendar().week.values[1:] != d.isocalendar().week.values[:-1]
    else: k[np.arange(every[1], T, every[0]) if isinstance(every, tuple) else np.arange(0, T, every)] = True
    return k
# ------------------------------------------------ trades: buy the open after a check day, sell at the open after the first exit sign
@nb.njit(cache=True)
def _walk(ti, j, O, C, FF, bad, last, hc, trail, hold, T):
    """why: 1 trailing stop on closes 2 exit sign 4 time 5 vanished 6 end of data"""
    n = len(ti); to = np.zeros(n, np.int64); po = np.zeros(n); ph = np.zeros(n, np.int64); wy = np.zeros(n, np.int64)
    for i in range(n):
        q = j[i]; hi = O[ti[i], q]; pend = 0; t = ti[i]; done = False
        while t < T:
            if t > last[q]: to[i] = t; po[i] = FF[last[q], q] * (1 - hc[q]); wy[i] = 5; done = True; break
            if pend > 0 and not np.isnan(O[t, q]): to[i] = t; po[i] = O[t, q]; wy[i] = pend; done = True; break
            if not np.isnan(C[t, q]):
                hi = max(hi, C[t, q])
                if pend == 0 and C[t, q] < hi * (1 - trail[i]): pend = 1
            if pend == 0 and bad[t, q]: pend = 2
            if pend == 0 and t - ti[i] + 1 >= hold: pend = 4
            t += 1
        if not done: to[i] = T - 1; po[i] = FF[T - 1, q]; ph[i] = 1; wy[i] = 6
    return to, po, ph, wy
def make(D, sig, bad, score, K, level='base', trail=None, hold=9999, w=None):
    """sig / bad [day, name] on the pruned context: buy at the open of t+1 when sig[t]; sell at the open after bad[t], after a close below the highest close x (1 - trail) or after `hold` sessions"""
    F = ctx(D); T = len(F['d']); t, j = np.where(sig[:-1]); ti = t + 1; p = F['o'][ti, j]; k = np.isfinite(p) & (ti <= F['last'][j]) & np.isfinite(score[t, j]); t, j, ti = t[k], j[k], ti[k]
    tl = np.full(len(t), 2.) if trail is None else np.clip(trail * F['atrp'][t, j], .05, .6).astype(float) if np.isscalar(trail) else trail[t, j].astype(float); tl = np.nan_to_num(tl, nan=2.)
    to, po, ph, wy = _walk(ti, j, F['o'], F['c'], F['ff'], bad, F['last'], F['hc'], tl, hold, T); ix = F['ix'][j]; n = 5e4 / K
    tr = pd.DataFrame(dict(t_in=ti, j=ix, t_out=to, px_in=F['o'][ti, j].astype(float), px_out=po, ph_in=0, ph_out=ph, why=wy, score=score[t, j].astype(float))); te = np.minimum(np.minimum(to, F['last'][j]), T - 1); tr['c_in'] = X.costs(D, ti, ix, 'open', n, level); tr['c_out'] = np.where(wy >= 5, X.costs(D, te, ix, 'close', n, level), X.costs(D, te, ix, 'open', n, level))
    if w is not None: tr['w'] = np.minimum(np.nan_to_num(w[t, j], nan=0.), 1.).astype(float)
    return tr[tr.t_out > tr.t_in]
def pct(F, k, m): return rk(feat(F, k), m)
def rotation(D, K=5, score='m126', gate_='none', gx=True, every='W', lo=2e7, nout=3, trail=None, hold=9999, filt=(), level='base', wv=None, raw=5., ec=None, parts=False):
    """top K names by the mean percentile of `score` (names joined by +, a minus sign reverses one) among E, dollar volume >= lo, price >= raw and the filters; held until the rank at a check day is below K x nout, the screen fails, the trail is hit or (gx) the gate closes"""
    F = ctx(D); U = F['E'] & (F['adv'] >= lo) & (F['raw'] >= raw) & np.isfinite(F['ff'])
    s = 0.
    if score[:4] == 'rand': s = np.random.default_rng(int(score[4:])).random(U.shape[1])[None].repeat(len(U), 0).astype('float32') + 0 * F['ff']; score = ''
    for k in filter(None, score.split('+')): s = s + (1 - pct(F, k[1:], U) if k[0] == '-' else pct(F, k, U))
    V = U.copy()
    for k, op, v in filt: V &= (feat(F, k) > v) if op == '>' else (feat(F, k) < v)
    r = pd.DataFrame(np.where(V, s, np.nan)).rank(axis=1, ascending=False, method='first').values; ck = checks(F, every); g = gate(F, gate_); sig = ck[:, None] & g[:, None] & (r <= K)
    bad = ck[:, None] & (~(r <= K * nout) | ~F['halal'])
    if gx: bad = bad | (~g & (ck | True))[:, None]
    wt = None if wv is None else np.minimum(1. / K, wv / K / np.maximum(feat(F, 'vol') * 252 ** .5, .05))
    if parts: return sig, bad, s
    if ec is not None: sig, bad = switch(D, sig, bad, s, K, level, ec, trail, hold)
    return make(D, sig, bad, s, K, level, trail, hold, wt)
def paper(D, sig, bad, s, K, level='base', trail=None, hold=9999, recycle=True):
    """daily net returns of the rule run on paper from the first year of the panel; row t = known after the close of t"""
    F = ctx(D); tr = make(D, sig, bad, s, K, level, trail, hold); return X.port(D, tr, K, recycle, start=F['d'][260], end=F['d'][-1])['r'].reindex(F['d']).fillna(0.)
def switch(D, sig, bad, s, K, level, ec, trail=None, hold=9999):
    """ec = (n, 'ret' | 'ma' | 'inv', 'entry' | 'all'): trade the rule only while its own paper account made money over the last n sessions ('ret'), stands above its n-day average ('ma'), or LOST money ('inv'); 'entry' blocks purchases only, 'all' also sells"""
    e = (1 + paper(D, sig, bad, s, K, level, trail, hold)).cumprod(); n, how, act = ec; g = (e > e.rolling(n).mean() if how == 'ma' else e > e.shift(n) if how == 'ret' else e < e.shift(n)).values
    return sig & g[:, None], (bad | ~g[:, None] if act == 'all' else bad)
def families(D, K=5, fams=(), n=126, every='M', level='base', stop0=False, **p):
    """each check day follow the family whose paper account made the most over the last n sessions; stop0: stay in cash while even the best one lost money"""
    F = ctx(D); Z = [rotation(D, K, score=f, parts=True, level=level, **p) for f in fams]; R = np.array([(1 + paper(D, *z, K, level)).cumprod().pct_change(n).fillna(-9).values for z in Z]); T = len(F['d']); ck = checks(F, every); pick = R.argmax(0); top = R.max(0); cur = np.zeros(T, int); x = 0
    for t in range(T):
        if ck[t]: x = pick[t]
        cur[t] = x
    sig = np.stack([Z[cur[t]][0][t] for t in range(T)]); bad = np.stack([Z[cur[t]][1][t] for t in range(T)]); s = np.stack([Z[cur[t]][2][t] for t in range(T)]); chg = np.r_[False, cur[1:] != cur[:-1]]
    if stop0: off = top <= 0; sig = sig & ~off[:, None]
    D['_cur'] = pd.Series(cur, F['d']); return make(D, sig, bad, s, K, level)
def go(name, K=5, recycle=True, mult=1., log=True, quiet=False, eras=('old', 'design'), fn=rotation, **p):
    par = {k: v for k, v in p.items()}; return X.run(name, lambda D, era, level='base': fn(D, K=K, level=level, **p), K, recycle, mult, par=par, log=log, quiet=quiet, eras=eras)
# ------------------------------------------------ the finished rules: rule(D, era) -> trades, ready for X.run on any era (nothing but D is read)
GT = dict(score='ind126+th126+m126', gate_='spy200', gx=False, nout=6)
def group_trend(D, era=None, level='base', K=5, every='W', **k): return rotation(D, K, level=level, every=every, **{**GT, **k})
def group_trend_monthly(D, era=None, level='base', K=5, **k): return rotation(D, K, level=level, every='M', **{**GT, **k})
def industry_year(D, era=None, level='base', K=5, **k): return rotation(D, K, level=level, **{**dict(score='ind252+m252', gate_='spy200', gx=False, nout=3), **k})
def checkup(fn, K=5, name='', log=True, **k):
    """costs x 2, optimistic costs, no recycled money, without the best 5 names, without the best 5 days, block bootstrap of the daily mean"""
    out = {}; r = X.run(name + ' base', fn, K, True, log=False); out['base'] = r
    x = X.run(name + ' costs x2', fn, K, True, mult=2., log=log); X.run(name + ' optimistic costs', fn, K, True, level='opt', log=log); X.run(name + ' no recycling', fn, K, False, log=log)
    best = {e: r[e]['tr'].groupby('j').pnl.sum().nlargest(5).index.values for e in ('old', 'design')}
    X.run(name + ' without best 5 names', lambda D, era: (lambda t: t[~t.j.isin(best[era])])(fn(D, era)), K, True, log=log)
    for e in ('old', 'design'):
        s = r[e]['r']; ln = np.log1p(s); g = np.random.default_rng(0); n = len(ln); L = 40; q = r[e]['tr']; bs = [100 * np.expm1(np.concatenate([ln.values[i:i + L] for i in g.integers(0, n - L, n // L)]).mean()) for _ in range(4000)]
        print('   ', e, 'without best 5 days', round(100 * np.expm1(ln.drop(ln.nlargest(5).index).sum() / n), 3), '| bootstrap 5/50/95%', np.round(np.percentile(bs, [5, 50, 95]), 3), '| P(<0)', round(np.mean(np.array(bs) < 0), 3), '| hold', round((q.t_exit - q.t_in).mean(), 1), 'win', round(100 * (q.net > 0).mean()), 'trades > +100%', int((q.gross > 1).sum()), 'top5 names share of profit', round(q.groupby('j').pnl.sum().nlargest(5).sum() / q.pnl.sum(), 2), '\n       ', {k_: float(v) for k_, v in r[e]['s']['by_year'].items()}, {q.ticker[q.j == j].iloc[0]: int(q.pnl[q.j == j].sum()) for j in best[e]}, 'CAGR', round(r[e]['s']['CAGR'], 1), flush=True)
    return r
if __name__ == '__main__':
    checkup(group_trend, name='group_trend W'); checkup(group_trend_monthly, name='group_trend M'); checkup(industry_year, name='industry_year')
