"""Pre-registered scalping evaluation. --dry rehearses on 2019-2020."""
import sys, json, pathlib, numpy as np, pandas as pd; sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from scalpers import *; from concurrent.futures import ProcessPoolExecutor
DRY = "--dry" in sys.argv; OUT = pathlib.Path(__file__).parent / ("results_dry" if DRY else "results"); OUT.mkdir(exist_ok=True)
QS = [str(d.date()) for d in (pd.date_range("2019-01-01", "2020-10-01", freq="QS") if DRY else pd.date_range("2021-01-01", "2026-10-01", freq="QS"))]; END = "2020-12-31" if DRY else "2026-11-30"
WIN = {"2021-26": ("2021-01-01", END), "2022-26": ("2022-01-01", END), "2024-26": ("2024-01-01", END)} if not DRY else {"2021-26": ("2019-01-01", END), "2022-26": ("2019-07-01", END), "2024-26": ("2020-01-01", END)}
YRS = [str(y) for y in (range(2019, 2021) if DRY else range(2021, 2027))]
def late(f, **k): return sig_union(f, **k).shift(1)
def late1(f, **k): return sig_breakout(f, **k).shift(1)
def late3(f, **k): return sig_crash(f, **k).shift(1)
A, U, X = dict(v=7., hold=240, K=4), dict(v=7., x=5., x15=5., hold=120, K=3), dict(x15=5., hold=240, tp=.03, K=3)
MAIN = {"SC1 Volume Breakout": (sig_breakout, A), "SC2 Union": (sig_union, U), "SC3 Crash Bounce": (sig_crash, X), "Ref: 0.3% target, 1% stop": (sig_union, dict(v=7., x=5., x15=5., hold=1440, K=3, tp=.003, sl=.01)),
        "Ref: SC2, stop day at +0.3%": (sig_union, {**U, "day_tp": .003}), "Ref: random entries": (sig_random, dict(p=1.6 / 1440, hold=120, K=3))}
ROB = {"SC1": [("entry +1 min", late1, A)] + [(str(d), sig_breakout, {**A, **d}) for d in (dict(v=5.), dict(v=10.), dict(hold=120), dict(hold=480), dict(K=3), dict(K=6))],
       "SC2": [("entry +1 min", late, U)] + [(str(d), sig_union, {**U, **d}) for d in (dict(v=5.), dict(v=10.), dict(x=4.), dict(x=6.), dict(x15=4.), dict(x15=6.), dict(hold=60), dict(hold=240), dict(K=2), dict(K=4))],
       "SC3": [("entry +1 min", late3, X)] + [(str(d), sig_crash, {**X, **d}) for d in (dict(x15=4.), dict(x15=6.), dict(tp=.02), dict(tp=.04), dict(hold=120), dict(hold=480), dict(K=2), dict(K=4))]}
def job(q):
    P = prep(q); m = {n: [simulate(P, s, cost=c, **k) for c in COSTS.values()] for n, (s, k) in MAIN.items()}
    for n in list(m)[:3]:
        T = m[n][2][1]
        if len(T): j = [P["names"].index(c) for c in T.coin]; Q = np.nan_to_num(np.stack([P["F"][c]["adv"].to_numpy() for c in P["names"]], 1)); T["day_vol"] = Q[T.t0.astype(int) - 1, j]
    return m, {g: [simulate(P, s, cost=.0003, **k)[0] for _, s, k in L] for g, L in ROB.items()}
def cut(r, w): return r[w[0]:w[1]] if isinstance(w, tuple) else r[w][:END]
if __name__ == "__main__":
    with ProcessPoolExecutor(4) as ex: R = list(ex.map(job, QS))
    res = {}; short = [f"{100*c:.2f}%" for c in COSTS.values()]; W = {**WIN, **{y: y for y in YRS}}; daily = {}
    for n in MAIN:
        res[n] = {}
        for j, c in enumerate(short):
            r = pd.concat([m[n][j][0] for m, _ in R])[:END]; T = pd.concat([m[n][j][1] for m, _ in R]); T = T[T.entry <= END] if len(T) else T
            if j == 2: daily[n] = r; T.drop(columns=["t0", "t1"]).to_csv(OUT / f"trades_{list(MAIN).index(n) + 1}.csv", index=False, float_format="%.6g")
            res[n][c] = {w: stats(cut(r, v), T[(T.entry >= cut(r, v).index[0]) & (T.entry < cut(r, v).index[-1] + pd.Timedelta(days=1))]) for w, v in W.items()}
            for w, v in W.items(): t = T[(T.entry >= cut(r, v).index[0]) & (T.entry < cut(r, v).index[-1] + pd.Timedelta(days=1))]; res[n][c][w]["win"] = 100 * (t.gross > 2 * COSTS[list(COSTS)[j]]).mean() if len(t) else np.nan
    rob = {g: {L[i][0]: {w: stats(cut(pd.concat([x[g][i] for _, x in R])[:END], v), [])["geo"] for w, v in WIN.items()} for i in range(len(L))} for g, L in ROB.items()}
    json.dump(dict(main=res, robust=rob), open(OUT / "scalp.json", "w"), indent=1, default=float); pd.DataFrame(daily).to_csv(OUT / "daily_returns_zero_fee.csv")
    for n in res:
        print("\n==", n)
        for c in short: print(f"  cost {c}: " + " | ".join(f"{w} {res[n][c][w]['geo']:6.3f} ({res[n][c][w]['dd']:4.0f})" for w in W))
        s = res[n][short[2]]; print("  gross bp/trade: " + " ".join(f"{w} {s[w]['gross_bp']:.1f}" for w in W) + f" | trades/day {s['2021-26']['per_day']:.2f} win {s['2021-26']['win']:.0f}% sharpe " + " ".join(f"{s[w]['sharpe']:.2f}" for w in WIN))
    print("\nrobustness at 0.03%/side, net %/day");
    for g in rob: print(g, {k: [round(x, 3) for x in v.values()] for k, v in rob[g].items()})
