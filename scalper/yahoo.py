"""Free 5-minute bars from Yahoo (last 60 days). Delayed/indicative: fine for signals and paper trading, not for execution prices."""
import functools, json, time, urllib.request, datetime as dt
from zoneinfo import ZoneInfo
import numpy as np
NY = ZoneInfo("America/New_York")


def fetch(symbol, interval="5m", rng="60d", tries=4):
    url = f"https://query2.finance.yahoo.com/v8/finance/chart/{symbol}?interval={interval}&range={rng}&includePrePost=false"
    for i in range(tries):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"}), timeout=30) as r:
                return json.load(r)["chart"]["result"][0]
        except Exception:
            if i == tries-1: raise
            time.sleep(2*(i+1))


@functools.lru_cache(200000)
def ny(ts): return dt.datetime.fromtimestamp(ts, NY)


def close_minute(d):
    """minutes from 09:30 to the closing bell: 210 on the usual NYSE half days, else 390"""
    thanksgiving_friday = d.month == 11 and d.weekday() == 4 and 23 <= d.day <= 29
    eve = (d.month, d.day) == (12, 24) and d.weekday() < 5 or (d.month, d.day) == (7, 3) and d.weekday() < 4
    return 210 if thanksgiving_friday or eve else 390


def cube(raw, now=None, partial=False):
    """-> days, {o,h,l,c,v: (D,78)}, number of bars per day. The bar still forming is dropped unless partial=True.
    Rows after the bell (Yahoo adds one on half days) are dropped; a day is kept if any bar of its first half hour exists."""
    now = now or dt.datetime.now(NY); q = raw["indicators"]["quote"][0]; rows = {}
    for i, ts in enumerate(raw["timestamp"]):
        z = ny(ts); m = z.hour*60+z.minute-570
        if not (0 <= m < close_minute(z.date())) or m % 5 or q["open"][i] is None or (z if partial else z+dt.timedelta(minutes=5)) > now: continue
        rows.setdefault(z.date(), {})[m//5] = [q[k][i] for k in ("open", "high", "low", "close", "volume")]
    days = sorted(d for d, v in rows.items() if min(v) < 6); A = np.full((len(days), 78, 5), np.nan)
    for i, d in enumerate(days):
        for b, v in rows[d].items(): A[i, b] = v
    return days, {k: A[:, :, j] for j, k in enumerate("ohlcv")}, np.array([max(rows[d])+1 for d in days])
