"""One cash account that trades every surviving edge of the third search together (long only, no leverage, T+1 settled cash, idle cash earns 0).
sleeves: E earnings night (six-rank score) | M earnings night (tree model) | C crash dip touch | B two-clock breakout | I insiders' purchases (micro caps / far below their price) | P quiet pre-market dip
usage: python3 deep/book.py trades [design|oos]   (build every sleeve's candidate trades)
       python3 deep/book.py search                (design years only: combinations and sizes)
       python3 deep/book.py run design|oos        (the frozen books of FROZEN_DEEP.json)
Costs are charged inside the simulator on the real order size: half-spread by dollar volume (kit.hs), impact 0.5 x daily volatility x sqrt(order / dollar volume), commission with its minimum."""
import os, sys; HERE = os.path.dirname(os.path.abspath(__file__)); sys.path[:0] = [os.path.dirname(HERE), HERE]
os.environ.setdefault('OMP_NUM_THREADS', '1'); os.environ.setdefault('NUMBA_NUM_THREADS', '1')
import json, numpy as np, pandas as pd, numba as nb, kit as K, warnings; warnings.filterwarnings('ignore')
WK = f'{K.S}/work/deep_book'; os.makedirs(WK, exist_ok=True); RES = f'{os.path.dirname(HERE)}/results/deep'
KIND = {'open': 0, 'close': 1, 'limit': 2, 'stop': 3}; HM = {'base': (2., 1., 0., 3.), 'opt': (1.5, .7, 0., 1.5)}; COLS = 'sleeve t_in j t_out px_in px_out ph_in ph_out kin kout w score tod'.split()

@nb.njit(cache=True)
def _sim(C, adv, last, hc, ti, pi, j, to, po, xi, xo, sl, w, hi, ho, ii, io, ai, ao, pri, pro, cap, NS, t0, t1, cash0, part, mult, cps, cmin, K):
    """events sorted by (t_in, ph_in, time of day, -score). hi/ho = half-spread part, ii/io = impact coefficient (0 for limit fills), ai/ao = dollar volume, pri/pro = raw prices for the per-share commission"""
    T = C.shape[0]; eq = np.full(T, np.nan); ex = np.zeros(T); P = np.full(K, -1); sh = np.zeros(K); lp = np.zeros(K); cost = np.zeros(K); cash = cash0; e = cash0; held = np.zeros(C.shape[1], np.bool_); cnt = np.zeros(NS, np.int64); out = []; n = len(ti); i = np.searchsorted(ti, t0)
    for t in range(t0, t1):
        new = 0.
        for ph in range(2):
            for k in range(K):
                q = P[k]
                if q < 0 or to[q] != t or po[q] != ph: continue
                g = sh[k] * xo[q]; c = mult * (ho[q] + io[q] * np.sqrt(g / ao[q]) + max(cps / pro[q], cmin / max(g, 1.))); g *= 1 - min(c, .5); new += g; out.append((q, t, g - cost[k], g / cost[k] - 1, cost[k])); P[k] = -1; held[j[q]] = False; cnt[sl[q]] -= 1
            while i < n and ti[i] == t and pi[i] == ph:
                q = i; i += 1
                if held[j[q]] or cnt[sl[q]] >= cap[sl[q]]: continue
                k = -1
                for m in range(K):
                    if P[m] < 0: k = m; break
                if k < 0: continue
                x = min(w[q] * e, cash / 1.02, part * adv[t - 1, j[q]])
                if not (x >= .25 * w[q] * e) or x < 500: continue
                c = mult * (hi[q] + ii[q] * np.sqrt(x / ai[q]) + max(cps / pri[q], cmin / x)); x = min(x, cash / (1 + c)); P[k] = q; held[j[q]] = True; cnt[sl[q]] += 1; sh[k] = x / xi[q]; lp[k] = xi[q]; cost[k] = x * (1 + c); cash -= cost[k]
                if to[q] == t and po[q] == ph: g = sh[k] * xo[q]; c = mult * (ho[q] + io[q] * np.sqrt(g / ao[q]) + max(cps / pro[q], cmin / max(g, 1.))); g *= 1 - min(c, .5); new += g; out.append((q, t, g - cost[k], g / cost[k] - 1, cost[k])); P[k] = -1; held[j[q]] = False; cnt[sl[q]] -= 1
        v = 0.
        for k in range(K):
            q = P[k]
            if q < 0: continue
            if t > last[j[q]]: g = sh[k] * lp[k] * (1 - hc[j[q]]); new += g; out.append((q, t, g - cost[k], g / cost[k] - 1, cost[k])); P[k] = -1; held[j[q]] = False; cnt[sl[q]] -= 1; continue
            if not np.isnan(C[t, j[q]]): lp[k] = C[t, j[q]]
            v += sh[k] * lp[k]
        cash += new; e = cash + v; eq[t] = e; ex[t] = v / e
    return eq, ex, out
