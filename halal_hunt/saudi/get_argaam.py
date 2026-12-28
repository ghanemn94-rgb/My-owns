"""Download the public chart feed of argaam.com (daily bars, value traded, capital-change marks).

Every answer is split on arrival: rows up to 2020-12-31 go to data/saudi/raw_argaam/,
rows from 2021-01-01 go to data/saudi/_sealed/raw_argaam/. Nothing from the second part is printed.
usage: get_argaam.py list.json      list.json = {"code": argaam_id, ...}
"""
import json, os, sys, time, requests, pandas as pd
ROOT = '/home/user/My-owns/halal_hunt/data/saudi'
CUT = pd.Timestamp('2021-01-01')
B = 'https://www.argaam.com/en/charts'
os.makedirs(f'{ROOT}/raw_argaam', exist_ok=True); os.makedirs(f'{ROOT}/_sealed/raw_argaam', exist_ok=True)
s = requests.Session(); s.headers['User-Agent'] = 'Mozilla/5.0'
def get(u, gap=0.6):
    for k in range(5):
        time.sleep(gap)
        try:
            r = s.get(u, timeout=90)
        except Exception:
            time.sleep(5 * (k + 1)); continue
        if r.status_code in (429, 500, 502, 503): time.sleep(10 * (k + 1)); continue
        return r
    return None
lst = json.load(open(sys.argv[1]))
for code, i in lst.items():
    p = f'{ROOT}/raw_argaam/{code}.csv.gz'
    if os.path.exists(p): continue
    sym = f'C_{int(i):04d}' if str(i).isdigit() else i
    r = get(f'{B}/history?symbol={sym}&resolution=D&from=1262304000&to=1609459199')
    if r is None or r.status_code != 200: print(code, i, 'history', r.status_code if r is not None else None, flush=True); continue
    try:
        j = json.loads(r.content.decode('utf-8-sig'))
    except Exception as e:
        print(code, i, 'json', str(e)[:60], flush=True); continue
    if j.get('s') != 'ok' or not j.get('t'): print(code, i, 'status', j.get('s'), flush=True); continue
    d = pd.DataFrame({k: j[k] for k in 'tohlcva'})
    d['date'] = pd.to_datetime(d.pop('t'), unit='s').dt.normalize()
    d.columns = ['open', 'high', 'low', 'close', 'volume', 'value', 'date']
    d = d[['date', 'open', 'high', 'low', 'close', 'volume', 'value']]
    a, z = d[d.date < CUT], d[d.date >= CUT]
    r = get(f'{B}/marks?symbol={sym}&from=0&to=1830000000&resolution=D')
    m = []
    if r is not None and r.status_code == 200:
        try:
            j = json.loads(r.content.decode('utf-8-sig'))
            m = [dict(t=t, text=x) for t, x in zip(j.get('time', []), j.get('text', []))]
        except Exception: print(code, i, 'marks parse', flush=True)
    else: print(code, i, 'marks', r.status_code if r is not None else None, flush=True)
    cut = CUT.timestamp()
    json.dump([x for x in m if x['t'] < cut], open(f'{ROOT}/raw_argaam/{code}.marks.json', 'w'))
    json.dump([x for x in m if x['t'] >= cut], open(f'{ROOT}/_sealed/raw_argaam/{code}.marks.json', 'w'))
    if len(z): z.to_csv(f'{ROOT}/_sealed/raw_argaam/{code}.csv.gz', index=False)
    a.to_csv(p, index=False)
print('done')
