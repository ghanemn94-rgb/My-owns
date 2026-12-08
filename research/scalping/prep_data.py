"""Turn raw downloads into compact .npz caches used by the backtests.

  python prep_data.py binance RAW_ZIP_DIR OUT_DIR      # PAXGUSDT + BTCUSDT 1m klines (Binance spot)
  python prep_data.py stocks  HF_PARQUET_DIR OUT_DIR   # 1m US stock bars -> (days x 390) regular-session grids
  python prep_data.py yahoo   OUT_DIR                  # recent 1m/5m bars from Yahoo, merged into OUT_DIR (fresh hold-out window)

Raw files are untrusted input: they are only parsed as CSV / parquet.
"""
import glob
import io
import os
import sys
import time
import zipfile

import numpy as np

# Stocks rated HALAL by Abyan's Shariah screen (AAOIFI method) on 2026-12-08 that are
# present in the 1-minute dataset. MSFT/GOOGL/AMZN/META were "Doubtful" and are excluded.
HALAL = ["AAPL", "ADBE", "AMD", "AVGO", "CL", "CRM", "CSCO", "CVX", "HD", "INTC", "JNJ", "KO",
         "LLY", "MRK", "MU", "NKE", "NVDA", "ORCL", "OXY", "PG", "QCOM", "SBUX", "SLB", "TSLA",
         "TXN", "UPS", "XOM"]


def prep_binance(raw, out):
    os.makedirs(out, exist_ok=True)
    for sym in ["PAXGUSDT", "BTCUSDT"]:
        parts = []
        for path in sorted(glob.glob(os.path.join(raw, f"{sym}-1m-*.zip"))):
            with zipfile.ZipFile(path) as z:
                with z.open(z.namelist()[0]) as f:
                    txt = f.read().decode()
            if txt[:1].isalpha():  # header row in some files
                txt = txt.split("\n", 1)[1]
            a = np.loadtxt(io.StringIO(txt), delimiter=",", usecols=(0, 1, 2, 3, 4, 5, 7, 8, 9), ndmin=2)
            parts.append(a)
        a = np.concatenate(parts)
        ts = a[:, 0]
        ts = np.where(ts > 1e14, ts / 1e6, ts / 1e3).astype(np.int64)  # ms before 2025, microseconds after
        order = np.argsort(ts, kind="stable")
        a, ts = a[order], ts[order]
        keep = np.concatenate([[True], np.diff(ts) > 0])
        a, ts = a[keep], ts[keep]
        # continuous minute grid; missing minutes carry the last close with zero volume
        t0 = ts[0] - ts[0] % 86400 + 86400  # start at the first full UTC day
        t1 = ts[-1]
        grid = np.arange(t0, t1 + 60, 60, dtype=np.int64)
        idx = np.searchsorted(ts, grid, side="right") - 1
        exact = ts[idx] == grid
        c = a[idx, 4]
        o = np.where(exact, a[idx, 1], c)
        h = np.where(exact, a[idx, 2], c)
        l = np.where(exact, a[idx, 3], c)
        v = np.where(exact, a[idx, 5], 0.0)
        qv = np.where(exact, a[idx, 6], 0.0)
        n = np.where(exact, a[idx, 7], 0.0)
        tb = np.where(exact, a[idx, 8], 0.0)
        np.savez_compressed(os.path.join(out, f"{sym}.npz"), ts=grid, o=o, h=h, l=l, c=c, v=v, qv=qv, n=n, tb=tb)
        print(sym, len(grid), "bars", time.strftime("%Y-%m-%d", time.gmtime(grid[0])), "->",
              time.strftime("%Y-%m-%d %H:%M", time.gmtime(grid[-1])), "missing minutes:", int((~exact).sum()))


def _session_grid(ts_utc, o, h, l, c, v, tz="America/New_York"):
    """Flat bars -> dict of (days x 390) arrays for the 09:30-16:00 regular session."""
    import pandas as pd
    idx = pd.to_datetime(ts_utc, unit="s", utc=True).tz_convert(tz)
    minute = idx.hour * 60 + idx.minute - 570
    ok = (minute >= 0) & (minute < 390)
    day = idx.tz_localize(None).normalize()[ok]  # local (New York) calendar date
    minute = np.asarray(minute[ok])
    days = np.unique(day.values)
    di = np.searchsorted(days, day.values)
    shape = (len(days), 390)
    O = np.full(shape, np.nan); H = np.full(shape, np.nan); L = np.full(shape, np.nan)
    C = np.full(shape, np.nan); V = np.zeros(shape)
    O[di, minute] = o[ok]; H[di, minute] = h[ok]; L[di, minute] = l[ok]; C[di, minute] = c[ok]; V[di, minute] = v[ok]
    have = ~np.isnan(C)
    # forward-fill closes inside the day, then seed leading gaps with the first print of the day
    last = np.where(have, np.arange(390)[None, :], -1)
    last = np.maximum.accumulate(last, axis=1)
    first = np.argmax(have, axis=1)
    rows = np.arange(len(days))[:, None]
    Cf = np.where(last >= 0, C[rows, np.maximum(last, 0)], O[rows, first[:, None]])
    O = np.where(have, O, Cf); H = np.where(have, H, Cf); L = np.where(have, L, Cf)
    return dict(days=days.astype("datetime64[D]").astype(str), o=O, h=H, l=L, c=Cf, v=V, have=have)


