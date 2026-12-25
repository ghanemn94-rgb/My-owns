"""Family 'nano' of the fourth search: names trading $200k-$10M a day, where only a small account fits.
Rules (all return trades for kit.port): drift(D, ...)  earnings releases answered by abnormal volume, bought patiently and held for weeks;  strong(D, ...)  names far above their 52-week low;  mix(D, ...) both.
Repairs made here: (1) the panels contain only names that reach $1M a day at SOME date, so a $300k name that has not reached it yet is there because it grew later: `seen` keeps a name only after it HAS traded $1M a day (20-day figure);
(2) per-name spread estimates (Abdi-Ranaldo over 60 days, opening-print roll measure) replace X.costs whenever they are larger."""
import os, sys; HERE = os.path.dirname(os.path.abspath(__file__)); sys.path[:0] = [HERE]
import two as X, numpy as np, pandas as pd, numba as nb; X.FAMILY = 'nano'; WK = f'{X.K.S}/work'; df = pd.DataFrame
def lag(a, n=1): o = np.full(a.shape, np.nan, 'f4'); o[n:] = a[:-n]; return o
def roll(a, n, f='mean', m=None): return getattr(df(a).rolling(n, min_periods=m or max(3, int(n * .6))), f)().values.astype('f4')
def prep(D):
    """causal matrices on the columns that ever qualify; row t = known after the close of t"""
    if '_nano' in D: return D['_nano']
    adv = np.asarray(D['adv'], 'f4'); seen = np.maximum.accumulate(np.nan_to_num(adv), 0) >= 1e6; el = np.asarray(D['halal']) & (np.asarray(D['raw_c']) >= 2) & (adv >= 2e5) & np.isfinite(D['c']) & seen; J = np.where(el.any(0))[0]; F = dict(J=J, el=el[:, J], T=len(D['dates']))
    for k in ('o', 'h', 'l', 'c', 'pc', 'adv', 'raw_c', 'p0935', 'v', 'atr'): F[k] = np.asarray(D[k][:, J], 'f4')
    F['last'] = np.asarray(D['lastidx'])[J].astype('i8'); F['hc'] = np.asarray(D['haircut'])[J].astype('f8'); F['cik'] = D['meta'].cik.values[J].astype(int); F['cf'] = df(F['c']).ffill().values.astype('f4'); c, cf, o, h, l, pc = [F[k] for k in ('c', 'cf', 'o', 'h', 'l', 'pc')]
    F['atrp'] = np.clip(F['atr'] / cf, .005, .25); F['r1'] = c / pc - 1; F['rv'] = F['v'] / lag(roll(F['v'], 20)); F['rv5'] = roll(F['v'], 5) / lag(roll(F['v'], 60), 5); F['hi'] = cf / roll(h, 252, 'max', 120); F['lo'] = cf / roll(l, 252, 'min', 120); F['clv'] = (c - l) / np.maximum(h - l, 1e-6 * c); F['gap'] = o / pc - 1; F['r126'] = cf / lag(cf, 126) - 1; F['r21'] = cf / lag(cf, 21) - 1; F['r5'] = cf / lag(cf, 5) - 1
    lc, eta = np.log(c), (np.log(h) + np.log(l)) / 2; F['vol'] = roll(np.log(c / pc), 60, 'std'); x = np.full(lc.shape, np.nan, 'f4'); x[1:] = 4 * (lc[:-1] - eta[:-1]) * (lc[:-1] - eta[1:]); x[np.abs(x) > .02] = np.nan; F['ar'] = np.clip(np.nan_to_num(np.sqrt(np.maximum(roll(x, 60), 0)) / 2), 0, .05)
    on, mo = np.log(o / pc), np.log(F['p0935'] / o); y = -on * mo; y[(np.abs(on) > .1) | (np.abs(mo) > .1)] = np.nan; F['ro'] = np.clip(np.nan_to_num(np.sqrt(np.maximum(roll(y, 60), 0))), 0, .05); F['news'] = releases(D, F); del F['v'], F['p0935'], F['atr']; D['_nano'] = F; return F
