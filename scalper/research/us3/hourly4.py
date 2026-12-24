"""April-December 2026 for the one-decision version: hourly bars (decision and fill at the close), then the shipped 5-minute rule (work/imp3/simple_pkg/scalper/us_core.py) from the first day it has 20 returns"""
import sys,io,contextlib,json,importlib.util as iu; sys.argv=["x"]; sys.path[:0]=["work/imp3/lead"]
import numpy as np,e3,hourly3 as h; D=np.datetime64; H=h.H
def load(n,p): s=iu.spec_from_file_location(n,p); m=iu.module_from_spec(s); s.loader.exec_module(m); return m
N=load("simple_core","work/imp3/simple_pkg/scalper/us_core.py"); Y=load("simple_yahoo","work/imp3/simple_pkg/scalper/yahoo.py"); L=h.L; import types,subprocess; old=types.ModuleType("old"); exec(subprocess.run(["git","-C","/home/user/My-owns","show","3a4c133:scalper/us_core.py"],capture_output=True,text=True).stdout,old.__dict__)
def sleeve(s,sized=True,cm=1.):
    o,_,_,c,_=H.arr(H.B[s]); cl=c[:,-1]; n=len(cl); w=(H.ibs(H.B[s])<.3)|(H.sp<.3); g=np.r_[1.,[N.split_adjusted_gap(o[i,0],cl[i-1]) for i in range(1,n)]]; r=g*cl/o[:,0]-1; W=np.array([(min(1,.06/r[max(0,d-19):d+1].std()) if sized and d>=20 else 1.)*w[d] for d in range(n)]); p=np.r_[0,W[:-1]]; held=p*r; left=p*(1+r)/(1+held); return held-np.abs(W-left)*H.C[s]*cm
S=("TQQQ","SOXL"); F=np.column_stack([sleeve(t) for t in S]); F2=np.column_stack([sleeve(t,cm=2.) for t in S]); O=np.column_stack([sleeve(t,False) for t in S]); hF=F.copy(); PB=h.Bs.copy(); HO=np.column_stack([np.r_[0,[N.split_adjusted_gap(o[i,0],c[i-1,-1])*c[i,-1]/o[i,0]-1 for i in range(1,len(c))]] for o,c in((H.arr(H.B[t])[0],H.arr(H.B[t])[3]) for t in S)]); f5={t:Y.cube(json.load(open(f"locked/yahoo/x5_{t}.json"))) for t in(*S,"SPY")}
for j,(t,c) in enumerate(zip(S,(2e-4,5e-4))):
    dd,a,nb=f5[t]; q=np.array(dd,"datetime64[D]"); i=np.arange(21,len(dd)); p=np.searchsorted(H.day,q[i]); assert (H.day[p]==q[i]).all()
    for M,m in((F,1),(F2,2)): M[p,j]=N.run(a,L.match(dd,f5["SPY"]),cost=c*m,n_bars=nb)["net"][i]
    HO[p,j]=N.run(a,L.match(dd,f5["SPY"]),n_bars=nb)["bh"][i]; i=np.arange(15,len(dd)); PB[np.searchsorted(H.day,q[i]),j]=old.run(a,L.match(dd,f5["SPY"]),cost=c,n_bars=nb)["net"][i]
if __name__=="__main__":
    print("5-minute rule from",q[21]); m=H.day>=D("2026-04-01"); mo=H.day[m].astype("datetime64[M]")
    for k,r in(("one decision, sized",F[m].mean(1)),("hourly only",hF[m].mean(1)),("unsized, hourly",O[m].mean(1)),("2x cost",F2[m].mean(1)),("previous version",PB[m].mean(1)),("hold",HO[m].mean(1))): e3.stats(H.day[m],r,k,skip=0); print("   total %.1f %%"%(100*(np.prod(1+r)-1)),[(str(x)[5:],round(100*(np.prod(1+r[mo==x])-1))) for x in np.unique(mo)])
    z=np.load("work/imp3/lead/SIMPLE_REAL.npz"); i=np.nonzero(z["d"]>=D("2025-01-02"))[0]; j=np.searchsorted(H.day,z["d"][i]); print("hourly against minute engine 2025-01..2026-03: corr",np.corrcoef(hF[j].mean(1),z["dip_s6"][i])[0,1].round(3),"mean",(100*hF[j].mean()).round(3),(100*z["dip_s6"][i].mean()).round(3)); np.savez("work/imp3/lead/H26S.npz",d=H.day[m],F=F[m].mean(1),F2=F2[m].mean(1),B=PB[m].mean(1),H=HO[m].mean(1))
