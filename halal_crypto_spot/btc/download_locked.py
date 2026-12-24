"""Fetches the two never-used BTC samples. Run only after FROZEN_BTC.json is committed (it refuses otherwise)."""
import io, json, time, zipfile, urllib.request, numpy as np, pandas as pd, lib
from concurrent.futures import ThreadPoolExecutor
assert lib.unlocked(), "freeze and commit the candidates first"


def get(u):
    for k in range(8):
        try: return urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "research"}), timeout=60).read()
        except Exception as e: err = e; time.sleep(1.5 * (k + 1))
    raise err


def stamp(t0): return [(int(x["timestamp"]), float(x["open"]), float(x["high"]), float(x["low"]), float(x["close"]), float(x["volume"])) for x in json.loads(get(f"https://www.bitstamp.net/api/v2/ohlc/btcusd/?step=60&limit=1000&start={t0}"))["data"]["ohlc"]]


a, b = (int(pd.Timestamp(x, tz="UTC").timestamp()) for x in ("2012-01-01", "2017-08-17"))
with ThreadPoolExecutor(8) as ex: R = [y for x in ex.map(stamp, range(a, b, 60000)) for y in x]
d = pd.DataFrame(R, columns=["t", "o", "h", "l", "c", "v"]).drop_duplicates("t").set_index("t").sort_index(); d.index = pd.to_datetime(d.index, unit="s").as_unit("us"); d = d[:"2017-08-16 23:59"]; d["v"] *= d["c"]; d["n"] = np.nan; d["tb"] = np.nan
full = pd.date_range("2012-01-01", "2017-08-16 23:59", freq="min"); print("bitstamp rows", len(d), "of", len(full), "zero-volume minutes", round(float((d.v == 0).mean()), 3)); d.reindex(full).to_parquet(lib.ROOT / "data" / "raw" / "btc_bitstamp_1m.parquet")
m = np.full((31 * 1440, 7), np.nan, np.float32); t0 = int(pd.Timestamp("2026-12-01").timestamp())
for k in range(1, 24):
    s = f"BTCUSDT-1m-2026-12-{k:02d}"
    try: z = get(f"https://data.binance.vision/data/spot/daily/klines/BTCUSDT/1m/{s}.zip")
    except Exception as e: print(s, e); continue
    x = pd.read_csv(io.BytesIO(zipfile.ZipFile(io.BytesIO(z)).read(s + ".csv")), header=None, usecols=[0, 1, 2, 3, 4, 7, 8, 10]).to_numpy(float); t = x[:, 0]; t = np.where(t > 1e14, t / 1e3, t) / 1e3; m[((t - t0) // 60).astype(int)] = x[:, 1:]
np.save(lib.M1 / "BTC_2026-12.npy", m); print("december minutes", int(np.isfinite(m[:, 3]).sum()))
