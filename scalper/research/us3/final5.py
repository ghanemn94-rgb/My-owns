"""comparisons asked for by the last review: holding at equal risk, the rule without SPY, 1999-2010 with half of the money each, odds with and without 1999-2010, frozen rules 1 and 4 for the shipped rule.
Run AFTER all years had been opened: information, not a test"""
import sys,os; sys.path[:0]=["work/imp3/lead"]
from v3 import *; import pickle; D=np.datetime64; R="locked/imp_all"; CF="work/imp3/lead/FIN5.npz"; mu=e3.mom_unit; zero=lambda X,j,k=386,*a,**q:(np.zeros(len(X["day"])),)+tuple(mu(X,j,k)[1:])
half=lambda X,**k: RK.strat(X,R,D=None,L=None,**k)[1]["sleeves"].sum(1)/2
if not os.path.exists(CF):
    o={}
    for f in("T2","REAL"):
        X=pickle.load(open(f"work/imp3/lead/{f}.pkl","rb")); o[f+"_d"]=X["day"]; o[f+"_hold"]=np.nan_to_num(np.column_stack([np.where(p["ok"],p["r"],0) for p in X["P"]])).sum(1)/2; o[f+"_prev"]=half(X,T=None); o[f+"_prev2"]=half(X,T=None,cm=2.); e3.mom_unit=zero
        o[f+"_new"]=half(X,T=.06); o[f+"_new2"]=half(X,T=.06,cm=2.); o[f+"_nospy"]=half(X,T=.06,w=e3.signal(X,spy=False)); o[f+"_nosize"]=half(X,T=None); e3.mom_unit=mu
        o[f+"_cost"]=np.column_stack([p["cl"] for p in X["P"]]); del X
    np.savez(CF,**o)
