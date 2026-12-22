"""The adopted plan (crypto 50%) against the original plan, same data, same costs, same dates.
ADOPTED: 25% momentum (12 stocks, exit rank 24) + 25% SPUS held all the time + 50% V1 crypto, reset to these weights every 6 months.
The engine defaults stay equal to the original specification; this file is the only place that defines the adopted plan."""
import json, sys, warnings, numpy as np, pandas as pd
from multiprocessing import Pool
from final import *; import robustness as R_
warnings.filterwarnings("ignore")
ADOPTED = dict(stocks=ES.SP(K=12, rank_out=24), index="SPUS", crypto=EC.CP(), weights=(.25, .25, .50), months=6)
ORIGINAL = dict(stocks=ES.SP(), index=None, crypto=EC.CP(), weights=(.5, .5), months=0)
PLANS = {"original, unlinked": ORIGINAL, "original, 6m": {**ORIGINAL, "months": 6}, "adopted 50%": ADOPTED}
def run_plan(P, DS, DC, a, b, x=1, delay=0, index="as plan", min_fee=0.):
    f, g = FS * x, FC * x; index = P["index"] if index == "as plan" or P["index"] is None else index; w = P["weights"]
    s = ES.run(DS, a, b, ES.replace(P["stocks"], fee=f, delay=delay, min_fee=min_fee), cap=50000 * w[0], detail=True); c = EC.run(DC, a, b, EC.replace(P["crypto"], fee=g, delay=delay), cap=50000 * w[-1], detail=True)
    L, F = [s["nav"], c["nav"]], [f, g]
    if index: L.insert(1, passive(DS, a, b) if index == "proxy" else etf(DS, index, a, b)); F.insert(1, f)
    return mix(L, w, P["months"], F), s, c
def more(n):
    m = n.resample("ME").last().pct_change().dropna(); u = n < n.cummax(); g = (~u).cumsum()[u]; return dict(WorstMonth=round(float(m.min()), 4), LongestUnderwaterDays=int(g.value_counts().max()) if len(g) else 0)
def job(x):
    per, name = x; a, b = PERIODS[per]; T = a.startswith("2021"); P = PLANS[name]; DS, DC = ES.StockData(), EC.CryptoData(); idx = "as plan" if T else "proxy"      # SPUS did not exist before 2020
    n, s, c = run_plan(P, DS, DC, a, b, index=idx); o = dict(row(n, 365), **more(n), Trades=len(s["trades"]) + len(c["trades"]), Yearly={int(y): round(float(v), 4) for y, v in yearly(n).items() if y >= int(a[:4])})
    if T:
        for y in ("2022-01-01", "2024-01-01"): o[f"from {y[:4]}"] = row(sub(n, y), 365)
    o["2x costs"] = row(run_plan(P, DS, DC, a, b, x=2, index=idx)[0], 365); o["+1 day delay"] = row(run_plan(P, DS, DC, a, b, delay=1, index=idx)[0], 365); o["$1.89 minimum per stock order"] = row(run_plan(P, DS, DC, a, b, min_fee=1.89, index=idx)[0], 365)
    ts, tc = list(s["pnl"].index[:3]), [q for q in c["pnl"].index if q != "BTC"][:3]; o["minus top-3"] = dict(row(run_plan(P, ES.StockData(drop=ts), EC.CryptoData(drop=tc), a, b, index="proxy")[0], 365), dropped=ts + tc)
    if T: o["coins incl. dead ones"] = row(run_plan(P, DS, R_.pit_data(), a, "2026-11-30")[0], 365)
    return per, name, o, n
if __name__ == "__main__":
    with Pool(3) as p: R = p.map(job, [(per, n) for per in PERIODS for n in PLANS], chunksize=1)
    J = {per: {} for per in PERIODS}; N = {per: {} for per in PERIODS}
    for per, n, o, nav in R: J[per][n] = o; N[per][n] = nav
    for per in PERIODS:                       # every 12-month window, stepped monthly
        X = pd.DataFrame(N[per]).dropna(); W = [X.loc[d:d + pd.DateOffset(months=12)] for d in pd.date_range(X.index[0], X.index[-1] - pd.DateOffset(months=12), freq="MS")]
        ret = pd.DataFrame([w.iloc[-1] / w.iloc[0] - 1 for w in W]); dd = pd.DataFrame([(w / w.cummax() - 1).min() for w in W]); A_ = "adopted 50%"
        J[per]["12-month windows"] = dict(n=len(W), **{f"vs {k}": dict(higher_return=round(float((ret[A_] > ret[k]).mean()), 3), smaller_drawdown=round(float((dd[A_] > dd[k]).mean()), 3)) for k in list(PLANS)[:2]}, worst_return={k: round(float(ret[k].min()), 4) for k in PLANS}, losing_windows={k: round(float((ret[k] < 0).mean()), 3) for k in PLANS})
    json.dump(J, open(RESULTS / "plan_vs_original.json", "w"), indent=1)
    for per, o in J.items():
        print("=" * 20, per)
        for k, v in o.items():
            if "CAGR" not in v: print(k, json.dumps(v)); continue
            print(f"{k:20s} {fmt(v)} RT {v['Trades']} worst month {v['WorstMonth']*100:.1f}% underwater {v['LongestUnderwaterDays']}d", {y: round(z * 100, 1) for y, z in v["Yearly"].items()}); [print(f"      {q:32s} {fmt(z)} {z.get('dropped', '')}") for q, z in v.items() if isinstance(z, dict) and "CAGR" in z]