def releases(D, F):
    """row t = an earnings 8-K (item 2.02 / old item 12) whose first tradable session is t"""
    best = None                                                              # the calendar file (or D['ann'], a path, for another era) that covers this panel's dates best
    for f in ([D['ann']] if 'ann' in D else [f'{WK}/deep_filings_earnings_old/ann.parquet', f'{WK}/deep_filings_earnings/ann.parquet']): x = pd.read_parquet(f, columns=['cik', 'fts']).dropna(); u = pd.to_datetime(x.fts); n = int(((u >= D['dates'][0]) & (u <= D['dates'][-1])).sum()); best = (n, x) if best is None or n > best[0] else best
    a = best[1].copy(); d = D['dates']; a['fts'] = pd.to_datetime(a.fts); a = a[(a.fts <= d[-1]) & (a.fts >= d[0])]; m = np.zeros(F['el'].shape, bool); mp = {}
    for i, k in enumerate(F['cik']): mp.setdefault(k, []).append(i)
    for t, k in zip(d.searchsorted(a.fts), a.cik.astype(int).values):
        for i in mp.get(k, ()): m[t, i] = True
    return m
@nb.njit(cache=True)
def _walk(ts, j, O, H, L, C, CF, atrp, pen, hso, last, hc, P, kb, chase, hold, P2, ks, stop):
    """entry: P = 0 market at the next open; P > 0 resting buy limit at the previous close x (1 - kb ATR), renewed for P days, then (chase) market at the open or nothing. exit after `hold` sessions: P2 = 0 closing print, P2 > 0 resting sell limit at the previous close x (1 + ks ATR) for P2 days, the last one sold in the closing print. stop: close below px x (1 - stop) -> next open.
    a limit is filled only by a trade `pen` beyond it; an open beyond the limit fills at the open made worse by the opening half-spread (never worse than the limit). kinds: 0 limit 1 open 2 close 3 vanished"""
    n = len(ts); T = C.shape[0]; out = []
    for i in range(n):
        q = j[i]; t = ts[i] + 1; px = np.nan; ki = 0; k = 0
        while t < T - 1 and t <= last[q]:
            if P == 0 or (k >= P and chase):
                if np.isnan(O[t, q]): t += 1; k += 1; (k,) ; 
                else: px = O[t, q]; ki = 1; break
                if k > P + 5: break
                continue
            if k >= P: break
            if np.isnan(O[t, q]) or np.isnan(L[t, q]): t += 1; k += 1; continue
            lim = CF[t - 1, q] * (1 - kb * atrp[t - 1, q])
            if O[t, q] < lim: px = min(lim, O[t, q] * (1 + hso[t - 1, q])); break
            if L[t, q] <= lim * (1 - pen[t - 1, q]): px = lim; break
            out.append((i, t, t, lim, lim, 0, 0, 0, 0)); t += 1; k += 1
        if np.isnan(px): continue
        a = t; e = a + hold; t = a + 1; k = 0; done = False; sp = False
        while t < T:
            if t > last[q]: out.append((i, a, t, px, CF[last[q], q] * (1 - hc[q]), ki, 3, 0, 1)); done = True; break
            if np.isnan(C[t, q]): t += 1; continue
            if sp: out.append((i, a, t, px, O[t, q] if not np.isnan(O[t, q]) else C[t, q], ki, 1, 0, 1)); done = True; break
            if t >= e:
                if P2 > 0:
                    lim = CF[t - 1, q] * (1 + ks * atrp[t - 1, q])
                    if O[t, q] > lim: out.append((i, a, t, px, max(lim, O[t, q] * (1 - hso[t - 1, q])), ki, 0, 0, 1)); done = True; break
                    if H[t, q] >= lim * (1 + pen[t - 1, q]): out.append((i, a, t, px, lim, ki, 0, 0, 1)); done = True; break
                k += 1
                if k >= P2: out.append((i, a, t, px, C[t, q], ki, 2, 1, 1)); done = True; break
            if stop > 0 and C[t, q] < px * (1 - stop): sp = True
            t += 1
        if not done: out.append((i, a, T - 1, px, CF[T - 1, q], ki, 2, 1, 1))
    return out
