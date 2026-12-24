"""per-sleeve daily returns of the final rules (P+spy) and of the shipped rules in one file per period, plus the 20-day volatility of each ETF"""
import sys; sys.path[:0]=["lib","work/imp/final"]
import numpy as np, data, m2, pickle
D=np.datetime64; w=sys.argv[1]; A="locked/imp_all"
if w=="DEV": X=pickle.load(open("work/imp/final/dev.pkl","rb"))
if w=="T1": X=data.build("locked/pre1m",A,"2010-02","2015-12",(D("2010-03-11"),D("2016-01-01")),True,{"QQQQ":"QQQ"})
if w=="T2":
    z=np.load("locked/rf.npz"); X=data.build("locked/pre1m",A,"1999-03","2010-03",(D("1999-03-10"),D("2010-03-11")),False,{"QQQQ":"QQQ"},lambda d:z["y"][np.clip(np.searchsorted(z["d"],d,side="right")-1,0,len(z["y"])-1)])
if w=="T3": X=data.build("locked/us1m",A,"2025-01","2026-03",(D("2025-01-01"),D("2026-04-01")),True)
if w=="REAL": X=data.build("locked/all1m",A,None,None,(D("2010-03-11"),D("2026-04-01")),True,{"QQQQ":"QQQ"}); pickle.dump(X,open("work/imp/final/real.pkl","wb"))
n=len(X["day"]); a=np.arange(n); last=np.where(X["half"],209,389); bh=np.column_stack([np.where(X["ok"][t],(1+X["on"][t])*X[t]["c"][a,last]/X[t]["o"][:,0]-1,np.nan) for t in("TQQQ","SOXL")]); sg=np.full((n,2),np.nan)
for j in(0,1):
    k=np.nonzero(np.isfinite(bh[:,j]))[0]; v=bh[k,j]
    for i in range(20,len(k)): sg[k[i],j]=v[i-20:i].std()
O=dict(d=X["day"],bh=bh,sg=sg,ok=np.column_stack([X["ok"][t] for t in("TQQQ","SOXL")]))
for nm,o in(("new",dict(mom="gap",k=386,fk=1,spy=True)),("old",{}),("new_dip",dict(mom=None,k=386,fk=1,spy=True)),("new_mom",dict(mom="gap",k=386,fk=1,th=-1.))): r,q=m2.run(X,parts=True,**o); O[nm]=q["sleeves"]; O[nm+"_dips"]=q["dips"]
np.savez(f"work/imp/final/ALL_{w}.npz",**O); print(w,n)
