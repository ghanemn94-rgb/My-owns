"""1-minute spot bars for a point-in-time universe: each quarter, the 10 halal coins with the highest trailing 90-day median volume.
Usage: python scalping/data1m.py download   |   load_quarter(q) refuses quarters after 2020 until the scalping freeze is committed."""
import io, json, pathlib, subprocess, sys, zipfile, urllib.request, urllib.error, time
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor
import numpy as np, pandas as pd
HERE = pathlib.Path(__file__).resolve().parent; ROOT = HERE.parent; RAW = ROOT / "data" / "raw" / "m1"; IS_END = pd.Timestamp("2020-12-31")
COLS = ["o", "h", "l", "c", "qv", "n", "tb"]                                     # tb = taker-buy quote volume


def universe():
    X = pd.read_parquet(ROOT / "data" / "panel_1d.parquet"); pick = lambda f: X[[c for c in X if c.endswith("|" + f)]].rename(columns=lambda c: c.split("|")[0])
    V, C = pick("qvol"), pick("close"); adv = V.rolling(90, min_periods=60).median(); n = C.notna().cumsum(); out = {}
    for q in pd.date_range("2018-01-01", "2026-10-01", freq="QS"):
        p = q - pd.Timedelta(days=1); a = adv.loc[p].where((n.loc[p] >= 200) & C.loc[p].notna()).dropna().nlargest(10)
        out[str(q.date())] = ["BTC"] + [c for c in a.index if c != "BTC"]
    return out


def symbol(c, m):
    if c == "LUNA_OLD": return "LUNAUSDT"
    if c == "BCH": return "BCCUSDT" if m < "2018-11" else "BCHABCUSDT" if m < "2019-12" else "BCHUSDT"
    return c + "USDT"


def fetch(cm):
    c, m = cm; f = RAW / f"{c}_{m}.npy"
    if f.exists(): return 1
    s = symbol(c, m); u = f"https://data.binance.vision/data/spot/monthly/klines/{s}/1m/{s}-1m-{m}.zip"
    for k in range(5):
        try: b = urllib.request.urlopen(u, timeout=60).read(); break
        except urllib.error.HTTPError as e:
            if e.code == 404: return 0
            time.sleep(2 * (k + 1))
        except Exception: time.sleep(2 * (k + 1))
    else: return -1
    d = pd.read_csv(io.BytesIO(zipfile.ZipFile(io.BytesIO(b)).read(f"{s}-1m-{m}.csv")), header=None, usecols=[0, 1, 2, 3, 4, 7, 8, 10])
    if not str(d.iloc[0, 0]).isdigit(): d = d.iloc[1:].astype(float)
    t = d[0].to_numpy(np.int64); t = np.where(t > 10 ** 14, t // 1000, t)                 # archive switched to microseconds in 2025
    t0 = pd.Timestamp(m + "-01"); T = int((t0 + pd.offsets.MonthBegin(1) - t0).total_seconds() // 60)
    i = (t // 60000 - int(t0.timestamp()) // 60); ok = (i >= 0) & (i < T); a = np.full((T, 7), np.nan, np.float32); a[i[ok]] = d.iloc[:, 1:].to_numpy(np.float32)[ok]
    np.save(f, a); return 1


def _unlocked():
    g = lambda *a: subprocess.run(["git", "-C", str(HERE), *a], capture_output=True, text=True).stdout; fs = ["FROZEN_SCALP.json", "scalpers.py", "data1m.py"]
    return all(f in g("ls-files").split() for f in fs) and g("status", "--porcelain", "--", *fs).strip() == ""


def load_quarter(q, coins=None):
    """dict coin -> float32 array [minutes, 7] for one quarter, plus the minute index."""
    q = pd.Timestamp(q); end = q + pd.offsets.QuarterBegin(1, startingMonth=1)
    if end - pd.Timedelta(days=1) > IS_END and not _unlocked(): raise PermissionError("SCALPING TEST SET LOCKED: commit FROZEN_SCALP.json and scalpers.py first")
    out = {}; ms = [str(m)[:7] for m in pd.date_range(q, periods=3, freq="MS")]
    for c in coins or json.load(open(HERE / "universe.json"))[str(q.date())]:
        P = []
        for m in ms:
            f = RAW / f"{c}_{m}.npy"; T = pd.Timestamp(m + "-01").days_in_month * 1440; P.append(np.load(f) if f.exists() else np.full((T, 7), np.nan, np.float32))
        a = np.concatenate(P)
        if c == 'LUNA_OLD': a[pd.date_range(q, periods=len(a), freq='min') > pd.Timestamp('2022-05-13 00:45')] = np.nan      # ticker reused for a new coin on 2022-05-31
        if np.isfinite(a[:, 3]).mean() > .2: out[c] = a
    return out, pd.date_range(q, periods=len(a), freq="min")


if __name__ == "__main__":
    RAW.mkdir(parents=True, exist_ok=True); U = universe(); json.dump(U, open(HERE / "universe.json", "w"), indent=0)
    jobs = [(c, str(m)[:7]) for q, cs in U.items() for m in pd.date_range(q, periods=3, freq="MS") for c in cs if m < pd.Timestamp("2026-12-01")]
    a, b = int(sys.argv[2]), int(sys.argv[3]); jobs = jobs[a::b]
    with ThreadPoolExecutor(8) as ex: r = list(ex.map(fetch, jobs))
    print(a, "ok", r.count(1), "404", [j for j, x in zip(jobs, r) if x == 0], "failed", r.count(-1))
