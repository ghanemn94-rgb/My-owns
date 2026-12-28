from s2_accounts import *
RR, eb = pickle.load(open(TMP + '/acc.pkl', 'rb')); R = RR['b2, frozen scores, audit rule and account']; g = R.tr.assign(code=D.codes[R.tr.c]); h = g.groupby('code').agg(trades=('ret', 'size'), gain=('gain', 'sum'), days=('in_', lambda s: int((g.out[s.index] - s).sum()))); u = D.u.loc[h.index]; h['name'] = u.name.str[:34] if False else D.u['name'].reindex(h.index).str[:34]; h['sector'] = D.u.sector.reindex(h.index); h['reason'] = D.u.reason.reindex(h.index).fillna('')
print(len(h), h.groupby('sector').agg(n=('trades', 'size'), trades=('trades', 'sum'), gain=('gain', 'sum')).round(3).sort_values('gain').to_string()); pd.set_option('display.width', 200); pd.set_option('display.max_rows', 300)
for s, z in h.groupby('sector'): print(s, '; '.join(f'{c} {r["name"]} ({r.trades}, {100*r.gain:.1f})' for c, r in z.iterrows()))
h.to_csv(TMP + '/holdings.csv')
