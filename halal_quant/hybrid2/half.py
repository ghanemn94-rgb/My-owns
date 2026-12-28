"""Half of the account in the halal index fund SPUS (SPY where SPUS did not exist yet), half for the overnight style.   python3 half.py ERA   -> results/hybrid2/night_half_<era>.csv
Written after 2021-2026 was seen: a suggestion for paper trading, not a test. The fund half is set back to 50% every day in this sum (costs of that: ignored; the drift is small). The overnight half is an account of its own: it never pays with the money of the fund."""
import os, sys; HERE = os.path.dirname(os.path.abspath(__file__)); sys.path[:0] = [HERE]
import numpy as np, pandas as pd, lab as B, account2 as A2, alloc2 as L, warnings; warnings.filterwarnings('ignore')
e = sys.argv[1]; D = B.load(e); tr = L.trades(D)['night']; d = D['dates']; w = B.X.WIN[e]; rows = []
for n in ('SPUS', 'SPY'):
    p = pd.Series(np.asarray(D[n], float), d) if n in D else pd.Series(np.nan, d); f = p.pct_change()[w[0]:w[1]]
    if f.notna().mean() > .95: break
f = f.fillna(0.)
for m in (1., 2.):
    for s in (None, 'T+1', 'then'): q = .5 * A2.run(D, dict(night=tr), pd.DataFrame({'night': 1.}, index=d), cap=.5, mult=m, settle=s, cash0=25000.)['r']; r = .5 * f.reindex(q.index).fillna(0.) + q; z = A2.stats(r); rows.append(dict(era=e, fund=n, costs=m, settle=str(s), month=z['month'], geo=z['month_geo'], DD=z['DD'], sharpe=z['sharpe'], end=z['end'], fund_month=A2.stats(f)['month'], fund_DD=A2.stats(f)['DD'], night_month=A2.stats(q)['month'], night_DD=A2.stats(q)['DD'], corr=round(float(f.corr(q)), 2))); print(rows[-1], flush=True)
pd.DataFrame(rows).to_csv(f'{B.RES}/night_half_{e}.csv', index=False)
