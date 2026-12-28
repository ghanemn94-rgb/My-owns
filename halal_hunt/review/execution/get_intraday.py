"""Yahoo chart API: 5-minute bars (last 60 days) and 1-minute bars (last 7 days) for the halal shares of the universe. Stops when refused."""
import sys, os, time, requests, pandas as pd, numpy as np
TMP = '/tmp/claude-0/s/746854440310/scratchpad/execution'; codes = [int(x) for x in open(TMP + '/codes.txt').read().split()]
s = requests.Session(); s.headers['User-Agent'] = 'Mozilla/5.0'; bad = 0
for iv, rg in (('5m', '60d'), ('1m', '7d')):
    os.makedirs(f'{TMP}/{iv}', exist_ok=True)
    for c in codes:
        f = f'{TMP}/{iv}/{c}.csv'
        if os.path.exists(f): continue
        time.sleep(.3)
        r = s.get(f'https://query1.finance.yahoo.com/v8/finance/chart/{c}.SR', params=dict(range=rg, interval=iv), timeout=40)
        if r.status_code in (401, 403, 429): bad += 1; print(c, r.status_code, flush=True); time.sleep(20)
        if bad > 5: print('refused, stopping'); sys.exit()
        try: j = r.json()['chart']['result'][0]; t = j['timestamp']
        except Exception: print(c, iv, r.status_code, 'none', flush=True); continue
        q = j['indicators']['quote'][0]; d = pd.DataFrame({k: q.get(k) for k in ['open', 'high', 'low', 'close', 'volume']}); d.insert(0, 'date', pd.to_datetime(t, unit='s') + pd.Timedelta(hours=3)); d.to_csv(f, index=False)
print('done')