def sim(D, tr, cap, w=None, prio=None, level='base', mult=1., start='2015-01-01' if K.MODE == 'design' else '2021-01-01', end=K.END, cash0=5e4, part=.01, K_=40, drop=None):
    """cap: {sleeve: max positions}; w: {sleeve: share of equity per position} (E/M/P trades carry their own weight, w then scales them); prio: {sleeve: number added to the ranking}"""
    d = D['dates']; t0 = max(1, d.searchsorted(pd.Timestamp(start))); t1 = d.searchsorted(pd.Timestamp(end), side='right'); S = sorted(cap); x = tr[tr.sleeve.isin(S) & (tr.t_in >= t0) & (tr.t_in < t1) & np.isfinite(tr.px_in) & np.isfinite(tr.px_out)].copy()
    if drop is not None: x = x[~x.j.isin(drop)]
    for s in S:
        if w and s in w: x.loc[x.sleeve == s, 'w'] *= w[s]
    x['pr'] = x.sleeve.map(prio or {}).fillna(0); x['rk'] = x.groupby('sleeve').score.rank(pct=True); x = x.sort_values(['t_in', 'ph_in', 'tod', 'pr', 'rk'], ascending=[True, True, True, False, False], kind='stable').reset_index(drop=True); b = level == 'base'
    if '_vol' not in D: K.cost_mats(D, 'base', 1e4)
    g = lambda k, t: np.ascontiguousarray(x[k].values.astype(t)); j = g('j', 'int64'); L = np.minimum(D['lastidx'].astype(int)[j], len(d) - 1)
    def side(t, kind): t = np.minimum(t, L); px, adv, mc = [np.asarray(D[k])[t, j].astype(float) for k in ('raw_c', 'adv', 'mc')]; adv = np.maximum(np.nan_to_num(adv, nan=1e5), 1e5); px = np.nan_to_num(px, nan=2.); h = np.nan_to_num(K.hs(px, adv, mc, level), nan=.0035) * np.array(HM[level])[kind]; return h, np.where(kind == 2, 0., (.5 if b else .25) * np.nan_to_num(D['_vol'][t, j], nan=.03)), adv, px
    hi, ii, ai, pri = side(g('t_in', 'int64'), g('kin', 'int64')); ho, io, ao, pro = side(g('t_out', 'int64'), g('kout', 'int64'))
    eq, ex, out = _sim(np.asarray(D['c'], 'f8'), np.asarray(D['adv'], 'f8'), D['lastidx'].astype('int64'), np.asarray(D['haircut'], 'f8'), g('t_in', 'int64'), g('ph_in', 'int64'), j, g('t_out', 'int64'), g('ph_out', 'int64'), g('px_in', 'f8'), g('px_out', 'f8'), x.sleeve.map({s: i for i, s in enumerate(S)}).values.astype('int64'), g('w', 'f8'), hi, ho, ii, io, ai, ao, pri, pro, np.array([cap[s] for s in S]), len(S), t0, t1, cash0, part, mult, (.015 if b else .005) * (1.15 if b else 1.), 1.89 * 1.15 if b else 1., K_)
    q = pd.DataFrame(out, columns=['q', 't_exit', 'pnl', 'net', 'cost']).join(x, on='q'); q['gross'] = q.px_out / q.px_in - 1; q['ticker'] = D['meta'].ticker.values[q.j.astype(int)] if len(q) else []; r = pd.Series(eq[t0:t1], d[t0:t1]).pct_change(); r.iloc[0] = eq[t0] / cash0 - 1; return dict(r=r, tr=q, s=K.summ(r, q, ex[t0:t1].mean()), eq=pd.Series(eq[t0:t1], d[t0:t1]))
