"""TASI index, closes 2009-04 to 2026 and open/high/low from 2014, joined from four public files (see IDX below).
Yahoo has no history for ^TASI.SR. Writes data/saudi/index.csv (to 2020-12-31) and data/saudi/_sealed/index.csv. Prints design statistics only."""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, pandas as pd
ROOT = '/home/user/My-owns/halal_hunt/data/saudi'; IDX = ROOT + '/_sealed/index_sources'; CUT = pd.Timestamp('2021-01-01')    # the source files run to 2026, so they are kept with the sealed data
num = lambda s: pd.to_numeric(s.astype(str).str.replace(',', ''), errors='coerce')
def inv(p):
    d = pd.read_csv(p, encoding='utf-8-sig'); d['date'] = pd.to_datetime(d['Date'], format='%m/%d/%Y')
    return pd.DataFrame(dict(date=d.date, open=num(d['Open']), high=num(d['High']), low=num(d['Low']), close=num(d['Price']))).dropna(subset=['close']).drop_duplicates('date').set_index('date').sort_index()
a = pd.read_csv(IDX + '/tasi_close_2009_2021.csv'); a = pd.Series(num(a['Close']).values, index=pd.to_datetime(a['Date'], format='mixed', dayfirst=False)).dropna().sort_index(); a = a[~a.index.duplicated()]
k = inv(IDX + '/tasi_ohlc_2014_2026.csv'); g = inv(IDX + '/tasi_ohlc_2018_2026.csv')
b = pd.read_csv(IDX + '/tasi_yahoo_dates_2010_2025.csv', parse_dates=['Date']).set_index('Date').TASI_price
S = pd.DatetimeIndex(sorted({d for p in __import__('glob').glob(ROOT + '/raw_argaam/*.csv.gz') for d in pd.read_csv(p, usecols=['date']).date.unique()})); S = pd.DatetimeIndex(S[S >= '2009-04-12'])
D = pd.DataFrame(index=S); D['close'] = a.reindex(S); D['src'] = np.where(D.close.notna(), 'A', '')
for q in 'open high low'.split(): D[q] = k[q].reindex(S).fillna(g[q].reindex(S))
m = D.close.isna(); print('sessions', len(S), 'missing in the main file', int(m.sum()))
for nm, s in (('K', k.close), ('G', g.close)):
    f = D.close.isna() & s.reindex(S).notna(); D.loc[f, 'close'] = s.reindex(S)[f]; D.loc[f, 'src'] = nm
f = np.where(D.close.isna())[0]
for i in f:                                        # third file: Yahoo dates (Saturday bars dated Sunday in 2010-2013): only when both neighbours agree with the main file
    for off in (0, 1):
        d = S[i] + pd.Timedelta(days=off)
        if d in b.index and (d not in a.index or abs(b[d] / a[d] - 1) > 1e-4): D.iloc[i, D.columns.get_loc('close')] = b[d]; D.iloc[i, D.columns.get_loc('src')] = 'B'; break
print('source of the close', D.src.value_counts().to_dict(), 'still missing', [str(x.date()) for x in D.index[D.close.isna()]])
x = pd.concat([a, k.close], axis=1, keys=['a', 'k'], join='inner'); x = x[x.index < CUT]; e = (x.a / x.k - 1).abs(); print('A against K before 2021:', len(e), 'max', e.max(), 'over 0.05%', [str(d.date()) for d in e.index[e > 5e-4]][:20])
m = D.close.isna(); D.loc[m, 'src'] = 'carried'; D['close'] = D.close.ffill()          # no source: the last close is carried (flagged)
bad = (D.high < D[['open', 'close']].max(axis=1) * .9995) | (D.low > D[['open', 'close']].min(axis=1) * 1.0005); print('high or low did not contain the close (closing auction), widened:', int(bad[D.index < CUT].sum()))
o = D.open.notna(); D.loc[o, 'high'] = D.loc[o, ['high', 'open', 'close']].max(axis=1); D.loc[o, 'low'] = D.loc[o, ['low', 'open', 'close']].min(axis=1)
h = D[(D.index >= '2010-01-01') & (D.index < CUT)]; r = h.close.pct_change(); print('largest daily moves in the design period'); print(r.reindex(r.abs().sort_values(ascending=False).index).head(8).round(4).to_string())
print(h.close.groupby(h.index.year).agg(['size', 'count', 'last']).assign(ohlc=h.open.groupby(h.index.year).count()).to_string())
D[D.index < CUT].to_csv(ROOT + '/index.csv', index_label='date')
# sealed part: written without printing any value
Z = pd.concat([k.close[k.close.index >= CUT], g.close[g.close.index >= CUT]]); Z = Z[~Z.index.duplicated()].sort_index()
Q = pd.DataFrame(dict(close=Z)); Q['src'] = np.where(Q.index.isin(k.index), 'K', 'G')
f = a[(a.index >= CUT) & ~a.index.isin(Q.index)]; Q = pd.concat([Q, pd.DataFrame(dict(close=f, src='A'))]).sort_index()
for q in 'open high low'.split(): Q[q] = k[q].reindex(Q.index).fillna(g[q].reindex(Q.index))
o = Q.open.notna(); Q.loc[o, 'high'] = Q.loc[o, ['high', 'open', 'close']].max(axis=1); Q.loc[o, 'low'] = Q.loc[o, ['low', 'open', 'close']].min(axis=1)
Q.to_csv(ROOT + '/_sealed/index.csv', index_label='date'); print('sealed rows', len(Q), 'from', Q.index[0].date(), 'to', Q.index[-1].date(), 'closes finite', int(Q.close.notna().sum()), 'opens', int(Q.open.notna().sum()))
