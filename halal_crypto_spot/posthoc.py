"""POST-HOC diagnostics, run after the test set was opened. Nothing here may be used to pick or tune a strategy."""
import json, numpy as np, pandas as pd
from data import load; from engine import simulate, stats; from strategies import FINAL
D = load("2026-12-20"); C = D["close"]; b = C.BTC; T0 = "2021-01-01"
WIN = {"2021-26": (T0, "2026-12-20"), "2022-26": ("2022-01-01", "2026-12-20"), "2024-26": ("2024-01-01", "2026-12-20")}
one = lambda s: pd.DataFrame({c: (s.astype(float) if c == "BTC" else 0.) for c in C.columns}, C.index)
R3 = simulate(FINAL["S3 Majors Core"](D), D, T0); out = {}
sm = (b > b.rolling(50).mean()).astype(float); lo, hi = .2, 1.
target = stats(R3)["maxDD"]
for _ in range(20):                                              # size SMA50 down until it has S3's full-period drawdown
    k = (lo + hi) / 2; dd = stats(simulate(one(sm * k), D, T0))["maxDD"]; lo, hi = (k, hi) if dd > target else (lo, k)
rows = {"S3": R3, f"SMA50 sized {k:.2f} (same max DD)": simulate(one(sm * k), D, T0), "SMA50 full size": simulate(one(sm), D, T0)}
for n, R in rows.items():
    s = {w: stats(R, *v) for w, v in WIN.items()}; out[n] = {w: {m: round(float(x[m]), 3) for m in ("daily_geo", "CAGR", "maxDD", "sharpe", "calmar", "expo")} for w, x in s.items()}; print(n, out[n])
r = {n: R.eq.pct_change().dropna() for n, R in rows.items()}; print("corr S3 vs SMA50", round(r["S3"].corr(r["SMA50 full size"]), 2))
# best and worst rolling 365-day results, share of rolling years reaching 0.30%/day
for n, f in FINAL.items():
    e = simulate(f(D), D, T0).eq; y = (e / e.shift(365)).dropna() ** (1 / 365) - 1; print(n, "rolling-1y geo%/d min/med/max", (100 * y.quantile([0, .5, 1])).round(3).tolist(), "share>=0.30%", round((y >= .003).mean(), 3))
    d = e.pct_change().dropna(); top = d.nlargest(20).index; print("   without 20 best days geo%/d", round(100 * (np.expm1(np.log1p(d.drop(top)).sum() / len(d))), 3))
json.dump(out, open("results/oos/posthoc.json", "w"), indent=1)
