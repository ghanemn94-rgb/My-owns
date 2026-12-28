"""Do the two candidates files run unchanged on a sealed set? A folder of the same structure is made: real design rows plus INVENTED rows 2021-2026 (random walks).
lib.ROOT points to it; the hook of aud.py blocks the real _sealed folder. Random walks must lose about the costs: a profit here would show a bug."""
from aud import *
import shutil, subprocess, pickle
P0 = TMP + '/fake'
def build(seed=0):
    os.makedirs(P0 + '/_sealed', exist_ok=True); rg = np.random.default_rng(seed)
    for f in ('universe.csv', 'panel_design.npz', 'index.csv', 'ext_design.csv'): shutil.copy(f'{ROOT}/{f}', P0)
    g = dict(np.load(ROOT + '/panel_design.npz')); d0 = g['dates'].astype('datetime64[D]'); days = pd.date_range('2021-01-03', '2026-12-27'); days = days[~days.dayofweek.isin([4, 5])]
    hol = rg.choice(len(days) // 5, 14, replace=False) * 5; days = days.delete(np.concatenate([np.arange(h, min(h + 5, len(days))) for h in hol])); N = len(days); T = len(d0)
    u = pd.read_csv(ROOT + '/universe.csv').code.to_numpy(); codes = np.array(sorted(set(g['codes']) | set(u[~np.isin(u, g['codes'])][:84]))); C = len(codes); at = np.searchsorted(codes, g['codes']); Z = {}
    for k in g:
        if k in ('codes', 'dates'): continue
        fill = False if g[k].dtype == bool else (-1 if k == 'age' else (0. if k == 'div' else np.nan)); Z[k] = np.full((T + N, C), fill, dtype=g[k].dtype); Z[k][:T, at] = g[k]
    tick = lambda p: np.where(p < 10, .01, np.where(p < 25, .02, np.where(p < 50, .05, np.where(p < 100, .1, .2))))
    for c in range(C):
        j = np.flatnonzero(at == c); px = np.nan; s = 0
        if len(j): v = g['close'][:, j[0]]; v = v[np.isfinite(v)]; px = float(v[-1]); med = float(np.nanmedian(g['value'][-250:, j[0]])) if np.isfinite(g['value'][-250:, j[0]]).any() else 3e6; age = int(g['age'][-1, j[0]])
        else: s = int(rg.integers(0, N - 100)); px = float(rg.uniform(10, 80)); med = float(np.exp(rg.normal(16.3, 1))); age = -1
        stop = N if rg.random() > .03 else int(rg.integers(s + 50, N))            # a few shares stop trading for good
        m = np.random.default_rng(777).normal(0, .009, N); r = m + rg.normal(-.0002, .02, N); k0 = 1. if len(j) == 0 else float(g['raw'][:, j[0]][np.isfinite(g['raw'][:, j[0]])][-1] / px)
        for i in range(s, N):
            t = T + i; Z['main'][t, c] = True; age += 1; Z['age'][t, c] = age
            if i >= stop or rg.random() < .003: continue
            first = len(j) == 0 and i == s; ref = px; tk = tick(ref * k0) / k0; up = np.floor(ref * 1.1 / tk + 1e-6) * tk; dn = np.ceil(ref * .9 / tk - 1e-6) * tk; cl = np.clip(ref * np.exp(r[i] * (3 if rg.random() < .02 else 1)), dn, up); op = np.clip(ref * np.exp(.4 * r[i] + rg.normal(0, .004)), dn, up)
            hi = min(up, max(op, cl) * (1 + abs(rg.normal(0, .006)))); lo = max(dn, min(op, cl) * (1 - abs(rg.normal(0, .006)))); val = med * np.exp(rg.normal(0, .7))
            for k, x in dict(open=op, high=hi, low=lo, close=cl, vwap=np.clip((op + cl) / 2, lo, hi), value=val, raw=cl * k0, ref=np.nan if first else ref, up=np.nan if first else up, dn=np.nan if first else dn, tick=np.nan if first else tk).items(): Z[k][t, c] = x
            if rg.random() < .006: Z['div'][t, c] = .02 * ref
            Z['traded'][t, c] = True; Z['synth'][t, c] = rg.random() < .0007; px = float(cl)
    np.savez(P0 + '/_sealed/panel_full.npz', **Z, dates=np.r_[d0, days.to_numpy().astype('datetime64[D]')], codes=codes); w = 8000 * np.exp(np.cumsum(rg.normal(0, .01, N)))
    pd.DataFrame(dict(date=days.strftime('%Y-%m-%d'), close=w.round(2), src='K', open=w, high=w, low=w)).iloc[:-61].to_csv(P0 + '/_sealed/index.csv', index=False); b = pd.date_range('2021-01-04', '2026-12-24', freq='B'); q = lambda s0: s0 * np.exp(np.cumsum(rg.normal(0, .012, len(b)))); e = pd.DataFrame(dict(date=b.strftime('%Y-%m-%d'), spx=q(3700), brent=q(51), wti=q(48), vix=np.exp(rg.normal(3, .2, len(b))))); e.loc[rg.choice(len(e), 6), 'spx'] = np.nan; e.to_csv(P0 + '/_sealed/ext.csv', index=False)
RUN = r'''
import sys, os, pickle; sys.path.insert(0, '/home/user/My-owns/halal_hunt/saudi/audit'); import aud, numpy as np
sys.path.insert(0, '/home/user/My-owns/halal_hunt/saudi'); import lib; lib.ROOT = sys.argv[1]
P = lib.load_panel(sealed=True); print('fake panel', P.close.shape, 'first sealed row', P.dates[P.i1], 'last', P.dates[-1]); O = {}; end = int(np.searchsorted(P.dates, np.datetime64('2026-12-25')))
import candidates_a as KA, candidates_b as KB
for n in KA.CANDIDATES:
    for c in (.002, .004): R = KA.run(P, n, cost=c, start=P.i1, end=end); M = lib.metrics(R); O[n, c] = R['equity']; print(n, c, 'per day %.4f' % M['per_day_pct'], 'trades', len(R['trades']), 'finite', bool(np.isfinite(R['equity']).all()), M['by_year'])
    s, x = KA.signals(P, n); O[n] = (s, x, 12)
F = KB.forecast(P)
for n in KB.CANDIDATES:
    S = KB.CANDIDATES[n].signal(P, F)
    for c in (.002, .004): R = KB.CANDIDATES[n].run(P, S, cost=c, start=P.i1, end=end); M = lib.metrics(R); O[n, c] = R['equity']; print(n, c, 'per day %.4f' % M['per_day_pct'], 'trades', len(R['trades']), 'finite', bool(np.isfinite(R['equity']).all()), M['by_year'])
    O[n] = S
print('rows of the last session with a score', int(np.isfinite(F.score[-1]).sum()), 'days without any score in the sealed part', int((~np.isfinite(F.score[P.i1:])).all(1).sum())); pickle.dump(dict(O=O, i1=P.i1, end=end, score=F.score, codes=P.codes), open(sys.argv[1] + '/out.pkl', 'wb'))
'''
if __name__ == '__main__':
    build(); subprocess.run([sys.executable, '-c', RUN, P0], check=True, env={**os.environ, 'HUNT_UNLOCK': '1'})
    q = pickle.load(open(P0 + '/out.pkl', 'rb')); z = pickle.load(open(TMP + '/frozen_b.pkl', 'rb')); D = load(); at = np.searchsorted(q['codes'], D.codes); print('scores of the design rows equal to the design run: largest difference', np.nanmax(np.abs(q['score'][:D.T][:, at] - z['score'])))
