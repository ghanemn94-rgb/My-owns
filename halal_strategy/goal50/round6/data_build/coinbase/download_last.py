"""Third download step, resumable. A premium is only a premium if both closes are from the end of the day. For the coin-days that matter (|premium relative to BTC| > 2%, the last panel day of a life,
the last Coinbase day before a gap of the candles) this stores the last hour (UTC) with a trade: last_cb.csv from Coinbase 5-minute candles, last_bn.csv from the hourly files of data.binance.vision (the panel's source)."""
import os, csv, sys, io, time, zipfile, numpy as np, pandas as pd, requests
from concurrent.futures import ThreadPoolExecutor
R = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, R); from download_coinbase import get
S = R + "/../../sealed"; Q = ("USD", "USDC", "USDT"); LIM = .02
def days():
    z = np.load(S + "/coins.npz", allow_pickle=True); cal = pd.DatetimeIndex(z["cal"]).as_unit("ns"); ent = z["ent"].astype(str); C, U = z["c"], z["usdt"]; m = pd.read_csv(R + "/map_coinbase.csv").set_index("ent"); m = m[m.status == "ok"]; out = []
    def book(b):
        s = i = None
        for q in Q:
            f = f"{R}/candles/{b}-{q}.csv"
            if os.path.exists(f):
                d = pd.read_csv(f); c = pd.Series(d.close.values, pd.to_datetime(d.time, unit="s")).reindex(cal); n = pd.Series(f"{b}-{q}", cal).where(c.notna()); s, i = (c, n) if s is None else (s.fillna(c), i.fillna(n))
        return s, i
    btc = book("BTC")[0] / C[:, list(ent).index("BTC#0")]
    for e, x in m.coinbase.items():
        j = list(ent).index(e); c = i = None
        for b in x.split("/"):
            if (e in ("GLM#0", "G#0")) and b in ("GNT", "GAL"): continue           # volume only, no premium
            s, n = book(b); c, i = (s, n) if c is None else (c.fillna(s), i.fillna(n))
        p = pd.Series(C[:, j], cal); r = (c / p / btc - 1); k = r.abs() > LIM; l = p.last_valid_index(); ok = r.notna(); k |= ok & (r.index == l); k |= ok & c.isna().shift(-1, fill_value=False)
        out += [(e, i[t], e.split("#")[0] + ("USDT" if U[cal.get_loc(t), j] else "BTC"), t.strftime("%Y-%m-%d")) for t in cal[k & ok]]
    return out
def cb(pid, day):
    r = get(f"/products/{pid}/candles", granularity=300, start=day + "T00:00:00Z", end=day + "T23:55:00Z"); x = [a[0] % 86400 // 3600 for a in r.json() if a[5] > 0] if r.status_code == 200 else []
    return max(x) if x else -1
SS = requests.Session(); SS.headers["User-Agent"] = "research-client/1.0"
def bn(sym, day):
    for a in range(6):
        try: r = SS.get(f"https://data.binance.vision/data/spot/daily/klines/{sym}/1h/{sym}-1h-{day}.zip", timeout=60)
        except requests.RequestException: time.sleep(2 * a + 2); continue
        if r.status_code == 404: return ""
        if r.status_code == 200: break
        time.sleep(2 * a + 2)
    else: raise RuntimeError(sym + day)
    f = zipfile.ZipFile(io.BytesIO(r.content)); d = pd.read_csv(f.open(f.namelist()[0]), header=None); d = d[pd.to_numeric(d[0], errors="coerce").notna()].astype(float); d = d[d[8] > 0]
    return int((d[0].where(d[0] < 1e14, d[0] / 1000) // 3600000 % 24).max()) if len(d) else -1
def run(name, keys, fn, w):
    F = f"{R}/{name}.csv"; done = set(map(tuple, pd.read_csv(F, dtype=str)[["id", "day"]].values)) if os.path.exists(F) else set()
    if not done: open(F, "w").write("id,day,last_hour\n")
    T = sorted(set(keys) - done); print(name, "to do", len(T), flush=True)
    with ThreadPoolExecutor(w) as ex, open(F, "a", newline="") as h:
        for (a, b), v in zip(T, ex.map(lambda k: fn(*k), T)): csv.writer(h).writerow((a, b, v))
if __name__ == "__main__":
    K = days(); print("coin-days to check", len(K), flush=True)
    run("last_bn", [(k[2], k[3]) for k in K], bn, 4); run("last_cb", [(k[1], k[3]) for k in K], cb, 4); print("done", flush=True)
