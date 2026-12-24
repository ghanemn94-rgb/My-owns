"""DEV only: independent check of the P rule against the intraday researcher's own engine, causality test, delay and neighbours"""
import sys; sys.path[:0]=["lib","work/imp/final"]
import numpy as np, pickle, copy, m2; from usd import st
X=pickle.load(open("work/imp/final/dev.pkl","rb")); d=X["day"]; P=dict(mom="gap",k=386,fk=1); b=m2.run(X,**P)
import importlib.util as u; s=u.spec_from_file_location("it","work/imp/intraday/strategy.py"); I=u.module_from_spec(s); s.loader.exec_module(I)
dd,r,_=I.minute_returns("data/us1m",maxrt=1); a=m2.run(X,mom="gap",k=379,fk=0,delay=0); k=np.intersect1d(d,dd); i,j=np.searchsorted(d,k),np.searchsorted(dd,k); print("15:50 no-delay vs researcher engine: corr",np.corrcoef(a[i][20:],r[j][20:])[0,1].round(4),"means",(100*a[i].mean()).round(3),(100*r[j].mean()).round(3))
rng=np.random.default_rng(0); Y=copy.deepcopy(X); c=1500
for t in("TQQQ","SQQQ","SOXL","SOXS","QQQ","SPY"):
    for q in"ohlc": Y[t][q][c:]*=np.exp(rng.normal(0,.02,Y[t][q][c:].shape))
for o in(P,dict(P,trend=.5),dict(P,trend=.5,spy=True)): e=np.abs(m2.run(Y,**o)[:c-1]-m2.run(X,**o)[:c-1]).max(); print("future changed -> earlier returns change by",e)
Y=copy.deepcopy(X); m=np.arange(390)>388      # change only prices after the last fill of the day (15:59+): the decision must not move
for t in("TQQQ","SOXL","QQQ","SPY"): Y[t]["c"][:,389]*=1.0; Y[t]["h"][:,389]*=1.05; Y[t]["l"][:,389]*=.95
A=m2.run(X,parts=True,**P)[1]["dips"]; B=m2.run(Y,parts=True,**P)[1]["dips"]; print("dip decisions that use the last bar:",int((A!=B).sum()))
for nm,o in(("P",{}),("P fill 2 min",dict(fk=2)),("15:55",dict(k=384)),("15:58",dict(k=387)),("15:53",dict(k=382)),("th .2",dict(th=.2)),("th .25",dict(th=.25)),("th .35",dict(th=.35)),("th .4",dict(th=.4)),("delay 5",dict(delay=5)),("2x cost",dict(cm=2.)),("3x cost",dict(cm=3.))):
    x=st(m2.run(X,**dict(P,**o))[20:]); print(f"{nm:14s}",x["mean"],"SR",x["sr"],"DD",x["dd"],flush=True)
