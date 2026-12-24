import sys; sys.path[:0]=["work/imp3/simple_pkg","work/imp3/lead"]
import numpy as np,pickle; from scalper import us_core as U; D=np.datetime64
def dd(x): e=np.cumprod(1+x); return 100*(e/np.maximum.accumulate(np.r_[1,e])[1:]-1).min()
s=np.load("work/imp3/lead/SIMPLE_T2.npz"); q=s["d"]>=D("1999-04-08"); x=s["dip_s6"][q]; print("1999-2010 drawdown full/balanced/careful",[round(dd(k*x)) for k in(1,.75,.5)],"hold a year",round(100*(np.exp(252*np.log1p(s["hold"][q]).mean())-1)))
N=np.genfromtxt("work/imp3/lead/us_daily4.csv",delimiter=",",names=True,dtype=None,encoding=None); d=N["date"].astype("datetime64[D]"); y=d.astype("datetime64[Y]").astype(int)+1970; F=N["full"]; un=(y<2016)|(y>=2025)
print("years at 0.3:",[int(u) for u in np.unique(y) if F[y==u].mean()>=.003],"losing years",[int(u) for u in np.unique(y) if np.prod(1+F[y==u])<1]); i=np.argsort(F)[:6]; print("worst days",[(str(d[k]),round(100*F[k],1),round(100*N["previous_version_full"][k],1)) for k in i])
for k in(1,.75,.5): e=np.cumprod(1+k*F); pk=np.maximum.accumulate(np.r_[1,e])[1:]; print("size",k,"growth a year outside",round(100*(np.exp(252*np.log1p(k*F[un]).mean())-1)),"all",round(100*(np.exp(252*np.log1p(k*F).mean())-1)))
X=pickle.load(open("work/imp3/lead/REAL.pkl","rb")); dy=X["day"]; Z=np.load("work/imp3/lead/FIN4.npz")
def five(M,i):
    n=len(i); r=lambda k:M[k][i].reshape(n,78,5); a=dict(o=r("o")[:,:,0].copy(),h=r("h").max(2),l=r("l").min(2),c=r("c")[:,:,-1].copy(),v=r("v").sum(2))
    for q in np.nonzero(X["half"][i])[0]:
        for k in "ohlc": a[k][q,42:]=np.nan
    return a
out=np.zeros((len(dy),2))
for j,(p,c) in enumerate(zip(X["P"],(2e-4,5e-4))): i=np.nonzero(p["L"]["c"][:,0]!=1.)[0]; out[i,j]=U.run(five(p["L"],i),five(X["SPY"],i),cost=c,n_bars=np.where(X["half"][i],42,78))["net"]
r=out.mean(1)
for a,b in(("2010-04-09","2016-01-01"),("2016-01-01","2025-01-01"),("2025-01-01","2026-04-01"),("2010-04-09","2026-04-01")): q=(dy>=D(a))&(dy<D(b)); print(a[:4],"shipped code",(100*r[q].mean()).round(3),"minute engine",(100*Z["new"][q].mean()).round(3),"corr",np.corrcoef(r[q],Z["new"][q])[0,1].round(3))
