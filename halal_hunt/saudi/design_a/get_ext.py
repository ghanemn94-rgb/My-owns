"""Oil and US closes from Yahoo's public chart feed, design years only (nothing after 2020-12-31 is requested)."""
import urllib.request, json, time, pandas as pd, sys
OUT = '/home/user/My-owns/halal_hunt/data/saudi/ext/'
p1 = int(pd.Timestamp('2008-06-01').timestamp()); p2 = int(pd.Timestamp('2020-12-31').timestamp())
for sym, nm in (('CL=F', 'wti'), ('BZ=F', 'brent'), ('^GSPC', 'spx'), ('EEM', 'eem'), ('^VIX', 'vix')):
    u = f'https://query1.finance.yahoo.com/v8/finance/chart/{urllib.request.quote(sym)}?period1={p1}&period2={p2}&interval=1d'
    d = json.load(urllib.request.urlopen(urllib.request.Request(u, headers={'User-Agent': 'Mozilla/5.0'}), timeout=60))['chart']['result'][0]
    q = d['indicators']['quote'][0]; off = d['meta']['gmtoffset']
    x = pd.DataFrame(dict(date=(pd.to_datetime(d['timestamp'], unit='s') + pd.Timedelta(seconds=off)).normalize(), close=q['close'])).dropna()
    x = x[x.date < '2021-01-01'].drop_duplicates('date', keep='last'); x.to_csv(OUT + nm + '.csv', index=False)
    print(nm, len(x), x.date.min(), x.date.max(), x.close.isna().sum()); time.sleep(1)
