"""THE SAME DAY in the second hybrid: the daytime gets NO budget.   import day2 as D2; D = Q.use(B.load(era)); tr = D2.day(D)      (tr is EMPTY on purpose: account.COLS, no rows)
Verdict    no purchase at 09:35 - 15:30 with a sale the same day, or one session later, kept a gain in all open eras at double cost, with a later entry and without its five best names. Drop v1's day sleeve AND its overnight reserve; the money serves the styles that hold overnight
v1's day   (s_day.day: two model names + results gaps, 09:35 -> close) lives from the first 25 minutes after the opening print and from models that had seen the era: python3 day2.py table ERA prints it on the v2 screen at 09:35, at 10:00, and with models trained on the OTHER eras only
gaps()     the least bad rule, FOR THE RECORD ONLY: results before the open, gap >= 15%, within 10% of the 52-week high. About 7 trades a year; it stops working at a gap of 20% and at 12% with a 10:00 entry, i.e. a peak, not a plateau. swing and burst already use the same mornings
refit()    honest version of v1's day models: mode 'loo' = trained on the other eras only, 'wf' = v1's walk-forward with other seeds, 'wf9' = plus the nineties, 'na' = without the two_ml columns, 'nv' = without pre-market volume. Predictions are cached in S/work/hyb2/day2/ml (a missing seed takes 5-10 minutes)
python3 day2.py table ERA | trunc ERA        every variant looked at: results/hybrid2/day2.csv, day2_model.csv, day2_hold.csv, day2_ml_legs.csv, day2_scan.csv, day2_extremes.csv, day2_hypotheses.csv; the final table: day2_final_<era>.csv"""
import os, sys; HERE = os.path.dirname(os.path.abspath(__file__)); sys.path[:0] = [HERE]
import numpy as np, pandas as pd, lab as B, screen as Q, execution as E, s_day as G, two_events as V; A, P, X = B.A, B.P, B.X; W = f'{B.OUT}/day2/ml'; NONE = pd.DataFrame(columns=A.COLS); PICK = dict(K_=2, a=1.5, b=.001, risk=1., vt=.02)
def day(D):
    """THE rule: no same-day trades"""
    return NONE.copy()
def gaps(D, gap=.15, hi=.9, prv=.01, entry='p0935', nmax=2):
    """research only. Decided at 09:35 of day t with: release time, opening print (repaired with the 09:35 price as in two_events.prep), pre-market volume, and rows up to t-1 for everything else; sold in the closing auction of t"""
    return E.auction(D, G.gapup(D, entry=entry, out='p1550', gap=gap, hi=hi, prv=prv, nmax=nmax), 'day')
def later(D, tr, k='p1000'):
    """the same purchases at a later clock price (names without one are dropped)"""
    p = np.asarray(D[k])[tr.t_in.values.astype(int), tr.j.values.astype(int)].astype(float); x = tr.copy(); x['px_in'] = p; x['s_in'] = A.SLOT[k]; x['k_in'] = G.KIN[k]; return x[np.isfinite(p)].reset_index(drop=True)
def years(e): return sorted(set(G.rows(P.load(e))['yr'].tolist()))
def member(D, kind, sd, mode):
    """one model: gb, sm = boosted trees, re = ridge on random units, rgb, rre = the same for results mornings"""
    e = D['era']; res = kind[0] == 'r' and kind != 're'; sub = G.results if res else G.own0 if mode == 'nv' else G.own1; tag = ('resq' if res else 'o3') + ('wf9' if mode == 'wf9' else ''); G.ERAS = ['nineties', 'old', 'design'] if mode == 'wf9' and not res else ['old', 'design']; oth = [q for q in ('nineties', 'old', 'design') if q != e and not (res and q == 'nineties')] if mode == 'loo' else None; k = dict(vol=mode != 'nv')
    if kind in ('re', 'rre'): return G.predict_relu(D, lam=.1, sub=sub, tag=tag, seeds=(sd,), train=oth, A_=mode != 'na', **k)
    return G.predict(D, z=True, seeds=(sd,), sub=sub, tag=tag, train=[(q, years(q)) for q in oth] if oth else None, **dict(gb={}, sm=G.SM, rgb=G.SR)[kind], **({} if mode != 'na' else dict(A_=False)), **k)
def refit(D, seeds=(11, 12), mode='loo', **k):
    """trades of v1's day MODEL (without the results-gap rule) with other seeds or other training eras; D = panel of the v2 screen"""
    os.makedirs(W, exist_ok=True); keep = G.W, G.ERAS; e = D['era']
    for q in ('nineties', 'old', 'design'):
        for f in (f'{q}_F.npy', f'{q}_Y.npz'):
            if not os.path.lexists(f'{W}/{f}'): os.symlink(f'{keep[0]}/{f}', f'{W}/{f}')
    G.W = W
    try: m = lambda n: np.mean([member(D, n, s, mode) for s in seeds], axis=0); g = (m('gb') + m('sm')) / 4 + m('re') / 2; r = m('rgb') / 2 + m('rre') / 2
    finally: G.W, G.ERAS = keep
    p = np.where(np.isfinite(r), (np.where(np.isfinite(g), g, r) + r) / 2, g).astype('f4'); R = G.rows(D); h = np.asarray(Q.mask(e)[:len(D['dates'])]); p = np.where(h[R['t'] - 1, R['j']], p, np.nan); return E.auction(D, G.pick(D, p, 'p0935', **{**PICK, **k}), 'day')
def no5(D, tr):
    """trades without the five names that earned most"""
    q = B.alone(D, tr)['tr']; return tr[~tr.j.isin(q.groupby('j').pnl.sum().nlargest(5).index)]
