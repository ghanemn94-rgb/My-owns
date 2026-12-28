"""Checks of the design panel against the official file and Yahoo (design years only)."""
from aud import *
import json
D = load(); d = pd.DatetimeIndex(D.dates); yr = d.year.to_numpy(); T, C = D.T, D.C
print('--- calendar'); print('sessions a year', pd.Series(yr).value_counts().sort_index().to_dict()); wk = d.dayofweek.to_numpy()
print('weekday counts before 2013-06-29', pd.Series(wk[d < '2013-06-29']).value_counts().sort_index().to_dict(), 'after', pd.Series(wk[d >= '2013-06-29']).value_counts().sort_index().to_dict(), '(0=Mon, 3=Thu, 4=Fri, 5=Sat, 6=Sun)')
g = np.diff(D.dates).astype(int); w = np.argsort(-g)[:28]; print('longest closures', sorted([(str(D.dates[i]), int(g[i])) for i in w if g[i] > 5]))
O = pd.read_pickle(ROOT + '/tadawul_official.pkl'); O = O[(O.date >= '2009-01-01') & (O.v > 0)]
od = O.groupby('date').size(); od = od[od > 20].index; md = d[d <= od.max()]; print('official days not in panel', [str(x.date()) for x in od.difference(md)][:20], 'panel days not in official', len(md.difference(od)), [str(x.date()) for x in md.difference(od)][:20])
print('--- companies in the official file with trades from 2010 on but not in the panel'); s = O[O.date >= '2010-01-01'].groupby('code').date.agg(['min', 'max', 'size']); print(s[~s.index.isin(D.codes)].to_string())
e = [(int(c), str(D.dates[D.lastrow[j]]), D.name[j], bool(D.halal[j]), D.dead[j]) for j, c in enumerate(D.codes) if D.lastrow[j] < T - 5]; print('codes in the panel whose trading stopped before the end'); [print('  ', x) for x in e]
print('--- limits: total moves in the panel beyond the band'); U = univ(D); pc = D.ref; up = D.high / pc - 1; dn = D.low / pc - 1; bad = D.ok & D.halal & (D.age > 3) & ((up > .1035) | (dn < -.1035)); bad[:D.i0] = False
print('halal share-days with high/low beyond 10.35%:', int(bad.sum()), [(int(D.codes[c]), str(D.dates[t]), round(float(up[t, c]), 3), round(float(dn[t, c]), 3)) for t, c in np.argwhere(bad)][:40])
r = D.ref[1:] / D.last[:-1]; m = D.ok[1:] & np.isfinite(r); print('ref differs from last known close', int((np.abs(r[m] - 1) > 1e-9).sum()))
print('--- opens'); ok = D.ok & D.halal; tab = {}
same = np.abs(D.open / D.ref - 1) < 1e-9; oc = np.abs(D.open / D.close - 1) < 1e-9; hl = D.high == D.low
for y in range(2010, 2021):
    q = ok & (yr == y)[:, None] & U; tab[y] = dict(n=int(q.sum()), open_is_prev_close=round(float(same[q].mean()), 3), open_is_close=round(float(oc[q].mean()), 3), flat_bar=round(float(hl[q].mean()), 4), open_outside_range=int((q & ((D.open > D.high * 1.0005) | (D.open < D.low * .9995))).sum()), abs_gap_median=round(float(np.nanmedian(np.abs(D.gap[q])) * 100), 3), vwap_vs_open=round(float(np.nanmean((D.vwap / D.open - 1)[q]) * 100), 3))
print(pd.DataFrame(tab).T.to_string())
k = O.set_index(['date', 'code']); pos = {int(c): j for j, c in enumerate(D.codes)}; row = pd.Series(np.arange(T), d)
q = O[O.code.isin(pos) & O.date.isin(d)]; tt = row[q.date].to_numpy(); cc = q.code.map(pos).to_numpy(); u = U[tt, cc]; q = q[u]; tt = tt[u]; cc = cc[u]; tol = np.maximum(.0035, .012 / q.c.to_numpy())
ro = q.o.to_numpy() / q.c.to_numpy(); po = D.open[tt, cc] / D.close[tt, cc]; bo = np.abs(ro / po - 1) > tol; vo = np.abs(q.val.to_numpy() / D.value[tt, cc] - 1) > .01; has = np.isfinite(ro)
print('open/close against the official file, universe share-days:', len(q), 'no official open', int((~has).sum()), 'differ', int((bo & has).sum()), 'value differs >1%', int(vo.sum())); print(pd.Series(q.date.dt.year.to_numpy()[bo & has]).value_counts().sort_index().to_dict())
nan_o = q[~has]; print('no official open, by year', nan_o.date.dt.year.value_counts().sort_index().to_dict())
# overnight continuity: panel return t-1 to t against the official one, adjusted for events
lc = np.full((T, C), np.nan); lc[tt, cc] = q.c.to_numpy(); rr = lc[1:] / lc[:-1] - 1; pr = D.close[1:] / D.close[:-1] - 1; df = np.abs(rr - pr) > .01; print('close to close returns that differ by more than 1 point:', int((df & np.isfinite(rr)).sum()))
B = pd.read_csv(ROOT + '/rawbreaks.csv'); B['date'] = pd.to_datetime(B.date); w = np.argwhere(df & np.isfinite(rr)); un = []
for t, c in w:
    b = B[(B.code == D.codes[c]) & ((B.date - d[t + 1]).dt.days.abs() <= 4) & (B.kind != 'end')]; un.append((int(D.codes[c]), str(D.dates[t + 1]), round(float(rr[t, c]), 3), round(float(pr[t, c]), 3), 'event ' + str(round(float(b.g.iloc[0]), 3)) + ' ' + b.kind.iloc[0] if len(b) else 'NO EVENT LISTED'))
print(pd.DataFrame(un, columns='code date official panel note'.split()).to_string())
