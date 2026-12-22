import sys,json; sys.path[:0]=["lib","work/ml_frozen"]; import core,numpy as np
core.STABLE.extend(x for x in json.load(open("work/final/tradfi.json")) if x not in core.STABLE)
import strategy as M; from core import stats
def pr(n,r): s=stats(r,365); y=np.sort(r)[::-1]; k=max(1,len(r)//100); print(f"{n:16s} n{s['n']} {s['mean_day_pct']:.3f}%/d SR {s['sharpe']:.2f} t {s['t']:.2f} DD {s['maxdd_pct']:.1f} worst {s['worst_day']:.1f} best {s['best_day']:.1f} x{s['total_x']:.2f} | w/o best1% {100*(r.sum()-y[:k].sum())/len(r):.3f}",flush=True)
o={}
for nm,cm in(("cost x1",1.),("cost x2",2.)):
    d,x=M.daily_returns("work/final/sub",variant="stag",hist_root="data",cm=cm,verbose=cm==1.); o["d"]=d; o[nm]=x; k=(d>=np.datetime64("2025-07-01"))&(d<np.datetime64("2026-12-01")); pr("HOLDOUT "+nm,x[k])
    if cm==1.: mo=d[k].astype("datetime64[M]"); print("monthly"," ".join(f"{str(v)[2:]}:{100*x[k][mo==v].sum():.1f}" for v in np.unique(mo)))
np.savez("work/final/sealed_ml.npz",**o)
