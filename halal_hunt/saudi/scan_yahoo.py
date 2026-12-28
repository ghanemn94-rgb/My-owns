"""Scan codes 1000-8999 at Yahoo (chart API) for Saudi listings.

Only meta fields that carry no price are kept. Output: data/saudi/yahoo_scan.jsonl
"""
import json, sys, time, threading, queue, os, requests
OUT = '/home/user/My-owns/halal_hunt/data/saudi/yahoo_scan.jsonl'
KEEP = ['symbol', 'currency', 'exchangeName', 'fullExchangeName', 'instrumentType',
        'firstTradeDate', 'longName', 'shortName']
done = set()
if os.path.exists(OUT):
    for l in open(OUT):
        done.add(json.loads(l)['code'])
codes = [c for c in range(1000, 9000) if c not in done]
q = queue.Queue(); [q.put(c) for c in codes]
lock = threading.Lock(); f = open(OUT, 'a')
last = [0.0]; GAP = 0.2   # 5 requests a second in total
def wait():
    with lock:
        t = max(time.time(), last[0] + GAP); last[0] = t
    d = t - time.time()
    if d > 0: time.sleep(d)
def work():
    s = requests.Session(); s.headers['User-Agent'] = 'Mozilla/5.0'
    while True:
        try: c = q.get_nowait()
        except queue.Empty: return
        for k in range(6):
            wait()
            try:
                r = s.get(f'https://query1.finance.yahoo.com/v8/finance/chart/{c}.SR',
                          params={'range': 'max', 'interval': '1mo'}, timeout=25)
            except Exception as e:
                time.sleep(3 * (k + 1)); continue
            if r.status_code in (429, 500, 502, 503, 999):
                time.sleep(10 * (k + 1)); continue
            break
        else:
            print('fail', c, flush=True); continue
        o = {'code': c, 'status': r.status_code}
        try:
            j = r.json()['chart']
            if j['result']:
                m = j['result'][0]['meta']; ts = j['result'][0].get('timestamp') or []
                o.update({a: m.get(a) for a in KEEP}); o['n_months'] = len(ts)
                if ts: o['first_ts'], o['last_ts'] = ts[0], ts[-1]
            else:
                o['err'] = j['error']['description']
        except Exception as e:
            o['err'] = 'parse ' + str(e)[:80]
        with lock:
            f.write(json.dumps(o) + '\n'); f.flush()
ths = [threading.Thread(target=work) for _ in range(4)]
[t.start() for t in ths]; [t.join() for t in ths]
print('done')
