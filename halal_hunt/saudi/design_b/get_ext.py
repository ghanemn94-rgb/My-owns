"""Outside series for the model: S&P 500, Brent, WTI, VIX daily closes from Yahoo. Split at 2021-01-01 on arrival; the sealed part goes to _sealed and only
counts are printed. Dates are the local (New York) dates of the bar, so a Saudi close of date d may use bars dated before d only."""
import os, time, requests, pandas as pd
ROOT = '/home/user/My-owns/halal_hunt/data/saudi'; CUT = pd.Timestamp('2021-01-01')
s = requests.Session(); s.headers['User-Agent'] = 'Mozilla/5.0'; out = {}
for k, y in dict(spx='^GSPC', brent='BZ=F', wti='CL=F', vix='^VIX').items():
    r = s.get(f'https://query1.finance.yahoo.com/v8/finance/chart/{y}', params=dict(period1=1167609600, period2=int(time.time()), interval='1d'), timeout=40); time.sleep(1)
    j = r.json()['chart']['result'][0]; tz = j['meta']['exchangeTimezoneName']
    d = pd.to_datetime(j['timestamp'], unit='s', utc=True).tz_convert(tz).tz_localize(None).normalize()
    x = pd.Series(j['indicators']['quote'][0]['close'], index=d).dropna(); out[k] = x[~x.index.duplicated(keep='last')]
D = pd.DataFrame(out).sort_index(); D.index.name = 'date'
a, b = D[D.index < CUT], D[D.index >= CUT]
a.to_csv(ROOT + '/ext_design.csv'); b.to_csv(ROOT + '/_sealed/ext.csv')
print('design rows', len(a), 'from', a.index[0].date(), 'to', a.index[-1].date(), 'missing', a.isna().sum().to_dict()); print('sealed rows', len(b), 'last', b.index[-1].date(), 'missing', b.isna().sum().to_dict())
g = a.pct_change(fill_method=None).abs(); print('largest design moves', g.max().round(3).to_dict(), g.idxmax().astype(str).to_dict())
