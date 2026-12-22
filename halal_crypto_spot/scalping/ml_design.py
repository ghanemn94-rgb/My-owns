"""Can ANY pattern in these 1-minute bars pay 0.30%/day? Gradient-boosted trees, walk-forward INSIDE the design years; never loads 2021+.
Each quarter of 2019-2020 is predicted by a model trained only on earlier quarters. Buy when predicted return > m x round-trip cost. Optional argument: minutes of extra entry delay (robustness, run after the gate failed).
GATE (set before running): open 2021+ only if one horizon/threshold nets >= 0.30%/day at 0.06%/side in BOTH 2019 and 2020."""
import sys, pathlib, numpy as np, pandas as pd; sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from data1m import load_quarter; from scalpers import _run; from sklearn.ensemble import HistGradientBoostingRegressor as HGB
QS = [str(d.date()) for d in pd.date_range("2018-04-01", "2020-10-01", freq="QS")]; assert max(QS) < "2021"
DELAY = int(sys.argv[1]) if len(sys.argv) > 1 else 0
HZ, STEP, COST = (60, 240, 1440), 5, {"0.20%": .002, "0.12%": .0012, "0.06%": .0006, "0.03%": .0003}


def feats(x, btc):
    o, h, l, c, v, n, tb = (pd.Series(x[:, j].astype(float)) for j in range(7)); c = c.ffill(limit=5); lc = np.log(c); r = lc.diff(); b = np.log(pd.Series(btc[:, 3].astype(float)).ffill(limit=5)); v = v.fillna(0); tb = tb.fillna(0); n = n.fillna(0)
    s60, s1d = r.rolling(60, min_periods=30).std(), r.rolling(1440, min_periods=600).std(); v1d = v.rolling(1440, min_periods=600).mean(); F = {}
    for k in (1, 5, 15, 60, 240, 1440): F[f"r{k}"] = lc.diff(k); F[f"b{k}"] = b.diff(k)
    for k in (5, 15, 60): F[f"z{k}"] = lc.diff(k) / (s1d * k**.5); F[f"v{k}"] = v.rolling(k).mean() / v1d; F[f"t{k}"] = tb.rolling(k).sum() / v.rolling(k).sum().replace(0, np.nan)
    F["n"] = n.rolling(5).mean() / n.rolling(1440, min_periods=600).mean(); F["s60"] = s60; F["s1d"] = s1d; F["sr"] = s60 / s1d; F["hi"] = c / h.rolling(1440, min_periods=600).max() - 1; F["lo"] = c / l.rolling(1440, min_periods=600).min() - 1
    F["lv"] = np.log(v1d.replace(0, np.nan)); F["hr"] = pd.Series(np.arange(len(c)) // 60 % 24, dtype=float); return pd.DataFrame(F).to_numpy(np.float32), o.to_numpy()


if __name__ == "__main__":
    D = {}
    for q in QS:
        X, ix = load_quarter(q); A = {}
        for c in X:
            f, o = feats(X[c], X["BTC"]); i = np.arange(STEP - 1, len(o), STEP); Y = np.full((len(i), 3), np.nan, np.float32)
            for j, hz in enumerate(HZ): k = i + 1 + hz; g = k < len(o); Y[g, j] = o[k[g]] / o[i[g] + 1] - 1
            f = f[i]; f[~np.isfinite(f)] = np.nan; A[c] = (i, f, Y)
        D[q] = (X, ix, A)
    res = []; ic = []; rng = np.random.default_rng(0)
    for t in range(3, len(QS)):
        q = QS[t]; X, ix, A = D[q]; names = list(A); O, H, L, C = (np.stack([X[n][:, j].astype(np.float64) for n in names], 1) for j in range(4)); tr = [D[p][2][c] for p in QS[:t] for c in D[p][2]]; XF = np.concatenate([a[1] for a in tr]); YF = np.concatenate([a[2] for a in tr])
        for j, hz in enumerate(HZ):
            y = YF[:, j]; g = np.flatnonzero(np.isfinite(y)); g = rng.choice(g, min(len(g), 700000), replace=False); cap = np.nanquantile(np.abs(y[g]), .999)
            m = HGB(max_iter=150, learning_rate=.05, max_leaf_nodes=31, min_samples_leaf=2000, l2_regularization=10., random_state=0).fit(XF[g], np.clip(y[g], -cap, cap)); P = {c: m.predict(A[c][1]) for c in names}
            pa, ya = np.concatenate([P[c] for c in names]), np.concatenate([A[c][2][:, j] for c in names]); ok = np.isfinite(ya); top = pa >= np.quantile(pa[ok], .999); ic.append((q[:4], hz, pd.Series(pa[ok]).corr(pd.Series(ya[ok]), method="spearman"), 1e4 * ya[ok & top].mean()))
            for cn, cost in COST.items():
                for mult in (1., 1.5, 2.5):
                    S = np.zeros(O.shape, bool)
                    for k, c in enumerate(names): u = A[c][0] + DELAY; w = u < len(S); S[u[w], k] = (P[c] > mult * 2 * cost)[w]
                    eq, T = _run(S, O, H, L, C, 3, 0., 0., 0., hz, 5, cost, 0.); e = eq[1439::1440]; res.append((q[:4], hz, cn, mult, np.log(np.maximum(e[-1], 1e-9)), len(e), len(T), sum(x[3] for x in T)))
    R = pd.DataFrame(res, columns="yr hold cost mult lg days n g".split()); K = ["hold", "cost", "mult"]; f = lambda d: 100 * (np.exp(d.lg.sum() / d.days.sum()) - 1)
    Z = pd.DataFrame({"2019-20": R.groupby(K).apply(f), "2019": R[R.yr == "2019"].groupby(K).apply(f), "2020": R[R.yr == "2020"].groupby(K).apply(f), "trades/day": R.groupby(K).n.sum() / R.groupby(K).days.sum(), "gross_bp": 1e4 * R.groupby(K).g.sum() / R.groupby(K).n.sum().replace(0, np.nan)}).round(3); Z.to_csv(pathlib.Path(__file__).parent / f"ml_design_delay{DELAY}.csv")
    print(Z.reset_index().to_string(index=False)); print("\nrank correlation of prediction with outcome, and mean gross return (bp) of the top 0.1% of predictions"); print(pd.DataFrame(ic, columns="yr hold ic top_bp".split()).groupby(["hold", "yr"]).mean().round(3).to_string())
    G = Z.xs("0.06%", level="cost"); G = G[(G["2019"] >= .3) & (G["2020"] >= .3)]; print("\nGATE:", "PASSED " + str(list(G.index)) if len(G) else "NOT PASSED: 2021+ stays closed for this model")
