"""Scalping sleeve of the hybrid: long-only trades of about 30 to 60 minutes.   import s_scalp as S; S.scalp(D, parts='A')  ->  trades in account.COLS format
Every clock segment of the day was measured in both eras first: outside three situations nothing moves as much as it costs (a round trip costs 15-60 bp; the extreme 2% of any single feature moves under 10 bp in its worse era, the extreme 0.3% under 20).
A results  leaders()  results came out after the last close or before the open; last pre-market trade >= `pre` (10%) above the close, pre-market shares >= `prv` (1%) of the 50-day average day, previous close >= `hi` (90%) of the 252-day high,
           dollar volume >= `adv` ($10M). Buy the opening print, sell at 10:30. At most `nmax` = 2 names, equal parts. These are the strongest signals of the day sleeve sold early: use it INSTEAD of that sleeve, never next to it.
B panic    panic()    the opening prints of all liquid eligible names (>= $20M a day) are on average 2% (`mk`) or more below their closes: at 09:35 buy the `n` = 5 names (>= $100M a day, price >= $5, no results that morning) that opened lowest, sell at 10:30.
           Four mornings per era make nine tenths or more of the result (2008-01-22, 10-10, 10-17, 12-12; 2015-08-24, 2020-03-09, 03-12, 03-16, the last three with market-wide halts); one minute of delay costs a sixth of it.
C rally    rally()    the same average is +1.5% or more: at 15:30 buy the five most traded names (>= $100M a day), sell the closing print.
Known at the time of the order: A uses trades before 09:30 only; B opening prints, bought five minutes later; C opening prints, bought six hours later. Dollar volume, highs and eligibility are those of the close before.
python3 s_scalp.py trunc    truncation test (must print 'same' everywhere)        minute(D, x): one-minute delays and stops on the 2015-2020 minute cubes"""
import os, sys; HERE = os.path.dirname(os.path.abspath(__file__)); sys.path[:0] = [HERE, os.path.join(os.path.dirname(HERE), 'deep')]
import numpy as np, pandas as pd, account as A, two_events as V
CK = ['o', 'p0935', 'p1000', 'p1030', 'p1200', 'p1530', 'p1550', 'c']; KIND = dict(o='open', p0935='open', p1000='mid', p1030='mid', p1200='mid', p1530='mid', p1550='close', c='close')
def px(D, k, t, j):
    """clock price k of rows t, names j; no trade after that clock time -> closing price; a single print > 12% away from both neighbours, which agree within 4%, is replaced by the next one (exits and entries alike)"""
    g = lambda q: (V.prep(D)['o'] if q == 'o' else np.asarray(D[q]))[t, j].astype(float); p = g(k); i = CK.index(k); c = g('c'); p = np.where(np.isfinite(p), p, c)
    if 0 < i < 7: a, b = g(CK[i - 1]), g(CK[i + 1]); f = lambda x, y: np.abs(np.log(x / y)); bad = (f(p, a) > .12) & (f(p, b) > .12) & (f(a, b) < .04); p = np.where(bad, b, p)
    return p
def pack(D, t, j, ent, out, score, w):
    x = pd.DataFrame(dict(t_in=t, s_in=A.SLOT[ent], j=j, t_out=t, s_out=A.SLOT[out], px_in=px(D, ent, t, j), px_out=px(D, out, t, j), k_in=KIND[ent], k_out=KIND[out], score=score, w=w)); return x[np.isfinite(x.px_in) & np.isfinite(x.px_out) & (x.px_in > 0)][A.COLS].reset_index(drop=True)
def none(): return pd.DataFrame({k: pd.Series(dtype=float) for k in A.COLS})
def listed(D, L, ent, out):
    if not L: return none()
    t, j, s, w = [np.array(z) for z in zip(*L)]; return pack(D, t.astype(int), j.astype(int), ent, out, s, w)