def prep_stocks(raw, out):
    import pyarrow as pa
    import pyarrow.parquet as pq
    os.makedirs(out, exist_ok=True)
    cols = ["symbol", "timestamp", "open", "high", "low", "close", "volume"]
    df = pa.concat_tables([pq.read_table(p, columns=cols) for p in sorted(glob.glob(os.path.join(raw, "*.parquet")))]).to_pandas()
    for sym in HALAL + ["SPY", "QQQ"]:
        d = df[df.symbol == sym].sort_values("timestamp")
        ts = (d.timestamp.astype("int64") // 10**9).to_numpy()
        g = _session_grid(ts, d.open.to_numpy(), d.high.to_numpy(), d.low.to_numpy(), d.close.to_numpy(), d.volume.to_numpy())
        np.savez_compressed(os.path.join(out, f"{sym}.npz"), **g)
        print(sym, len(g["days"]), "days", g["days"][0], "->", g["days"][-1], "bar coverage %.3f" % g["have"].mean())


def prep_yahoo(out):
    """Download recent bars and merge them into the cache, so the hold-out window grows with every
    run (Yahoo serves 1-minute bars for the last 30 days and 5-minute bars for the last 60)."""
    import requests
    os.makedirs(out, exist_ok=True)
    s = requests.Session(); s.headers["User-Agent"] = "Mozilla/5.0"
    now = int(time.time())
    day = 86400
    # 1-minute requests may span at most 7 days: contiguous 6-day windows, newest first
    one_min = [(max(now - (k + 1) * 6 * day, now - 29 * day), now - k * 6 * day) for k in range(5)]
    for sym in HALAL + ["SPY", "QQQ"]:
        for interval, spans in (("5m", [(now - 59 * day, now)]), ("1m", one_min)):
            path = os.path.join(out, f"{sym}_{interval}.npz")
            step = 300 if interval == "5m" else 60
            rows = {}
            if os.path.exists(path):  # keep what earlier runs downloaded; new rows replace old ones
                z = np.load(path)
                rows = {int(t): tuple(x) for t, x in zip(z["ts"], np.column_stack([z[k] for k in "ohlcv"])) if t % step == 0}
            kept = len(rows)
            for p1, p2 in spans:
                for attempt in range(5):
                    r = s.get(f"https://query1.finance.yahoo.com/v8/finance/chart/{sym}",
                              params=dict(interval=interval, period1=p1, period2=p2, includePrePost="false"), timeout=30)
                    if r.status_code == 200:
                        break
                    time.sleep(2 + 3 * attempt)
                else:
                    print("FAIL", sym, interval, r.status_code); continue
                res = r.json()["chart"]["result"][0]
                q = res["indicators"]["quote"][0]
                for i, t in enumerate(res.get("timestamp") or []):
                    # the bar still forming at download time carries an off-grid timestamp: skip it
                    if t % step == 0 and q["close"][i] is not None and q["open"][i] is not None:
                        rows[int(t)] = (q["open"][i], q["high"][i], q["low"][i], q["close"][i], q["volume"][i] or 0)
                time.sleep(0.4)
            if not rows:
                continue
            ts = np.array(sorted(rows)); a = np.array([rows[t] for t in ts], dtype=float)
            np.savez_compressed(path, ts=ts, o=a[:, 0], h=a[:, 1], l=a[:, 2], c=a[:, 3], v=a[:, 4])
            print(sym, interval, len(ts), "bars (%d already cached)" % kept, time.strftime("%Y-%m-%d", time.gmtime(ts[0])), "->",
                  time.strftime("%Y-%m-%d %H:%M", time.gmtime(ts[-1])))


if __name__ == "__main__":
    mode = sys.argv[1]
    if mode == "binance":
        prep_binance(sys.argv[2], sys.argv[3])
    elif mode == "stocks":
        prep_stocks(sys.argv[2], sys.argv[3])
    elif mode == "yahoo":
        prep_yahoo(sys.argv[2])
