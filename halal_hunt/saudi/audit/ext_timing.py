"""Are the outside bars dated right, and what does the shift in designer A's oil files do?"""
from aud import *
B = pd.read_csv(ROOT + '/ext_design.csv', parse_dates=['date']).set_index('date'); D = load()
A = {k: pd.read_csv(f'{ROOT}/ext/{k}.csv', parse_dates=['date']).set_index('date').close for k in ('wti', 'brent', 'spx', 'vix')}
print('weekday of the bars (0=Mon ... 6=Sun)'); print('B', {k: B[k].dropna().index.dayofweek.value_counts().sort_index().to_dict() for k in B}); print('A', {k: v.index.dayofweek.value_counts().sort_index().to_dict() for k, v in A.items()})
for k, v in A.items():
    x = B[k].dropna(); x = x[x.index >= '2008-06-03']; same = np.isclose(v.reindex(x.index), x, rtol=1e-6); early = np.isclose(v.reindex(x.index - pd.Timedelta(days=1)), x, rtol=1e-6); print(k, 'bars', len(x), 'same date in A and B %.3f' % same.mean(), 'dated one day EARLIER in A %.3f' % early.mean(), 'by month', pd.Series(early).groupby(x.index.month).mean().round(2).to_dict())
known = {('spx', '2008-10-13'): 1003.35, ('spx', '2020-03-16'): 2386.13, ('wti', '2020-04-20'): -37.63, ('brent', '2020-03-09'): 34.36, ('wti', '2008-06-02'): 127.76, ('spx', '2011-08-08'): 1119.46}
for (k, dd_), v in known.items(): print('known close', k, dd_, v, 'file B', float(B[k].get(pd.Timestamp(dd_), np.nan)), 'file A', float(A[k].get(pd.Timestamp(dd_), np.nan)))
d = pd.DatetimeIndex(D.dates); U = univ(D); g = np.array([np.nanmean(D.gap[t][U[t]]) if U[t].any() else np.nan for t in range(D.T)]); it = np.array([np.nanmean((D.close / D.open - 1)[t][U[t]]) if U[t].any() else np.nan for t in range(D.T)])
def al(s, side): s = s.dropna(); i = s.index.searchsorted(d, side=side) - 1; return np.log(s.where(s > 0).ffill().to_numpy()[np.maximum(i, 0)])
for nm, s in (('B brent', B.brent), ('A brent', A['brent']), ('B wti', B.wti), ('A wti', A['wti']), ('B spx', B.spx), ('A spx', A['spx'])):
    x = np.r_[np.nan, np.diff(al(s, 'left'))]; m = np.isfinite(x) & np.isfinite(g) & (np.arange(D.T) > D.i0); print(f'{nm:8s} move up to the bar before the session: correlation with the opening gap %.3f, open to close %.3f, next open to close %.3f' % (np.corrcoef(x[m], g[m])[0, 1], np.corrcoef(x[m], it[m])[0, 1], np.corrcoef(x[m][:-1], it[m][1:])[0, 1]))
