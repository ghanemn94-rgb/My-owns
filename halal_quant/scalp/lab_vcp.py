"""The owner's lab-approved swing rule on the wider halal universe incl. delisted stocks (2015-2020 only): ATR10/ATR50 < x, then a close above the prior 10-day high; exit by ATR trailing stop."""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import numpy as np, pandas as pd, lib, engine
D = lib.load(design=True); c, h, l, pc = D['c'], D['h'], D['l'], D['pc']; tr = np.fmax(h, pc) - np.fmin(l, pc); a = lambda n: pd.DataFrame(tr).rolling(n, min_periods=n).mean().values; q = lib.lag(a(10) / a(50)); hh = lambda n: lib.lag(lib.rmax(h, n)); rng = np.random.default_rng(0); out = []
for x in (.5, .6, .7, .8):
    for n in (10, 20):
        for t in (2., 3., 4.):
            s = np.where((q < x) & (c > hh(n)), -q, np.nan); o = engine.Book(D).run(s, [dict(trail=t)], K=5, park=False); b = o.stats(); g = o.tr.p_out / o.tr.p_in - 1; out.append(dict(x=x, n=n, trail=t, day_net=b['net_day_geo'], CAGR=b['CAGR'], DD=b['maxDD'], sharpe=b['sharpe'], trades=len(g), avg_pct=100 * g.mean(), win=b['win'], expo=b['expo'], signals=int(np.isfinite(np.where(D['elig'], s, np.nan)).sum())))
R = pd.DataFrame(out); R.to_csv(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'results/scalp/lab_vcp.csv'), index=False); print(R.round(3).to_string(index=False))
