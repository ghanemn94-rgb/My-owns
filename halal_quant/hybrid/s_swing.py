"""Swing sleeves (family 'swing'): one night to eight weeks.   import s_swing as W; W.swing(D), W.burst(D), W.night(D) -> trades in account.COLS
swing   Results are public before the open of day R (after the close of R-1 or that morning). The last pre-market trade is >= 9% above the previous close, the opening print still >= 8% above it, the previous close is within 10% of the 252-day high
        and the stock trades >= $10M a day. Bought at 09:35. At most four positions; size = 33% of the sleeve at a 12% gap, in proportion to the gap (17%..66%). Sold in the closing print after 40 sessions, or in the closing print of the first day whose 15:50 price is
        more than 8 daily standard deviations below the highest close since the purchase. When four are held, the oldest is sold in the opening print as soon as a new pre-market signal exists. No pre-market VOLUME is used (prv=.03 switches it on; it does not add anything).
burst   Two-day version for the money that other sleeves free in the morning: the single largest gap of the day (>= 10%, within 20% of the high, pre-market shares >= 3% of a normal day) is bought at 09:35 and sold at 15:30 of the next session. It is held over one night, so unsettled money may pay for it; invested about 10% of all days.
night   Walk-forward models (two_ml.edge, cached in work/hyb_ml, not refitted here) predict the overnight return at 15:50. Only when more than half of the screened stocks stood above their 50-day average the evening before: the two stocks with the
        largest predicted edge after the full round-trip cost, sized by edge squared, not over a night with scheduled results and no name on more than 14 of the last 20 nights. Bought in the closing print (entry='p1550' = the price the models have just seen), sold in the next opening print.
Needs D['ann'] (table of results releases); without one swing and burst return no trades: gaps on other news have no drift in either era.
check   python3 hybrid/s_swing.py final | trunc"""
import os, sys; HERE = os.path.dirname(os.path.abspath(__file__)); sys.path[:0] = [HERE, os.path.join(os.path.dirname(HERE), 'deep')]
import numpy as np, pandas as pd, panel as P, account as A, two_events as V; X = P.X; S = A.SLOT; NONE = pd.DataFrame(columns=A.COLS)
def events(D):
    """releases public before the open of R, name eligible at the close of R-1; pre / gap = last pre-market trade / opening print over the previous close"""
    if '_sw' not in D: a = V.table(D); D['_sw'] = a[a.el & (a.ses != 'in') & (a.gap.abs() < 1.5) & (a.pre < .6)].copy()
    return D['_sw']
def nocal(D): return not (D.get('ann') and os.path.exists(D['ann']))
def stops(D, R, j, hold, trail):
    """closing print of R+hold or of the first session whose 15:50 price is under highest close since R x (1 - trail x daily volatility)"""
    p = V.prep(D); px, to = V.exitpx(D, R + hold, j, 'c'); T = len(p['c']); L = V.last(D); m = np.asarray(D['p1550'])
    for i, (r, q) in enumerate(zip(R, j) if trail else ()):
        b = min(to[i], T - 1, L[q] + 1)
        if b <= r + 1: continue
        lev = np.fmax.accumulate(p['ff'][r:b - 1, q]) * (1 - min(.5, trail * np.nan_to_num(p['vol'][r - 1, q], nan=.03))); k = np.where((m[r + 1:b, q] < lev) & np.isfinite(p['c'][r + 1:b, q]))[0]
        if len(k): to[i] = r + 1 + k[0]; px[i] = p['c'][to[i], q]
    return px, to
