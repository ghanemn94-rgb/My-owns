"""Are the rows BEFORE 2021 of the full panel the same as the design panel (up to the price unit of each share)? Rows from 2021 on are dropped at once and never used; the unit itself is not printed."""
import numpy as np, pandas as pd
R = '/home/user/My-owns/halal_hunt/data/saudi/'; g = dict(np.load(R + 'panel_design.npz')); T = len(g['dates']); z = np.load(R + '_sealed/panel_full.npz'); assert z['dates'].astype('datetime64[D]')[T - 1] < np.datetime64('2021-01-01') <= z['dates'].astype('datetime64[D]')[T]
co = z['codes']; f = {k: z[k][:T] for k in z.files if k != 'codes'}; new = ~np.isin(co, g['codes']); print('codes only in the full panel with a trade before 2021', co[new & f['traded'].any(0)].tolist(), ' design codes absent from it', g['codes'][~np.isin(g['codes'], co)].tolist())
ix = np.searchsorted(co, g['codes']); f = {k: (v[:, ix] if v.ndim == 2 else v) for k, v in f.items()}; tr = g['traded']; d = pd.DatetimeIndex(g['dates'].astype('datetime64[D]')); out = []
for k in ('traded', 'synth', 'main', 'age'): out.append((k, int((f[k] != g[k]).sum())))
def cmp(nm, a, b, tol=1e-6):
    e = ~np.isclose(a, b, rtol=tol, atol=1e-9, equal_nan=True) & tr; w = np.argwhere(e); out.append((nm, int(e.sum()), sorted(set(g['codes'][w[:, 1]].tolist()))[:12], [str(d[w[0, 0]].date()), str(d[w[-1, 0]].date())] if len(w) else ''))
cmp('value', f['value'], g['value']); cmp('raw', f['raw'], g['raw'])
for k in ('open', 'high', 'low', 'vwap', 'ref', 'up', 'dn', 'tick', 'div'): cmp(k + '/close', f[k] / f['close'], g[k] / g['close'])
for x in out: print(x)
