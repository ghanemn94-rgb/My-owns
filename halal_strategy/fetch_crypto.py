"""Daily UTC candles for the 19 coins from several venues, stored separately so they can be cross-checked."""
import io, time, zipfile, json, concurrent.futures as cf
import requests, pandas as pd
from common import DATA
COINS = "BTC ETH SOL XRP ADA LINK LTC XLM BCH FIL VET ATOM ALGO HBAR DOT AVAX NEAR ICP SUI".split()
H = {"User-Agent": "Mozilla/5.0"}; OUT = DATA / "crypto"
def get(url, **p):
    for k in range(6):
        try:
            r = requests.get(url, params=p, headers=H, timeout=30)
            if r.status_code == 200: return r
            if r.status_code in (400, 404): return None
        except requests.RequestException: pass
        time.sleep(1.5 ** k)
def coinbase(c):
    f = OUT / f"cb_{c}.parquet"
    if f.exists(): return
    rows, t = [], pd.Timestamp("2015-06-01")
    while t < pd.Timestamp.now():
        e = t + pd.Timedelta(days=299)
        r = get(f"https://api.exchange.coinbase.com/products/{c}-USD/candles", granularity=86400, start=t.isoformat(), end=e.isoformat())
        if r is None: return
        rows += r.json(); t = e + pd.Timedelta(days=1); time.sleep(.15)
    if rows:
        d = pd.DataFrame(rows, columns="t l h o c v".split()); d["date"] = pd.to_datetime(d.t, unit="s")
        d.drop_duplicates("date").set_index("date").sort_index()[list("ohlcv")].to_parquet(f)
def bitstamp(c):
    f = OUT / f"bs_{c}.parquet"
    if f.exists(): return
    rows, t = [], int(pd.Timestamp("2015-06-01").timestamp())
    while t < time.time():
        r = get(f"https://www.bitstamp.net/api/v2/ohlc/{c.lower()}usd/", step=86400, limit=1000, start=t)
        if r is None: return
        x = r.json().get("data", {}).get("ohlc", [])
        rows += x; t += 1000 * 86400
    if rows:
        d = pd.DataFrame(rows).astype(float); d["date"] = pd.to_datetime(d.timestamp, unit="s")
        d = d.rename(columns=dict(open="o", high="h", low="l", close="c", volume="v")).drop_duplicates("date").set_index("date").sort_index()
        d[d.v > 0][list("ohlcv")].to_parquet(f)
def bitfinex(c):
    f = OUT / f"bf_{c}.parquet"
    if f.exists(): return
    r = get(f"https://api-pub.bitfinex.com/v2/candles/trade:1D:t{c}USD/hist", limit=10000, sort=1, start=1420070400000)
    if r is None or not r.json(): return
    d = pd.DataFrame(r.json(), columns="t o c h l v".split()); d["date"] = pd.to_datetime(d.t, unit="ms")
    d.set_index("date")[list("ohlcv")].to_parquet(f)
def yahoo(c):
    f = OUT / f"yh_{c}.parquet"
    if f.exists(): return
    s = {"SUI": "SUI20947-USD"}.get(c, f"{c}-USD")
    r = get(f"https://query1.finance.yahoo.com/v8/finance/chart/{s}", period1=1420070400, period2=int(time.time()), interval="1d")
    if r is None: return
    j = r.json()["chart"]["result"][0]; q = j["indicators"]["quote"][0]
    d = pd.DataFrame(dict(o=q["open"], h=q["high"], l=q["low"], c=q["close"], v=q["volume"]), index=pd.to_datetime(j["timestamp"], unit="s").normalize()).dropna()
    d.index.name = "date"; d[~d.index.duplicated()].to_parquet(f)
def binance(pair):
    f = OUT / f"bn_{pair}.parquet"
    if f.exists(): return
    out = []
    def one(m):
        r = get(f"https://data.binance.vision/data/spot/monthly/klines/{pair}/1d/{pair}-1d-{m}.zip")
        if r is None: return None
        z = zipfile.ZipFile(io.BytesIO(r.content)); return pd.read_csv(z.open(z.namelist()[0]), header=None)
    with cf.ThreadPoolExecutor(8) as ex:
        out = [x for x in ex.map(one, [str(p) for p in pd.period_range("2017-08", "2026-12", freq="M")]) if x is not None]
    if out:
        d = pd.concat(out); d = d[pd.to_numeric(d[0], errors="coerce").notna()].astype(float)
        t = d[0].where(d[0] < 1e14, d[0] / 1000); d["date"] = pd.to_datetime(t, unit="ms").dt.normalize()
        d = d.rename(columns={1: "o", 2: "h", 3: "l", 4: "c", 7: "v"}).drop_duplicates("date").set_index("date").sort_index()
        d[list("ohlcv")].to_parquet(f)
if __name__ == "__main__":
    with cf.ThreadPoolExecutor(3) as ex: list(ex.map(coinbase, COINS))
    with cf.ThreadPoolExecutor(6) as ex:
        list(ex.map(bitstamp, COINS)); list(ex.map(yahoo, COINS))
    for c in COINS: bitfinex(c)
    for c in COINS: binance(c + "USDT")
    for c in COINS:
        s = []
        for k in ("cb", "bs", "bf", "yh"):
            f = OUT / f"{k}_{c}.parquet"
            if f.exists(): d = pd.read_parquet(f); s.append(f"{k}:{d.index[0].date()}→{d.index[-1].date()}({len(d)})")
        f = OUT / f"bn_{c}USDT.parquet"
        if f.exists(): d = pd.read_parquet(f); s.append(f"bn:{d.index[0].date()}→{d.index[-1].date()}({len(d)})")
        print(c, " ".join(s))
