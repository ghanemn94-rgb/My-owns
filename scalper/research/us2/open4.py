"""Opens a sealed period ONCE. python3 open4.py T1|T2|T3"""
import sys; sys.path[:0]=["lib","work/imp/final"]
import numpy as np, data, m2, json; from usd import st,years
D=np.datetime64; w=sys.argv[1]; A="locked/imp_all"
if w=="T1": X=data.build("locked/pre1m",A,"2010-02","2015-12",(D("2010-03-11"),D("2016-01-01")),True,{"QQQQ":"QQQ"})
if w=="T2":
    z=np.load("locked/rf.npz"); rf=lambda d:z["y"][np.clip(np.searchsorted(z["d"],d,side="right")-1,0,len(z["y"])-1)]
    X=data.build("locked/pre1m",A,"1999-03","2010-03",(D("1999-03-10"),D("2010-03-11")),False,{"QQQQ":"QQQ"},rf)
if w=="T3": X=data.build("locked/us1m",A,"2025-01","2026-03",(D("2025-01-01"),D("2026-04-01")),True)
d=X["day"]; print(w,len(d),d[0],d[-1],"half days",int(X["half"].sum()),{k:int(v.sum()) for k,v in X["ok"].items()}); P=dict(mom="gap",k=386,fk=1)
V=dict([("shipped",{}),("P",P),("P+trend/2",dict(P,trend=.5)),("P+trend/2+spy",dict(P,trend=.5,spy=True)),("dip 15:57",dict(P,mom=None)),("gap momentum only",dict(P,th=-1.)),("shipped 2x cost",dict(cm=2.)),("P 2x cost",dict(P,cm=2.))]); O={}
for nm,o in V.items(): r=m2.run(X,**o)[15:]; O[nm]=r; s=st(r); print(f"{nm:18s} mean {s['mean']:.3f} geo {s['geo']:.3f} SR {s['sr']:.2f} t {s['t']:.2f} DD {s['dd']} worst {s['worst']} no1% {s['no1pct']}\n     {years(d[15:],r)}",flush=True)
bh=np.mean([np.where(X["ok"][t],np.r_[0,(X[t]["c"][:,-1][1:]/X[t]["o"][1:,0])*(1+X["on"][t][1:])-1],0) for t in("TQQQ","SOXL")],0)[15:]; print("buy and hold 50/50",st(bh)); np.savez(f"work/imp/final/{w}.npz",d=d[15:],bh=bh,**{k.replace(" ","_").replace("/","").replace(":","").replace("%","").replace("+","_"):v for k,v in O.items()})
