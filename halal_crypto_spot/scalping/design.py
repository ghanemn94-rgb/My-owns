import sys, json, pathlib, numpy as np, pandas as pd; sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from scalpers import *; from concurrent.futures import ProcessPoolExecutor
QS = [str(d.date()) for d in pd.date_range("2018-04-01", "2020-10-01", freq="QS")]
CFG = []; add = lambda n, s, **k: CFG.append((n, s, k))
for sg, k, nm in ((sig_dip, dict(z=3.), "dip z<-3"), (sig_thrust, dict(x=5.), "thrust 5sig"), (sig_random, {}, "random entry")):
    for sl in (.003, .01, .03): add(f"LITERAL TP0.3% SL{100*sl:g}% | {nm}", sg, tp=.003, sl=sl, hold=1440, **k)
for x in (4., 5., 6., 8.):
    for h in (30, 60, 240): add(f"thrust {x:g}sig hold{h}", sig_thrust, x=x, hold=h)
add("thrust 5sig h60 trend", sig_thrust, trend=True, hold=60); add("thrust 5sig h240 trail1%", sig_thrust, trail=.01, hold=240); add("thrust 5sig h240 trail2%", sig_thrust, trail=.02, hold=240); add("thrust 5sig h60 sl1%", sig_thrust, sl=.01, hold=60); add("thrust 5sig h60 tp2%", sig_thrust, tp=.02, hold=60)
for K in (2, 8): add(f"thrust 5sig h60 K{K}", sig_thrust, hold=60, K=K)
for v in (5., 10., 20.):
    for h in (60, 240, 1440): add(f"breakout24h vol>{v:g}x hold{h}", sig_breakout, v=v, hold=h)
add("breakout24h vol>10x h1440 trail3%", sig_breakout, v=10., hold=1440, trail=.03); add("breakout24h vol>10x h240 trend", sig_breakout, v=10., hold=240, trend=True)
for x in (3., 5., 8.):
    for h in (60, 240, 1440): add(f"crash r15<-{x:g}% hold{h}", sig_crash, x15=x, hold=h)
add("crash r15<-5% h240 tp3%", sig_crash, x15=5., hold=240, tp=.03); add("crash r15<-5% h1440 tp5%", sig_crash, x15=5., hold=1440, tp=.05); add("crash r15<-5%|r60<-8% h1440", sig_crash, x15=5., x60=8., hold=1440)
def job(q):
    P = prep(q); return [[simulate(P, s, cost=c, **k) for c in COSTS.values()] for _, s, k in CFG]
if __name__ == "__main__":
    with ProcessPoolExecutor(4) as ex: R = list(ex.map(job, QS))
    print(f"{'config (design 2018Q2-2020)':44s} {'tr/day':>6s} {'gross bp':>8s} | net %/day (max DD) at cost/side: " + " | ".join(f"{100*c:.2f}%" for c in COSTS.values())); log = []
    for i, (n, _, _) in enumerate(CFG):
        o = []
        for j in range(len(COSTS)): s = stats(pd.concat([r[i][j][0] for r in R]), pd.concat([r[i][j][1] for r in R])); o.append(s)
        yr = pd.concat([r[i][2][0] for r in R]); y = " ".join(f"{100*((1+yr[a]).prod()**(1/len(yr[a]))-1):6.3f}" for a in ("2018", "2019", "2020"))
        print(f"{n:44s} {o[0]['per_day']:6.2f} {o[0]['gross_bp']:8.1f} | " + " | ".join(f"{s['geo']:7.3f} ({s['dd']:4.0f})" for s in o) + f" | zero-fee by yr {y}"); log.append(dict(name=n, **{c: s["geo"] for c, s in zip(COSTS, o)}, sharpe=o[2]["sharpe"]))
    json.dump(log, open(pathlib.Path(__file__).parent / "design_log.json", "w"), indent=0)
