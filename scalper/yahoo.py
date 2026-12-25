"""Free 5-minute bars from Yahoo (last 60 days). Delayed/indicative: fine for signals and paper trading, not for execution prices."""
import functools, json, time, urllib.request, datetime as dt
from zoneinfo import ZoneInfo
import numpy as np
NY = ZoneInfo("America/New_York")


def fetch(symbol, interval="5m", rng="60d", tries=4):
    url = f"https://query2.finance.yahoo.com/v8/finance/chart/{symbol}?interval={interval}&range={rng}&includePrePost=false&events=split"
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


def holidays(y):
    """scheduled full-day NYSE closures of year y (checked against the exchange_calendars package, 2010-2027)"""
    nth = lambda m, w, n: dt.date(y, m, 1)+dt.timedelta((w-dt.date(y, m, 1).weekday()) % 7+7*(n-1)); a, b, c = y % 19, y//100, y % 100
    h = (19*a+b-b//4-(b-(b+8)//25+1)//3+15) % 30; k = (32+2*(b % 4)+2*(c//4)-h-c % 4) % 7; m = (a+11*h+22*k)//451; e = h+k-7*m+114; easter = dt.date(y, e//31, e % 31+1)
    fixed = [dt.date(y, 1, 1), dt.date(y, 7, 4), dt.date(y, 12, 25)]+([dt.date(y, 6, 19)] if y >= 2022 else []); out = {nth(1, 0, 3), nth(2, 0, 3), easter-dt.timedelta(2), nth(9, 0, 1), nth(11, 3, 4), dt.date(y, 5, 31)-dt.timedelta(dt.date(y, 5, 31).weekday())}
    for d in fixed:
        if d.weekday() == 6: out.add(d+dt.timedelta(1))
        elif d.weekday() == 5: out |= set() if d.month == 1 else {d-dt.timedelta(1)}          # 1 January on a Saturday is not made up
        else: out.add(d)
    return out


def is_session(d): return d.weekday() < 5 and d not in holidays(d.year)


CLOCK = dt.timedelta(seconds=60)                        # prices up to a minute "in the future" are accepted: the download takes time and the computer's clock may be slow


def newest(raw, now):
    """time of the newest price that cube() uses"""
    q = raw["indicators"]["quote"][0]; return max((t for t, o, c in zip(raw["timestamp"], q["open"], q["close"]) if o is not None and c is not None and t <= (now+CLOCK).timestamp()), default=0)


def cube(raw, now=None, partial=False):
    """-> days, {o,h,l,c,v: (D,78)}, number of bars per day. partial=True adds what has traded in the bar that is still forming, Yahoo's live price included.
    On half days Yahoo often has no last bars for some funds: the row it adds at the bell opens at the official close and fills that gap. A day is kept if any bar of its first half hour exists."""
    now = now or dt.datetime.now(NY); q = raw["indicators"]["quote"][0]; rows = {}
    for i, ts in enumerate(raw["timestamp"]):
        z = ny(ts); d = z.date(); m = z.hour*60+z.minute-570; end = close_minute(d); v = [q[k][i] for k in ("open", "high", "low", "close", "volume")]
        if z > now+CLOCK or not 0 <= m <= end or v[0] is None or v[3] is None: continue
        r = rows.setdefault(d, {})
        if m == end: r.setdefault(end//5-1, [v[0]]*4+[0])
        elif m % 5 or z.second:                            # live price
            if partial: b = r.get(m//5, [v[3]]*4+[0]); r[m//5] = [b[0], max(b[1], v[3]), min(b[2], v[3]), v[3], b[4]]
        elif partial or z+dt.timedelta(minutes=5) <= now: r[m//5] = v
    days = sorted(d for d, v in rows.items() if v and min(v) < 6); A = np.full((len(days), 78, 5), np.nan)
    for i, d in enumerate(days):
        for b, v in rows[d].items(): A[i, b] = v
    return days, {k: A[:, :, j] for j, k in enumerate("ohlcv")}, np.array([max(rows[d])+1 for d in days])
