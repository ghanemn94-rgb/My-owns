import sys, json, pathlib, numpy as np, pandas as pd; sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from scalpers import *; from concurrent.futures import ProcessPoolExecutor
QS = [str(d.date()) for d in pd.date_range("2018-04-01", "2020-10-01", freq="QS")]
CFG = []; add = lambda n, s, **k: CFG.append((n, s, k))

for v in (5., 7., 10.):
    for h in (120, 240, 480): add(f"breakout vol>{v:g}x hold{h}", sig_breakout, v=v, hold=h)
for K in (2, 3, 4):
    for h in (60, 120, 240, 480): add(f"UNION hold{h} K{K}", sig_union, hold=h, K=K)
add("UNION h240 K3 sl3%", sig_union, hold=240, K=3, sl=.03); add("UNION h240 K3 sl5%", sig_union, hold=240, K=3, sl=.05); add("UNION h240 K3 tp5%", sig_union, hold=240, K=3, tp=.05); add("UNION h240 K3 tp1%", sig_union, hold=240, K=3, tp=.01)
for dt in (.003, .01): add(f"UNION h240 K3 STOP DAY at +{100*dt:g}%", sig_union, hold=240, K=3, day_tp=dt); add(f"breakout 7x h240 STOP DAY at +{100*dt:g}%", sig_breakout, v=7., hold=240, day_tp=dt)
for x in (4., 5., 6.):
    for t in (.02, .03, .04): add(f"crash r15<-{x:g}% h240 tp{100*t:g}%", sig_crash, x15=x, hold=240, tp=t)
add("crash r15<-5% h240 tp3% K2", sig_crash, x15=5., hold=240, tp=.03, K=2)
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
    json.dump(log, open(pathlib.Path(__file__).parent / "design2_log.json", "w"), indent=0)