def show(D, name, build, **k):
    e = D['era']; q = build if isinstance(build, tuple) else None; r = B.score(name, lambda D: build, eras=(e,), log=f'day2_final_{e}', show=False, **k); s = (A.run(D, *q, cap=.5, **k) if q else B.alone(D, build, **k))['s']; w = '' if q else f" | no best five {B.alone(D, no5(D, build))['s']['month']:+.2f} (x2 {B.alone(D, no5(D, build), mult=2.)['s']['month']:+.2f})"
    print(f"{e:8s} {name:58s} {r[e + '_month']:+.2f} (x2 {r[e + '_month_x2']:+.2f}) DD {r[e + '_DD']:.0f} Sh {r[e + '_sh']:.2f} n {r[e + '_n']}{w} | {' '.join(f'{int(a)}:{b:+.0f}' for a, b in s['years'].items())}", flush=True)
def table(era):
    """average month %, at double cost, drawdown, Sharpe, trades, years: v1's day style, its honest refits, the results gaps, and the whole v1 account with and without the day"""
    D = Q.use(E.ready(era)); v = Q.v1(era); x = E.auction(D, v['day'], 'day'); show(D, "v1 day", x); show(D, "v1 day, entry 10:00", later(D, x))
    if era != 'nineties':
        y = refit(D); show(D, 'day model trained on the other eras', y); show(D, 'day model trained on the other eras, entry 10:00', later(D, y))
        for g in (.10, .15, .20): z = gaps(D, g); show(D, f'results gap >= {g:.2f}', z); show(D, f'results gap >= {g:.2f}, entry 10:00', gaps(D, g, entry='p1000'))
    u = E.upgrade(D, v, p=E.edge30(D)); w = pd.read_parquet(f'{B.S}/work/hyb_alloc/lock_{era}_universal_W.parquet').reindex(D['dates']).fillna(0.); t = {n: k for n, k in u.items() if n != 'calm' and len(k) and n in w}; show(D, 'account: v1 weights, all styles', (t, w[list(t)]), idle=1., reserve=1.)
    if era != 'nineties': ev = x[x.score > 5]; k = set(zip(ev.t_in, ev.j)); h = {**t, 'day': pd.concat([ev, y[[q not in k for q in zip(y.t_in, y.j)]]], ignore_index=True)}; show(D, 'account: the same, day model trained on the other eras', (h, w[list(h)]), idle=1., reserve=1.)
    d = [n for n in t if n not in ('day', 'scalp')]; f = (w.sum(axis=1) / w[[n for n in w if n not in ('day', 'scalp')]].sum(axis=1).where(lambda q: q > 1e-9)).fillna(0.); show(D, 'account: no day, no scalp, their money shared by the others', ({n: t[n] for n in d}, w[d].mul(f, axis=0)), idle=1., reserve=0.)
def trunc(era, cuts=5, names=1500, span=700):
    """no-look-ahead test of gaps(): on `cuts` mornings with a trade, every price, volume and screen row after that morning's 09:35 is scrambled; the trades up to and including that morning (name, order, weight, purchase price) must not move. day() has no trades to test"""
    D = Q.apply(B.load(era)); a, b = np.asarray(D['p0935']), np.asarray(D['c']); print('names with a price at 09:35 and none at the close', int((np.isfinite(a) & ~np.isfinite(b)).sum())); full = gaps(D, .15); days = np.unique(full.t_in[full.t_in > span // 2 + 260].astype(int)); g = np.random.default_rng(7); n = tested = 0; NOW = ('o', 'pc', 'pre_c', 'pre_v', 'p0935')
    for cut in np.sort(g.choice(days, min(cuts, len(days)), replace=False)):
        lo, hi = max(0, cut - span), min(len(D['dates']), cut + 60); jx = np.unique(np.r_[np.argsort(-np.nan_to_num(np.asarray(D['adv'][lo:hi])).sum(0))[:names], full.j[full.t_in == cut].astype(int)]); out = []
        for e in ('ta', 'tb'):
            K = {'era': e, 'ann': D.get('ann') or V.ANN[era]}
            for k, v in D.items():
                if not isinstance(k, str) or k[0] == '_' or k in K: continue
                if k == 'meta': x = v.iloc[jx].reset_index(drop=True)
                elif getattr(v, 'ndim', 0) == 2: x = np.array(v[lo:hi][:, jx])
                elif k in ('lastidx', 'haircut'): x = np.asarray(v)[jx] - (lo if k == 'lastidx' else 0)
                elif k in ('SPY', 'SPUS', 'QQQ'): x = v.iloc[lo:hi].copy()
                elif k == 'dates': x = v[lo:hi]
                else: x = v
                if e == 'tb' and getattr(x, 'ndim', 0) == 2 and k != 'meta': s = cut - lo + (k in NOW); z = x[s:]; x[s:] = g.permuted(z, axis=1) if z.dtype == bool else z * np.exp(g.normal(0, .3, z.shape))
                if e == 'tb' and k in ('SPY', 'QQQ'): x.iloc[cut - lo:] *= 1.3
                K[k] = x
            out.append([(q := gaps(K, gp, h, nmax=m))[q.t_in <= cut - lo][['t_in', 'j', 'score', 'w', 'px_in']].reset_index(drop=True) for gp, h, m in ((.15, .9, 2), (.10, .9, 2), (.05, 0., 9))])
        for x, y in zip(*out): assert len(x) == len(y) and np.allclose(x.values.astype(float), y.values.astype(float)), f'trades moved, cut {D["dates"][cut].date()}'; n += len(x); tested += int((x.t_in == cut - lo).sum())
    assert tested > 0; print(f'truncation test passed: {era}, {n} trades compared, {tested} of them on the scrambled mornings')
if __name__ == '__main__': dict(table=table, trunc=trunc)[sys.argv[1]](sys.argv[2])
