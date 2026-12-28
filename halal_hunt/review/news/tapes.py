"""REVIEW news, parts 2 and 5. Every single trade print of the venue on the event day, fetched afresh from the public archives (Binance aggTrades, Gate deals, KuCoin trades, Coinbase trades API); Bitget's trade archive refuses, so its three coins have minute bars only.
Saved: <event>.npz with t (microseconds), p, q, buy (True when the buyer was the aggressor)."""
import sys, io, zipfile, gzip, json, time, urllib.request, urllib.error
from base import *
UA = {"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) research-script"}; OUT = TMP / "tapes"; OUT.mkdir(exist_ok=True)
def get(u, t=300):
    for k in range(4):
        try: return urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=t).read()
        except urllib.error.HTTPError as e:
            if e.code in (403, 404): return None
        except Exception: pass
        time.sleep(3)
def zcsv(b, **k): z = zipfile.ZipFile(io.BytesIO(b)); return pd.read_csv(io.BytesIO(z.read(z.namelist()[0])), **k)
def binance(sym, day):
    b = get(f"https://data.binance.vision/data/spot/daily/aggTrades/{sym}/{sym}-aggTrades-{day}.zip")
    if b is None: return None
    d = zcsv(b, header=None, low_memory=False); d = d[pd.to_numeric(d[0], errors="coerce").notna()]; t = d[5].astype("int64").to_numpy(); t = np.where(t < 10 ** 14, t * 1000, t); mk = d[6].astype(str).str.lower().eq("true").to_numpy(); return t, d[1].astype(float).to_numpy(), d[2].astype(float).to_numpy(), ~mk
def gate(coin, ym):
    b = get(f"https://download.gatedata.org/spot/deals/{ym}/{coin}_USDT-{ym}.csv.gz")
    if b is None: return None
    d = pd.read_csv(io.BytesIO(gzip.decompress(b)), header=None).sort_values([0, 1]); return (d[0].astype(float).to_numpy() * 1e6).astype("int64"), d[2].astype(float).to_numpy(), d[3].astype(float).to_numpy(), (d[4].astype(int) == 2).to_numpy()
def kucoin(sym, day):
    b = get(f"https://historical-data.kucoin.com/data/spot/daily/trades/{sym}/{sym}-trades-{day}.zip")
    if b is None: return None
    d = zcsv(b); c = {x.lower(): x for x in d.columns}; tc = next(c[x] for x in c if "time" in x); t = d[tc].astype("int64").to_numpy(); t = np.where(t < 10 ** 14, t * 1000, np.where(t > 10 ** 17, t // 1000, t)); return t, d[c["price"]].astype(float).to_numpy(), d[c["size"]].astype(float).to_numpy(), d[c["side"]].astype(str).str.lower().eq("buy").to_numpy()
def coinbase(prod, a, b):
    """walk back by trade id from a bisection"""
    f = lambda i: json.loads(get(f"https://api.exchange.coinbase.com/products/{prod}/trades?limit=1000&after={i}")); lo, hi = 1, json.loads(get(f"https://api.exchange.coinbase.com/products/{prod}/trades?limit=1"))[0]["trade_id"] + 1
    while hi - lo > 500: m = (lo + hi) // 2; x = f(m); lo, hi = (m, hi) if x and pd.Timestamp(x[0]["time"]).tz_localize(None) < b else (lo, m); time.sleep(.2)
    R, i = [], hi + 1000
    while True:
        x = f(i); R += x; i = x[-1]["trade_id"]; time.sleep(.2)
        if pd.Timestamp(x[-1]["time"]).tz_localize(None) < a: break
    d = pd.DataFrame(R).drop_duplicates("trade_id").sort_values("trade_id"); t = pd.to_datetime(d.time).dt.tz_localize(None).astype("datetime64[us]").astype("int64").to_numpy(); return t, d.price.astype(float).to_numpy(), d["size"].astype(float).to_numpy(), d.side.eq("sell").to_numpy()   # side = side of the resting order
if __name__ == "__main__":
    E, O1, O2 = orders(SR); X = E.set_index("event_id"); D = pd.read_pickle(TMP / "N2_f1.pkl").set_index("event_id")
    for o in O2:
        i = o["id"]; e = X.loc[i]; f = OUT / f"{i}.npz"
        if f.exists(): continue
        day = str(e.ts.date()); s = e.symbol.replace("-", "")
        r = binance(s, day) if e.venue == "binance" else gate(e.symbol.split("-")[0], day[:7].replace("-", "")) if e.venue == "gate" else kucoin(s, day) if e.venue == "kucoin" else coinbase(e.symbol, e.ts - pd.Timedelta("90min"), e.ts + pd.Timedelta("180min")) if e.venue == "coinbase" else None
        if r is None: print(i, e.venue, "no trade file"); continue
        a = (e.ts - pd.Timedelta("2h")).value // 1000; b = (e.ts + pd.Timedelta("9h")).value // 1000; k = (r[0] >= a) & (r[0] < b); np.savez_compressed(f, t=r[0][k], p=r[1][k], q=r[2][k], buy=r[3][k]); print(i, e.venue, k.sum(), flush=True)
