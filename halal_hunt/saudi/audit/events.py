"""Corporate actions, dividends and the fills actually used by a1/a2, against outside sources (design years)."""
from aud import *
import json, rules_a
D = load(); d = pd.DatetimeIndex(D.dates); U = univ(D); pos = {int(c): j for j, c in enumerate(D.codes)}; row = pd.Series(np.arange(D.T), d)
O = pd.read_pickle(ROOT + '/tadawul_official.pkl'); O = O[(O.date >= '2010-03-01') & (O.v > 0) & O.code.isin(pos) & O.date.isin(d)]; t = row[O.date].to_numpy(); c = O.code.map(pos).to_numpy()
ret = D.close[t, c] / D.ref[t, c] - 1; p = O.pct.to_numpy() / 100; tol = np.maximum(.006, .012 / O.c.to_numpy()); u = U[t, c] & np.isfinite(ret) & np.isfinite(p)
b = u & (np.abs(ret - p) > tol); print('official % change against panel close/ref-1: share-days', int(u.sum()), 'differ', int(b.sum())); X = pd.DataFrame(dict(code=O.code.to_numpy()[b], date=O.date.to_numpy()[b], official=p[b], panel=ret[b])); print('by year', X.date.dt.year.value_counts().sort_index().to_dict()); print(X.assign(a=(X.official - X.panel).abs()).sort_values('a', ascending=False).head(25).round(4).to_string())
B = pd.read_csv(ROOT + '/rawbreaks.csv'); B['date'] = pd.to_datetime(B.date); B = B[(B.kind != 'end') & B.code.isin([k for k, j in pos.items() if D.halal[j]]) & (B.date >= '2010-03-01')]; print('event kinds, halal', B.kind.value_counts().to_dict())
# Yahoo
n = 0; w = []
for k, j in pos.items():
    f = f'{ROOT}/raw_yahoo/{k}.csv.gz'
    if not D.halal[j] or not os.path.exists(f): continue
    y = pd.read_csv(f, parse_dates=['date']); y = y[y.volume > 0].drop_duplicates('date').set_index('date').close.reindex(d).to_numpy(float); r = y[1:] / y[:-1] - 1; q = D.close[1:, j] / D.close[:-1, j] - 1; m = U[1:, j] & np.isfinite(r) & np.isfinite(q); n += m.sum(); z = m & (np.abs(r - q) > .03); w += [(k, d[i + 1], r[i], q[i]) for i in np.flatnonzero(z)]
W = pd.DataFrame(w, columns='code date yahoo panel'.split()); print('Yahoo close to close (Yahoo adjusts for splits itself): share-days', n, 'differ by more than 3 points', len(W)); print(W.date.dt.year.value_counts().sort_index().to_dict())
W['event'] = [';'.join(f'{x.kind} {x.g:.3f}' for x in B[(B.code == k) & ((B.date - a).dt.days.abs() <= 5)].itertuples()) for k, a in zip(W.code, W.date)]
W.to_pickle(TMP + '/yahoo_diff.pkl'); print(W[W.date >= '2013-01-01'].round(3).to_string()[:6000])
print('--- dividends'); v = D.div > 0; v[:, ~D.halal] = False; v[:D.i0] = False; tt, cc = np.nonzero(v & D.ok); yl = D.div[tt, cc] / D.last[tt - 1, cc]; gp = D.gap[tt, cc]; yy = d.year.to_numpy()[tt]
mg = np.array([np.nanmedian(D.gap[a][U[a]]) for a in range(D.T)])
print(pd.DataFrame(dict(y=yy, yl=yl, gap=gp - mg[tt], cc=(D.close[tt, cc] / D.ref[tt, cc] - 1))).groupby('y').agg(n=('yl', 'size'), yl=('yl', 'mean'), gap=('gap', 'mean'), close=('cc', 'mean'), ymax=('yl', 'max')).round(4).to_string())
