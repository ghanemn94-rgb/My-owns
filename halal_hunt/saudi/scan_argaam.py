"""Find Argaam company ids for marketid 3 (Saudi), including dead companies.
The page answers with a tiny redirect that carries the company slug."""
import requests, sys, time, json, threading, queue
a, b = int(sys.argv[1]), int(sys.argv[2])
OUT = '/home/user/My-owns/halal_hunt/data/saudi/argaam_ids.jsonl'
q = queue.Queue(); [q.put(i) for i in range(a, b)]
lock = threading.Lock(); last = [0.0]; f = open(OUT, 'a')
def wait(gap=0.22):
    with lock:
        t = max(time.time(), last[0] + gap); last[0] = t
    time.sleep(max(0, t - time.time()))
def work():
    s = requests.Session(); s.headers['User-Agent'] = 'Mozilla/5.0'
    while True:
        try: i = q.get_nowait()
        except queue.Empty: return
        for k in range(5):
            wait()
            try:
                r = s.get(f'https://www.argaam.com/en/company/companyoverview/marketid/3/companyid/{i}', allow_redirects=False, timeout=25)
                if r.status_code in (429, 500, 502, 503): time.sleep(8 * (k + 1)); continue
                break
            except Exception: time.sleep(4)
        else:
            print('fail', i, flush=True); continue
        loc = r.headers.get('Location', '')
        with lock:
            f.write(json.dumps({'id': i, 'status': r.status_code, 'loc': loc}) + '\n'); f.flush()
T = [threading.Thread(target=work) for _ in range(3)]; [t.start() for t in T]; [t.join() for t in T]; print('done')
