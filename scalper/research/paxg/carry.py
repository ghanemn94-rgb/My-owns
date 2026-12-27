"""PAXG against PAXG: own the coin, sell the PAXGUSDT perpetual, collect funding. Real funding files of data.binance.vision."""
import glob, io, zipfile, numpy as np, polars as pl
S = "/tmp/claude-0/s/079399616019/scratchpad/"; f = []
for z in sorted(glob.glob(S + "work/g3/fund/*.zip")): k = zipfile.ZipFile(z); f.append(pl.read_csv(io.BytesIO(k.read(k.namelist()[0]))).select(pl.col("calc_time").cast(pl.Int64), pl.col("last_funding_rate").cast(pl.Float64)))
F = pl.concat(f).unique("calc_time").sort("calc_time"); T, R = F["calc_time"].to_numpy(), F["last_funding_rate"].to_numpy(); d = (T[-1] - T[0]) / 864e5
print(str(np.datetime64(int(T[0]), "ms"))[:10], str(np.datetime64(int(T[-1]), "ms"))[:10], len(R), "payments, negative", round((R < 0).mean(), 2), "| sum %", round(100 * R.sum(), 2))
print("always on, 1 USD coin per 1 USD short, %/day on the short's size:", round(100 * R.sum() / d, 4), "| on the whole account with one quarter kept as margin:", round(75 * R.sum() / d, 4), "%/day =", round(75 * R.sum() / d * 365.25, 1), "%/yr before fees")
m = (T.astype("datetime64[ms]")).astype("datetime64[M]"); print("month %", {str(u): round(100 * R[m == u].sum(), 2) for u in np.unique(m)})
best = max((100 * R[m == u].sum() / 30.4, str(u)) for u in np.unique(m)); print("best month, %/day:", round(best[0], 3), best[1])
C = 2 * (9 + 5) / 1e4   # coin 9 bp and contract 5 bp, in and out
for n in (3, 9, 30):
    for th in (0., 5e-5, 1e-4):
        on, s, k = 0, 0., 0
        for i in range(n, len(R)):
            w = 1 if R[i - n:i].mean() > th else 0; s += w * R[i] - (C / 2) * abs(w - on); k += w != on; on = w
        print(f"only when the mean of the last {n} payments is above {1e4*th:.1f} bp: {75*s/d:+.4f} %/day, {k} switches")
print("perfect foresight, no fees:", round(75 * R[R > 0].sum() / d, 4), "%/day")
