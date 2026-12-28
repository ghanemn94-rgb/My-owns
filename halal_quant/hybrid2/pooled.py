"""Pooled numbers of section I: 2021-01..2026-12-24 (oos and fresh, each era started with $50,000).   python3 pooled.py -> results/hybrid2/pooled.csv
95% range = 10,000 resamples of the 72 months in blocks of three. The rows 'night' and 'half' were picked after 2021-2026 had been seen; 'v1 auction' = the first hybrid with the opening-auction orders of the second, a comparison planned before the test for 2021-March 2026 and run afterwards for April-December 2026."""
import os, sys; HERE = os.path.dirname(os.path.abspath(__file__)); sys.path[:0] = [HERE]
import numpy as np, pandas as pd, lab as B, account2 as A2, alloc2 as L, warnings; warnings.filterwarnings('ignore')
R = {}
for e in ('oos', 'fresh'):
    q = pd.read_parquet(f'{B.RES}/lock2_{e}_daily.parquet'); q.columns = [c.split('|', 1)[1] for c in q]; n = pd.read_parquet(f'{B.OUT}/night_only_{e}.parquet'); D = B.load(e); tr = L.trades(D)['night']; f = q['SPUS|held']; H = {}
    half = lambda x, **k: .5 * f + .5 * A2.run(D, dict(night=x), pd.DataFrame({'night': 1.}, index=D['dates']), cap=.5, cash0=25000., **k)['r']      # an account of its own: the fund half never pays for overnight purchases
    for tag, m, s in (('half|base', 1., None), ('half|costs x 2', 2., None), ('half|settled then', 1., 'then')): H[tag] = half(tr, mult=m, settle=s)
    H['half|one step later'] = half(L.later(D, {**{k: tr.iloc[:0] for k in L.ORDER}, 'night': tr})['night']); R[e] = pd.concat([q, n.add_prefix('night|'), pd.DataFrame(H)], axis=1)
    v = pd.read_parquet(f'{B.RES}/lock2_v1_{e}_daily.parquet'); v.columns = [c.split('|', 1)[1] for c in v]; v = v[[c for c in v if 'universal' in c]].reindex(q.index).fillna(0.)      # the first hybrid on the strict screen, old orders and auction orders
    R[e] = pd.concat([R[e], v], axis=1)
C = [c for c in R['oos'] if c in R['fresh'] and not c.startswith('only')]; g = np.random.default_rng(0); out = []
for c in C:
    r = pd.concat([R['oos'][c], R['fresh'][c]]); m = 100 * ((1 + r).groupby([r.index.year, r.index.month]).prod() - 1).values; ix = (g.integers(0, len(m), (10000, len(m) // 3))[:, :, None] + np.arange(3)) % len(m); b = m[ix].reshape(10000, -1).mean(1); z = A2.stats(r)
    out.append(dict(row=c, months=len(m), month=round(m.mean(), 3), lo=round(np.quantile(b, .025), 2), hi=round(np.quantile(b, .975), 2), above10=round(100 * (m >= 10).mean(), 1), losing=round(100 * (m < 0).mean(), 1), DD=float(z['DD']), sharpe=float(z['sharpe']), end=int(z['end'])))
o = pd.DataFrame(out); o.to_csv(f'{B.RES}/pooled.csv', index=False); print(o.to_string())
