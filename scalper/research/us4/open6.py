"""FREEZE6: opens the sealed stock panels once. `dev` = dry run on the development panel with the same code.
python open6.py dev | H | N"""
import sys,json; sys.path[:0]=["lib","work/r4","work/r4/tug","work/r4/final"]; import numpy as np
from run_dev import prepare,walk,book,net; import night_core as NC
from xs4 import years
def S(r): r=np.asarray(r); e=np.cumprod(1+r); q=np.sort(r); k=max(1,len(r)//100); return f"n {len(r)} mean {100*r.mean():.3f} SR {r.mean()/r.std()*252**.5:.2f} DD {100*(e/np.maximum.accumulate(np.r_[1,e])[1:]-1).min():.0f} worst {100*r.min():.1f} without best 1% {100*q[:-k].sum()/len(r):.3f}"
def tstat(r): return r.mean()/r.std()*len(r)**.5
def show(which,label,z,s,a,b):
    days=z["days"]; sh=lambda x:np.r_[0,x[:-1]]; D64=np.datetime64
    first=days[np.nonzero(np.isfinite(s).any(1))[0][0]]; a=max(D64(a),first+np.timedelta64(1,"D")); t=(days>=a)&(days<=D64(b)); W=book(z,s,10,"lin"); p1=np.isfinite(s); ew=np.where(p1,1/np.maximum(p1.sum(1,keepdims=True),1),0)
    L=np.load("work/r4/final/live.npz"); ix={d:i for i,d in enumerate(L["days"])}; j=np.array([ix.get(d,-1) for d in days]); live=np.where(j>=0,L["ret"][j],np.nan); idle=np.where(j>=0,L["idle"][j],False)
    n,nc,nx,pool=net(z,W,True),net(z,W),net(z,W,True,3.),net(z,ew,True); y=days.astype("datetime64[Y]").astype(int)+1970
    print("=====",which,label,"| night stocks alone, every night",a,"..",days[t][-1])
    for nm,r in(("10 names, bought 15:57",n),("same, closing auction",nc),("same, 3 x cost",nx),("all 100, equal",pool)): r=sh(r); print(f"  {nm:26s}",S(r[t]),"|",years(days[t],r[t]))
    q=sh(n)[t]; p=sh(pool)[t]; B=np.cov(q,p)[0,1]/p.var(); al=q-B*p; print(f"  against the same 100 stocks: beta {B:.2f}, extra {100*al.mean():.3f} %/day, t {tstat(al):.1f}; simple difference {100*(q-p).mean():.3f}, t {tstat(q-p):.1f}")
    v=t&np.isfinite(live); 
    if v.any(): v&=days>=D64("2010-04-09")
    if v.any():
        print("  --- with the shipped system",days[v][0],"..",days[v][-1],"idle nights",idle[v].mean().round(2)); g=sh(n*idle)
        for nm,r in(("shipped alone",live),("shipped + night stocks",live+g),("same, stocks at 3 x cost",live+sh(nx*idle)),("same, closing auction",live+sh(nc*idle)),("night stocks part only",g)): print(f"  {nm:26s}",S(r[v]),"|",years(days[v],r[v]))
        w=sh(n)[v&sh(idle).astype(bool)]; print(f"  per idle night {1e4*w.mean():.1f} bp, t {tstat(w):.1f}, wins {100*(w>0).mean():.0f} %")
    np.savez(f"work/r4/final/out_{which}_{label}.npz",days=days,live=live,idle=idle,night=n,night3=nx,auction=nc,pool=pool,t=t,W=W.astype(np.float32),kk=z["kk"],tk=z["P"].tk[z["kk"]],score=s.astype(np.float32))
def main(which):
    root,a,b,coef={"dev":("data/xs","2017-07-10","2024-12-31",None),"H":("locked/xsH","2005-01-01","2015-12-31",None),"N":("locked/xsN","2025-01-01","2026-12-31","work/r4/final/night_coef.json")}[which]
    z=prepare(root,100); b0=None if coef is None else np.array([json.load(open(coef))[n] for n in NC.NAMES])/1e4; s,bl,_=walk(z,b0=b0); show(which,"V1",z,s,a,b); del z
    import v2; z,s=v2.scores(root,None if coef is None else [f"work/r4/final/tree_model_{q}.txt" for q in v2.SEEDS]); show(which,"V2",z,s,a,b)
if __name__=="__main__": main(sys.argv[1])
