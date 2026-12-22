"""Parallel design-period runner. Every configuration tried is appended to results/trials.csv."""
import os, sys, time, json, numpy as np, pandas as pd, multiprocessing as mp
import lib, engine, strategies as S
D = None
def boot(**k):
    global D; t = time.time(); D = lib.load(design=True, **k); print(f"loaded {D['c'].shape} {D['dates'][0].date()}..{D['dates'][-1].date()} in {time.time()-t:.0f}s | eligible/day {D['elig'].sum(1)[300:].mean():.0f}", flush=True); return D
def one(a):
    tag, fn, kw, run = a; k = fn(D) if callable(fn) else getattr(S, fn)(D, **kw); r = engine.Book(D).run(**{**k, **run}); o = r.stats(); y = r.r.groupby(r.r.index.year).apply(lambda x: (1 + x).prod() - 1)
    h1 = r.r[:'2017-12-31']; h2 = r.r['2018-01-01':]; o['c1'], o['c2'] = [100 * ((1 + h).prod() ** (252 / len(h)) - 1) for h in (h1, h2)]
    z = r.r[:'2019-12-31']; o['x20'] = 100 * ((1 + z).prod() ** (252 / len(z)) - 1); cg = lambda q: 100 * ((1 + q.r).prod() ** (252 / len(q.r)) - 1)
    top = r.tr.groupby('j').pnl.sum().sort_values().index[-5:].astype(int).tolist(); o['xt5'] = cg(engine.Book(D).run(**{**k, **run, 'ban': top})); o['c2x'] = cg(engine.Book(D).run(**{**k, **run, 'cost_mult': 2.0}))
    return dict(tag=tag, fn=getattr(fn, '__name__', fn), kw=json.dumps(kw), run=json.dumps(run), **o, **{str(k): 100 * v for k, v in y.items()})
def go(cfg, warm=(), show=True, log=True):
    for f, a in warm: getattr(S, f)(D, *a)                              # populate the shared feature cache before forking
    one(cfg[0])
    with mp.get_context('fork').Pool(4) as p: R = pd.DataFrame(p.map(one, cfg, chunksize=1))
    os.makedirs('results', exist_ok=True); f = 'results/trials.csv'
    if log: R.to_csv(f, mode='a', header=not os.path.exists(f), index=False)
    if show: 
        pd.set_option('display.width', 250, 'display.max_columns', 40, 'display.max_colwidth', 60)
        c = ['tag', 'net_day_geo', 'CAGR', 'maxDD', 'sharpe', 'calmar', 'trades', 'win', 'PF', 'hold', 'expo', 'turn_yr', 'c1', 'c2', 'x20', 'xt5', 'c2x'] + [x for x in R if x.isdigit()]; print(R[[x for x in c if x in R]].round(dict(net_day_geo=3, sharpe=2, calmar=2, PF=2, expo=2)).round(1 if False else 3).to_string(index=False, float_format=lambda v: f'{v:.3g}'))
    return R
