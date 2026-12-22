"""Is the 2021+ result a data or code fault? (1) minute bars against the daily panel, both periods; (2) book 1 of the primary re-run with the older, separate simulator swing.py on daily bars only; (3) random names from the same pool with the same orders.
usage: check_oos.py data | sim | placebo"""
import os, sys; sys.argv = [sys.argv[0], 'oos'] + sys.argv[1:]
import numpy as np, pandas as pd, locked as K, lib, intra as I
A = sys.argv[2]
if A == 'data':
    D = lib.load()
    for y in (2017, 2019, 2021, 2022, 2023, 2024, 2025, 2026):
        Y = I.year(y, D); ok = np.where((Y.t > 0) & (Y.j >= 0) & Y.el)[0]; ok = ok[np.random.default_rng(0).permutation(len(ok))[:15000]]; ok.sort(); X = np.asarray(Y.X[ok]); t, j = Y.t[ok], Y.j[ok]; f = D['raw_c'][t, j] / D['c'][t, j]
        lo, hi = np.nanmin(X[:, :, 2], 1), np.nanmax(X[:, :, 1], 1); c = pd.DataFrame(X[:, :, 3].T).ffill().values[-1]; o = X[:, 0, 0]; q = lambda a, k: np.nanmean(np.abs(a / (D[k][t, j] * f) - 1) < .002); n = (~np.isnan(X[:, :, 0])).sum(1)
        print(y, 'rows', len(ok), 'within 0.2%% of the daily bar: open %.3f high %.3f low %.3f close %.3f' % (q(o, 'o'), q(hi, 'h'), q(lo, 'l'), q(c, 'c')), 'median minutes', int(np.median(n)), 'median $ volume bar sum / panel %.2f' % np.nanmedian(np.nansum(X[:, :, 4] * X[:, :, 3], 1) / D['dv'][t, j]) if 'dv' in D else '')
if A == 'sim':
    import swing as W
    for mode, st, en in (('2015-2020', '2015-01-01', '2020-12-31'), ('2021-2026-03', '2021-01-01', '2026-03-31')):
        D = lib.load(); c = D['c']; atr = pd.DataFrame(np.fmax(D['h'], D['pc']) - np.fmin(D['l'], D['pc'])).rolling(63, min_periods=45).mean().values / c; rk = lib.rank(atr, D['elig']); r3 = lib.rsi(c, 3); s = np.where(D['elig'] & (D['adv'] >= 1e8) & (rk > .5) & (r3 < 20) & (D['meta'].ticker.values != 'DWTI'), -r3 + .001 * rk, np.nan)
        b = W.run(D, s, K=5, entry='limit', lim=D['l'] * .98, target=.0175 if False else None, xsig=None, hold=5, level='base', start=st, end=en); print(mode, 'swing.py, same signal and limit, 5-session exit, no target:', {k: round(float(v), 3) for k, v in b['s'].items() if np.isscalar(v)}, b['s'].get('by_year'))
if A == 'placebo':
    C, S = K.lab(); kw = K.kw_of('STACK'); D = S.D; F = S.F; g = np.random.default_rng(1); act = K.geo(S.run(**kw)['r']); pool = D['elig'] & (D['adv'] >= 1e8) & (F['atr_rk'] > .5); hv = D['elig'] & (F['v63'] > .8) & ~F['event'] & F['gate'][:, None]; n1 = (~np.isnan(kw['s1'])).sum(1); R = []
    for _ in range(100):
        a = np.where(pool, g.random(pool.shape), np.nan); rk = pd.DataFrame(-a).rank(axis=1).values; s1 = np.where(rk <= n1[:, None], a, np.nan); s2 = np.where(hv, g.random(hv.shape), np.nan); R.append(K.geo(S.run(**{**kw, 's1': s1, 's2': s2})['r']))
    R = np.array(R); print('primary %.4f | 100 random books from the same pools, same orders: mean %.4f sd %.4f 5-95%% %.4f..%.4f share >= primary %.2f' % (act, R.mean(), R.std(), *np.percentile(R, [5, 95]), (R >= act).mean()))
