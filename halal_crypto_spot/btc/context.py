"""After the exam: (1) recompute the daily rules from another price file, (2) how often a month averages 0.30% a day anyway, (3) how accurate a daily or 4h forecast must be. No tuning."""
import json, numpy as np, pandas as pd, lib, importlib
P = pd.read_parquet(lib.ROOT / "data" / "panel_1d.parquet"); g = pd.DataFrame({k: P[f"BTC|{k}"] if f"BTC|{k}" in P else P[("BTC", k)] for k in ("open", "high", "low", "close")}).dropna(); g.columns = list("ohlc"); out = {}


def simple(w, a, b, cost=.0015):                                   # plain pandas engine, all-in or cash
    h = w.shift(1).fillna(0.); o, c = g.o, g.c; prev = h.shift(1).fillna(0.); r = np.where((h == 1) & (prev == 1), c / c.shift(), np.where((h == 1), c / o / (1 + cost), np.where(prev == 1, o / c.shift() * (1 - cost), 1.))) - 1
    return pd.Series(r, g.index)[a:b].dropna()


W = {n: importlib.import_module("cands." + n).position(lambda f: g) for n in ("trend", "intraday")}; W["BTC > SMA50"] = (g.c > g.c.rolling(50).mean()).astype(float)
for n, w in W.items(): out[f"recheck {n}"] = {y: round(lib.geo(simple(w, a, "2026-11-30")), 4) for y, a in (("2021-26", "2021"), ("2022-26", "2022"), ("2024-26", "2024"))}
D = pd.read_csv(lib.HERE / "results" / "daily.csv", index_col=0, parse_dates=True)
for n in ("trend", "BTC > SMA50", "Hold BTC"):
    r = D[f"{n} [new]"].dropna()["2022":]; m = np.expm1(np.log1p(r).rolling(30).mean().dropna()); t = np.expm1(np.log1p(r).rolling(365).mean().dropna())
    out[f"windows {n}"] = {"share of 30-day windows averaging >=0.30%/day": round(float((m >= .003).mean()), 3), "share of 365-day windows": round(float((t >= .003).mean()), 3), "best 365-day window %/day": round(100 * float(t.max()), 3)}
r = D["Hold BTC [new]"].dropna()["2022":]; out["share of days BTC rose >=0.30%"] = round(float((r >= .003).mean()), 3)
rng = np.random.default_rng(0)
for f, cost in (("1D", .0015), ("4h", .0020), ("1h", .0020)):
    b = lib.bars(f, "new")["2022":]; o = b["o"].to_numpy(); x = o[1:] / o[:-1] - 1; days = len(x) / (pd.Timedelta("1D") / pd.Timedelta(f)); best = None
    for p in np.arange(.50, .901, .005):
        v = []
        for _ in range(20): s = np.where(rng.random(len(x)) < p, x > 0, x <= 0); ch = np.abs(np.diff(s.astype(int), prepend=0)); v.append((np.log1p(np.where(s, x, 0.)) + ch * np.log1p(-cost)).sum() / days)
        if np.expm1(np.mean(v)) >= .003: best = round(float(p), 3); break
    out[f"forecast accuracy needed, every {f} bar, 2022-26"] = best
json.dump(out, open(lib.HERE / "results" / "context.json", "w"), indent=1)
for k, v in out.items(): print(k, v)
