"""One run of the frozen all-weather system on the locked years. --dry = the same code on the design years."""
import sys, json, importlib, time, numpy as np, pandas as pd, lib
DRY = "--dry" in sys.argv; PART = "design" if DRY else "full"; FF = lib.HERE / "FROZEN_ALLWEATHER.json"; F = json.load(open(FF)) if FF.exists() else {"primary": "allweather", "systems": ["allweather", "table", "learner", "free"]}
WIN = {"2014-20": ("2014", "2020"), "2018-20": ("2018", "2020")} if DRY else {"2021-26": ("2021", "2026"), "2022-26": ("2022", "2026"), "2024-26": ("2024", "2026"), "2026": ("2026", "2026")}
KEY = "2018-20" if DRY else "2022-26"; A, B = WIN[list(WIN)[0]]


def ci(r, n=2000, block=20):                                       # stationary block bootstrap: 95% range of the net daily rate, chance of >= 0.30%
    rng = np.random.default_rng(0); v = np.log1p(r.to_numpy()); T = len(v); m = np.empty(n)
    for k in range(n): s = rng.random(T) < 1 / block; s[0] = True; st = rng.integers(0, T, T); i = np.maximum.accumulate(np.where(s, np.arange(T), 0)); m[k] = v[(st[i] + np.arange(T) - i) % T].mean()
    return [round(float(100 * np.expm1(q)), 3) for q in np.quantile(m, [.025, .975])] + [round(float((m >= np.log(1.003)).mean()), 3)]


def row(r): return {w: dict(net=round(float(lib.geo(r[a:b])), 4), dd=round(float(lib.dd(r[a:b])), 1), sharpe=round(lib.sharpe(r[a:b]), 2), end_50k=round(50000 * float((1 + r[a:b]).prod()))) for w, (a, b) in WIN.items()}
def years(r): r = r[A:B]; return {int(y): round(float(lib.geo(v)), 3) for y, v in r.groupby(r.index.year)}


if __name__ == "__main__":
    p = F["primary"]; assert p in F["systems"]; t0 = time.time(); D = lib.Data(PART); P = lib.phase5(D); X = lib.plays(D); print("plays", X.shape, round(time.time() - t0), "s"); out, daily, W = {}, {}, {}
    if not DRY:                                                     # phases and plays of the design years must be the same as when the future did not exist
        D0 = lib.Data(); X0 = lib.plays(D0); gap = (X.loc[X0.index].fillna(-9) - X0.fillna(-9)).abs().max(); print("design years unchanged by later data:", bool((gap < 1e-6).all()) and bool((P.loc[X0.index] == lib.phase5(D0)).all()), gap[gap >= 1e-6].to_dict())
    for n in F["systems"]: t = time.time(); W[n] = importlib.import_module("commanders." + n).weights(D); print(n, round(time.time() - t), "s")
    W["Hold in the three up phases, else cash"] = P.isin(("hot_up", "calm_up", "recovery")).astype(float)
    for n, w in W.items():
        r = lib.run(w, D); to, tr, ex = lib.run.turnover.copy(), lib.run.trades.copy(), lib.run.exposure.copy(); daily[n] = r; k = slice(*WIN[KEY])
        out[n] = {"base": row(r), "2x cost": row(lib.run(w, D, .004)), "5 minutes late": row(lib.run(w.shift(1).fillna(0.), D)), "4h late": row(lib.run(w.shift(48).fillna(0.), D)), "worst price of the next bar": row(lib.run_worst(w, D)), "years": years(r), "fee ladder " + KEY: lib.ladder(w, D, *WIN[KEY]), f"{KEY} range": ci(r[k]), "turnover": round(float(to[k].mean()), 3), "changes a day": round(float(tr[k].mean()), 2), "exposure": round(float(ex[k].mean()), 3), "by phase": lib.by_phase(w, D, P, lib.BRIEF, *WIN[KEY]).to_dict("index")}
    for n, r in (("Hold BTC", lib.hold(D)), ("BTC > SMA50", lib.sma50(D)), ("BTC > SMA50 at 0.20%", lib.run(lib.sma50_w(D), D))): daily[n] = r; out[n] = {"base": row(r), "years": years(r), f"{KEY} range": ci(r[slice(*WIN[KEY])])}
    out["plays"] = {c: {**{w: v["net"] for w, v in row(lib.run(X[c], D)).items()}, "at 0.05%": round(float(lib.geo(lib.run(X[c], D, .0005)[slice(*WIN[KEY])])), 4)} for c in X}
    for n, v in out.items():
        print("\n==", n)
        for k, x in v.items():
            if k == "by phase": print("   by phase\n" + pd.DataFrame(x).T.round(3).to_string())
            else: print("  ", k, " | ".join(f"{w}: {s['net']:.3f}% dd{s['dd']:.0f} sh{s['sharpe']} ${s['end_50k']:,}" for w, s in x.items()) if isinstance(x, dict) and "net" in str(x) else x)
    if not DRY:
        g = out[p]["base"]; print("\nTARGET 0.30%/day in 2022-26 and 2024-26:", p, "MET" if min(g["2022-26"]["net"], g["2024-26"]["net"]) >= .3 else "NOT MET", g["2022-26"]["net"], g["2024-26"]["net"]); h = out["BTC > SMA50"]["base"]; print("BEATS BTC > SMA50 in 2022-26:", g["2022-26"]["net"] > h["2022-26"]["net"], "| smaller fall:", g["2022-26"]["dd"] > h["2022-26"]["dd"]); h = out["free"]["base"]; print("BEATS the same plays without phases in 2022-26:", g["2022-26"]["net"] > h["2022-26"]["net"], "| smaller fall:", g["2022-26"]["dd"] > h["2022-26"]["dd"])
        R = lib.HERE / "results"; R.mkdir(exist_ok=True); json.dump(out, open(R / "exam.json", "w"), indent=1, default=float); pd.DataFrame(daily).to_csv(R / "daily.csv", float_format="%.6f"); pd.DataFrame(W).to_parquet(lib.RAW / "_locked" / "aw_weights.parquet"); X.to_parquet(lib.RAW / "_locked" / "aw_plays.parquet"); P.rename("phase").to_frame().to_parquet(lib.RAW / "_locked" / "aw_phases.parquet")
