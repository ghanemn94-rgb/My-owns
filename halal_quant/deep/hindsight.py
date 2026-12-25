"""Hindsight ceiling on 2021-01-01..2026-03-31: sizes, slot counts and mixes picked AFTER seeing the period. Not evidence, only an upper bound. DEEP_MODE=oos python3 deep/hindsight.py"""
import os, sys; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import book as B, kit as K, small_momentum as M, numpy as np, pandas as pd; assert K.MODE == 'oos'
D = M.data(); x = pd.read_parquet(f'{B.WK}/trades_oos.parquet'); yr = D['dates'].year.values; PR = {'E': 3, 'M': 3, 'C': 2, 'B': 2, 'I': 1}; CAP = {'E': 30, 'M': 30, 'C': 3, 'B': 2, 'I': 3}; rows = []
def add(per, what, S, cap, w, **k): s = B.sim(D, x, {a: cap[a] for a in S}, w=w, prio=PR, K_=60, **k)['s']; rows.append(dict(period=per, test=what, mix=S, slots_C=cap['C'], day=round(s['day_net'], 3), DD=round(s['DD']), trades=s['trades'], gross_bp=round(s['gross_bp']), expo=round(s['expo'], 2)))
for per, k in (('2015-2020', dict(start='2015-01-01', end='2020-12-31')), ('2021-2026', {})):
    for S in ('C', 'EC', 'MC', 'ECB', 'MCB'):
        for n in (2, 3, 5, 10, 20, 40): add(per, 'crash-dip slots', S, {**CAP, 'C': n}, {'C': 3 / n}, **k)
    for S in ('E', 'M'):
        for v in (.5, 1., 1.5, 2.): add(per, f'earnings size x{v}', S, CAP, {S: v}, **k)
o = pd.DataFrame(rows); o.to_csv(f'{B.RES}/oos_hindsight_sizes.csv', index=False); print(o.pivot_table(index=['test', 'mix', 'slots_C'], columns='period', values=['day', 'DD', 'expo']).to_string())
c = x[(x.sleeve == 'C')].copy(); c['g'] = c.px_out / c.px_in - 1; c['per'] = np.where(yr[c.t_in.values] <= 2020, 'to 2020', '2021+'); g = c[yr[c.t_in.values] >= 2015].groupby(['per', 't_in']).g.agg(['mean', 'size']).reset_index()
for p, a in g.groupby('per'): b = a.nlargest(20, 'size'); print(p, 'crash-dip days', len(a), 'candidate average %.3f' % (a['mean'] * a['size']).sum().__truediv__(a['size'].sum()), 'day average %.3f' % a['mean'].mean(), 'median day %.3f' % a['mean'].median(), 'share of candidates on the 20 busiest days %.2f' % (b['size'].sum() / a['size'].sum()))
