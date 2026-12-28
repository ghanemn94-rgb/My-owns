"""Laboratory of the second hybrid (v2).   import lab as B; D = B.load('old')
Open for design    nineties 1998-2002 (business screen, no results calendar, no pre-market volume), old 2005-2013 (business screen), design 2015-2020 (full halal screen)
Locked             oos 2021-01..2026-03, fresh 2026-04..2026-12 and the MIRROR universe (liquid stocks that FAIL the halal screen; only a test of whether a rule is real, never a candidate for trading) until FROZEN_HYBRID2.json exists
The files of ../hybrid are the frozen first version: import them, never edit them.
B.v1(era)          dict of the first version's trades per style (night = best name, calm = careful night), cached
B.score(name, build, eras, ...)   runs one style (build(D) -> trades in account.COLS) or a whole account (build(D) -> (trades, W) or the dict of account.run) in every open era: base costs, costs x 2; prints and logs average month (%)
cost kinds         those of account.Cost plus 'moo' / 'moc': an order in the official opening / closing auction (B.AUC = share of the half-spread that is still charged; impact, commission and VAT unchanged)"""
import os, sys, pickle, json, time; HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE); sys.path[:0] = [HERE, f'{ROOT}/hybrid', f'{ROOT}/deep']
import numpy as np, pandas as pd, panel as P, account as A; X = P.X; S = X.K.S; OUT = f'{S}/work/hyb2'; RES = f'{ROOT}/results/hybrid2'; FROZEN2 = f'{ROOT}/FROZEN_HYBRID2.json'; P.FROZEN = FROZEN2; P.LOCKED = ('oos', 'fresh'); OPEN = ('nineties', 'old', 'design')
AUC = dict(moo=.5, moc=.5); _i = A.Cost.__init__
def _init(s, D, level='base', mult=1.): _i(s, D, level, mult); s.f = {**s.f, **AUC}
A.Cost.__init__ = _init
def load(era): return P.load(era)
def mirror(era):
    """the same panel with the screen turned round: eligible = liquid but not halal"""
    if not os.path.exists(FROZEN2): raise SystemExit('the mirror universe is locked until FROZEN_HYBRID2.json exists')
    D = {k: v for k, v in P.load(era).items() if isinstance(k, str) and k[0] != '_'}; h = np.asarray(D['halal']); l = np.asarray(D['liq']); D['elig'] = l & ~h; D['halal'] = ~h; D['era'] = f'mirror_{era}'; X.WIN[D['era']] = X.WIN[era]; P._C[D['era']] = X._C[D['era'], False] = D; return D
def v1(era):
    f = f'{OUT}/v1_{era}.pkl'
    if not os.path.exists(f):
        import subprocess; c = f"import sys; sys.argv = ['x', '{era}']; sys.path[:0] = ['{HERE}']; import lab as B, lock_hybrid as K, pickle; D = K.load(); t = K.models(D); q = K.refill(D, K.L.sleeves_for(D, 'base', False, t)); q['calm'] = K.refill(D, K.L.sleeves_for(D, 'base', True, t, only=['night']))['night']; pickle.dump(q, open('{f}', 'wb'))"; subprocess.run([sys.executable, '-W', 'ignore', '-c', c], check=True)
    return pickle.load(open(f, 'rb'))
def alone(D, tr, cap=.5, **k): n = 'day' if len(tr) and (tr.t_out == tr.t_in).any() else 'x'; return A.run(D, {n: tr}, pd.DataFrame({n: 1.}, index=D['dates']), cap=cap, **k)
def months(r): return (1 + r).groupby([r.index.year, r.index.month]).prod() - 1
def score(name, build, eras=OPEN, params='', log=None, x2=True, show=True, **k):
    """log = name of the csv in results/hybrid2 (one row per variant, every variant that is looked at must be logged)"""
    row = dict(name=name, params=str(params))
    for e in eras:
        D = P.load(e)
        for m in (1., 2.) if x2 else (1.,):
            q = build(D); q = q if isinstance(q, dict) and 'r' in q else alone(D, q, mult=m, **k) if isinstance(q, pd.DataFrame) else A.run(D, q[0], q[1], mult=m, **{'cap': .5, **k}); s = q['s']; t = '' if m == 1 else '_x2'; row[f'{e}_month{t}'] = s['month']
            if m == 1: row.update({f'{e}_geo': s['month_geo'], f'{e}_DD': s['DD'], f'{e}_sh': s['sharpe'], f'{e}_n': len(q['tr'])}); best = q['tr'].groupby('j').pnl.sum().nlargest(5).sum() / max(q['tr'].pnl.sum(), 1e-9) if len(q['tr']) else np.nan; row[f'{e}_top5'] = round(float(best), 2)
    row['worst'] = min(row[f'{e}_month'] for e in eras)
    if show: print(name, params, ' | '.join(f"{e} {row[f'{e}_month']:+.2f}" + (f" (x2 {row[f'{e}_month_x2']:+.2f})" if x2 else '') + f" DD {row[f'{e}_DD']:.0f} Sh {row[f'{e}_sh']:.2f} n {row[f'{e}_n']} top5 {row[f'{e}_top5']}" for e in eras), flush=True)
    if log: f = f'{RES}/{log}.csv'; pd.DataFrame([row]).to_csv(f, mode='a', header=not os.path.exists(f), index=False)
    return row
if __name__ == '__main__':
    e = sys.argv[1]; q = v1(e); D = P.load(e)
    for n, t in q.items():
        if len(t): score(f'v1 {n}', lambda D: t, eras=(e,), log='base_' + e)
