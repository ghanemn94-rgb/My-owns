"""Raw download, resumable. products.json, currencies.json, candles/<id>.csv (time,low,high,open,close,volume as returned), probe.csv (is <SYM>-USD/-USDC/-USDT known for panel tickers absent from the product list)."""
import os, json, time, threading, csv, sys, datetime as dt, numpy as np, requests
from concurrent.futures import ThreadPoolExecutor
R = os.path.dirname(os.path.abspath(__file__)); B = "https://api.exchange.coinbase.com"; UA = {"User-Agent": "research-client/1.0"}
END = dt.date(2026, 11, 30); RPS = 6.5; lock = threading.Lock(); nxt = [0.]; loc = threading.local()
def get(path, **q):
    if not hasattr(loc, "s"): loc.s = requests.Session(); loc.s.headers.update(UA)
    for k in range(12):
        with lock:
            now = time.time(); w = max(0, nxt[0] - now); nxt[0] = max(now, nxt[0]) + 1 / RPS
        time.sleep(w)
        try: r = loc.s.get(B + path, params=q, timeout=40)
        except requests.RequestException: time.sleep(2 * (k + 1)); continue
        if r.status_code == 429 or r.status_code >= 500: time.sleep(2 * (k + 1)); continue
        return r
    raise RuntimeError(path)
def windows(first):
    a = first
    while a <= END: b = min(a + dt.timedelta(days=299), END); yield a, b; a = b + dt.timedelta(days=1)
def one(pid):
    f = f"{R}/candles/{pid}.csv"
    if os.path.exists(f): return
    first = dt.date(2015, 1, 1) if pid.split("-")[0] in ("BTC", "ETH", "LTC") else dt.date(2017, 5, 1); rows = {}; note = set()
    for a, b in windows(first):
        r = get(f"/products/{pid}/candles", granularity=86400, start=f"{a}T00:00:00Z", end=f"{b}T00:00:00Z")
        if r.status_code != 200: note.add(f"{r.status_code}:{r.text[:80]}"); break
        for x in r.json(): rows[x[0]] = x
    with open(f + ".tmp", "w", newline="") as h: w = csv.writer(h); w.writerow("time low high open close volume".split()); w.writerows(rows[k] for k in sorted(rows))
    os.rename(f + ".tmp", f)
    if note: print(pid, note, flush=True)
if __name__ == "__main__":
    os.makedirs(R + "/candles", exist_ok=True)
    for n in ("products", "currencies"):
        if not os.path.exists(f"{R}/{n}.json"): open(f"{R}/{n}.json", "w").write(get("/" + n).text)
    P = json.load(open(R + "/products.json")); o = {"USD": 0, "USDC": 1, "USDT": 2}; ids = [p["id"] for p in sorted(P, key=lambda p: (o.get(p["quote_currency"], 3), p["id"]))]
    with ThreadPoolExecutor(5) as ex:
        for i, _ in enumerate(ex.map(one, ids)):
            if i % 50 == 0: print(i, ids[i], time.strftime("%T"), flush=True)
    if not os.path.exists(R + "/probe.csv"):
        z = np.load(R + "/../../sealed/coins.npz", allow_pickle=True); have = {p["base_currency"] for p in P if p["quote_currency"] in o}; miss = sorted({e.split("#")[0] for e in z["ent"]} - have)
        def pr(i): r = get(f"/products/{i}/candles", granularity=86400, start="2022-01-01T00:00:00Z", end="2022-01-02T00:00:00Z"); return i, r.status_code, r.text[:60]
        with ThreadPoolExecutor(5) as ex: out = list(ex.map(pr, [f"{s}-{q}" for s in miss for q in o]))
        with open(R + "/probe.csv", "w", newline="") as h: csv.writer(h).writerows([("id", "status", "text")] + out)
    print("done", flush=True)
