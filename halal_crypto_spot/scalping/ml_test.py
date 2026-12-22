"""SC5, frozen in FROZEN_ML.json. `--dry` rehearses on 2019-2020; without it, evaluates 2021-01-01..2026-11-30 once (needs the frozen files committed)."""
import sys, json, subprocess, pathlib; DRY = "--dry" in sys.argv; sys.argv = sys.argv[:1]; HERE = pathlib.Path(__file__).resolve().parent; sys.path.insert(0, str(HERE))
import numpy as np, pandas as pd; from ml_design import feats, HGB, STEP; from data1m import load_quarter; from scalpers import _run, stats
from concurrent.futures import ProcessPoolExecutor
END = "2020-12-31" if DRY else "2026-11-30"; QS = [str(d.date()) for d in pd.date_range("2018-04-01", "2020-10-01" if DRY else "2026-10-01", freq="QS")]; T0 = "2019-01-01" if DRY else "2021-01-01"; HZ = (60, 240)
# name: (hold, predicted-return threshold, cost per side, delay)
V = {"SC5 at 0.03%": (60, .0009, .0003, 0), "same trades at 0.06%": (60, .0009, .0006, 0), "same trades at 0.20%": (60, .0009, .002, 0), "entry +1 min, 0.03%": (60, .0009, .0003, 1), "threshold for 0.06%": (60, .0018, .0006, 0), "threshold for 0.12%": (60, .0036, .0012, 0), "threshold for 0.20%": (60, .006, .002, 0),
     "h60 m1.0 0.03%": (60, .0006, .0003, 0), "h60 m2.5 0.03%": (60, .0015, .0003, 0), "h240 m1.0 0.03%": (240, .0006, .0003, 0), "h240 m1.5 0.03%": (240, .0009, .0003, 0), "h240 m2.5 0.03%": (240, .0015, .0003, 0), "h240 m2.5 0.20%": (240, .01, .002, 0)}


def build(q):
    X, ix = load_quarter(q); A = {}
    for c in X:
        f, o = feats(X[c], X["BTC"]); i = np.arange(STEP - 1, len(o), STEP); Y = np.full((len(i), len(HZ)), np.nan, np.float32)
        for j, hz in enumerate(HZ): k = i + 1 + hz; g = k < len(o); Y[g, j] = o[k[g]] / o[i[g] + 1] - 1
        f = f[i]; f[~np.isfinite(f)] = np.nan; A[c] = (i, f, Y)
    return A