Z=dict(np.load(CF)); t=Z["T2_d"]>=D("1999-04-08"); T={k[3:]:v[t] for k,v in Z.items() if k[:3]=="T2_"}; m=Z["REAL_d"]>=D("2010-04-09"); X={k[5:]:v[m] for k,v in Z.items() if k[:5]=="REAL_"}
c=np.genfromtxt("work/imp3/lead/us_daily4.csv",delimiter=",",names=True,dtype=None,encoding=None); d=c["date"].astype("datetime64[D]"); y=d.astype("datetime64[Y]").astype(int)+1970; F,B,H=c["full"],c["previous_version_full"],c["buy_hold_50_50"]; un=(y<2016)|(y>=2025)
def dd(r): e=np.cumprod(1+r); return 100*(e/np.maximum.accumulate(np.r_[1,e])[1:]-1).min()
def g(r): return f"mean {100*r.mean():.3f} a year {100*(np.exp(252*np.log1p(r).mean())-1):.0f}% SR {r.mean()/r.std()*252**.5:.2f} DD {dd(r):.0f} worst {100*r.min():.1f}"
def uw(r): e=np.cumprod(1+r); p=np.maximum.accumulate(np.r_[1,e])[1:]; b=u=0; [b:=max(b,u:=0 if a>=q else u+1) for a,q in zip(e,p)]; return b
print("== the shipped rule, holding, and holding less money so that it swings exactly as much")
for n,f,b,h in [(k,F[p],B[p],H[p]) for k,p in(("2010-15",y<2016),("2016-24",(y>=2016)&(y<2025)),("2025-26",y>=2025),("outside, real, joined",un),("2010-26",y>0))]+[("1999-2010, half each",T["new"],T["prev"],T["hold"])]: k=f.std()/h.std(); print(n); [print("  ",a,g(x)) for a,x in(("new",f),("careful",f/2),("balanced",.75*f),("previous",b),("hold",h),(f"hold x{k:.2f}",k*h))]
print("== without the SPY condition (minute engine, to 2026-03)"); yx=X["d"].astype("datetime64[Y]").astype(int)+1970
for n,p in(("2010-15",yx<2016),("2016-24",(yx>=2016)&(yx<2025)),("2025-26/03",yx>=2025)): print(n,"with",g(X["new"][p]),"| without",g(X["nospy"][p]))
print("1999-2010 with",g(T["new"]),"| without",g(T["nospy"])); print("1999-2010 2x cost new",g(T["new2"]),"| previous",g(T["prev2"])); print("days with only one fund 1999-2010",int(np.isfinite(T["cost"]).all(1).size-(T["cost"][:,1]>0).sum()))
print("longest under water: since 2010",uw(F),"1999-2010",uw(T["new"])); q=np.array([1e4*np.median(X["cost"][yx==u],0) for u in range(2010,2027)]).round(1); print("median cost per side, bp (TQQQ, SOXL) by year",dict(zip(range(2010,2027),q.tolist())))
rng=np.random.default_rng(1); L=21
def boot(x,n,b=5000): s=np.concatenate([rng.integers(a,z-L,(b,n//L)) if 0 else None or np.zeros((b,0),int) for a,z in()] or [rng.integers(0,len(x)-L,(b,n//L))],1); return x[(s[:,:,None]+np.arange(L)).reshape(b,-1)]
print("== odds from 21-day blocks")
for lab,x in(("real outside",F[un]),("with 1999-2010",np.r_[T["new"],F[un]])):
    for k,s,lim in(("full",1.,-.5),("balanced",.75,-.4),("careful",.5,-.3)):
        b=boot(s*x,252); z=np.prod(1+b,1)-1; out=[]
        for yrs in(5,10): e=np.cumprod(1+boot(s*x,252*yrs,2000),1); out.append((((e/np.maximum.accumulate(np.maximum(e,1),1)-1).min(1))<lim).mean().round(2))
        print(lab,k,"P(losing year)",(z<0).mean().round(2),"median year",round(100*np.median(z)),"bad year 5%",round(100*np.percentile(z,5)),"P(mean>=.3)",(b.mean(1)>=.003).mean().round(3),f"P(drawdown beyond {lim}) in 5, 10 years",out)
print("== frozen rules for the shipped rule, 'equal volatility' as in open5.py"); V1,V3=(dict(np.load(f"work/imp3/lead/SIMPLE_{k}.npz")) for k in("V1","V3")); cut=lambda k:V1[k][20:]; cv=lambda r:np.sort(r)[:max(1,round(len(r)/100))].mean(); A=[]
for n,f,b in(("T2",T["new"],T["prev"]),("T1",X["new"][yx<2016],X["prev"][yx<2016]),("T3",X["new"][yx>=2025],X["prev"][yx>=2025]),("V1",V1["dip_s6"][20:],V1["one"][20:]),("V3",V3["dip_s6"][20:],V3["one"][20:])):
    k=f.std()/b.std(); s=(f.mean()/f.std()-b.mean()/b.std())*252**.5; A.append((cv(f)>cv(k*b),f.min()>k*b.min(),s,cv(f)>cv(b))); print("  ",n,f"CVaR {100*cv(f):.2f} vs {100*cv(k*b):.2f} | worst {100*f.min():.2f} vs {100*k*b.min():.2f} | Sharpe diff {s:.2f} | CVaR unscaled base {100*cv(b):.2f}")
print("rule 1: CVaR better",sum(a[0] for a in A),"of 5, worst day",sum(a[1] for a in A),"of 5, mean Sharpe diff",np.mean([a[2] for a in A]).round(3),"| CVaR better than unscaled base",sum(a[3] for a in A))
s=lambda r:r.mean()/r.std()*252**.5; print("rule 4: Sharpe at 2x cost, all sealed years: new",s(np.r_[T["new2"],X["new2"][(yx<2016)|(yx>=2025)]]).round(2),"previous",s(np.r_[T["prev2"],X["prev2"][(yx<2016)|(yx>=2025)]]).round(2))
print("2010-26 momentum gain: size+momentum minus size outside design, see PARTS.txt and PARTS_26")