def cal(D): return D.get('ann') is not None or D.get('era') in V.ANN                    # is there a results calendar for this era? without one A is empty and B cannot leave out results mornings
def leaders(D, pre=.10, prv=.01, hi=.9, adv=1e7, nmax=2, ent='o', out='p1030', wmax=1., m21=9.):
    if not cal(D): return none()
    a = V.ev(D); s = a[(a.pre >= pre) & (a.prv >= prv) & (a.hi252 >= hi) & (a.adv >= adv) & (a.m21 < m21)].sort_values(['R', 'pre'], ascending=[True, False], kind='stable'); s = s[s.groupby('R').cumcount() < nmax]
    return pack(D, s.R.values, s.j.values, ent, out, s.pre.values, np.minimum(1. / s.groupby('R').j.transform('size').values, wmax))
def gaps(D):
    """opening gap of every name eligible at the close before, and the average of the liquid ones"""
    if '_sg' not in D:
        P = V.prep(D); T, N = P['c'].shape; adv = np.asarray(D['adv'], 'f4'); g = np.full((T, N), np.nan, 'f4'); g[1:] = np.where(P['E'][:-1] & (np.asarray(D['raw_c'], 'f4')[:-1] >= 3), P['o'][1:] / P['ff'][:-1] - 1, np.nan); a = np.zeros((T, N), 'f4'); a[1:] = np.nan_to_num(adv[:-1]); q = np.where(a >= 2e7, np.clip(g, -.2, .2), np.nan); m = np.array([np.nanmean(q[t]) if np.isfinite(q[t]).sum() >= 50 else 0. for t in range(T)]); D['_sg'] = g, a, m
    return D['_sg']
def panic(D, mk=-.02, n=5, adv=1e8, ent='p0935', out='p1030', px0=5.):
    g, a, m = gaps(D); rc = D['raw_c']; L = []; ev = set()
    if cal(D): e = D['_tb'] if '_tb' in D else V.table(D); D['_tb'] = e; e = e[e.ses.isin(['am', 'pm'])]; ev = set(zip(e.R, e.j))
    for t in np.where(m <= mk)[0]:
        q = np.where((a[t] >= adv) & np.isfinite(g[t]) & (rc[t - 1] >= px0))[0]; q = q[np.argsort(g[t, q], kind='stable')]; q = [j for j in q if (t, j) not in ev][:n]; L += [(t, j, -g[t, j], 1. / n) for j in q]
    return listed(D, L, ent, out)
def rally(D, mk=.015, n=5, adv=1e8, ent='p1530', out='c'):
    """the average liquid name opened `mk` or more up -> buy the n most traded names at 15:30, sell the closing print"""
    g, a, m = gaps(D); L = []
    for t in np.where(m >= mk)[0]: q = np.where((a[t] >= adv) & np.isfinite(g[t]))[0]; q = q[np.argsort(-a[t, q], kind='stable')][:n]; L += [(t, j, a[t, j], 1. / n) for j in q]
    return listed(D, L, ent, out)
def scalp(D, parts='A', **k):
    """THE sleeve. parts: any of 'A' (leaders), 'B' (panic), 'C' (rally); k goes to leaders"""
    L = [f(D, **(k if q == 'A' else {})) for q, f in dict(A=leaders, B=panic, C=rally).items() if q in parts]; L = [x for x in L if len(x)] or [none()]; return pd.concat(L, ignore_index=True).sort_values(['t_in', 's_in'], kind='stable').reset_index(drop=True)
