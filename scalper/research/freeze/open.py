"""Applies FREEZE.json. `python open.py dev real|base` = dry run on dev dates only; `python open.py hold real|base` = the holdout."""
import sys,json; sys.path[:0]=["lib"]; import numpy as np; from core import stats
Z=json.load(open("work/final/FREEZE.json")); W=Z["weights"]; US=Z["us_capital"]; mode,VER=sys.argv[1:3]
REAL={k:f"work/final/sealedR_{k}.npz" for k in W}; BASE={"xs":"work/final/sealed_xs.npz","trend":"work/final/sealed_T20_LO.npz","listing":"work/final/sealed_listing.npz","dip":"work/final/sealed_dip.npz"}
F=dict(REAL if VER=="real" else BASE)
if mode=="dev":
    a,b="2020-10-01","2025-01-01"
    if VER=="real": F["listing"]="work/final/devR_listing.npz"
    else: F["listing"]="csv:work/event/dev_daily_listing.csv"
else: a,b="2025-07-01","2026-12-01"
g=np.arange(np.datetime64(a),np.datetime64(b))
def al(d,r): v=np.zeros(len(g)); i=np.isin(d,g); v[np.searchsorted(g,d[i])]=r[i]; return v
def rd(f):
    if f.startswith("csv:"): C=np.genfromtxt(f[4:],delimiter=",",skip_header=1,dtype=None,encoding=None); return np.array([x[0] for x in C],dtype="datetime64[D]"),np.array([float(x[1]) for x in C])
    z=np.load(f); return z["d"],z["r"]
C={k:al(*rd(F[k])) for k in W}
def pr(nm,r,n=365):
    s=stats(r,n); y=np.sort(r)[::-1]; k=max(1,len(r)//100); nb=len(r)//21; bl=r[:nb*21].reshape(nb,21).sum(1); print(f"{nm:26s} n{s['n']} {s['mean_day_pct']:.3f}%/d geo {s['geo_day_pct']:.3f} SR {s['sharpe']:.2f} (21d-block SR {bl.mean()/bl.std(ddof=1)*(n/21)**.5:.2f}) t {s['t']:.2f} DD {s['maxdd_pct']:.1f} worst {s['worst_day']:.1f} best {s['best_day']:.1f} x{s['total_x']:.2f} | w/o best1% {100*(r.sum()-y[:k].sum())/len(r):.3f}")
n=np.load("work/final/us_new.npz"); u=np.load("work/final/us_real.npz"); U=al(np.r_[u["days"],n["days"]],np.r_[u[Z["us_version"]],n["full"]])
print("==",mode,VER,a,b)
for k in C: pr(k+" (own size)",C[k])
B=sum(W[k]*C[k] for k in W); p=US*U+(1-US)*B; pr("CRYPTO BOOK",B); pr("US system",U); pr(f"TOTAL {US:.0%} US",p)
td=np.is_busday(g).sum(); print(f"per US trading day: TOTAL {100*p.sum()/td:.3f}% | crypto {100*B.sum()/td:.3f} | US {100*U.sum()/td:.3f} | corr US-crypto {np.corrcoef(U,B)[0,1]:.2f}")
if VER=="real":
    z=np.load(REAL["dip"]); mi=al(z["d"],z["m"]); q=p+(1-US)*W["dip"]*(mi-C["dip"]); eq=np.cumprod(1+p); pk=np.maximum.accumulate(np.r_[1,eq])[:-1]; print(f"TOTAL max drawdown incl. dip intraday lows {100*(np.r_[1,eq[:-1]]*(1+np.minimum(p,q))/pk-1).min():.1f}% ; worst intraday {100*np.minimum(p,q).min():.1f}%")
mo=g.astype("datetime64[M]")
for nm,x in(("total",p),("crypto",B),("US",U)): print("monthly",nm," ".join(f"{str(v)[2:]}:{100*(np.prod(1+x[mo==v])-1):.1f}" for v in np.unique(mo)))
np.savez(f"work/final/{mode}_{VER}_out.npz",g=g,B=B,U=U,p=p,**C)
