"""Public minute history of each venue, all in one shape: DataFrame indexed by minute start (UTC, tz-naive) with
o h l c (US dollars), bv (coin volume), qv (dollar volume). Nothing is computed from the prices here.
Binance spot archive (data.binance.vision), KuCoin REST, Gate deals archive, Bitget REST, OKX REST, Coinbase REST, Bitfinex REST."""
import gzip, io, json, os, pathlib, threading, time, urllib.error, urllib.parse, urllib.request, zipfile
from functools import lru_cache
import numpy as np, pandas as pd
DATA = pathlib.Path(__file__).resolve().parent.parent / "data" / "news"
UA = {"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) research-script"}
SPLIT = pd.Timestamp("2025-01-01"); COL = ["o", "h", "l", "c", "bv", "qv"]
_L, _next = threading.Lock(), {}


def fetch(url, rate=4.0, tries=5, timeout=90):
    """bytes, or None for 404. At most `rate` requests a second per host over all threads of this process."""
    host = urllib.parse.urlsplit(url).netloc
    for k in range(tries):
        with _L: w = max(_next.get(host, 0), time.time()); _next[host] = w + 1 / rate
        time.sleep(max(0, w - time.time()))
        try: return urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=timeout).read()
        except urllib.error.HTTPError as e:
            if e.code == 404: return None
            if e.code in (400, 403): return b'{"http_error":%d}' % e.code
            err = e
        except Exception as e: err = e
        time.sleep(2 * (k + 1))
    raise err


def J(url, **k):
    b = fetch(url, **k); return None if b is None else json.loads(b)


def frame(t_s, arr):
    d = pd.DataFrame(np.asarray(arr, dtype=np.float64).reshape(-1, 6), columns=COL, index=pd.to_datetime(np.asarray(t_s, dtype=np.int64), unit="s"))
    d = d[~d.index.duplicated(keep="last")].sort_index(); d.index = d.index.as_unit("s"); return d


EMPTY = lambda: frame([], np.zeros((0, 6)))


