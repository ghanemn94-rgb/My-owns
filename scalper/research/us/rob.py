import sys,numpy as np; sys.path[:0]=["lib","work/usfinal"]; from engine import *; from core import stats
def port(S,scale=None,**a):
    d=np.intersect1d(S["TQQQ"].d,S["SOXL"].d); return d,np.mean([(pnl(s,**a)*(1 if scale is None else vt(s,scale)))[np.isin(s.d,d)] for s in S.values()],0)
def vt(s,tgt,n=20):
    v=np.full(len(s.r),np.nan)
    for i in range(n,len(v)): v[i]=s.r[i-n:i-0].std() if False else s.r[i-n:i].std()
    e=np.minimum(1,tgt/v); e[~np.isfinite(e)]=0; 
    return np.r_[e[:1],e[:-1]]*0+e          # s.r[:i] excludes day i ; overnight leg into day i uses vol through day i-1 as well
def rep(nm,r,d):
    s=stats(r[20:],252); y=d.astype("datetime64[Y]").astype(int)+1970; print(f"{nm:40s} day {s['mean_day_pct']:.3f}% geo {s['geo_day_pct']:.3f} SR {s['sharpe']:.2f} DD {s['maxdd_pct']:.0f}% worst {s['worst_day']:.1f} win {s['win_days']:.0f} "," ".join(f"{q%100}:{100*r[y==q].mean():.2f}" for q in np.unique(y)),flush=True)
if __name__=="__main__":
    S={t:Sym(t) for t in("TQQQ","SOXL")}
    for t,s in S.items():
        r,W,ov,tr=pnl(s,path=True); i=np.argsort(r)[:7]
        for k in i: print(t,s.d[k],round(r[k]*100,1),"pos",W[k].astype(int).tolist(),"ov",ov[k],f"on {100*s.on[k]:.1f}% day {100*(np.prod(1+s.seg[k])-1):.1f}% px {s.px[k]:.1f}")
    d,r=port(S); rep("base",r,d)
    for v in(.02,.03,.04,.05): d,r=port(S,scale=v); rep(f"vol-target {v}",r,d)
    for c in(5e-4,1e-3): d,r=port(S,cost=c); rep(f"cost {1e4*c:.0f}bps/side",r,d)
    d,r=port(S,scale=.04,cost=5e-4); rep("vt .04 cost 5bps",r,d)
    for kw in(dict(mult=.7),dict(mult=1.3),dict(look=7),dict(look=28),dict(step=15),dict(step=60)):
        S2={t:Sym(t,**kw) for t in("TQQQ","SOXL")}; d,r=port(S2,scale=.04); rep(f"vt .04 {kw}",r,d)