MIN = f"{A.K.S}/minute_design"
def minute(D, x, y0=2015, y1=2020):
    """design era only: adds to trades x the minute prices of the same day around the fills. e_k = open of the bar k minutes after the planned entry minute, q_k = same for the exit, lo = lowest price from 1 minute after the entry to the exit minute, vw = average price of the first full minute after the entry. nan = day not in the cubes. All as ratios to the planned entry price"""
    m0 = dict(o=0, p0935=5, p1000=30, p1030=60, p1200=150, p1530=360, p1550=380, c=389); cl = {v: k for k, v in A.SLOT.items()}; d = D['dates']; sid = D['meta'].sid.values; out = []; x = x.reset_index(drop=True); yr = d.year.values[x.t_in.values]
    for y in range(y0, y1 + 1):
        r = x[yr == y]
        if not len(r): continue
        X = np.load(f'{MIN}/{y}.npy', mmap_mode='r'); ix = pd.read_parquet(f'{MIN}/{y}_ix.parquet'); key = pd.Series(np.arange(len(ix)), index=pd.MultiIndex.from_arrays([pd.to_datetime(ix.d.values), ix.sid.values])); key = key[~key.index.duplicated()]
        for i, z in r.iterrows():
            k = key.get((d[z.t_in], sid[z.j]), -1); q = dict(i=i, cov=k >= 0)
            if k >= 0:
                b = np.array(X[k], float); a, e = m0[cl[z.s_in]], m0[cl[z.s_out]]; f = np.asarray(D['raw_c'])[z.t_in, z.j] / np.asarray(D['c'])[z.t_in, z.j]; p = z.px_in * f; nx = lambda m: next((b[n, 0] for n in range(m, 390) if np.isfinite(b[n, 0])), np.nan) / p
                q.update({f'e{n}': nx(a + n) for n in (0, 1, 2, 5)}, **{f'q{n}': nx(min(e + n, 389)) for n in (0, 1, 2, 5)}, vw=np.nanmean(b[a + 1, :4]) / p, bars=np.isfinite(b[a:e, 0]).sum(), lo=np.nanmin(b[a + 1:e + 1, 2]) / p if e > a + 1 else np.nan, gapmin=np.max(np.diff(np.r_[a, np.where(np.isfinite(b[:e + 1, 0]))[0][np.where(np.isfinite(b[:e + 1, 0]))[0] >= a], e])) if e > a else 0)
            out.append(q)
    return x.join(pd.DataFrame(out).set_index('i'))
SIG = ['t_in', 's_in', 'j', 't_out', 's_out', 'k_in', 'k_out', 'score', 'w', 'px_in']
def trunc(era, cuts=6, step=1):
    """truncation test: every row after day x is scrambled, and on day x itself everything later than the purchase (later clock prices, close, high, low, volume, adv, eligibility); trades signalled up to x must stay the same (exit prices only up to x-1)"""
    import panel as P; D0 = P.load(era); keep = np.arange(0, len(D0['meta']), step); base = {k: (np.array(v[:, keep], 'f4' if v.dtype != bool else bool) if isinstance(v, np.ndarray) and v.ndim == 2 else v) for k, v in D0.items() if not k.startswith('_')}; base.update(meta=D0['meta'].iloc[keep].reset_index(drop=True), lastidx=np.asarray(D0['lastidx'])[keep], haircut=np.asarray(D0['haircut'])[keep]); full = {q: scalp(dict(base), q) for q in 'ABC'}; g = np.random.default_rng(1); bad = 0
    for q in 'ABC':
        ts = np.unique(full[q].t_in); ts = ts[ts >= 300]
        for x in g.choice(ts, min(cuts, len(ts)), replace=False):
            C = dict(base)
            for k, v in base.items():
                if not (isinstance(v, np.ndarray) and v.ndim == 2): continue
                v = v.copy(); a = x + 1 if k in ('o', 'p0935', 'pre_c', 'pre_v', 'pc') + (('p1000', 'p1030', 'p1200', 'p1530') if q == 'C' else ()) else x; r = v[a:]; v[a:] = g.random(r.shape) < .5 if v.dtype == bool else (lambda z: np.where(np.isfinite(z), z, r))(r[g.permutation(len(r))]) * np.exp(g.normal(0, .3, r.shape)).astype('f4'); C[k] = v
            y = scalp(C, q); f = lambda z: z[z.t_in <= x][SIG].reset_index(drop=True); e = f(full[q]).round(6).equals(f(y).round(6)); u = lambda z: z[z.t_in < x].px_out.round(5).tolist(); same = u(full[q]) == u(y); bad += not (e and same); print(era, q, str(D0['dates'][x].date()), 'trades up to the cut', len(f(y)), 'on the day', (y.t_in == x).sum(), 'same' if e and same else 'CHANGED', flush=True)
    return bad
if __name__ == '__main__' and sys.argv[1] == 'trunc': sys.exit(trunc('old', step=4) + trunc('design', step=2))
