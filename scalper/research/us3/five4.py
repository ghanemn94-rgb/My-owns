"""the shipped 5-minute rule on five other 3x funds, 2016-02..2026-03 (cache of 5-minute bars made by the reviewer), normal and double cost. TECL starts in 2017"""
import sys; sys.path[:0]=["work/imp3/simple_pkg"]
import numpy as np; from scalper import us_core as U, live as L
Z=np.load("work/imp3/rev_claims/five5m.npz"); D=np.datetime64
def get(t):
    d=Z[t+"d"]; a={k:Z[t+k].copy() for k in "ohlcv"}; keep=(np.isfinite(a["c"]).sum(1)>=30)&np.isfinite(a["o"][:,0]); a={k:v[keep] for k,v in a.items()}; return list(d[keep].astype(object)),a,np.array([np.nonzero(np.isfinite(r))[0][-1]+1 for r in a["c"]])
spy=get("SPY"); R={}
for t in("UPRO","TNA","TECL","FAS","UDOW","TQQQ","SOXL"): d,a,nb=get(t); c=2e-4 if t=="TQQQ" else 5e-4; s=L.match(d,spy); x,x2=(U.run(a,s,cost=c*m,n_bars=nb) for m in(1,2)); R[t]=(np.array(d,"datetime64[D]"),x["net"],x2["net"],x["bh"])
def pf(ts,i):
    dd=np.unique(np.concatenate([R[t][0] for t in ts])); M=np.full((len(dd),len(ts)),np.nan)
    for j,t in enumerate(ts): v=R[t][i].copy(); v[:21]=np.nan; M[np.searchsorted(dd,R[t][0]),j]=v
    return dd,np.nanmean(M,1)
def st(r): e=np.cumprod(1+r); return f"mean {100*r.mean():.3f} SR {r.mean()/r.std()*252**.5:.2f} DD {100*(e/np.maximum.accumulate(np.r_[1,e])[1:]-1).min():.0f} worst {100*r.min():.1f}"
for n,ts in(("five funds",("UPRO","TNA","TECL","FAS","UDOW")),("TQQQ+SOXL",("TQQQ","SOXL"))):
    for a,b in(("2016-03-15","2025-01-01"),("2016-03-15","2021-01-01"),("2021-01-01","2025-01-01")):
        d,x=pf(ts,1); q=(d>=D(a))&(d<D(b)); y,h=pf(ts,2)[1],pf(ts,3)[1]; A=np.column_stack([np.ones(q.sum()),h[q]]); c=np.linalg.lstsq(A,x[q],rcond=None)[0]; e=x[q]-A@c; se=np.sqrt((e**2).sum()/(q.sum()-2)*np.linalg.inv(A.T@A)[0,0]); print(n,a[:4],b[:4],"rule",st(x[q]),"| 2x cost",st(y[q]),"| hold",st(h[q]),f"| extra over holding {100*c[0]:.3f} t {c[0]/se:.1f}")
z=np.load("work/imp3/lead/FIN4.npz"); H=np.genfromtxt("/home/user/My-owns/scalper/results/us_daily.csv",delimiter=",",names=True,dtype=None,encoding=None); hd=H["date"].astype("datetime64[D]"); N=np.genfromtxt("work/imp3/lead/us_daily4.csv",delimiter=",",names=True,dtype=None,encoding=None)
for n,q in(("2010-15",hd<D("2016-01-01")),("2016-24",(hd>=D("2016-01-01"))&(hd<D("2025-01-01"))),("2025-26",hd>=D("2025-01-01")),("outside, real",(hd<D("2016-01-01"))|(hd>=D("2025-01-01")))): x,h=N["full"][q],N["buy_hold_50_50"][q]; A=np.column_stack([np.ones(len(h)),h]); c=np.linalg.lstsq(A,x,rcond=None)[0]; e=x-A@c; se=np.sqrt((e**2).sum()/(len(x)-2)*np.linalg.inv(A.T@A)[0,0]); print("main pair",n,f"extra over holding {100*c[0]:.3f} t {c[0]/se:.1f} beta {c[1]:.2f}")
for k in("V1","V3"): s=np.load(f"work/imp3/lead/SIMPLE_{k}.npz"); x,h=s["dip_s6"][20:],s["hold"][20:]; A=np.column_stack([np.ones(len(h)),h]); c=np.linalg.lstsq(A,x,rcond=None)[0]; e=x-A@c; se=np.sqrt((e**2).sum()/(len(x)-2)*np.linalg.inv(A.T@A)[0,0]); print("five funds",k,f"extra {100*c[0]:.3f} t {c[0]/se:.1f}")
s=np.load("work/imp3/lead/SIMPLE_T2.npz"); q=s["d"]>=D("1999-04-08"); x,h=s["dip_s6"][q],s["hold"][q]; A=np.column_stack([np.ones(len(h)),h]); c=np.linalg.lstsq(A,x,rcond=None)[0]; e=x-A@c; se=np.sqrt((e**2).sum()/(len(x)-2)*np.linalg.inv(A.T@A)[0,0]); print("1999-2010",f"extra {100*c[0]:.3f} t {c[0]/se:.1f}")
# shock
W=np.load("work/imp3/lead/SIMPLE_REAL.npz")["W"]; w=W[(W>0).any(1)]; b=(w*[.6,.7]).sum(1)/2; print("nights with a position",(W>0).any(1).mean().round(2),"both",(W>0).all(1).mean().round(2),"loss if the index opens -20 %: mean",(100*b.mean()).round(),"worst",(100*b.max()).round())
