"""Free 5-minute bars from Yahoo (last 60 days). Delayed/indicative: fine for signals and paper trading, not for execution prices."""
import json, time, urllib.request, datetime as dt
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


def cube(raw, now=None):
    """-> days, {o,h,l,c,v: (D,78)}, number of COMPLETED bars per day. The bar still forming is dropped."""
    now = now or dt.datetime.now(NY); q = raw["indicators"]["quote"][0]; rows = {}
    for i, ts in enumerate(raw["timestamp"]):
        z = dt.datetime.fromtimestamp(ts, NY); m = z.hour*60+z.minute-570
        if not (0 <= m < 390) or m % 5 or q["open"][i] is None or z+dt.timedelta(minutes=5) > now: continue
        rows.setdefault(z.date(), {})[m//5] = [q[k][i] for k in ("open", "high", "low", "close", "volume")]
    days = sorted(d for d, v in rows.items() if 0 in v); A = np.full((len(days), 78, 5), np.nan)
    for i, d in enumerate(days):
        for b, v in rows[d].items(): A[i, b] = v
    return days, {k: A[:, :, j] for j, k in enumerate("ohlcv")}, np.array([max(rows[d])+1 for d in days])
