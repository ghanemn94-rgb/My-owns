"""final numbers: minute engine 2010-03..2026-03 + hourly 2026-04..2026-12-23, three sizes, plus synthetic 1999-2010; writes scalper/results/us_daily.csv"""
import sys; sys.path[:0]=["lib","work/imp/final","/home/user/My-owns"]
import numpy as np; from usd import st; import importlib.util as u
D=np.datetime64; PR=dict(full=(1.,None),balanced=(1.,.04),careful=(.5,.03)); Z=dict(np.load("work/imp/final/ALL_REAL.npz")); S2=dict(np.load("work/imp/final/ALL_T2.npz"))
import io,contextlib
with contextlib.redirect_stdout(io.StringIO()): s=u.spec_from_file_location("hh","work/imp/final/hourly.py"); H=u.module_from_spec(s); s.loader.exec_module(H)
k=(H.day>=D("2026-04-01"))&(H.day<D("2026-12-24")); hd=H.day[k]; hs={}
for nm,q in(("new","new"),("old","shipped")): hs[nm]=np.column_stack([H.sleeve(t,q) for t in("TQQQ","SOXL")])[k]
bh=[]; 
for t in("TQQQ","SOXL"): o,h,l,c,v=H.arr(H.B[t]); bh.append(np.r_[0,[H.U.split_adjusted_gap(o[i,0],c[i-1,-1])*c[i,-1]/o[i,0]-1 for i in range(1,len(c))]])
bh=np.column_stack(bh); sg=np.full(bh.shape,np.nan)
for i in range(20,len(bh)): sg[i]=bh[i-20:i].std(0)
# exact 5-minute rules from the first day with 15 sessions of history
import json,subprocess,types; sys.path[:0]=["/home/user/My-owns"]; from scalper import us_core as U, yahoo as Y, live as L
old=types.ModuleType("old"); exec(subprocess.run(["git","-C","/home/user/My-owns","show","dc30109:scalper/us_core.py"],capture_output=True,text=True).stdout,old.__dict__); f5={t:Y.cube(json.load(open(f"locked/yahoo/x5_{t}.json"))) for t in("TQQQ","SOXL","SPY")}
for j,(t,c) in enumerate((("TQQQ",2e-4),("SOXL",5e-4))):
    dd,a,nb=f5[t]; dd_=np.array(dd,"datetime64[D]"); i=np.arange(15,len(dd)); i=i[np.isin(dd_[i],hd)]; p=np.searchsorted(hd,dd_[i]); hs["new"][p,j]=U.run(a,L.match(dd,f5["SPY"]),cost=c,n_bars=nb)["net"][i]; hs["old"][p,j]=old.run(a,cost=c,n_bars=nb)["net"][i]
print("exact 5-minute from",dd_[15],"days",len(i)); d=np.r_[Z["d"],hd]; ok=np.r_[Z["ok"],np.ones((k.sum(),2),bool)]; SG=np.r_[Z["sg"],sg[k]]; B=np.r_[np.nan_to_num(Z["bh"]),bh[k]]; R={q:np.r_[Z[q],hs[q]] for q in("new","old")}; n0=20
def port(x,sg,ok,p): cap,vt=PR[p]; s=np.full(sg.shape,cap) if vt is None else np.nan_to_num(np.minimum(cap,vt/sg)); return ((x*s*ok).sum(1)/np.maximum(ok.sum(1),1))[n0:]
F={p:port(R["new"],SG,ok,p) for p in PR}; F["old_full"]=port(R["old"],SG,ok,"full"); _h=(B*ok).sum(1)[n0:]/np.maximum(ok.sum(1),1)[n0:]; F["buy_hold"]=(B*ok).sum(1)[n0:]/np.maximum(ok.sum(1),1)[n0:]; d=d[n0:]; y=d.astype("datetime64[Y]").astype(int)+1970
T2={p:port(S2["new"],S2["sg"],S2["ok"],p) for p in PR}
P=[("1999-2010 synthetic",None),("2010-2015",("2010-01-01","2016-01-01")),("2016-2024",("2016-01-01","2025-01-01")),("2025..2026-12",("2025-01-01","2027-01-01")),("2010..2026-12",("2010-01-01","2027-01-01"))]
for nm,q in P:
    for p in("full","balanced","careful","old_full","buy_hold"):
        if q is None:
            if p not in T2: continue
            r=T2[p]
        else: r=F[p][(d>=D(q[0]))&(d<D(q[1]))]
        s=st(r); b=np.sort(r)[::-1]; print(f"{nm:20s}{p:9s} n {s['n']} mean {s['mean']:.3f} geo {s['geo']:.3f} SR {s['sr']:.2f} t {s['t']:.2f} DD {s['dd']} worst {s['worst']} best50share {100*b[:50].sum()/r.sum():.0f}% win {100*(r>1e-5).mean():.0f}/{100*(r<-1e-5).mean():.0f}")
