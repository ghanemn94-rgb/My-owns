"""keys, ranges, frozen stretches, sudden jumps of the finished files"""
from raw import *
d = pd.read_parquet(S + '/fundamentals.parquet'); m = pd.read_parquet(S + '/fundamentals_mkt.parquet'); z = np.load(S + '/coins.npz'); cal = pd.DatetimeIndex(z['cal']); ent = z['ent'].astype(str); C = pd.DataFrame(z['c'], cal, ent)
num = [c for c in d if c not in ('date', 'ent')]; i, j = cal.get_indexer(d.date), pd.Index(ent).get_indexer(d.ent)
print('rows', len(d), 'lives', d.ent.nunique(), 'dates not in cal', (i < 0).sum(), 'ents not in list', (j < 0).sum(), 'duplicates', d.duplicated(['date', 'ent']).sum(), 'infinite', int(np.isinf(d[num].values).sum() + np.isinf(m.drop(columns='date').values).sum()), 'rows without a panel price', int((~np.isfinite(z['c'][i, j])).sum()), 'market dates = cal', bool((pd.DatetimeIndex(m.date) == cal).all()), 'dtypes', d.date.dtype, sorted({str(t) for t in d[num].dtypes}))
print('rows with no value at all', int(d[[c for c in num if c != 'kind' and not c.endswith(('_seen_days', '_live_share'))]].isna().all(axis=1).sum()))
g = d.sort_values(['ent', 'date'])
for c in ('tvl', 'stables_chain', 'mcap', 'fees_1d', 'fees_30d', 'dexvol_30d', 'adr_act_30d', 'mvrv'):
    x = g[g[c].notna()]; same = (x[c] == x.groupby('ent')[c].shift()) & (x[c] != 0); run = same.groupby([x.ent, (~same).cumsum()]).cumsum(); k = run.groupby(x.ent).max().sort_values(ascending=False).head(4); r = np.log(x[c].where(x[c] > 0)); q = (r - r.groupby(x.ent).shift()).abs()
    print(f'{c:14s} longest equal runs {k.to_dict()}  negative {int((x[c] < 0).sum())}  day-to-day moves above x10: {int((q > np.log(10)).sum())}', x.assign(q=q).nlargest(3, 'q')[['ent', 'date', 'q']].assign(date=lambda v: v.date.dt.strftime('%Y-%m-%d'), q=lambda v: np.exp(v.q).round(0)).values.tolist())
for a, b in (('fees_7d', 'fees_30d'), ('fees_30d', 'fees_90d'), ('rev_30d', 'fees_30d'), ('holders_rev_30d', 'rev_30d'), ('tvl_exown', 'tvl')): x = d[[a, b]].dropna(); v = x[a] > x[b] * 1.001 + 1; print(f'{a} > {b}: {int(v.sum())} of {len(x)} rows', d.ent[v[v].index].value_counts().head(5).to_dict())
for c in num:
    if c.endswith('_live_share'): print(c, 'range', d[c].min().round(3), d[c].max().round(3))