def geo(r): return 100 * np.expm1(np.log1p(r).mean())

# ------------------------------------------------ candidate trades of each sleeve (identical rules to the family files)
def fin(x, s): x = x.copy(); x['sleeve'] = s; [x.__setitem__(k, v) for k, v in dict(tod=0., ph_in=0, ph_out=0).items() if k not in x]; return x[COLS]
def earn(D, z, th, s, total=.5, cap=.5):
    k = z[z.el2 & (z.edge > th) & np.isfinite(z.op) & np.isfinite(z.p1550)]; k = k[np.asarray(D['elig'])[np.maximum(k.R.values - 2, 0), k.j.values]]; n = k.groupby('R').j.transform('size').values; return fin(pd.DataFrame(dict(t_in=k.R.values - 1, j=k.j.values, t_out=k.R.values, px_in=k.p1550.values, px_out=k.op.values, ph_in=1, ph_out=0, kin=1, kout=0, w=np.minimum(cap, total / n), score=k.edge.values)), s)
def crash(s, v=.05, a=-.3, b=-.2, x=.10, hold=21, tgt=.2, start='2015-01-01', end=K.END):
    import small_reversal as R; X = R.r_touch(s, R.setA(s, v, a, b), hold=hold, tgt=tgt, start=start, end=end) if x == .10 else s.dip(R.setA(s, v, a, b), x, hold, 3, mode='touch', tgt=tgt, start=start, end=end); X = X['X']; ko = np.where(X.why == 2, np.where(X.px_out > X.px_in * (1 + tgt) * 1.0001, 0, 2), 1); return fin(X.assign(kin=2, kout=ko, w=1 / 3, tod=.3), 'C')
def breakout(D, **k):
    import small_momentum as M; L = []
    for t, p in M.two_clock(D, **k): L.append(t.assign(kin=1 if p == 0 else 0, kout=np.select([t.why == 1, t.why == 2, t.why == 7, t.why >= 5], [3, 2, 1, 0], 0), w=.5, tod=.5, score=t.score.values + 10 * p))
    return fin(pd.concat(L, ignore_index=True), 'B')
def insiders(D, hold=40, **k):
    import insider_rules as N; e = N.rule_a(D, **k); x = N.trades(D, e, hold, 3, score='sc'); return fin(x.assign(kin=0, kout=np.where(x.ph_out == 1, 1, 0), w=1 / 3, tod=0.), 'I')
def predip(D, level='base', **k):
    import overnight_close as O; m = O.dipmask(**k); a = O.trades(m, -O.ctx()['x'], 1, 'open', 'close', level, 3); a['w'] = O.dyn(m, 3, .5)[a.fi.values]; g = a.px_out.values < 1e-8; a['px_in'] = D['o'][a.t_in.values, a.j.values]; a['px_out'] = np.where(g, 1e-9, D['c'][a.t_out.values, a.j.values]); return fin(a.assign(kin=0, kout=np.where(a.ph_out == 1, 1, 0), tod=0.), 'P')
def build(mode='design'):
    import small_momentum as M, small_reversal as R, filings_earnings as F; D = M.data(); out = []
    for nm, th, s in (('earn_night_simple', 0., 'E'), ('earn_night_ml', .001, 'M')): z = pd.read_parquet(f'{F.W}/{nm}.parquet'); out.append(earn(D, z, th, s))
    out.append(crash(R.Ctx(D))); out.append(breakout(D)); out.append(insiders(D)); out.append(predip(D)); x = pd.concat(out, ignore_index=True); x.to_parquet(f'{WK}/trades_{mode}.parquet'); print(x.groupby('sleeve').agg(n=('j', 'size'), gross=('px_out', lambda v: 0))); return D, x
def show(n, r): s = r['s']; print(f"{n:34s} day {s['day_net']:.3f} DD {s['DD']:.0f} Sh {s['sharpe']:.2f} n {s['trades']} gr {s['gross_bp']:.0f} net {s['net_bp']:.0f} ex {s['expo']:.2f} {[float(v) for v in s['by_year'].values()]}", flush=True)
if __name__ == '__main__':
    if sys.argv[1] == 'trades': build(*sys.argv[2:])