def dd(r): e=np.cumprod(1+r); return 100*(e/np.maximum.accumulate(np.r_[1,e])[1:]-1).min()

un=((y<2016)|(y>=2025))
for p in PR:
    r=F[p][un]; q=np.concatenate([T2[p],r]); print("unseen real days",p,"mean",(100*r.mean()).round(3),"SR",(r.mean()/r.std()*252**.5).round(2),"| with 1999-2010",(100*q.mean()).round(3))
for nm,q in P[1:]:
    m=(d>=D(q[0]))&(d<D(q[1])); h=F["buy_hold"][m]; r=F["full"][m]; w=r.std()/h.std(); b=np.cov(r,h)[0,1]/h.var(); e=r-b*h; al=e.mean(); se=(e-al).std()/len(e)**.5; print(nm,"hold scaled to same volatility: size",w.round(2),"mean",(100*w*h.mean()).round(3),"DD",st(w*h)["dd"],"| beta",b.round(2),"alpha",(100*al).round(3),"t",(al/se).round(2))
for a in("2025-01-01",):
    m=d>=D(a); r=np.sort(F["full"][m])[::-1]; print("2025+ without best 5 days",(100*r[5:].sum()/len(r)).round(3),"DD old",st(F["old_full"][m])["dd"])
print("\nyear | full % (mean/day) maxDD | careful % | old full % | hold %")
for q in np.unique(y): m=y==q; g=lambda p:100*(np.prod(1+F[p][m])-1); print(q,f"{g('full'):.0f} ({100*F['full'][m].mean():.2f}) {dd(F['full'][m]):.0f} | {g('careful'):.0f} | {g('old_full'):.0f} | {g('buy_hold'):.0f}")
print("years with mean>=0.3:",[int(q) for q in np.unique(y) if F["full"][y==q].mean()>=.003]); print("growth x full",np.prod(1+F["full"]).round(0),"careful",np.prod(1+F["careful"]).round(1),"old",np.prod(1+F["old_full"]).round(1),"hold",np.prod(1+F["buy_hold"]).round(1))
rng=np.random.default_rng(0)
def boot(x,n=252,L=21,B=5000): s=rng.integers(0,len(x)-L,(B,n//L)); return x[(s[:,:,None]+np.arange(L)).reshape(B,-1)]
for lab,m in(("all 2010+",y>=2010),("unseen",un)):
    for p in PR: b=boot(F[p][m]); print(lab,p,"P(mean>=.3)",(b.mean(1)>=.003).mean().round(2),"P(loss year)",(np.prod(1+b,1)<1).mean().round(2),"median year",round(100*(np.median(np.prod(1+b,1))-1)),"5% worst year",round(100*(np.percentile(np.prod(1+b,1),5)-1)))
x=F["full"]-F["old_full"]; b=boot(x,len(x)//21*21); print("new-old",(100*x.mean()).round(3),(100*np.percentile(b.mean(1),[5,95])).round(3))
np.savetxt("/home/user/My-owns/scalper/results/us_daily.csv",np.column_stack([d.astype(str)]+[np.char.mod("%.6f",F[p]) for p in("full","balanced","careful","old_full","buy_hold")]),fmt="%s",delimiter=",",header="date,full,balanced,careful,previous_version_full,buy_hold_50_50",comments="")
