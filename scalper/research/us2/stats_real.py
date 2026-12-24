import sys; sys.path[:0]=["lib"]
import numpy as np; from usd import st,years
W=("T2","T1","DEV","T3"); _R=dict(np.load("work/imp/final/ALL_REAL.npz")); _T=np.load("work/imp/final/ALL_T2.npz"); _D=np.datetime64; _q=dict(T1=("2010-01-01","2016-01-01"),DEV=("2016-01-01","2025-01-01"),T3=("2025-01-01","2027-01-01")); Z={w:({k:v[(_R["d"]>=_D(_q[w][0]))&(_R["d"]<_D(_q[w][1]))] for k,v in _R.items()} if w!="T2" else _T) for w in W}; SK=dict(T2=20,T1=20,DEV=0,T3=0); PR=dict(full=(1.,None),balanced=(1.,.04),careful=(.5,.03))
def port(z,k,p):
    n0=20 if str(z["d"][0])<"2016" else 0
    cap,vt=PR[p]; s=np.full(z["sg"].shape,cap) if vt is None else np.nan_to_num(np.minimum(cap,vt/z["sg"])); ok=z["ok"]; return ((z[k]*s*ok).sum(1)/np.maximum(ok.sum(1),1))[n0:],z["d"][n0:]
N={"T2":"1999-2010 synth","T1":"2010-2015","DEV":"2016-2024","T3":"2025-26/03"}
for k in("old","new"):
    for p in PR:
        for w in W:
            r,d=port(Z[w],k,p)
            if w=="T2" and k=="old": q=r>-.9; r=r[q]                          # one bad tick (2000-01-28) removed
            s=st(r); print(f"{k:3s} {p:9s}{N[w]:16s} mean {s['mean']:.3f} geo {s['geo']:.3f} SR {s['sr']:.2f} t {s['t']:.2f} DD {s['dd']} worst {s['worst']} no1% {s['no1pct']} win {100*(r>1e-5).mean():.0f} loss {100*(r<-1e-5).mean():.0f}")
R=np.concatenate([port(Z[w],"new","full")[0] for w in("T1","DEV","T3")]); d=np.concatenate([port(Z[w],"new","full")[1] for w in("T1","DEV","T3")]); print("real funds 2010-2026/03 full",st(R)); print(years(d,R)); O=np.concatenate([port(Z[w],"old","full")[0] for w in("T1","DEV","T3")]); print("old",st(O)); x=R-O; rng=np.random.default_rng(0)
def boot(x,n,L=21,B=4000): s=rng.integers(0,len(x)-L,(B,n//L+1)); return x[(s[:,:,None]+np.arange(L)).reshape(B,-1)[:,:n]]
q=boot(x,len(x)).mean(1)*100; print("new-old mean diff",round(100*x.mean(),3),"90%",np.percentile(q,[5,95]).round(3),"P(>0)",(q>0).mean().round(3)); y=d.astype("datetime64[Y]").astype(int)+1970
for nm,m in(("from 2010",y>=2010),("from 2016",y>=2016)):
    for p in PR:
        r=np.concatenate([port(Z[w],"new",p)[0] for w in("T1","DEV","T3")])[m]; b=boot(r,252); print(nm,p,"mean",round(100*r.mean(),3),"P(year mean>=0.3%)",(b.mean(1)>=.003).mean().round(2),"P(losing year)",(np.prod(1+b,1)<1).mean().round(2),"median year %",round(100*(np.median(np.prod(1+b,1))-1)))
for w in W: z=Z[w]; print(N[w],"dip days per sleeve",z["new_dips"].mean().round(2),"momentum-only",st(np.where(z["ok"],z["new_mom"],0).sum(1)[20:]/np.maximum(z["ok"].sum(1),1)[20:])["mean"],"dip-only",st(np.where(z["ok"],z["new_dip"],0).sum(1)[20:]/np.maximum(z["ok"].sum(1),1)[20:])["mean"],"buy&hold",st(np.nan_to_num(z["bh"]).sum(1)[20:]/np.maximum(z["ok"].sum(1),1)[20:]))