def swing(D, pre=.09, opn=.08, hi=.9, adv=1e7, prv=0., K=4, hold=40, trail=8., w0=.33, tilt=True, entry='p0935'):
    if nocal(D): return NONE.copy()
    a = events(D); s = a[(a.pre >= pre) & (a.hi252 >= hi) & (a.adv >= adv) & (a.prv >= prv)].sort_values(['R', 'pre'], ascending=[True, False], kind='stable'); p = V.prep(D); T = len(p['c']); L = V.last(D); R_, J_ = s.R.values, s.j.values; px, to = stops(D, R_, J_, hold, trail); W = np.minimum(w0 * (np.clip(s.pre.values / .12, .5, 2) if tilt else 1.) * np.ones(len(s)), 1.); E = np.asarray(D[entry]); live = []; out = []
    for r, q, sc, g, x, t, w in zip(R_, J_, s.pre.values, s.gap.values, px, to, W):
        live = [z for z in live if z['t_out'] > r or (z['t_out'] == r and not z['dead'])]
        if r >= T - 1 or not np.isfinite(E[r, q]) or any(z['j'] == q for z in live): continue
        if len(live) >= K:                                                               # known before the open: sell the oldest in the opening print
            old = [z for z in live if z['t_in'] < r and np.isfinite(p['o'][r, z['j']])]
            if not old: continue
            z = min(old, key=lambda z: (z['t_in'], z['score'])); live.remove(z); z.update(t_out=r, s_out=0, px_out=float(p['o'][r, z['j']]), k_out='open')
        if not g >= opn or t <= r: continue                                              # the opening print must confirm the gap
        dead = t > L[q]; z = dict(t_in=r, s_in=S[entry], j=q, t_out=t, s_out=0 if dead else 7, px_in=float(E[r, q]), px_out=x, k_in='open', k_out='close', score=sc, w=w, dead=dead); live.append(z); out.append(z)
    y = pd.DataFrame(out)[A.COLS] if out else NONE.copy(); return y[np.isfinite(y.px_out.astype(float))].reset_index(drop=True)
def burst(D, pre=.1, opn=.09, hi=.8, adv=1e7, prv=.03, out='p1530', kout='mid'):
    if nocal(D): return NONE.copy()
    a = events(D); s = a[(a.pre >= pre) & (a.hi252 >= hi) & (a.adv >= adv) & (a.prv >= prv)]; p = V.prep(D); T = len(p['c']); L = V.last(D); days = np.unique(s.R.values); E = np.asarray(D['p0935']); s = s[(s.gap >= opn) & (s.R + 2 < T)]; s = s[np.isfinite(E[s.R.values, s.j.values])].sort_values(['R', 'pre'], ascending=[True, False], kind='stable').drop_duplicates('R'); R, j = s.R.values, s.j.values
    po, to = V.exitpx(D, R + 1, j, 'c'); dead = to > L[j]; z = np.asarray(D[out])[to, j].astype(float); g = np.isfinite(z) & ~dead; po = np.where(g, z, po); so = np.where(dead, 0, np.where(g, S[out], 7)); kd = np.where(g, kout, 'close')
    k = np.searchsorted(days, R, 'right'); nx = np.where(k < len(days), days[np.minimum(k, len(days) - 1)], T + 9); q = np.minimum(nx, T - 1); m = (nx <= to) & (so > 0) & np.isfinite(p['o'][q, j]); to, po, so, kd = np.where(m, nx, to), np.where(m, p['o'][q, j], po), np.where(m, 0, so), np.where(m, 'open', kd)     # a new signal the next morning: sell in the opening print
    x = pd.DataFrame(dict(t_in=R, s_in=1, j=j, t_out=to, s_out=so, px_in=E[R, j].astype(float), px_out=po, k_in='open', k_out=kd, score=s.pre.values, w=1.)); return x[np.isfinite(x.px_out) & (x.t_out > x.t_in)][A.COLS].reset_index(drop=True)
