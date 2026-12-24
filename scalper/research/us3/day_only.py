"""lead idea: same signal, but buy the next morning instead of holding overnight (no gap risk, a stop can work). dev years only"""
import sys; sys.path[:0]=["work/imp3/lead"]
import e3,numpy as np,pickle; X=pickle.load(open("work/imp3/dev.pkl","rb")); d=X["day"]; n=len(d); a=np.arange(n); H=d<np.datetime64("2021-01-01"); w=e3.signal(X); k=386
def both(nm,r): e3.stats(d,r,nm); print("      2016-20",{q:round(v,2) for q,v in e3.stats(d[H],r[H],show=False).items() if q in("mean","sr","dd","worst")}," 2021-24",{q:round(v,2) for q,v in e3.stats(d[~H],r[~H],skip=0,show=False).items() if q in("mean","sr","dd","worst")})
def day(j,m,stop=None,ref="open"):
    p=X["P"][j]; L=p["L"]; F=e3.fill(X,j,k); E=L["o"][:,m]; r=F/E-1; x=np.zeros(n,bool)
    if stop is not None:
        for i in range(n):
            if not p["ok"][i] or not np.isfinite(stop[i]): continue
            for q in range(m+4,e3.kk(X,k)[i]-1,5):
                if L["c"][i,q]/E[i]<1-stop[i]: r[i]=L["o"][i,q+2]/E[i]-1; break
    return np.where(p["ok"],r-2*p["cl"],0.)          # bought and sold every signal day
both("base",e3.run(X)); mom=[e3.mom_unit(X,j)[0] for j in(0,1)]
for m in(1,5,30,60):
    u=[day(j,m) for j in(0,1)]; h=np.vstack([np.zeros(2),w[:-1]]); R=np.column_stack([h[:,j]*u[j]+(1-h[:,j])*mom[j] for j in(0,1)]); both(f"day only from minute {m}",R.mean(1))
for s in(1.,1.5,2.):
    u=[day(j,1,s*X["P"][j]["sig"]) for j in(0,1)]; R=np.column_stack([h[:,j]*u[j]+(1-h[:,j])*mom[j] for j in(0,1)]); both(f"day only, stop {s} sigma",R.mean(1))
own=np.column_stack([(e3.ibs_etf(X,j,k)<.3) for j in(0,1)])*1.; sp=((e3.ibs(X,X["SPY"],k)<.3)[:,None]&(own==0))*1.; ho=np.vstack([np.zeros(2),own[:-1]]); hs=np.vstack([np.zeros(2),sp[:-1]])
on=[e3.run(X,w=np.where(np.arange(2)[None]==9,0,own),parts=True)[1]["sleeves"]][0]; u=[day(j,1) for j in(0,1)]; mix=np.column_stack([np.where(hs[:,j]>0,u[j],on[:,j]) for j in(0,1)]); both("own: overnight, SPY-only: next open",mix.mean(1))
