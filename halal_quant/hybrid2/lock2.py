"""The second hybrid on the locked data, once each, after FROZEN_HYBRID2.json was pushed.
python3 lock2.py oos | fresh | mirror        2021-01..2026-03 | 2026-04..2026-12 | the liquid stocks that FAIL the halal screen of 2015-2020 and of 2021-2026 (is the rule real? never a candidate for trading)
python3 lock2.py open                        the same table on nineties, old and design, where everything was designed
python3 lock2.py dry                         the three locked code paths on 2019-2020 of the design era (no locked data): oos path = models of 2003-2018 plus own past; fresh path = no pre-market volume, no 09:35 price, closing print for 15:50; mirror path = no strict screen, own model tables
python3 lock2.py v1 ERA                      the first version on the same footing: strict screen, its own styles, models and weights ('v1'), and with the auction orders of execution.py ('v1 auction')
Writes results/hybrid2/lock2_<mode>.csv (one row per era, version and variant) and lock2_<mode>_daily.parquet (daily returns, column era|version|variant). Run oos before fresh: fresh learns from the tables of oos. Every era runs in a process of its own (3-6 GB, 1 thread, 15-40 minutes where the overnight models have to be fitted; tables stay in work/hyb2/night2/t).
Variants     base | costs x 2 | one step later (09:35 -> 10:00, 15:50 -> closing print, sales at the open -> 09:35; fresh: 09:35 and the open -> 10:30) | purchases with settled money only, with the settlement of the time (T+3, T+2, T+1) and with T+1 | without its best 5 names | without its best 5 names, costs x 2;   every style alone, base and costs x 2;   SPUS, SPY, QQQ held
oos       walk-forward: a year is predicted by models of 2003..the year before. The kinds of rules and v1's results there were known: not virgin
fresh     purchases at 09:35 before October: opening print x (1 + mean move to 09:35 of the same style in the open eras, results/hybrid2/alloc2_drift.json), later the true price; everything 'at 15:50' gets the closing print"""
import os, sys, subprocess, time, pickle; os.environ.setdefault('OMP_NUM_THREADS', '1'); HERE = os.path.dirname(os.path.abspath(__file__)); sys.path[:0] = [HERE]
import numpy as np, pandas as pd, warnings; warnings.filterwarnings('ignore'); JOB = dict(open=['nineties', 'old', 'design'], oos=['oos'], fresh=['fresh'], mirror=['mirror_design', 'mirror_oos'], dry=['dry', 'dryfresh', 'mirror_dry'])
def row(e, v, var, s, n, big=None): return dict(era=e, version=v, variant=var, **{k: float(s[k]) for k in ('month', 'month_geo', 'med_month', 'm10', 'mneg', 'CAGR', 'DD', 'sharpe', 'vol', 'end')}, trades=n, **dict(zip(('largest_name', 'nights_45'), big or (np.nan, np.nan))), **{f'y{y}': round(float(x), 1) for y, x in s['years'].items()})
def panel(e):
    """panel of a job; the dry ones are the design era under another name, scored 2019-2020"""
    import lab as B, night2 as N
    if e in ('nineties', 'old', 'design', 'oos', 'fresh'): return B.load(e)
    if e in ('mirror_design', 'mirror_oos'): return B.mirror(e[7:])
    B.X.WIN[e] = ('2019-01-01', '2020-12-31'); N.YEARS[e.split('_')[-1]] = (2019, 2099); D = {k: v for k, v in B.load('design').items() if isinstance(k, str) and k[0] != '_'}; D['era'] = e
    if e != 'mirror_dry': D['mask_era'] = 'design'
    if e == 'dryfresh': c = np.asarray(D['c']); D['fill1550'] = np.array(c, 'f4'); D['pre_v'] = np.full(c.shape, np.nan, 'f4'); D['m5'] = np.full(c.shape, np.nan, 'f4'); D['p0935'] = np.array(D['o'], 'f4')
    B.P._C[e] = B.X._C[e, False] = D; return D
def one(e, part):
    """all versions and variants of one era"""
    import lab as B, alloc2 as L, night2 as N, execution as E, shutil; t0 = time.time(); D = panel(e); dry = 'dry' in e; rows = []; keep = {}
    if dry: root = f'{B.OUT}/alloc2/{e}'; shutil.rmtree(root, ignore_errors=True); os.makedirs(f'{root}/m'); os.makedirs(f'{root}/x'); old = E.W30, N.M.W; E.W30, N.M.W = f'{root}/x', f'{root}/m'
    def add(v, var, q): rows.append(row(e, v, var, q['s'], len(q['tr']), L.largest(D, q) if var == 'base' and v in L.VERSIONS else None)); keep[f'{e}|{v}|{var}'] = q['r']; s = q['s']; print(f"{e:13s} {v:8s} {var:40s} {s['month']:+6.2f} geo {s['month_geo']:+.2f} >=10% {s['m10']:.0f} DD {s['DD']:.0f} Sh {s['sharpe']:.2f} n {len(q['tr'])}", s['years'], flush=True); pd.DataFrame(rows).to_csv(part + '.csv', index=False)
    try:
        for v in L.VERSIONS:
            q = L.run(D, v); add(v, 'base', q); b = q['tr'].groupby('j').pnl.sum().nlargest(5).index; print('   mean share invested', q['ex'].mean().round(3).to_dict(), 'profit by style', q['tr'].groupby('sleeve').pnl.sum().round(0).to_dict(), 'purchases', q['tr'].groupby('sleeve').size().to_dict(), round(time.time() - t0), 's', flush=True); q['tr'].to_parquet(f'{part}_{v}_trades.parquet')
            add(v, 'costs x 2', L.run(D, v, mult=2.)); add(v, 'one step later', L.run(D, v, late=True)); add(v, 'settled money only, settlement of the time', L.run(D, v, settle='then')); add(v, 'settled money only, T+1', L.run(D, v, settle='T+1')); add(v, 'without its best 5 names', L.run(D, v, drop=b)); add(v, 'without its best 5 names, costs x 2', L.run(D, v, mult=2., drop=b))
        for n, x in L.trades(D, 'main').items():
            z = (x.t_in >= D['dates'].searchsorted(pd.Timestamp(B.X.WIN[e][0]))).any() if len(x) else False
            if z: add(f'only {n}', 'base', B.alone(D, x)); add(f'only {n}', 'costs x 2', B.alone(D, x, mult=2.))
            else: print(e, n, 'no trades in this era', flush=True)
        d = D['dates']; w = B.X.WIN[e]; i = (d >= pd.Timestamp(w[0]) - pd.Timedelta('6D')) & (d <= w[1])
        for n in ('SPUS', 'SPY', 'QQQ'):
            r = pd.Series(np.asarray(D[n], float), d)[i].pct_change()[w[0]:]
            if r.notna().sum() > .9 * len(r): r = r.fillna(0.); add(n, 'held', dict(s=B.A.stats(r), r=r, tr=[]))
        if e in ('dry', 'dryfresh'): compare(L, D, e)
        if e == 'oos': import events2 as V2; S = L.strict(D); V2.save_prior(S)                                      # reference events for the first mornings of fresh
    finally:
        if dry: E.W30, N.M.W = old; shutil.rmtree(root); [os.remove(f'{N.W}/{k}') for k in os.listdir(N.W) if k.startswith(f'{e}_')]
    pd.DataFrame(keep).to_parquet(part + '_daily.parquet'); print(e, 'done', round(time.time() - t0), 's', flush=True)
