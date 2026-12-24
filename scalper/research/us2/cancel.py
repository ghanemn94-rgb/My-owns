import sys; sys.path[:0]=["lib","work/imp/final"]
import numpy as np, data, m2, pickle; from usd import st,years
D=np.datetime64; w=sys.argv[1]; A="locked/imp_all"
if w=="T2": z=np.load("locked/rf.npz"); X=data.build("locked/pre1m",A,"1999-03","2010-03",(D("1999-03-10"),D("2010-03-11")),False,{"QQQQ":"QQQ"},lambda d:z["y"][np.clip(np.searchsorted(z["d"],d,side="right")-1,0,len(z["y"])-1)]); per=[("1999-2010","1999-01-01","2011-01-01")]
else: X=pickle.load(open("work/imp/final/real.pkl","rb")); per=[("2010-2015","2010-01-01","2016-01-01"),("2016-2024","2016-01-01","2025-01-01"),("2025-26/03","2025-01-01","2027-01-01"),("2010-26/03","2010-01-01","2027-01-01")]
d=X["day"][20:]; N=dict(mom="gap",k=386,fk=1,spy=True); O={}
for nm,o in(("new",N),("new+cancel",dict(N,cancel=True)),("new+cancel 2x cost",dict(N,cancel=True,cm=2.)),("P+cancel (no spy)",dict(N,cancel=True,spy=False)),("shipped",{})):
    r=m2.run(X,**o)[20:]; O[nm]=r
    for q,a,b in per: k=(d>=D(a))&(d<D(b)); s=st(r[k]); print(f"{nm:19s} {q:11s} mean {s['mean']:.3f} geo {s['geo']:.3f} SR {s['sr']:.2f} t {s['t']:.2f} DD {s['dd']} worst {s['worst']} 5 worst {np.sort(r[k])[:5].round(3)*100}")
np.savez(f"work/imp/final/CANCEL_{w}.npz",d=d,**{k.replace(" ","_"):v for k,v in O.items()})
