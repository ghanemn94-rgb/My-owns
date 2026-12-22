import sys,numpy as np; sys.path[:0]=["lib","work/usfinal"]; from engine import *; from core import stats
S={t:Sym(t) for t in("TQQQ","SOXL")}; d=np.intersect1d(S["TQQQ"].d,S["SOXL"].d); 
def rep(nm,r,d):
    s=stats(r[20:],252); y=d.astype("datetime64[Y]").astype(int)+1970; print(f"{nm:34s} day {s['mean_day_pct']:.3f}% geo {s['geo_day_pct']:.3f} SR {s['sharpe']:.2f} DD {s['maxdd_pct']:.0f}% worst {s['worst_day']:.1f} "," ".join(f"{q%100}:{100*r[y==q].mean():.2f}" for q in np.unique(y)),flush=True)
for a in({"wd":0},{"wm":0},{},{"th":.2},{"th":.4},{"short":False},{"cap":2.}):
    R=[]
    for t,s in S.items():
        r=pnl(s,**a)[np.isin(s.d,d)]; rep(f"{t} {a}",r,d); R.append(r)
    rep(f"50/50 {a}",(R[0]+R[1])/2,d)
m=[pnl(s,wd=0)[np.isin(s.d,d)] for s in S.values()]; q=[pnl(s,wm=0)[np.isin(s.d,d)] for s in S.values()]; print("corr mom/dip",np.corrcoef(m+q).round(2).tolist())
