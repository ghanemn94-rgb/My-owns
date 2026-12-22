"""SC4: the SC3 crash-bounce rule, unchanged, on the 40 most liquid halal coins (ranks 11-40 are unseen minute data), plus a death-spiral breaker.
Usage: design | download i n | test"""
import sys, json, pathlib, numpy as np, pandas as pd; HERE = pathlib.Path(__file__).resolve().parent; sys.path.insert(0, str(HERE))
import data1m; from data1m import load_quarter, fetch, ROOT, RAW; from scalpers import _run, stats; from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor
END = "2026-11-30"


def wide(n=40):
    X = pd.read_parquet(ROOT / "data" / "panel_1d.parquet"); pick = lambda f: X[[c for c in X if c.endswith("|" + f)]].rename(columns=lambda c: c.split("|")[0])
    V, C = pick("qvol"), pick("close"); adv = V.rolling(90, min_periods=60).median(); h = C.notna().cumsum(); out = {}
    for q in pd.date_range("2018-04-01", "2026-10-01", freq="QS"):
        p = q - pd.Timedelta(days=1); a = adv.loc[p].where((h.loc[p] >= 200) & C.loc[p].notna() & (adv.loc[p] > 2e6)).dropna().nlargest(n); out[str(q.date())] = list(a.index)
    return out


def quarter(a):
    q, coins, cfgs = a; X, ix = load_quarter(q, coins); names = list(X); st = lambda j: np.stack([X[n][:, j].astype(np.float64) for n in names], 1); O, H, L, C = map(st, range(4))
    c = pd.DataFrame(C).ffill(limit=5); lc = np.log(c); r15 = lc.diff(15).to_numpy(); dd = (c / pd.DataFrame(H).rolling(1440, min_periods=60).max() - 1).to_numpy(); mv = pd.DataFrame(st(4)).to_numpy(); out = []
    for k in cfgs:
        S = (r15 < -k["x"] / 100) & ((dd > -k["brk"]) if k["brk"] else True) & (~np.isin(names, k.get("drop", ()))[None, :])
        if k.get("late"): S = np.vstack([np.zeros((1, S.shape[1]), bool), S[:-1]])
        eq, tr = _run(S, O, H, L, C, k["K"], k["tp"], 0., 0., k["hold"], 5, k["cost"], 0.); d = pd.Series(eq, ix).resample("1D").last(); T = pd.DataFrame(tr, columns=["t0", "t1", "coin", "gross", "why"])
        if len(T): j = T.coin.astype(int).to_numpy(); T["min_vol"] = mv[T.t0.astype(int), j]; T["entry"] = ix[T.t0.astype(int)]; T["coin"] = [names[i] for i in j]
        out.append((d / d.shift().fillna(1.) - 1, T))
    return out


def run(U, qs, cfgs, workers=4):
    with ProcessPoolExecutor(workers) as ex: R = list(ex.map(quarter, [(q, U[q], cfgs) for q in qs]))
    return [(pd.concat([r[i][0] for r in R]), pd.concat([r[i][1] for r in R if len(r[i][1])])) for i in range(len(cfgs))]


B = dict(x=5., hold=240, tp=.03, K=3, cost=.002, brk=.4)
def show(n, r, T, W):
    o = []
    for a, b in W: x = r[a:b]; t = T[(T.entry >= x.index[0]) & (T.entry < x.index[-1] + pd.Timedelta(days=1))]; s = stats(x, t); o.append(f"{s['geo']:6.3f} dd{s['dd']:4.0f} sh{s['sharpe']:5.2f} n{s['trades']:4d} {s['gross_bp']:5.0f}bp")
    print(f"{n:34s}", " | ".join(o))
if __name__ == "__main__":
    U10 = json.load(open(HERE / "universe.json"))
    if sys.argv[1] == "design":
        qs = [q for q in U10 if "2018-04" <= q < "2021"]; W = [("2018-04-01", "2020-12-31"), ("2018-04-01", "2018-12-31"), ("2019-01-01", "2019-12-31"), ("2020-01-01", "2020-12-31")]
        cf = [{**B, "brk": b, "cost": c} for c in (.002, .0012) for b in (0, .3, .4, .5, .6)]
        for k, (r, T) in zip(cf, run(U10, qs, cf)): show(f"brk{k['brk']} cost{k['cost']}", r, T, W)
    if sys.argv[1] == "download":
        U = wide(); json.dump(U, open(HERE / "universe_wide.json", "w"), indent=0); jobs = sorted({(c, str(m)[:7]) for q, cs in U.items() if q >= "2021" for m in pd.date_range(q, periods=3, freq="MS") for c in cs if m < pd.Timestamp("2026-12-01")}); jobs = [j for j in jobs if not (RAW / f"{j[0]}_{j[1]}.npy").exists()][int(sys.argv[2])::int(sys.argv[3])]
        with ThreadPoolExecutor(8) as ex: r = list(ex.map(fetch, jobs))
        print("ok", r.count(1), "404", [j for j, x in zip(jobs, r) if x == 0][:12], "failed", r.count(-1))
    if sys.argv[1] == "test":
        U = json.load(open(HERE / "universe_wide.json")); qs = [q for q in U if q >= "2021"]; NEW = {q: [c for c in U[q] if c not in U10[q]] for q in qs}; f = lambda y: (f"{y}-01-01", f"{y}-12-31"); W = [("2021-01-01", END), ("2022-01-01", END), ("2024-01-01", END)] + [f(y) for y in range(2021, 2027)]
        print("columns: 2021-26 | 2022-26 | 2024-26 | 2021..2026  (net %/day, max DD, Sharpe, trades, gross bp/trade)")
        cf = [{**B, "cost": c} for c in (.002, .004, .0012, .0003)] + [{**B, "brk": 0}, {**B, "late": 1}] + [{**B, **d} for d in (dict(x=4.), dict(x=6.), dict(tp=.02), dict(tp=.04), dict(hold=120), dict(hold=480), dict(K=2), dict(K=5), dict(brk=.3), dict(brk=.5))]
        lab = ["cost .20%", "cost .40% (2x)", "cost .12%", "cost .03%", "no breaker", "entry +1 min", "x4", "x6", "tp2%", "tp4%", "hold120", "hold480", "K2", "K5", "brk30%", "brk50%"]
        A = run(U, qs, cf, 3); N = run(NEW, qs, cf[:6], 3)
        for l, (r, T) in zip(lab, A): show("TOP-40  " + l, r, T, W)
        for l, (r, T) in zip(lab, N): show("UNSEEN 11-40  " + l, r, T, W)
        r, T = A[0]; T.to_csv(HERE / "results" / "trades_SC4.csv", index=False, float_format="%.6g"); pd.DataFrame({"SC4": r}).to_csv(HERE / "results" / "daily_SC4.csv"); pnl = T.groupby("coin").gross.sum().sort_values(); top = tuple(pnl.index[-3:]); (r2, T2), = run(U, qs, [{**B, "drop": top}], 3); show(f"TOP-40 ex {','.join(top)}", r2, T2, W)
        print("worst trades", T.nsmallest(6, "gross")[["coin", "gross", "entry"]].to_string()); part = 50000 / 3 / T.min_vol.replace(0, np.nan); print("$16.7k order as share of entry-minute volume: median", round(part.median(), 3), "p90", round(part.quantile(.9), 2)); print("active days", T.entry.dt.date.nunique(), "of", len(r))
