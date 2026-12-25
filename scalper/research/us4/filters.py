import sys; sys.path[:0]=["lib","work/r4","work/r4/tug","work/r4/final"]; import numpy as np, warnings; warnings.simplefilter("ignore")
from xs4 import load; import night_core as NC
z=np.load("work/r4/final/out_dev.npz"); days,live,idle,n,pool,t,W=[z[k] for k in("days","live","idle","night","pool","t","W")]; y=days.astype("datetime64[Y]").astype(int)+1970; sh=lambda x:np.r_[0,x[:-1]]
P=load("data/xs"); j=int(np.nonzero(P.tk=="SPY")[0][0]); c=np.asarray(P.c[:,j]).astype(float); D=len(c); ma=np.array([np.nanmean(c[max(0,i-199):i+1]) for i in range(D)]); roll=lambda x,k:np.r_[np.full(k,np.nan),np.convolve(x,np.ones(k)/k,"valid")[:-1]]    # rows up to d-1 only: night d-1 -> d is stored at d-1 and known at d
don=c/np.asarray(P.pc[:,j])-1; vol20=np.array([np.nanstd(don[max(0,i-19):i+1]) for i in range(D)])
F={"always":np.ones(D,bool),"SPY above its 200-day mean":c>ma,"pool's nights up over 63 days":roll(pool,63)>0,"book's nights up over 63 days":roll(n,63)>0,"SPY 20-day vol below 1.5 %":vol20<.015,"SPY up over 63 days":np.r_[np.zeros(63,bool),c[63:]>c[:-63]],"SPY up today":don>0}
m=lambda r:f"{100*r.mean():.3f} SR {r.mean()/r.std()*252**.5:.2f} DD {100*(np.cumprod(1+r)/np.maximum.accumulate(np.r_[1,np.cumprod(1+r)])[1:]-1).min():.0f}"
v=t&np.isfinite(live)
for k,f in F.items():
    r=live+sh(n*idle*f); print(f"{k:34s} on {f[t].mean():.2f} | 2017-20 {m(r[v&(y<2021)])} | 2021-24 {m(r[v&(y>=2021)])} | per night on/off bp {1e4*n[t&idle&f].mean():.1f}/{1e4*n[t&idle&~f].mean() if (t&idle&~f).any() else np.nan:.1f} |"," ".join(f"{q}:{100*r[v&(y==q)].mean():.3f}" for q in range(2017,2025)))
for s in(.5,.75,1.,1.25,1.5): r=live+sh(n*idle)*s; print("size of the stock part",s,"| 2017-20",m(r[v&(y<2021)]),"| 2021-24",m(r[v&(y>=2021)]))
sv=np.minimum(1,.02/np.array([np.nanstd(n[max(0,i-20):i]) if i>25 else .02 for i in range(D)])); r=live+sh(n*idle*sv); print("stock part scaled to 2 %/night volatility",m(r[v&(y<2021)]),"|",m(r[v&(y>=2021)]))
