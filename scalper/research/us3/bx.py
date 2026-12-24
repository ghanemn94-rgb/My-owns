"""build the engine input of the sealed periods (base was opened before; candidates are not run here)"""
import sys; sys.path[:0]=["work/imp3/lead"]
import e3,numpy as np,pickle,time; D=np.datetime64; w=sys.argv[1]; t=time.time()
if w=="REAL": X=e3.build("locked/all1m","locked/imp_all",cut=(D("2010-03-11"),D("2026-04-01")),alias={"QQQQ":"QQQ"})
if w=="T2":
    z=np.load("locked/rf.npz"); X=e3.synth("locked/pre1m","locked/imp_all","1999-03","2010-03",(D("1999-03-10"),D("2010-03-11")),{"QQQQ":"QQQ"},lambda d:z["y"][np.clip(np.searchsorted(z["d"],d,side="right")-1,0,len(z["y"])-1)])
pickle.dump(X,open(f"work/imp3/lead/{w}.pkl","wb")); print(w,len(X["day"]),X["day"][0],X["day"][-1],X["half"].sum(),round(time.time()-t)); r,q=e3.run(X,parts=True); d=X["day"]
for a,b in (("1999-01-01","2010-03-11"),("2010-03-11","2016-01-01"),("2016-01-01","2025-01-01"),("2025-01-01","2027-01-01")):
    k=(d>=D(a))&(d<D(b))
    if k.sum()>50: e3.stats(d[k],r[k],a[:4]+"-"+b[:4],skip=20 if a<="2010-03-11" else 0); print("   ",e3.years(d[k],r[k]))
for p in X["P"]: print(p["t"],"ok days",p["ok"].sum(),"cost bp median by year",{int(y):round(1e4*np.median(p["cl"][(d.astype('datetime64[Y]').astype(int)+1970==y)&p["ok"]]),1) for y in np.unique(d.astype('datetime64[Y]').astype(int)+1970) if ((d.astype('datetime64[Y]').astype(int)+1970==y)&p["ok"]).any()})
