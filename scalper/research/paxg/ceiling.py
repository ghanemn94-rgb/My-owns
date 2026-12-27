"""Can PAXG alone give .3 % a day? Real Binance prices, long or cash, 9 bp a side. Upper limits, not strategies."""
import numpy as np, polars as pl
O = "/tmp/claude-0/s/079399616019/scratchpad/gold_all/"; C = 9e-4
p = pl.read_parquet(O + "paxg1m.parquet").filter(pl.col("n") > 0).sort("t"); T, X, L = (p[k].to_numpy() for k in ("t", "c", "l"))
def bars(h, a, b):
    g = np.arange(int(np.datetime64(a, "ms").astype(int)), int(np.datetime64(b, "ms").astype(int)) + 1, h * 3600000); i = np.searchsorted(T, g) - 1
    q = (i >= 0) & (g <= T[-1] + 60000); return np.log(X[i[q]])
def best(r):
    """perfect foresight: best long-or-cash path after costs (log)"""
    c, l = 0., -1e9; k = np.log(1 - C)
    for x in r: c, l = max(c, l + k), max(l, c + k); l += x
    return max(c, l + k)
def hit(r, days, n=60, rng=np.random.default_rng(1)):
    """share of right calls needed for .3 %/day when every block is traded on the forecast"""
    U = rng.random((n, len(r))); up = r > 0; s = np.expm1(r)
    def f(a): w = np.where(U < a, up, ~up).astype(float); return ((w * s).sum(1) - C * np.abs(np.diff(w, axis=1, prepend=0)).sum(1)).mean() / days * 100
    if f(1.) < .3: return None
    lo, hi = .5, 1.
    for _ in range(14): m = (lo + hi) / 2; lo, hi = (m, hi) if f(m) < .3 else (lo, m)
    return hi
print("year | perfect foresight %/day: 1 h, 4 h, 1 day | hit rate needed for .3 %/day: 1 h, 4 h, 1 day | days PAXG rose .3 % or more")
for y in list(range(2021, 2027)) + ["all"]:
    a, b = ("2020-09-01", "2026-12-27") if y == "all" else (f"{y}-01-01", f"{y+1}-01-01" if y < 2026 else "2026-12-27"); o = []
    for h in (1, 4, 24): r = np.diff(bars(h, a, b)); d = len(r) * h / 24; o.append((100 * best(r) / d, hit(r, d)))
    print(y, "|", *[f"{x[0]:.2f}" for x in o], "|", *["impossible" if x[1] is None else f"{100*x[1]:.0f} %" for x in o], f"| {100*(np.expm1(r) >= .003).mean():.0f} %")
lp = bars(24, "2020-09-01", "2026-12-27"); r = np.expm1(np.diff(lp)); print(f"\nholding with borrowed money, reset daily, borrowing FREE (too kind). mean {100*r.mean():.4f} %/day, sd {100*r.std():.2f}")
for k in (1, 2, 3, 4, 5, 7, 10):
    x = 1 + k * r; e = np.cumprod(np.maximum(x, 0)); g = 100 * (e[-1] ** (1 / len(r)) - 1) if e[-1] > 0 else -100; print(f"{k:2d}x simple mean {100*k*r.mean():+.3f} | real growth {g:+.3f} %/day | deepest fall {100*(e/np.maximum.accumulate(e)-1).min():.0f} % | worst day {100*k*r.min():.0f} %")
g = [np.log(np.maximum(1 + k * r, 1e-9)).mean() for k in np.arange(0, 12, .1)]; print(f"best growth at any borrowing: {100*max(g):.3f} %/day at {np.arange(0,12,.1)[int(np.argmax(g))]:.1f}x (known only afterwards)")
