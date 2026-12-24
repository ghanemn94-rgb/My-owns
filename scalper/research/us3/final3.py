"""final numbers of version 3: minute engine 2010-03..2026-03, hourly / 5-minute bars 2026-04..2026-12-24, synthetic 1999-2010, five other fund pairs. writes scalper/results/us_daily.csv"""
import sys; sys.path[:0]=["work/imp3/lead"]
from v3 import *; import pickle,os; D=np.datetime64; R="locked/imp_all"; L=lambda f:pickle.load(open(f"work/imp3/lead/{f}.pkl","rb")); CF="work/imp3/lead/FIN.npz"
if not os.path.exists(CF):
    o={}
    for f in("T2","REAL","V1","V3"):
        X=L(f); d=X["day"]; o[f+"_d"]=d; o[f+"_B"]=e3.run(X); r,i=v3(X,R,T=.06,L=None,parts=True); o[f+"_F"]=r; o[f+"_h"]=np.nan_to_num(np.nanmean(np.column_stack([np.where(p["ok"],p["r"],np.nan) for p in X["P"]]),1)); o[f+"_F2"]=v3(X,R,T=.06,L=None,cm=2)
        if f=="REAL":
            for p in X["P"]: p["cl"]=p["cl"]+.015/np.maximum(p["L"]["o"][:,0],.5); p["ci"]=p["ci"]+.015/np.maximum(p["I"]["o"][:,0],.5)          # broker at 1.5 cents a share on top of the spread
            o["REAL_FA"]=v3(X,R,T=.06,L=None); o["REAL_sosx"]=np.array([np.nanmedian(p["I"]["o"][-300:,0]) for p in X["P"]]+[np.nanmedian(p["L"]["o"][-300:,0]) for p in X["P"]])
        del X
    np.savez(CF,**o)
Z=dict(np.load(CF)); h=np.load("work/imp3/lead/H26.npz"); import json; sys.path[:0]=["work/imp/final"]
a=(Z["REAL_d"]>=D("2010-04-09")); d=np.r_[Z["REAL_d"][a],h["d"]]; F=np.r_[Z["REAL_F"][a],h["F"]]; B=np.r_[Z["REAL_B"][a],h["B"]]
import io,contextlib,importlib.util as iu
with contextlib.redirect_stdout(io.StringIO()): s=iu.spec_from_file_location("hh","work/imp/final/hourly.py"); sys.path[:0]=["lib"]; H=iu.module_from_spec(s); s.loader.exec_module(H)
def hd(t): o,_,_,c,_=H.arr(H.B[t]); return np.r_[0,[H.U.split_adjusted_gap(o[i,0],c[i-1,-1])*c[i,-1]/o[i,0]-1 for i in range(1,len(c))]]
bh=np.r_[Z["REAL_h"][a],np.mean([hd(t) for t in("TQQQ","SOXL")],0)[np.searchsorted(H.day,h["d"])]]; y=d.astype("datetime64[Y]").astype(int)+1970
def g(r,q=None): r=r if q is None else r[q]; s=e3.stats(np.arange(len(r)),r,skip=0,show=False); return f"mean {s['mean']:.3f} geo {s['geo']:.3f} SR {s['sr']:.2f} DD {s['dd']:.1f} worst {s['worst']:.1f} CVaR1 {s['cvar']:.1f}"
S={"full":F,"balanced":.75*F,"careful":.5*F,"previous full":B,"hold":bh}; per=[("2010-15",y<2016),("2016-24",(y>=2016)&(y<2025)),("2025-26",y>=2025),("2010-26",y>0)]
for n,q in per: [print(f"{n:9s}{k:14s}",g(x,q)) for k,x in S.items()]
q=Z["T2_d"]>=D("1999-04-08"); [print("1999-2010",k,g(x[q])) for k,x in(("full",Z["T2_F"]),("balanced",.75*Z["T2_F"]),("careful",.5*Z["T2_F"]),("previous",Z["T2_B"]))]
for v,s in(("V1",20),("V3",20)): print("new funds",v,"full",g(Z[v+"_F"][s:]),"| previous",g(Z[v+"_B"][s:]),"| hold",g(Z[v+"_h"][s:]))
un=(y<2016)|(y>=2025); f=Z["T2_F"][q]
for k,m in(("full",1.),("balanced",.75),("careful",.5)): print("outside the design years, real days:",k,(100*m*F[un].mean()).round(3),"| with 1999-2010",(100*m*np.r_[f,F[un]].mean()).round(3),"SR",(F[un].mean()/F[un].std()*252**.5).round(2))
print("2x cost 2010-26/03",g(Z["REAL_F2"][a]),"| with 1.5 c/share",g(Z["REAL_FA"][a]),"| 2025-26/03",g(Z["REAL_FA"][Z["REAL_d"]>=D("2025-01-01")]),"| median price SQQQ SOXS TQQQ SOXL",Z["REAL_sosx"].round(1))
def dd(r): e=np.cumprod(1+r); return 100*(e/np.maximum.accumulate(np.r_[1,e])[1:]-1).min()
print("year | full total% (mean/day) DD | careful | previous full | hold")
for u in np.unique(y): m=y==u; t=lambda r:100*(np.prod(1+r[m])-1); print(u,f"{t(F):.0f} ({100*F[m].mean():.2f}) {dd(F[m]):.0f} | {t(.75*F):.0f} | {t(.5*F):.0f} {dd(.5*F[m]):.0f} | {t(B):.0f} {dd(B[m]):.0f} | {t(bh):.0f}")
rng=np.random.default_rng(0)
def boot(x,n=252,l=21,b=5000): s=rng.integers(0,len(x)-l,(b,n//l)); return x[(s[:,:,None]+np.arange(l)).reshape(b,-1)]
for lab,x in(("all 2010+",F),("outside design",F[un])):
    for k,m in(("full",1.),("balanced",.75),("careful",.5)): b=boot(m*x); t=np.prod(1+b,1)-1; print(lab,k,"P(mean>=.3)",(b.mean(1)>=.003).mean().round(2),"P(loss year)",(t<0).mean().round(2),"median year",round(100*np.median(t)),"5% worst year",round(100*np.percentile(t,5)))
m=y>=2025; x=np.sort(F[m])[::-1]; print("2025-26 without best 5 days",(100*x[5:].sum()/len(x)).round(3)); print("win/loss days",(F>1e-5).mean().round(2),(F<-1e-5).mean().round(2),"growth",[round(float(np.prod(1+k*F)),1) for k in(1,.75,.5)],"previous",np.prod(1+B).round(1),"hold",np.prod(1+bh).round(1)); print("days worse than -10 %: new",int((F<-.1).sum()),"previous",int((B<-.1).sum()),"| last two months",(100*(np.prod(1+F[-40:])-1)).round(1),(100*(np.prod(1+B[-40:])-1)).round(1))
np.savetxt("/home/user/My-owns/scalper/results/us_daily.csv",np.column_stack([d.astype(str)]+[np.char.mod("%.6f",k) for k in(F,.75*F,.5*F,B,bh)]),fmt="%s",delimiter=",",header="date,full,balanced,careful,previous_version_full,buy_hold_50_50",comments="")
