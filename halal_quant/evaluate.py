"""Locked out-of-sample evaluation of the three frozen architectures. Every execution is appended to results/oos_runs.log.  usage: evaluate.py "note" """
import sys, os, json, hashlib, datetime as dt, numpy as np, pandas as pd, multiprocessing as mp, warnings; warnings.filterwarnings('ignore')
import lib, engine, frozen
S0, E0 = '2021-01-01', '2026-12-21'; WIN = {'2021-2026': (S0, E0), '2022-2026': ('2022-01-01', E0), '2024-2026': ('2024-01-01', E0), '2021-Mar2026 (archive only)': (S0, '2026-03-31')}; WIN.update({str(y): (f'{y}-01-01', f'{y}-12-31') for y in range(2021, 2027)})
def cut(r, a, b, full=True):
    q = r.r[a:b]; tr = r.tr[(r.tr.out >= a) & (r.tr.out <= b)]; k = r.eq.index.get_indexer(q.index); return engine.stats(q, tr, r.ex[k], r.tu[k], r.eq.iloc[k])
def job(a): n, tag, kw = a; return n, tag, frozen.run(D, n, S0, E0, SIG[n], **kw)
if __name__ == '__main__':
    D = lib.load(design=False, **frozen.SPEC['universe']); print('loaded', D['c'].shape, D['dates'][-1].date(), 'eligible/day', D['elig'][D['dates'] >= S0].sum(1).mean().round()); N = list(frozen.SPEC['architectures']); SIG = {n: frozen.build(D, n) for n in N}
    os.makedirs('results', exist_ok=True); open('results/oos_runs.log', 'a').write(f"{dt.datetime.utcnow().isoformat()} frozen={hashlib.sha256(open('FROZEN.json','rb').read()).hexdigest()[:12]} note={sys.argv[1] if len(sys.argv) > 1 else ''}\n")
    # design-window reproduction on the full panel (data-consistency check, not a tuning step)
    for n in N: q = frozen.run(D, n, '2015-01-01', '2020-12-31', SIG[n]).stats(); print('design window re-run on full panel', n, 'CAGR %.1f Sharpe %.2f DD %.1f' % (q['CAGR'], q['sharpe'], q['maxDD']))
    base = {n: frozen.run(D, n, S0, E0, SIG[n]) for n in N}; J = []
    for n in N:
        t = base[n].tr; top = t.groupby('j').pnl.sum().sort_values().index[-5:].astype(int).tolist(); J += [(n, '2x', dict(cost_mult=2.0)), (n, 'xt5', dict(ban=top)), (n, '3x', dict(cost_mult=3.0))]
    with mp.get_context('fork').Pool(4) as p: X = {(n, t): r for n, t, r in p.map(job, J)}
    rows = []
    for n in N:
        base[n].tr.to_csv(f'results/trades_{n}.csv', index=False); base[n].eq.to_csv(f'results/equity_{n}.csv')
        for w, (a, b) in WIN.items():
            o = cut(base[n], a, b); q = base[n].tr[(base[n].tr.out >= a) & (base[n].tr.out <= b)].pnl.sort_values(); lost = q.iloc[-5:].sum()
            rows.append(dict(arch=n, window=w, **o, CAGR_2x=cut(X[n, '2x'], a, b)['CAGR'], day_2x=cut(X[n, '2x'], a, b)['net_day_geo'], CAGR_3x=cut(X[n, '3x'], a, b)['CAGR'], CAGR_xtop5stocks=cut(X[n, 'xt5'], a, b)['CAGR'], pnl_total=q.sum(), pnl_xtop5trades=q.sum() - lost))
        print(n, 'top-5 stocks removed:', base[n].tr.groupby('ticker').pnl.sum().sort_values().tail(5).round(0).to_dict())
    for k in ('SPY', 'QQQ', 'SPUS'):
        r = D[k].pct_change(fill_method=None).fillna(0)
        for w, (a, b) in WIN.items(): rows.append(dict(arch=k, window=w, **engine.stats(r[a:b])))
    ew = pd.Series(np.nan_to_num(np.nanmean(np.where(np.vstack([np.zeros((1, D['elig'].shape[1]), bool), D['elig'][:-1]]), D['c'] / D['pc'] - 1, np.nan), axis=1)), D['dates'])
    for w, (a, b) in WIN.items(): rows.append(dict(arch='EW_HALAL', window=w, **engine.stats(ew[a:b])))
    R = pd.DataFrame(rows); R.to_csv('results/oos_scorecard.csv', index=False); pd.set_option('display.width', 260, 'display.max_columns', 40)
    print(R[['arch', 'window', 'net_day_geo', 'CAGR', 'end50k', 'maxDD', 'sharpe', 'calmar', 'trades', 'win', 'PF', 'expo', 'turn_yr', 'CAGR_2x', 'day_2x', 'CAGR_xtop5stocks', 'pnl_total', 'pnl_xtop5trades']].to_string(index=False, float_format=lambda v: f'{v:.3g}' if abs(v) < 1000 else f'{v:,.0f}'))
