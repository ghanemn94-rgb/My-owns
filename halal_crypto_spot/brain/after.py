"""Explains the exam result. Nothing here changes the system; everything marked HINDSIGHT uses the future on purpose, to show the ceiling."""
import json, numpy as np, pandas as pd, lib
from scipy.optimize import minimize
D = lib.Data("full"); W = pd.read_parquet(lib.RAW / "exam_weights.parquet"); E = pd.read_parquet(lib.RAW / "exam_experts.parquet"); out = {}
# 1 second engine, straight from the minute archive: value the account bar by bar with plain arithmetic, no shared code
A = np.concatenate([np.load(lib.RAW.parent / "m1" / f"BTC_{str(m)[:7]}.npy")[:, :5].astype(float) for m in pd.date_range("2020-12-01", "2026-12-01", freq="MS")]); n0 = len(A) // 240 * 240; op = A[:, 0]; cl = pd.Series(A[:, 3]).ffill().to_numpy(); op = np.where(np.isnan(op), np.r_[cl[0], cl[:-1]], op)
o4 = pd.Series(op[:n0:240], pd.date_range("2020-12-01", periods=n0 // 240, freq="4h")); w = W["council"].reindex(o4.index); v = 1.; held = 0.; X = []
for i in range(1, len(o4)):                                            # value at open i, then move to the weight decided at the close just before
    x = o4.iloc[i] / o4.iloc[i - 1]; v0 = v; v = v * (1 - held + held * x); now = held * x / (1 - held + held * x); t = w.iloc[i - 1]
    if i > 1 and abs(t - w.iloc[i - 2]) > 1e-9 or i == 1: v *= 1 - lib.BRIEF * abs(t - now); held = t
    else: held = now
    X.append(v)
X = pd.Series(X, o4.index[1:]); a = lambda s, e: 100 * ((X[:e].iloc[-1] / X[:s].iloc[-1]) ** (1 / ((X[:e].index[-1] - X[:s].index[-1]).total_seconds() / 86400)) - 1); out["second engine, council"] = {"2022-26": round(a("2021-12-31", "2026-12-23"), 4), "2024-26": round(a("2023-12-31", "2026-12-23"), 4)}
# 2 ceiling: what could any allocator have made from these experts
R = pd.DataFrame({c: lib.run(E[c], D, lib.BRIEF) for c in E})["2022":"2026"]; g = lambda r: round(float(lib.geo(r)), 3); out["HINDSIGHT best single expert, held 2022-26"] = {R.apply(lib.geo).idxmax(): g(R[R.apply(lib.geo).idxmax()])}
M = R.to_numpy(); z = minimize(lambda q: -np.log1p(M @ q).mean() * 1e3, np.full(M.shape[1], .02), bounds=[(0, 1)] * M.shape[1], constraints={"type": "ineq", "fun": lambda q: 1 - q.sum()}, method="SLSQP"); out["HINDSIGHT best fixed mix"] = round(float(lib.geo(pd.Series(M @ z.x))), 3)
for f, n in (("YS", "year"), ("QS", "quarter"), ("MS", "month")): out[f"HINDSIGHT best expert picked again every {n}"] = g(pd.concat([x[x.apply(lib.geo).idxmax()].clip(lower=-1) if x.apply(lib.geo).max() > 0 else x.iloc[:, 0] * 0 for _, x in R.groupby(pd.Grouper(freq=f))]))
# 3 did the experts keep their rank, and how much did the edge shrink
R0 = pd.DataFrame({c: lib.run(E[c], D, lib.BRIEF) for c in E}); a1, a2, a3 = (R0[s:e].apply(lib.geo) for s, e in (("2014", "2017"), ("2018", "2020"), ("2022", "2026"))); out["average expert net %/day"] = {"2014-17": round(a1.mean(), 3), "2018-20": round(a2.mean(), 3), "2022-26": round(a3.mean(), 3)}; out["rank agreement 2018-20 vs 2022-26"] = round(float(a2.corr(a3, method="spearman")), 2); out["experts with a profit 2022-26"] = int((a3 > 0).sum())
out["council in dollars from 50,000"] = {f"{s} to Dec 2026": round(50000 * float((1 + lib.run(W["council"], D, lib.BRIEF)[s:]).prod())) for s in ("2021", "2022", "2024")}; out["target in dollars from 2022"] = round(50000 * 1.003 ** len(R)); out["council days in market 2022-26"] = round(float((W["council"]["2022":] > .05).mean()), 2)
r = lib.run(W["council"], D, lib.BRIEF); y = (1 + r).rolling(30).apply(np.prod, raw=True) ** (1 / 30) - 1; out["share of 30-day windows since 2022 at 0.30%/day or more"] = round(float((y["2022":] >= .003).mean()), 3); y = (1 + r).rolling(365).apply(np.prod, raw=True) ** (1 / 365) - 1; out["same, 365-day windows"] = round(float((y["2022":] >= .003).mean()), 3)
for k, x in out.items(): print(k, x)
json.dump(out, open(lib.HERE / "results" / "after.json", "w"), indent=1, default=float)
