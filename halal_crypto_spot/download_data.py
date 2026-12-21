"""Download raw daily (and selected 4H) spot candles. Public endpoints only, no keys.

  binance : EVERY *USDT spot pair Binance ever listed, delisted ones included (survivorship-free)
  legacy  : pre-Binance history (2015-2018) - Coinbase/Bitstamp/Bitfinex USD pairs, Poloniex BTC pairs
Usage: python download_data.py daily|legacy|4h
"""
import json, re, sys, time, threading, urllib.parse, urllib.request, urllib.error, pathlib
from concurrent.futures import ThreadPoolExecutor
import pandas as pd

RAW = pathlib.Path(__file__).parent / "data" / "raw"
END_MS = int(pd.Timestamp("2026-12-21").timestamp() * 1000)      # last full bar: 2026-12-20
_lock, _next = threading.Lock(), [0.0]


def get(url, rate=40.0, tries=6):
    for k in range(tries):
        with _lock:
            now = time.monotonic(); t = max(now, _next[0]); _next[0] = t + 1 / rate
        time.sleep(max(0, t - time.monotonic()))
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "python-research"})
            body = urllib.request.urlopen(req, timeout=40).read()
            return json.loads(body) if body.strip() else None      # Poloniex: empty 200 = delisted market
        except urllib.error.HTTPError as e:
            if e.code in (400, 404): return None
            time.sleep(3 * (k + 1))
        except Exception:
            time.sleep(1.5 * (k + 1))
    raise RuntimeError(url)


def archive_usdt():
    base = "https://s3-ap-northeast-1.amazonaws.com/data.binance.vision?delimiter=/&prefix=data/spot/monthly/klines/"
    out, marker = [], ""
    while True:
        x = urllib.request.urlopen(base + marker, timeout=60).read().decode()
        p = re.findall(r"<Prefix>data/spot/monthly/klines/([^/<]+)/</Prefix>", x)
        out += p
        if "<IsTruncated>true" not in x: break
        marker = f"&marker=data/spot/monthly/klines/{p[-1]}/"
    return sorted({s for s in out if s.endswith("USDT")})


def binance(sym, interval, start_ms=0):
    step = {"1d": 86400000, "4h": 14400000}[interval]
    rows, s = [], start_ms
    while s < END_MS:
        r = get(f"https://data-api.binance.vision/api/v3/klines?symbol={urllib.parse.quote(sym)}&interval={interval}&limit=1000&startTime={s}&endTime={END_MS-1}")
        if not r: break
        rows += r; s = r[-1][0] + step
        if len(r) < 1000: break
    if not rows: return None
    d = pd.DataFrame([[x[0], *map(float, (x[1], x[2], x[3], x[4], x[7]))] for x in rows],
                     columns=["ts", "open", "high", "low", "close", "qvol"])
    d["ts"] = pd.to_datetime(d.ts, unit="ms")
    return d.drop_duplicates("ts").set_index("ts")


def run_binance(syms, interval, folder):
    out = RAW / folder; out.mkdir(parents=True, exist_ok=True)
    def one(s):
        f = out / f"{s}.parquet"
        if f.exists(): return
        d = binance(s, interval)
        if d is not None: d.to_parquet(f)
    with ThreadPoolExecutor(24) as ex: list(ex.map(one, syms))
    print(folder, len(list(out.glob("*.parquet"))))


def polo(market):
    rows, s, W = [], pd.Timestamp("2015-01-01"), pd.Timedelta(days=450)
    while s < pd.Timestamp("2018-12-31"):
        e = s + W
        r = get(f"https://api.poloniex.com/markets/{market}/candles?interval=DAY_1&limit=500&startTime={int(s.timestamp()*1e3)}&endTime={int(e.timestamp()*1e3)}", 12)
        if r: rows += r
        s = e
    if not rows: return None
    d = pd.DataFrame([[int(x[12]), float(x[2]), float(x[1]), float(x[0]), float(x[3]), float(x[4])] for x in rows],
                     columns=["ts", "open", "high", "low", "close", "qvol"])
    d["ts"] = pd.to_datetime(d.ts, unit="ms").dt.normalize()
    return d.drop_duplicates("ts").set_index("ts").sort_index()


