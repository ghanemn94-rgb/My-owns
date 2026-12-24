import sys; sys.path[:0]=["lib","work/imp/final"]
import numpy as np, pickle, data, m2; from usd import st
f="work/imp/final/dev_syn.pkl"; c=(np.datetime64("2016-01-01"),np.datetime64("2025-01-01"))
X=data.build("data/us1m","work/imp/dev",cut=c,real=False); pickle.dump(X,open(f,"wb")); R=pickle.load(open("work/imp/final/dev.pkl","rb"))
k=np.intersect1d(X["day"],R["day"]); i,j=np.searchsorted(X["day"],k),np.searchsorted(R["day"],k); print(len(k),"half",X["half"].sum())
for nm,o in(("shipped",dict()),("dip 15:57",dict(mom=None,k=386,fk=1)),("P gap mom 15:57",dict(mom="gap",k=386,fk=1)),("P+trend/2",dict(mom="gap",k=386,fk=1,trend=.5))):
    a,b=m2.run(X,**o)[i],m2.run(R,**o)[j]; print(nm,"synthetic",{q:st(a)[q] for q in("mean","sr","dd")},"real",{q:st(b)[q] for q in("mean","sr","dd")},"corr",np.corrcoef(a,b)[0,1].round(3),flush=True)
