"""Does a value labelled D describe day D? Daily changes of every DefiLlama flow series against the changes of EXCHANGE VOLUME (own coin and all coins; no prices, no returns) of day D+1, D, D-1, per quarter.
EARLY = fits D+1 (value stood on the day before the one it covers: look-ahead), LATE = fits D-1 (harmless). Second part: edges of the stretch in which many series were early. Writes labels.csv"""
import sys; from raw import *; sys.path.insert(0, B); import fetch_fundamentals as ff
z = np.load(S + '/coins.npz'); cal = pd.DatetimeIndex(z['cal']); ent = list(z['ent'].astype(str)); Q = pd.DataFrame(z['qv'], cal, ent); LQ = np.log(Q.where(Q > 0)).diff(); lives = {}
for e in ent: lives.setdefault(e.split('#')[0], []).append(e)
own = {t: LQ[v].bfill(axis=1).iloc[:, 0] for t, v in lives.items()}; tot = np.log(Q.sum(axis=1)).diff(); keys = {}
for t, a in ff.APPS.items(): keys.update({f'{k}_p{i}': t for i in a['ids'] for k in ('fees', 'rev', 'dex')})
for t, c in ff.CHAINS.items(): t = t.split('#')[0]; keys.update({f'{k}_c{x}': t for x in c['chains'] for k in ('fees', 'rev', 'dex', 'ecofees', 'ecorev')}); keys.update({f'{k}_p{i}': t for i in c['ids'] for k in ('fees', 'rev', 'dex')})
out = []; X = {}
for k, t in keys.items():
    s = ch(k)
    if not s: continue
    s = S_(s).reindex(cal); s = X[k] = np.log(s.where(s > 1)).diff()
    for a in pd.date_range('2017-09-01', '2026-10-01', freq='QS'):
        b = a + pd.DateOffset(months=3) - pd.Timedelta(days=1); x = s.loc[a:b]
        if x.notna().sum() >= 40: out.append((k, t, str(a.date()), int(x.notna().sum()), *[round(float(np.nanmean([x.corr(r.shift(-h).loc[a:b], method='spearman') for r in (own[t], tot)])), 2) for h in (1, 0, -1)]))
o = pd.DataFrame(out, columns='key coin quarter n next_day same_day day_before'.split()); m = lambda a, b: (o[a] > .3) & (o[a] > o[b] + .2)
o['label'] = np.where(m('next_day', 'same_day'), 'EARLY', np.where(m('day_before', 'same_day'), 'LATE', np.where(o.same_day > .3, 'ok', 'unclear'))); o.to_csv('labels.csv', index=False)
print(len(o), 'series-quarters', o.label.value_counts().to_dict()); e = o[o.label == 'EARLY']; print('EARLY per quarter', e.groupby('quarter').size().to_dict()); print(e.groupby('key').quarter.agg(list).to_string()); print('LATE'); print(o[o.label == 'LATE'].groupby('key').quarter.agg(['count', 'min', 'max']).query('count > 1').to_string())
aff = sorted(set(e[e.quarter.between('2024-07-01', '2025-01-01')].key)); f = lambda d: ((d - d.rolling(60, min_periods=20, center=True).median()) / d.rolling(60, min_periods=20, center=True).std()).clip(-2.5, 2.5)
r = (f(pd.DataFrame({k: own[keys[k]] for k in aff})) + f(pd.concat([tot] * len(aff), axis=1, keys=aff))) / 2; w = (f(pd.DataFrame({k: X[k] for k in aff})) * (r.shift(-1) - r)).mean(axis=1).loc['2024-06-01':'2025-04-30'].resample('7D').mean().round(2)
print('weekly score of the affected series (above 0 = early)', {str(i.date()): v for i, v in w.items()})