def cst(D, F, t, i, kind, notional, level):
    """per-side cost at the trades: the larger of X.costs and commission + impact + the name's own spread estimate"""
    j = F['J'][i]; a = X.costs(D, t, j, kind, notional, level)
    if kind == 'limit': return a
    lim = X.costs(D, t, j, 'limit', notional, level); im = (.5 if level == 'base' else .25) * np.nan_to_num(D['_vol'][t, j], nan=.03) * np.sqrt(notional / np.maximum(F['adv'][t, i], 5e4)); return np.maximum(a, lim + im + F['ro' if kind == 'open' else 'ar'][t, i])
def trades(D, S, score, K=10, level='base', wx=None, P=0, kb=0., chase=False, hold=20, P2=0, ks=0., stop=0., w=None):
    """S [day, col] bool signals known after the close of the row; score: higher first"""
    w = wx / K if wx else w; F = prep(D); ts, j = np.where(S); sc = score[ts, j]; pen = np.where(F['adv'] < 1e6, .0075, np.where(F['adv'] < 3e6, .0035, .002)).astype('f4'); pen = np.maximum(pen, .01 / np.maximum(F['raw_c'], .5)).astype('f4'); hso = np.maximum(F['ro'], pen).astype('f4')
    x = df(_walk(ts, j.astype('i8'), F['o'], F['h'], F['l'], F['c'], F['cf'], F['atrp'], pen, hso, F['last'], F['hc'], P, kb, chase, hold, P2, ks, stop), columns=['i', 't_in', 't_out', 'px_in', 'px_out', 'ki', 'ko', 'ph_out', 'fill']); x['fill'] = x.fill.astype(bool); jj = j[x.i.values]; x['j'] = F['J'][jj]; x['score'] = np.nan_to_num(sc[x.i.values]); x['ts'] = ts[x.i.values]; x['ph_in'] = 0
    n = lambda t: np.clip(np.minimum((w or 1 / K) * 5e4, .01 * F['adv'][t, jj]), 1500, None); t0 = x.t_in.values - 1; t1 = np.minimum(x.t_out.values - 1, np.minimum(F['last'][jj], F['T'] - 1)); c = lambda t, k: cst(D, F, t, jj, k, n(t0), level)
    x['c_in'] = np.where(x.ki == 1, c(t0, 'open'), c(t0, 'limit')); x['c_out'] = np.select([x.ko == 0, x.ko == 1, x.ko == 2], [c(t1, 'limit'), c(t1, 'open'), c(t1, 'close')], 0.)
    if w: x['w'] = w
    return x
def drift_sig(D, rv=5., up=.03, hi=0., lo_adv=2e5, hi_adv=1e7, clv=1.01):
    F = prep(D); return F['el'] & F['news'] & (F['rv'] > rv) & (F['r1'] > up) & (F['hi'] > hi) & (F['adv'] >= lo_adv) & (F['adv'] < hi_adv) & (F['clv'] < clv)
def quality(D):
    """one fixed scale for a release: volume of the day and of the week, weak close, opening gap, low price, near the 52-week high (each term has the same sign in both eras)"""
    F = prep(D); return np.log(np.maximum(F['rv'], .05)) + np.log(np.maximum(F['rv5'], .2)) - F['clv'] + 5 * np.clip(F['gap'], -.2, .2) - .4 * np.log(F['raw_c']) + 1.5 * np.clip(F['hi'], .3, 1)
def drift2(D, e=None, level='base', K=10, q=2.1, rv=1.5, up=0., lo_adv=2e5, hi_adv=1e7, **k): s = quality(D); return trades(D, drift_sig(D, rv, up, 0., lo_adv, hi_adv) & (s > q), s, K=K, level=level, **k)
def drift(D, e=None, level='base', K=10, rv=5., up=.03, hi=0., lo_adv=2e5, hi_adv=1e7, clv=1.01, **k): return trades(D, drift_sig(D, rv, up, hi, lo_adv, hi_adv, clv), prep(D)['rv'], K=K, level=level, **k)