# ---------------------------------------------------------------- Binance archive
def _csv(b, name):
    d = pd.read_csv(io.BytesIO(zipfile.ZipFile(io.BytesIO(b)).read(name)), header=None, usecols=[0, 1, 2, 3, 4, 5, 7], low_memory=False)
    if not str(d.iloc[0, 0]).isdigit(): d = d.iloc[1:].astype(float)
    t = d[0].to_numpy(np.float64).astype(np.int64); t = np.where(t > 10 ** 14, t // 1000, t)          # microseconds since 2025
    return t // 1000, d[[1, 2, 3, 4, 5, 7]].to_numpy(np.float64)


@lru_cache(None)
def binance_listing(sym, itv="1m"):
    """months for which the archive holds this symbol, from the bucket listing"""
    import re
    u = f"https://s3-ap-northeast-1.amazonaws.com/data.binance.vision?delimiter=/&prefix=data/spot/monthly/klines/{sym}/{itv}/"
    x = (fetch(u) or b"").decode(); return sorted(set(re.findall(rf"{sym}-{itv}-(\d{{4}}-\d\d)\.zip<", x)))


def put(f, t, a):
    """write next to the target and rename, so that no other thread ever reads half a file"""
    f.parent.mkdir(parents=True, exist_ok=True); g = f.with_name(f"{f.stem}.{threading.get_ident()}.tmp.npz"); np.savez_compressed(g, t=t, a=a); os.replace(g, f)


def cache_dir(ym): return DATA / ("_sealed/cache" if ym >= "2025-01" else "cache")


def binance_month(sym, ym):
    """one month of 1-minute bars, cached as npz; months from 2025 on are kept under _sealed"""
    f = cache_dir(ym) / "binance" / f"{sym}_{ym}.npz"
    if f.exists(): z = np.load(f); return frame(z["t"], z["a"])
    b = fetch(f"https://data.binance.vision/data/spot/monthly/klines/{sym}/1m/{sym}-1m-{ym}.zip")
    if b is not None: t, a = _csv(b, f"{sym}-1m-{ym}.csv")
    else:                                                                                            # current month: daily files
        T, A = [], []
        if ym >= "2026-11":
            for d in pd.date_range(ym + "-01", periods=pd.Timestamp(ym + "-01").days_in_month):
                d = str(d.date()); b = fetch(f"https://data.binance.vision/data/spot/daily/klines/{sym}/1m/{sym}-1m-{d}.zip")
                if b is not None: x, y = _csv(b, f"{sym}-1m-{d}.csv"); T.append(x); A.append(y)
        t, a = (np.concatenate(T), np.concatenate(A)) if T else (np.zeros(0, np.int64), np.zeros((0, 6)))
    put(f, t, a); return frame(t, a)


def months(a, b): return [str(p) for p in pd.period_range(pd.Timestamp(a), pd.Timestamp(b), freq="M")]


def cut(d, a, b): return d[(d.index >= a) & (d.index < b)]


def binance(sym, a, b):
    have = binance_listing(sym); P = [binance_month(sym, m) for m in months(a, b - pd.Timedelta(seconds=1)) if m in have or m >= "2026-11"]
    P = [p for p in P if len(p)]; return cut(pd.concat(P), a, b) if P else EMPTY()


def binance_1s(sym, a, b):
    """1-second bars from the daily archive files"""
    P = []
    for d in pd.date_range(a.normalize(), (b - pd.Timedelta(seconds=1)).normalize()):
        d = str(d.date()); z = fetch(f"https://data.binance.vision/data/spot/daily/klines/{sym}/1s/{sym}-1s-{d}.zip")
        if z is not None: P.append(frame(*_csv(z, f"{sym}-1s-{d}.csv")))
    return cut(pd.concat(P), a, b) if P else EMPTY()


# ---------------------------------------------------------------- other venues
def kucoin(coin, a, b, quote="USDT"):
    P, s, e = [], int(a.timestamp()), int(b.timestamp())
    for x in range(s, e, 1440 * 60):
        d = J(f"https://api.kucoin.com/api/v1/market/candles?type=1min&symbol={coin}-{quote}&startAt={x}&endAt={min(e, x + 1440 * 60)}")
        if not d or d.get("code") != "200000": return EMPTY()
        P += [[int(r[0])] + [float(r[i]) for i in (1, 3, 4, 2, 5, 6)] for r in d["data"] or []]        # time open close high low volume turnover
    P = np.array(P, dtype=np.float64).reshape(-1, 7); return cut(frame(P[:, 0], P[:, 1:]), a, b)


def gate_month(coin, ym):
    """bars built from every trade of the month (deals archive), so volumes and prices are exact; cached"""
    f = cache_dir(ym) / "gate" / f"{coin}_USDT_{ym}.npz"
    if f.exists(): z = np.load(f); return frame(z["t"], z["a"])
    k = ym.replace("-", ""); b = fetch(f"https://download.gatedata.org/spot/deals/{k}/{coin}_USDT-{k}.csv.gz", timeout=300)
    if b is None: t, a = np.zeros(0, np.int64), np.zeros((0, 6))
    else:
        d = pd.read_csv(io.BytesIO(gzip.decompress(b)), header=None, usecols=[0, 1, 2, 3], names=["t", "i", "p", "v"]).sort_values(["t", "i"])
        d["q"] = d.p * d.v; g = d.groupby((d.t // 60).astype("int64") * 60); x = g.agg(o=("p", "first"), h=("p", "max"), l=("p", "min"), c=("p", "last"), bv=("v", "sum"), qv=("q", "sum"))
        t, a = x.index.to_numpy(np.int64), x.to_numpy(np.float64)
    put(f, t, a); return frame(t, a)


def gate(coin, a, b, quote="USDT"):
    P = [p for p in (gate_month(coin, m) for m in months(a, b - pd.Timedelta(seconds=1))) if len(p)]; return cut(pd.concat(P), a, b) if P else EMPTY()


def bitget(coin, a, b, quote="USDT"):
    P, e, s = [], int(b.timestamp()), int(a.timestamp())
    while e > s:
        d = J(f"https://api.bitget.com/api/v2/spot/market/history-candles?symbol={coin}{quote}&granularity=1min&endTime={e * 1000}&limit=200")
        if not d or d.get("code") != "00000" or not d["data"]: break
        r = d["data"]; P += [[int(x[0]) // 1000] + [float(v) for v in x[1:7]] for x in r]; e2 = int(r[0][0]) // 1000
        if e2 >= e: break
        e = e2
    P = np.array(P, dtype=np.float64).reshape(-1, 7); return cut(frame(P[:, 0], P[:, 1:]), a, b)


def okx(coin, a, b, quote="USDT"):
    P, e, s = [], int(b.timestamp()), int(a.timestamp())
    while e > s:
        d = J(f"https://www.okx.com/api/v5/market/history-candles?instId={coin}-{quote}&bar=1m&after={e * 1000}&limit=100")
        if not d or d.get("code") != "0" or not d["data"]: break
        r = d["data"]; P += [[int(x[0]) // 1000] + [float(x[i]) for i in (1, 2, 3, 4, 5, 7)] for x in r]; e = int(r[-1][0]) // 1000
    P = np.array(P, dtype=np.float64).reshape(-1, 7); return cut(frame(P[:, 0], P[:, 1:]), a, b)


def coinbase(coin, a, b, quote="USD"):
    """no dollar volume is published: qv = coin volume x mean of open, high, low, close (flag approx_qv)"""
    P, s, e = [], int(a.timestamp()), int(b.timestamp()); iso = lambda x: pd.Timestamp(x, unit="s").strftime("%Y-%m-%dT%H:%M:%SZ")
    for x in range(s, e, 300 * 60):
        d = J(f"https://api.exchange.coinbase.com/products/{coin}-{quote}/candles?granularity=60&start={iso(x)}&end={iso(min(e, x + 299 * 60))}")
        if not isinstance(d, list) or (not P and not d and x >= s + 3 * 300 * 60): return EMPTY()          # not listed, or nothing in the first 20 hours
        P += [[r[0], r[3], r[2], r[1], r[4], r[5], r[5] * (r[1] + r[2] + r[3] + r[4]) / 4] for r in d]
    P = np.array(P, dtype=np.float64).reshape(-1, 7); return cut(frame(P[:, 0], P[:, 1:]), a, b)


def bitfinex(coin, a, b, quote="USD"):
    """same approximation of dollar volume as coinbase()"""
    c = {"IOTA": "IOT", "DASH": "DSH", "QTUM": "QTM", "ALGO": "ALG", "MANA": "MNA", "DATA": "DAT"}.get(coin, coin); P, s, e = [], int(a.timestamp() * 1000), int(b.timestamp() * 1000)
    while s < e:
        d = J(f"https://api-pub.bitfinex.com/v2/candles/trade:1m:t{c}{quote if len(c) <= 3 else ':' + quote}/hist?start={s}&end={e}&sort=1&limit=10000", rate=0.4)
        if not isinstance(d, list) or not d or not isinstance(d[0], list): break
        P += [[r[0] // 1000, r[1], r[3], r[4], r[2], r[5], r[5] * (r[1] + r[2] + r[3] + r[4]) / 4] for r in d]
        if len(d) < 10000: break
        s = d[-1][0] + 60000
    P = np.array(P, dtype=np.float64).reshape(-1, 7); return cut(frame(P[:, 0], P[:, 1:]), a, b)
