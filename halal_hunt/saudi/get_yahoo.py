"""Download Yahoo daily bars, dividends and splits for the codes in a list. Split at 2021-01-01 on arrival.
usage: get_yahoo.py codes.json   (list of codes)       get_yahoo.py codes.json 1h   (hourly bars, all sealed)"""
import json, os, sys, time, requests, pandas as pd
ROOT = '/home/user/My-owns/halal_hunt/data/saudi'
CUT = pd.Timestamp('2021-01-01')
iv = sys.argv[2] if len(sys.argv) > 2 else '1d'
a = f'{ROOT}/raw_yahoo'; z = f'{ROOT}/_sealed/raw_yahoo' + ('_1h' if iv == '1h' else '')
os.makedirs(a, exist_ok=True); os.makedirs(z, exist_ok=True)
s = requests.Session(); s.headers['User-Agent'] = 'Mozilla/5.0'
def get(code, p):
    for k in range(6):
        time.sleep(0.25)
        try: r = s.get(f'https://query1.finance.yahoo.com/v8/finance/chart/{code}.SR', params=p, timeout=40)
        except Exception: time.sleep(4 * (k + 1)); continue
        if r.status_code in (429, 500, 502, 503, 999): time.sleep(10 * (k + 1)); continue
        return r
for code in json.load(open(sys.argv[1])):
    if os.path.exists(f'{z}/{code}.csv.gz') or os.path.exists(f'{a}/{code}.csv.gz') and iv == '1d': continue
    p = dict(period1=0, period2=int(time.time()), interval='1d', events='div,split,capitalGain') if iv == '1d' else dict(range='730d', interval='1h')
    r = get(code, p)
    try: j = r.json()['chart']['result'][0]; t = j['timestamp']
    except Exception: print(code, r.status_code if r is not None else None, 'none', flush=True); continue
    q = j['indicators']['quote'][0]
    d = pd.DataFrame({k: q.get(k) for k in ['open', 'high', 'low', 'close', 'volume']})
    if 'adjclose' in j['indicators']: d['adjclose'] = j['indicators']['adjclose'][0]['adjclose']
    d.insert(0, 'date', pd.to_datetime(t, unit='s') + pd.Timedelta(hours=3))
    if iv == '1h': 
        assert d.date.min() > CUT; d.to_csv(f'{z}/{code}.csv.gz', index=False); continue
    d['date'] = d.date.dt.normalize()
    ev = j.get('events') or {}
    E = [dict(t=v['date'], kind='div', amount=v['amount']) for v in (ev.get('dividends') or {}).values()] + \
        [dict(t=v['date'], kind='split', num=v['numerator'], den=v['denominator']) for v in (ev.get('splits') or {}).values()]
    c = CUT.timestamp()
    json.dump([e for e in E if e['t'] < c], open(f'{a}/{code}.ev.json', 'w')); json.dump([e for e in E if e['t'] >= c], open(f'{z}/{code}.ev.json', 'w'))
    d[d.date >= CUT].to_csv(f'{z}/{code}.csv.gz', index=False)
    d[d.date < CUT].to_csv(f'{a}/{code}.csv.gz', index=False)
print('done')