def compare(L, D, e):
    """the dry path must find the purchases of the design era itself (night: refitted trees draw whole days at random, so not every name agrees; fresh: no pre-market volume)"""
    import lab as B; Q = B.load('design'); a = Q['dates'].searchsorted(pd.Timestamp('2019-01-01')); x, y = L.trades(D, 'main'), L.trades(Q, 'main')
    for n in y:
        f = lambda z: {(int(t), int(j)) for t, j in zip(z.t_in, z.j) if t >= a} if len(z) else set(); p, q = f(x[n]), f(y[n]); print(f'   {e} {n}: purchases {len(p)}, in design {len(q)}, in common {len(p & q)}', flush=True)
def v1(e):
    import lab as B, screen as Q, execution as E; from alloc2 import largest as big; sys.argv = ['x', e]; import lock_hybrid as K; L = K.L; D = Q.use(E.ready(e)); t = Q.v1(e); rows = []; keep = {}; TR = {'v1': t}
    try: TR['v1 auction'] = {k: x for k, x in E.upgrade(D, t, p=E.edge30(D)).items()}
    except Exception as x: print('v1 auction not available:', repr(x)[:200], flush=True)
    for m in ('universal', 'calm'):
        c = m == 'calm'; pick = lambda q: {**{n: x for n, x in q.items() if n != 'calm'}, **({'night': q['calm']} if c else {})}; R = L.history(D, pick(t), 'base', 1., c)
        for tag, q in TR.items():
            z = pick(q); g = lambda tr, mu=1., **k: L.hybrid(D, m, 'base', mu, trades=tr, R=R, **k); b = g(z); W = b['W']; top = b['tr'].groupby('j').pnl.sum().nlargest(5).index; lt = K.later(D, {n: x.assign(s_in=x.s_in.astype(int)) for n, x in z.items() if len(x)})
            for var, o in {'base': b, 'costs x 2': g(z, 2.), 'one step later': g(lt, W=W), 'without its best 5 names': g(z, drop=top), 'without its best 5 names, costs x 2': g(z, 2., drop=top)}.items(): rows.append(row(e, f'{tag} {m}', var, o['s'], len(o['tr']), big(D, o) if var == 'base' else None)); keep[f'{e}|{tag} {m}|{var}'] = o['r']; print(rows[-1]['version'], var, rows[-1]['month'], rows[-1]['DD'], rows[-1]['sharpe'], flush=True)
            b['tr'].to_parquet(f"{B.OUT}/alloc2/v1_{e}_{tag.replace(' ', '_')}_{m}_trades.parquet")
    pd.DataFrame(rows).to_csv(f'{B.RES}/lock2_v1_{e}.csv', index=False); pd.DataFrame(keep).to_parquet(f'{B.RES}/lock2_v1_{e}_daily.parquet')
def main(mode):
    import lab as B; W = f'{B.OUT}/alloc2'; os.makedirs(W, exist_ok=True)
    if mode in ('oos', 'fresh', 'mirror') and not os.path.exists(B.FROZEN2): raise SystemExit(f'{mode} is locked until FROZEN_HYBRID2.json exists')
    F = [f'{W}/{mode}_{e}' for e in JOB[mode]]
    for e, f in zip(JOB[mode], F): subprocess.run([sys.executable, '-W', 'ignore', os.path.abspath(__file__), 'one', e, f], check=True)
    o = pd.concat([pd.read_csv(f + '.csv') for f in F], ignore_index=True); o.to_csv(f'{B.RES}/lock2_{mode}.csv', index=False); pd.concat([pd.read_parquet(f + '_daily.parquet') for f in F], axis=1).to_parquet(f'{B.RES}/lock2_{mode}_daily.parquet'); print(o[[c for c in o if not (c[0] == 'y' and c[1:].isdigit())]].to_string())
if __name__ == '__main__': one(*sys.argv[2:4]) if sys.argv[1] == 'one' else v1(sys.argv[2]) if sys.argv[1] == 'v1' else main(sys.argv[1])
