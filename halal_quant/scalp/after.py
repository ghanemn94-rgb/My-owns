"""Reads the saved daily returns of the locked runs only. Bootstrap ranges and how often a rule looked like 0.30% a day for a while. Writes results/scalp/after_locked.csv"""
import os, sys; sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import numpy as np, pandas as pd, lib
W = f'{lib.ROOT}/work/lock_'; g = np.random.default_rng(0); R = []; L = 21
for n in ('STACK', 'F12', 'S1', 'W1', 'W1_K3_T3', 'W4', 'S5', 'ORB', 'ORBX', 'W7'):
    f = f'{W}oosfix_r_{n}_base.parquet'; f = f if os.path.exists(f) else f'{W}oos_r_{n}_base.parquet'      # W7 was not rerun without the mislabelled funds (19 of 8,763 trades)
    if not os.path.exists(f): print('missing', n); continue
    r = pd.read_parquet(f).r; x = np.log1p(r.values); m = len(x); s = np.array([x[((g.integers(0, m, m // L + 1)[:, None] + np.arange(L)) % m).ravel()[:m]].mean() for _ in range(10000)]); q = 100 * np.expm1(np.percentile(s, [2.5, 50, 97.5])); w = lambda k: 100 * (np.expm1(np.log1p(r).rolling(k).mean().dropna()) >= .003).mean(); mo = np.expm1(np.log1p(r).groupby(r.index.to_period('M')).mean())
    R.append(dict(rule=n, day_net=100 * np.expm1(x.mean()), lo=q[0], hi=q[2], p_ge_016=(s >= np.log(1.0016)).mean(), p_ge_030=(s >= np.log(1.003)).mean(), months=len(mo), months_ge_030=int((mo >= .003).sum()), win21=w(21), win63=w(63), win252=w(252), best_day=100 * r.max(), days_ge_030=100 * (r >= .003).mean()))
R = pd.DataFrame(R); R.round(4).to_csv(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'results/scalp/after_locked.csv'), index=False); print(R.round(3).to_string(index=False))
