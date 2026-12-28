"""Second download step, resumable: 5-minute candles for every dollar book on days with high/low > 1.4 (there coins x typical daily price is a poor dollar volume).
Only the day sums are kept: fine_dollars.csv = id, day, number of 5-minute candles, coins, dollars (coins x mean of O, H, L, C of each 5 minutes). Stablecoins are skipped."""
import os, json, csv, sys, time, pandas as pd, numpy as np
from concurrent.futures import ThreadPoolExecutor
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); from download_coinbase import R, get
MAXR = 1.4; F = R + "/fine_dollars.csv"; SKIP = {"USDT", "USDC", "DAI", "PAX", "BUSD", "GUSD", "USDS", "USD1", "PYUSD", "EURC", "GYEN", "XSGD", "TGBP", "AUDD", "UST", "MUSD", "PAXG"}
def todo():
    books = {}
    for p in json.load(open(R + "/products.json")):
        if p["quote_currency"] in ("USD", "USDC", "USDT") and p["base_currency"] not in SKIP: books.setdefault(p["base_currency"], {})[p["quote_currency"]] = pd.read_csv(f"{R}/candles/{p['id']}.csv").set_index("time")
    out = []
    for b, v in sorted(books.items()):
        seen = set()
        for q in ("USD", "USDC", "USDT"):                                       # the book used by build_coinbase.py on that day
            if q in v: d = v[q]; w = d[(d.high / d.low > MAXR) & (d.volume > 0) & (d.index >= 1502928000)]; out += [(f"{b}-{q}", int(t)) for t in w.index if t not in seen]; seen |= set(d.index)
    return out
def one(k):
    pid, t = k; r = get(f"/products/{pid}/candles", granularity=300, start=time.strftime("%Y-%m-%dT00:00:00Z", time.gmtime(t)), end=time.strftime("%Y-%m-%dT23:55:00Z", time.gmtime(t)))
    x = np.array(r.json() if r.status_code == 200 else [], float).reshape(-1, 6); x = x[(x[:, 0] >= t) & (x[:, 0] < t + 86400)]
    return pid, t, len(x), x[:, 5].sum(), (x[:, 5] * x[:, 1:5].mean(1)).sum()
if __name__ == "__main__":
    done = set()
    if os.path.exists(F): done = {(a, int(b)) for a, b in pd.read_csv(F)[["id", "day"]].values}
    else: csv.writer(open(F, "w", newline="")).writerow("id day n coins dollars".split())
    T = [k for k in todo() if k not in done]; print("to do", len(T), flush=True)
    with ThreadPoolExecutor(5) as ex, open(F, "a", newline="") as h:
        w = csv.writer(h)
        for i, r in enumerate(ex.map(one, T)):
            w.writerow(r)
            if i % 500 == 0: h.flush(); print(i, r, time.strftime("%T"), flush=True)
    print("done", flush=True)