if __name__ == "__main__":
    if not DRY:
        fr = ["FROZEN_ML.json", "ml_test.py", "ml_design.py", "data1m.py", "scalpers.py"]; g = lambda *a: subprocess.run(["git", *a], cwd=HERE, capture_output=True, text=True).stdout
        assert len(g("ls-files", *fr).split()) == len(fr) and not g("status", "--porcelain", *fr).strip(), "SC5 LOCKED: commit the frozen files first"
    with ProcessPoolExecutor(4) as ex: D = dict(zip(QS, ex.map(build, QS)))
    X, ix = load_quarter("2019-04-01"); bad = {k: v.copy() for k, v in X.items()}; cut = 60000       # lookahead check: scrambling the future must not move past features
    for k in bad: bad[k][cut:] *= np.random.default_rng(1).uniform(.5, 2, bad[k][cut:].shape).astype(np.float32)
    assert np.array_equal(feats(X["ETH"], X["BTC"])[0][:cut], feats(bad["ETH"], bad["BTC"])[0][:cut], equal_nan=True)
    out = {n: ([], []) for n in V}; ic = []
    for t, q in enumerate(QS):
        if q < T0: continue
        rng = np.random.default_rng(0); A = D[q]; names = list(A); X, ix = load_quarter(q); O, H, L, C, VO = (np.stack([X[n][:, j].astype(np.float64) for n in names], 1) for j in range(5)); P = {}
        XF = np.concatenate([a[1] for p in QS[:t] for a in D[p].values()]); YF = np.concatenate([a[2] for p in QS[:t] for a in D[p].values()])
        for j, hz in enumerate(HZ):
            y = YF[:, j]; g = np.flatnonzero(np.isfinite(y)); g = rng.choice(g, min(len(g), 700000), replace=False); cap = np.quantile(np.abs(y[g]), .999)
            m = HGB(max_iter=150, learning_rate=.05, max_leaf_nodes=31, min_samples_leaf=2000, l2_regularization=10., random_state=0).fit(XF[g], np.clip(y[g], -cap, cap)); P[hz] = {c: m.predict(A[c][1]) for c in names}
            pa, ya = np.concatenate([P[hz][c] for c in names]), np.concatenate([A[c][2][:, j] for c in names]); ok = np.isfinite(ya); ic.append((q[:4], hz, pd.Series(pa[ok]).corr(pd.Series(ya[ok]), method="spearman")))
        for n, (hz, th, cost, dl) in V.items():
            S = np.zeros(O.shape, bool)
            for k, c in enumerate(names): u = A[c][0] + dl; w = u < len(S); S[u[w], k] = (P[hz][c] > th)[w]
            eq, tr = _run(S, O, H, L, C, 3, 0., 0., 0., hz, 5, cost, 0.); d = pd.Series(eq, ix).resample("1D").last(); T = pd.DataFrame(tr, columns=["t0", "t1", "coin", "gross", "why"])
            if len(T): j = T.coin.astype(int).to_numpy(); T["min_vol"] = np.nan_to_num(VO)[T.t0.astype(int), j]; T["entry"] = ix[T.t0.astype(int)]; T["coin"] = [names[i] for i in j]; out[n][1].append(T)
            out[n][0].append(d / d.shift().fillna(1.) - 1)
    W = {"all": (T0, END), "2022-26": ("2022-01-01", END), "2024-26": ("2024-01-01", END)} if not DRY else {"all": (T0, END)}; W |= {str(y): (f"{y}-01-01", f"{y}-12-31") for y in range(int(T0[:4]), int(END[:4]) + 1)}; res = {}
    for n in V:
        r = pd.concat(out[n][0])[:END]; T = pd.concat(out[n][1]); res[n] = {}
        for w, (a, b) in W.items(): x = r[a:b]; res[n][w] = stats(x, T[(T.entry >= x.index[0]) & (T.entry < x.index[-1] + pd.Timedelta(days=1))])
        print(f"{n:22s}", " | ".join(f"{w} {s['geo']:6.3f} dd{s['dd']:4.0f} {s['gross_bp']:5.1f}bp" for w, s in res[n].items()), f"| {res[n]['all']['per_day']:.1f}/day")
        if n == "SC5 at 0.03%": R0, TT = r, T[T.entry <= END]
    print("rank IC by year:", pd.DataFrame(ic, columns=["yr", "h", "ic"]).groupby(["h", "yr"]).ic.mean().unstack().round(3).to_string())
    part = 50000 / 3 / TT.min_vol.replace(0, np.nan); print("$16.7k order / entry-minute volume: median", round(part.median(), 3), "p90", round(part.quantile(.9), 2)); print("$1 becomes", round((1 + R0).prod(), 2)); print("gross P&L share by coin (top 5):", (TT.groupby("coin").gross.sum() / TT.gross.sum()).nlargest(5).round(2).to_dict())
    if not DRY:
        a, b = res["SC5 at 0.03%"], res["same trades at 0.06%"]; print("SUCCESS RULE:", "MET" if min(a[w]["geo"] for w in ("2022-26", "2024-26")) >= .3 and min(b[w]["geo"] for w in ("2022-26", "2024-26")) > 0 else "NOT MET")
        json.dump(res, open(HERE / "results" / "ml.json", "w"), indent=1, default=float); pd.DataFrame({"SC5": R0}).to_csv(HERE / "results" / "daily_SC5.csv"); TT.drop(columns=["t0", "t1"]).to_csv(HERE / "results" / "trades_SC5.csv.gz", index=False, float_format="%.5g")
