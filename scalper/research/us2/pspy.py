"""rule C of FREEZE4 for the spy addition without trend (trend failed its rule in T2)"""
import sys; sys.path[:0]=["lib","work/imp/final"]
import numpy as np, data, m2, pickle; from usd import st,years
D=np.datetime64; w=sys.argv[1]; A="locked/imp_all"
if w=="DEV": X=pickle.load(open("work/imp/final/dev.pkl","rb"))
if w=="T1": X=data.build("locked/pre1m",A,"2010-02","2015-12",(D("2010-03-11"),D("2016-01-01")),True,{"QQQQ":"QQQ"})
if w=="T2":
    z=np.load("locked/rf.npz"); X=data.build("locked/pre1m",A,"1999-03","2010-03",(D("1999-03-10"),D("2010-03-11")),False,{"QQQQ":"QQQ"},lambda d:z["y"][np.clip(np.searchsorted(z["d"],d,side="right")-1,0,len(z["y"])-1)])
if w=="T3": X=data.build("locked/us1m",A,"2025-01","2026-03",(D("2025-01-01"),D("2026-04-01")),True)
P=dict(mom="gap",k=386,fk=1); O={}; d=X["day"][15:]
for nm,o in(("shipped",{}),("P",P),("P+spy",dict(P,spy=True)),("P+spy 2x cost",dict(P,spy=True,cm=2.)),("dip+spy",dict(P,spy=True,mom=None))):
    r,q=m2.run(X,parts=True,**o); r=r[15:]; s=st(r); O[nm.replace("+","_").replace(" ","_")]=r; print(f"{w} {nm:14s} mean {s['mean']:.3f} geo {s['geo']:.3f} SR {s['sr']:.2f} t {s['t']:.2f} DD {s['dd']} worst {s['worst']} no1% {s['no1pct']} dip-days {q['dips'].mean():.2f}\n     {years(d,r)}",flush=True)
np.savez(f"work/imp/final/PS_{w}.npz",d=d,**O)
if w=="T2":
    r=O["shipped"]; i=np.argsort(r)[:3]; print("worst shipped days",d[i],r[i].round(3)); q=m2.run(X,parts=True)[1]["sleeves"][15:]; print(q[i].round(3)); j=i[0]+15; print("SMH-based on",X["on"]["SOXL"][j].round(3),"SOXS o range",X["SOXS"]["o"][j].min().round(3),X["SOXS"]["o"][j].max().round(3),X["SOXS"]["c"][j,[0,30,60,120,200,300,389]].round(3))
