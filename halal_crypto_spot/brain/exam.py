"""One run of the frozen system on the locked years. The brain keeps learning as it moves through 2021-2026, using only what was known at each step. --dry = same code on the design years."""
import sys, json, importlib, time, numpy as np, pandas as pd, lib
DRY = "--dry" in sys.argv; PART = "design" if DRY else "full"; F = json.load(open(lib.HERE / "FROZEN_BRAIN.json")) if (lib.HERE / "FROZEN_BRAIN.json").exists() else {"brains": ["council", "online", "meta", "regime"]}
WIN = {"2014-20": ("2014", "2020"), "2018-20": ("2018", "2020")} if DRY else {"2021-26": ("2021", "2026"), "2022-26": ("2022", "2026"), "2024-26": ("2024", "2026"), "2026": ("2026", "2026")}
KEY = "2018-20" if DRY else "2022-26"


def ci(r, n=2000, block=20):                                       # stationary block bootstrap: 95% range of the net daily rate, chance of >= 0.30%
    rng = np.random.default_rng(0); v = np.log1p(r.to_numpy()); T = len(v); m = np.empty(n)
    for k in range(n): s = rng.random(T) < 1 / block; s[0] = True; st = rng.integers(0, T, T); i = np.maximum.accumulate(np.where(s, np.arange(T), 0)); m[k] = v[(st[i] + np.arange(T) - i) % T].mean()
    return [round(float(100 * np.expm1(q)), 3) for q in np.quantile(m, [.025, .975])] + [round(float((m >= np.log(1.003)).mean()), 3)]


def row(r): return {w: dict(net=round(float(lib.geo(r[a:b])), 4), dd=round(float(lib.dd(r[a:b])), 1), sharpe=round(lib.sharpe(r[a:b]), 2), end_50k=round(50000 * float((1 + r[a:b]).prod()))) for w, (a, b) in WIN.items()}


if __name__ == "__main__":
    t0 = time.time(); D = lib.Data(PART); E = lib.all_experts(D); print("experts", E.shape, round(time.time() - t0), "s"); out = {}; daily = {}; W = {}; ew = E.mean(axis=1).fillna(0.)
    if not DRY:                                                     # the design years must come out the same as when the future did not exist (the very last bar is left out: the design files stop one second before its close)
        E0 = lib.all_experts(lib.Data("design")).iloc[:-1]; gap = (E.loc[E0.index].fillna(-9) - E0.fillna(-9)).abs(); print("design years unchanged by later data:", bool((gap.max() < 1e-6).all()), gap.max()[gap.max() >= 1e-6].round(3).to_dict())
    day = pd.Series(np.where(ew.index.hour == 20, ew, np.nan), ew.index).ffill().fillna(0.); W["Plain average of experts"] = (((day / .1).round() * .1), lib.DAILY)
    W["Simple: all in when the average is above 0.3"] = ((day > .3).astype(float), lib.DAILY); W["Simple: equal trust, same sizing as online"] = (importlib.import_module("brains.online").weights(D, E.copy(), eta=0.), lib.DAILY)      # fair rivals: is the learning worth anything?
    for n in F["brains"]: m = importlib.import_module("brains." + n); t = time.time(); W[n] = (m.weights(D, E.copy()), lib.DAILY if m.DECIDE == "1D" else lib.BRIEF); print(n, round(time.time() - t), "s")
    for n, (w, c) in W.items():
        r = lib.run(w, D, c); to, ex = lib.run.turnover.copy(), lib.run.exposure.copy(); daily[n] = r; out[n] = {"base": row(r), "2x cost": row(lib.run(w, D, .0030 if c == lib.DAILY else .0040)), "zero cost": row(lib.run(w, D, 0.)), "4h late": row(lib.run(w.shift(1), D, lib.BRIEF)), "years": {int(y): round(float(lib.geo(v)), 3) for y, v in r[WIN[list(WIN)[0]][0]:].groupby(r[WIN[list(WIN)[0]][0]:].index.year)}, "turnover": round(float(to[slice(*WIN[KEY])].mean()), 3), "exposure": round(float(ex[slice(*WIN[KEY])].mean()), 3), f"{KEY} range": ci(r[slice(*WIN[KEY])])}
    for n, r in (("Hold BTC", lib.hold(D)), ("BTC > SMA50", lib.sma50(D))): daily[n] = r; out[n] = {"base": row(r), "years": {int(y): round(float(lib.geo(v)), 3) for y, v in r[WIN[list(WIN)[0]][0]:].groupby(r[WIN[list(WIN)[0]][0]:].index.year)}, f"{KEY} range": ci(r[slice(*WIN[KEY])])}
    ex = {c: {w: v["net"] for w, v in row(lib.run(E[c], D, lib.BRIEF)).items()} for c in E}; out["experts at 0.20%"] = ex
    for n, v in out.items():
        print("\n==", n)
        for k, x in v.items(): print("  ", k, " | ".join(f"{w}: {s['net']:.3f}% dd{s['dd']:.0f} sh{s['sharpe']}" for w, s in x.items()) if isinstance(x, dict) and "net" in str(x) else x)
    if not DRY:
        p = F["primary"]; g = out[p]["base"]; print("\nTARGET 0.30%/day in 2022-26 and 2024-26:", p, "MET" if min(g["2022-26"]["net"], g["2024-26"]["net"]) >= .3 else "NOT MET", g["2022-26"]["net"], g["2024-26"]["net"])
        R = lib.HERE / "results"; R.mkdir(exist_ok=True); json.dump(out, open(R / "exam.json", "w"), indent=1, default=float); pd.DataFrame(daily).to_csv(R / "daily.csv", float_format="%.6f"); pd.DataFrame({n: w for n, (w, c) in W.items()}).to_parquet(lib.RAW / "exam_weights.parquet"); E.to_parquet(lib.RAW / "exam_experts.parquet")