def coinbase(p):
    rows, s = [], pd.Timestamp("2015-01-01")
    while s < pd.Timestamp("2018-12-31"):
        e = s + pd.Timedelta(days=290)
        r = get(f"https://api.exchange.coinbase.com/products/{p}/candles?granularity=86400&start={s:%Y-%m-%d}&end={e:%Y-%m-%d}", 5)
        if r: rows += r
        s = e
    d = pd.DataFrame(rows, columns=["ts", "low", "high", "open", "close", "vol"])
    d["ts"] = pd.to_datetime(d.ts, unit="s"); d["qvol"] = d.vol * d.close
    return d.drop_duplicates("ts").set_index("ts").sort_index()[["open", "high", "low", "close", "qvol"]]


def bitfinex(p):
    r = get(f"https://api-pub.bitfinex.com/v2/candles/trade:1D:{p}/hist?limit=2000&sort=1&start=1420070400000", 0.5)
    d = pd.DataFrame(r, columns=["ts", "open", "close", "high", "low", "vol"])
    d["ts"] = pd.to_datetime(d.ts, unit="ms"); d["qvol"] = d.vol * d.close
    return d.drop_duplicates("ts").set_index("ts").sort_index()[["open", "high", "low", "close", "qvol"]]


if __name__ == "__main__":
    mode = sys.argv[1]
    if mode == "daily":
        syms = archive_usdt(); (RAW).mkdir(parents=True, exist_ok=True)
        json.dump(syms, open(RAW / "archive_symbols.json", "w"))
        run_binance(syms, "1d", "binance_1d")
    elif mode == "4h":
        run_binance(sys.argv[2:], "4h", "binance_4h")
    elif mode == "legacy":
        out = RAW / "legacy"; out.mkdir(parents=True, exist_ok=True)
        for p in ("BTC-USD", "ETH-USD", "LTC-USD"): coinbase(p).to_parquet(out / f"coinbase_{p}.parquet")
        for p in ("tETCUSD", "tXRPUSD", "tEOSUSD", "tIOTUSD", "tNEOUSD"):
            bitfinex(p).to_parquet(out / f"bitfinex_{p}.parquet")
        mk = [m["symbol"] for m in get("https://api.poloniex.com/markets", 5)]
        json.dump(mk, open(out / "polo_markets.json", "w"))
        # every BTC-quoted market, current or not, that existed on Poloniex in 2016-17
        old = """XRP LTC ETH XLM STR XEM ETC DCR DGB SC MAID LSK STEEM STRAT BTS FCT NXT ARDR SYS VTC BLK BURST CLAM DOGE
        EMC2 EXP FLDC FLO GAME GNO GNT GRC HUC LBC NAV NEOS NMC NOTE OMNI PASC PINK POT PPC RADS REP SBD STORJ VIA VRC
        XBC XCP XPM XVC ZRX CVC OMG GAS BCH AMP BCN BELA BTCD BTM DASH NAUT RIC SJCX XMR ZEC""".split()
        def one(c):
            d = polo(f"{c}_BTC")
            if d is not None: d.to_parquet(out / f"polo_{c}_BTC.parquet")
            return c, None if d is None else (str(d.index[0])[:10], str(d.index[-1])[:10], len(d))
        with ThreadPoolExecutor(8) as ex:
            got = [r for r in ex.map(one, old) if r[1]]
        print("poloniex (survivors only):", got)
        # Coin Metrics community reference closes: includes faded coins Poloniex no longer serves
        cm = """btc eth ltc xrp xlm etc xem neo dgb dcr vtc btg bch maid lsk waves gno gnt rep steem xvg nmc ppc
        bts sc strat ardr nxt qtum omg icn eos trx ada link bat zrx cvc knc ae""".split()
        def cmf(a):
            try:
                x = pd.read_csv(f"https://raw.githubusercontent.com/coinmetrics/data/master/csv/{a}.csv", low_memory=False)
                x = x.set_index(pd.to_datetime(x.time)); p = x["PriceUSD"].dropna()
                v = x[[c for c in x.columns if c.startswith("volume_reported")]]
                p = p[(p.index < "2019-01-01")]
                if len(p) < 50: return a, None
                pd.DataFrame({"close": p}).to_parquet(out / f"cm_{a.upper()}.parquet")
                return a, str(p.index[0])[:10], len(p), list(v.columns)
            except Exception as e: return a, repr(e)[:60]
        with ThreadPoolExecutor(12) as ex:
            for r in ex.map(cmf, cm): print(*r)