def night(D, K=2, a=1., lo=2e7, lim=14, win=20, skip=True, breadth=.5, power=2, entry='c'):
    """a = weight of the cost in the ranking, only positive net edges trade; lo = dollar volume; breadth None = every night. Needs the finished files of work/hyb_ml for D['era'] (otherwise two_ml fits them: hours)"""
    import sleeves as Z; M = Z.M; p = M.edge(D); R = M.rows(D['era'], D); s, j = R['t'], R['j']; T = len(D['dates']); m = np.isfinite(p) & (np.asarray(D['adv'])[s, j] >= lo) & (s + 2 < T) & (s + 1 <= V.last(D)[j])
    if breadth is not None: m &= R['S'][s, 6] > breadth
    ix = np.where(m & (p > 0))[0]; s, j = s[ix], j[ix]; e = p[ix].astype(float) - a * (X.costs(D, s, j, 'close', 2.5e4) + X.costs(D, s, j, 'open', 2.5e4)); k = e > 0; s, j, e = s[k], j[k], e[k]; t = s + 1
    if skip and not nocal(D): v = V.table(D); v = v[v.ses != 'in']; k = ~np.isin((t + 1) * 10**6 + j, v.R.values * 10**6 + v.j.values); t, j, e = t[k], j[k], e[k]
    o = np.lexsort((-e, t)); t, j, e = t[o], j[o], e[o]; H = {}; n = {}; keep = np.zeros(len(t), bool)
    for i, (d, q) in enumerate(zip(t, j)):
        if n.get(d, 0) >= K: continue
        h = [x for x in H.get(q, ()) if x > d - win]
        if lim is None or len(h) < lim: h.append(d); keep[i] = True; n[d] = n.get(d, 0) + 1
        H[q] = h
    t, j, e = t[keep], j[keep], e[keep]; m5, c = np.asarray(D['p1550'])[t, j].astype(float), np.asarray(D['c'])[t, j].astype(float); pi = np.where(np.isfinite(c), c, m5) if entry == 'c' else m5; o = np.asarray(D['o']); po, to = V.exitpx(D, t + 1, j, 'o'); r = o[np.minimum(to, T - 1), j].astype(float); po = np.where(np.isfinite(r) & (to <= V.last(D)[j]), r, po)
    x = pd.DataFrame(dict(t_in=t, s_in=S[entry], j=j, t_out=to, s_out=0, px_in=pi, px_out=po, k_in='close', k_out='open', score=e)); x = x[np.isfinite(x.px_in) & np.isfinite(x.px_out) & np.isfinite(m5)]; g = x.score ** power; x['w'] = g / g.groupby(x.t_in).transform('sum'); return x[A.COLS].reset_index(drop=True)
if __name__ == '__main__' and sys.argv[1] == 'final':
    for n, f, k in (('swing', swing, {}), ('swing prv.03', swing, dict(prv=.03)), ('burst', burst, {}), ('night', night, {}), ('night every evening', night, dict(breadth=None)), ('night filled 15:50', night, dict(entry='p1550'))):
        for e in ('old', 'design'): D = P.load(e); A.show(f'{e} {n}', A.run(D, {n: f(D, **k)}, A.flat(D, [n], 1.)))
if __name__ == '__main__' and sys.argv[1] == 'trunc':                                     # everything after a day is scrambled: trades entered up to that day must not change
    D = P.load('design'); g = np.random.default_rng(1)
    for day in ('2016-06-15', '2018-10-10', '2020-03-20'):
        t0 = int(D['dates'].searchsorted(pd.Timestamp(day))); C = {k: v for k, v in D.items() if k[0] != '_'}; C['elig'] = np.array(D['elig']); C['elig'][t0 + 1:] = g.random(C['elig'][t0 + 1:].shape) < .4
        for k in 'o h l c v dv raw_c pc pre_c pre_v post_c p0935 p1000 p1530 p1550 atr adv mc'.split(): z = np.array(D[k], 'f8' if k in ('o', 'c', 'pc') else 'f4'); z[t0 + 1:] *= np.exp(g.normal(0, .15, z[t0 + 1:].shape)).astype(z.dtype); C[k] = z
        for n, f in (('swing', swing), ('burst', burst)): a, b = [y[y.t_in <= t0][['t_in', 's_in', 'j', 'w', 'px_in']].astype(float).values for y in (f(D), f(C))]; assert a.shape == b.shape and np.allclose(a, b), (n, day); print(n, day, len(a), 'entries unchanged')