def near_release(F): n = F['news'].astype('f4'); return F['news'] | (lag(n) == 1) | (lag(n, 2) == 1)
def quiet_sig(D, rv=3., r=.02, a=-.05, b=.02, vol=.03, lo_adv=2e5, hi_adv=3e6):
    """heavy volume, no price move, no release, quiet name: somebody absorbs somebody else's block"""
    F = prep(D); r10 = F['cf'] / lag(F['cf'], 10) - 1; return F['el'] & ~near_release(F) & (F['rv'] > rv) & (np.abs(F['r1']) < r) & (r10 > a) & (r10 < b) & (F['vol'] < vol) & (F['adv'] >= lo_adv) & (F['adv'] < hi_adv)
def quiet(D, e=None, level='base', K=10, q=None, P=5, kb=.25, P2=5, ks=.25, hold=20, **k): return trades(D, quiet_sig(D, **(q or {})), np.log(np.maximum(prep(D)['rv'], .05)), K=K, level=level, P=P, kb=kb, P2=P2, ks=ks, hold=hold, **k)
def tax_sig(D, day=10, loss=-.3, lo_adv=2e5, hi_adv=1e7):
    """names down `loss` or more since the last close of the previous year, on the close of the `day`-th session of December"""
    F = prep(D); d = D['dates']; y, m = d.year.values, d.month.values; S = np.zeros(F['el'].shape, bool); ytd = np.full(F['el'].shape, np.nan, 'f4')
    for u in np.unique(y):
        k = np.where((y == u) & (m == 12))[0]; f = np.where(y == u)[0][0]
        if len(k) >= day and f > 0: t = k[day - 1]; ytd[t] = F['cf'][t] / F['cf'][f - 1] - 1; S[t] = F['el'][t] & (ytd[t] < loss) & (F['adv'][t] >= lo_adv) & (F['adv'][t] < hi_adv)
    return S, -ytd
def tax(D, e=None, level='base', K=10, hold=14, day=10, loss=-.3, hi_adv=1e7, **k): S, s = tax_sig(D, day, loss, hi_adv=hi_adv); return trades(D, S, s, K=K, level=level, hold=hold, **k)
def mix(D, e=None, level='base', K=10, d2=None, qt=None, tx=None):
    """sleeves share the K slots; when slots are short a release comes first, then the tax-loss names, then the quiet-volume names"""
    return pd.concat([f(D, level=level, K=K, **p).assign(sl=n).eval(f'score = score + {b}') for f, p, b, n in ((drift2, d2, 200, 'release'), (tax, tx, 100, 'tax'), (quiet, qt, 0, 'quiet')) if p is not None], ignore_index=True).pipe(lambda x: x.assign(w=x.w.fillna(1 / K)) if 'w' in x else x)

def patient(D, e=None, level='base', slots=16, w=1 / 8):
    """final rule 1 (use X.run(..., K_=16, recycle=True, wide=True)): the best-scored releases (quality > 2.9), resting buy limit 1/4 ATR under the previous close for 5 days, held 40 sessions, resting sell limit 1/4 ATR above the previous close for 5 days, then the closing print; idle slots take quiet-volume names for 20 sessions"""
    return mix(D, K=slots, level=level, d2=dict(q=2.9, hold=40, P=5, kb=.25, P2=5, ks=.25, w=w), qt=dict(hold=20, P=5, kb=.25, P2=5, ks=.25, w=w))
def patient6(D, e=None, level='base', slots=12, w=1 / 6):
    """final rule 2 (K_=12): more releases (quality > 2.3), held 20 sessions, sold into strength: resting sell limit 1.25 ATR above the previous close for up to 10 days, then the closing print"""
    return mix(D, K=slots, level=level, d2=dict(q=2.3, hold=20, P=5, kb=.25, P2=10, ks=1.25, w=w), qt=dict(hold=20, P=5, kb=.25, P2=5, ks=.25, w=w))
def market(D, e=None, level='base', slots=16, w=1 / 8):
    """final rule 1 with every order at the market: next open in, closing print out (no limit-fill assumption at all)"""
    return mix(D, K=slots, level=level, d2=dict(q=2.9, hold=40, w=w), qt=dict(hold=20, P=0, P2=0, w=w))
if __name__ == '__main__':
    for n, f, k in (('patient', patient, 16), ('patient6', patient6, 12), ('market', market, 16)):
        for m in (1., 2.): X.run(f'FINAL {n} x{m:g}', f, k, recycle=True, wide=True, mult=m)
