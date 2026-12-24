import sys; sys.path[:0]=["lib","work/imp/final"]
import numpy as np, pickle, os, data, m2; from usd import st,years
f="work/imp/final/dev.pkl"
if not os.path.exists(f): pickle.dump(data.build("data/us1m","work/imp/dev",cut=(np.datetime64("2016-01-01"),np.datetime64("2025-01-01"))),open(f,"wb"))
X=pickle.load(open(f,"rb")); d=X["day"]; y=d.astype("datetime64[Y]").astype(int)+1970; assert d[-1]<np.datetime64("2025-01-01"); print(len(d),d[0],d[-1],"half",X["half"].sum(),{k:int(v.sum()) for k,v in X["ok"].items()})
for nm,o in(("shipped",dict()),("dip 15:50",dict(mom=None)),("dip 15:57",dict(mom=None,k=386,fk=1)),("old mom, 15:57",dict(k=386,fk=1)),("gap mom, 15:50",dict(mom="gap")),("gap mom, 15:57",dict(mom="gap",k=386,fk=1)),("dip+trend 15:57",dict(mom=None,k=386,fk=1,trend=1.)),("gap+trend/2 15:57",dict(mom="gap",k=386,fk=1,trend=.5)),("same +spy",dict(mom="gap",k=386,fk=1,trend=.5,spy=True)),("gap+trend/2 2x cost",dict(mom="gap",k=386,fk=1,trend=.5,cm=2.))):
    r=m2.run(X,**o)[20:]; a,b,c=st(r[y[20:]<=2020]),st(r[y[20:]>2020]),st(r); print(f"{nm:20s} 16-20 {a['mean']:.3f} SR {a['sr']:.2f} | 21-24 {b['mean']:.3f} SR {b['sr']:.2f} | all {c['mean']:.3f} geo {c['geo']} SR {c['sr']} DD {c['dd']} worst {c['worst']} no1% {c['no1pct']}",flush=True)
