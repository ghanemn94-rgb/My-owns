"""One run of the frozen Bitcoin candidates on the locked samples. --dry runs the same code on the design sample."""
import sys, json, importlib, numpy as np, pandas as pd, lib; from concurrent.futures import ProcessPoolExecutor
DRY = "--dry" in sys.argv; F = json.load(open(lib.HERE / "FROZEN_BTC.json")); PARTS = ["design"] if DRY else ["old", "new", "dec"]
WIN = {"design": {"2017-20": ("2017", "2020")}, "old": {"2012-17": ("2012", "2017"), "2014-17": ("2014", "2017")}, "new": {"2021-26": ("2021", "2026"), "2022-26": ("2022", "2026"), "2024-26": ("2024", "2026")}, "dec": {"Dec 2026": ("2026", "2026")}}


def cell(a):
    name, part = a; get = lambda f: lib.bars(f, part)
    if name == "Hold BTC": x = {"base": lib.hold_btc(part)}
    elif name == "BTC > SMA50": x = {"base": lib.sma50(part)}
    else:
        m = importlib.import_module("cands." + name)
        if m.KIND == "weights":
            w = m.position(get); q = (w > .5).astype(float); x = {"base": lib.run(w, m.FREQ, part, m.COST), "2x cost": lib.run(w, m.FREQ, part, 2 * m.COST), "0.10%": lib.run(w, m.FREQ, part, .001), "zero cost": lib.run(w, m.FREQ, part, 0.), "one bar late": lib.run(w.shift(1), m.FREQ, part, m.COST)}
        else:
            o = m.orders(get); sh = {k: (v.shift(1) if isinstance(v, pd.Series) else v) for k, v in o.items()}; x = {"base": lib.run_limit(**o, part=part), "2x cost": lib.run_limit(**o, part=part, cm=.004, ct=.004), "0.10%": lib.run_limit(**o, part=part, cm=.001, ct=.001), "zero cost": lib.run_limit(**o, part=part, cm=0., ct=0.), "one bar late": lib.run_limit(**sh, part=part), "harder fills": lib.run_limit(**o, part=part, thru=.001)}
    return name, part, x


def ci(r, n=2000, block=20):                                       # stationary block bootstrap of the daily log mean, 95%
    rng = np.random.default_rng(0); v = np.log1p(r.to_numpy()); T = len(v); m = np.empty(n)
    for k in range(n): s = rng.random(T) < 1 / block; s[0] = True; st = rng.integers(0, T, T); i = np.maximum.accumulate(np.where(s, np.arange(T), 0)); m[k] = v[(st[i] + np.arange(T) - i) % T].mean()
    return [round(100 * np.expm1(q), 3) for q in np.quantile(m, [.025, .975])] + [round(float((m >= np.log(1.003)).mean()), 3)]


if __name__ == "__main__":
    names = F["candidates"] + ["BTC > SMA50", "Hold BTC"]
    with ProcessPoolExecutor(3) as ex: R = list(ex.map(cell, [(n, p) for p in PARTS for n in names]))
    out = {}; daily = {}
    for n, p, x in R:
        for w, (a, b) in WIN[p].items():
            for k, r in x.items():
                r = r[a:b]; out.setdefault(n, {}).setdefault(w, {})[k] = dict(net=round(lib.geo(r), 4), dd=round(lib.dd(r), 1), sharpe=round(lib.sharpe(r), 2), end_50k=round(50000 * float((1 + r).prod())))
        b = x["base"]; daily[(n, p)] = b; out[n][f"{p} years"] = {int(y): round(lib.geo(v), 3) for y, v in b.groupby(b.index.year)}; out[n][f"{p} info"] = {k: round(float(v), 3) for k, v in b.attrs.items()}
        w0 = "2022-26" if p == "new" else list(WIN[p])[0]; a, z = WIN[p][w0]; out[n][f"{w0} 95% range and chance of >=0.30"] = ci(b[a:z]) if p != "dec" else None
    for n in names:
        print("\n==", n)
        for k, v in out[n].items(): print("  ", k, v if not isinstance(v, dict) or "base" not in v else " | ".join(f"{q}: {s['net']:.3f}% dd{s['dd']:.0f} sh{s['sharpe']}" for q, s in v.items()))
    if not DRY:
        for n in F["candidates"]: g = {w: out[n][w]["base"]["net"] for w in ("2012-17", "2022-26", "2024-26")}; print("TARGET 0.30%/day in 2022-26 and 2024-26:", n, "MET" if min(g["2022-26"], g["2024-26"]) >= .3 else "NOT MET", g)
        (lib.HERE / "results").mkdir(exist_ok=True); json.dump(out, open(lib.HERE / "results" / "exam.json", "w"), indent=1, default=float); pd.DataFrame({f"{n} [{p}]": r for (n, p), r in daily.items()}).to_csv(lib.HERE / "results" / "daily.csv", float_format="%.6f")
