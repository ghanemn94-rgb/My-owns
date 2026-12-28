"""Second source: Argaam chart feed for the shares whose panel rows come from Yahoo only (listed after 2020). Saved in the scratch folder. Generic User-Agent, one request each 0.7 s."""
import json, os, time, requests, numpy as np, pandas as pd
ROOT = '/home/user/My-owns/halal_hunt/data/saudi'; O = '/tmp/claude-0/s/746854440310/scratchpad/replicate/argaam'; os.makedirs(O, exist_ok=True)
m = json.load(open(ROOT + '/argaam_map.json')); s = requests.Session(); s.headers['User-Agent'] = 'Mozilla/5.0'
have = {int(f.split('.')[0]) for f in os.listdir(ROOT + '/_sealed/raw_argaam') if f.endswith('csv.gz')}; codes = np.load(ROOT + '/_sealed/panel_full.npz')['codes']; n = 0; miss = []
for c in codes:
    c = int(c); p = f'{O}/{c}.csv'
    if c in have or os.path.exists(p): continue
    if str(c) not in m: miss.append(c); continue
    i = m[str(c)][0]; sym = f'C_{int(i):04d}' if str(i).isdigit() else i; time.sleep(.7)
    r = s.get(f'https://www.argaam.com/en/charts/history?symbol={sym}&resolution=D&from=1546300800&to=1798761600', timeout=90)
    if r.status_code != 200: print(c, r.status_code); break
    j = json.loads(r.content.decode('utf-8-sig'))
    if j.get('s') != 'ok' or not j.get('t'): miss.append(c); continue
    d = pd.DataFrame({k: j[k] for k in 'tohlcva'}); d['date'] = pd.to_datetime(d.pop('t'), unit='s').dt.normalize(); d.columns = ['open', 'high', 'low', 'close', 'volume', 'value', 'date']; d.to_csv(p, index=False); n += 1
    time.sleep(.7); r = s.get(f'https://www.argaam.com/en/charts/marks?symbol={sym}&from=0&to=1830000000&resolution=D', timeout=90); open(f'{O}/{c}.marks.json', 'wb').write(r.content)
print('fetched', n, 'no answer', miss)
