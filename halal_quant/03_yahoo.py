"""Yahoo chart API for currently listed tickers: split history (all), and daily raw OHLCV for 2026 to extend the archive past 2026-03."""
import requests, sys, json, time, pandas as pd, datetime as dt
from concurrent.futures import ThreadPoolExecutor
tick_file, OUT = sys.argv[1], sys.argv[2]
T = json.load(open(tick_file)); H = {'User-Agent': 'Mozilla/5.0'}
P1, P2 = int(dt.datetime(2013, 1, 1).timestamp()), int(dt.datetime(2026, 12, 22).timestamp())
def one(t):
    for k in range(4):
        try:
            r = requests.get(f'https://query1.finance.yahoo.com/v8/finance/chart/{t}', params=dict(period1=P1, period2=P2, interval='1d', events='div,split'), headers=H, timeout=25)
            if r.status_code == 404: return t, None, None
            if r.status_code != 200: time.sleep(2 + 3 * k); continue
            j = r.json()['chart']['result'][0]; q = j['indicators']['quote'][0]
            if 'timestamp' not in j: return t, None, None
            d = pd.DataFrame(dict(d=pd.to_datetime(j['timestamp'], unit='s').normalize(), o=q['open'], h=q['high'], l=q['low'], c=q['close'], v=q['volume'], adj=j['indicators']['adjclose'][0]['adjclose']))
            d['ticker'] = t; ev = j.get('events', {})
            s = [(t, pd.Timestamp(x['date'], unit='s').normalize(), x['numerator'] / x['denominator']) for x in ev.get('splits', {}).values()]
            return t, d.dropna(subset=['c']), s
        except Exception: time.sleep(2)
    return t, 'fail', None
px, sp, no, fail = [], [], [], []
with ThreadPoolExecutor(12) as ex:
    for i, (t, d, s) in enumerate(ex.map(one, T)):
        if d is None: no.append(t)
        elif isinstance(d, str): fail.append(t)
        else: px.append(d); sp += s
        if i % 500 == 0: print(i, len(no), len(fail), flush=True)
pd.concat(px).to_parquet(f'{OUT}/yahoo_px.parquet'); pd.DataFrame(sp, columns=['ticker', 'd', 'ratio']).to_parquet(f'{OUT}/yahoo_splits.parquet')
print('done', len(px), 'none', len(no), 'fail', len(fail), fail[:20])
