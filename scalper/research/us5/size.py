"""1) stocks with the money that is left on fund nights (development years). 2) what a size above 100 % would cost if 0.3 % a day had to come from size alone"""
import sys; sys.path[:0]=["work/r4/final"]; import numpy as np
a=np.load("work/r4/lead_acct.npz"); o=np.load("work/r4/final/out_dev_V2.npz"); print(o.files); ix={d:i for i,d in enumerate(a["days"])}; j=np.array([ix.get(d,-1) for d in o["days"]]); w=np.where(j>=0,np.abs(a["wF"])[j],0); left=np.where(w>0,1-np.minimum(w,1),0); g=np.r_[0,(np.nan_to_num(o["night"])*left)[:-1]]; y=o["days"].astype("datetime64[Y]").astype(int)+1970; v=o["t"]&np.isfinite(o["live"])
print("left-over money, %/day:",[round(100*g[v&m].mean(),4) for m in(y<2021,y>2020)])
z=np.load("work/r4/final/final_series.npz"); r=z["fund"]+z["night"]; yy=z["day"].astype("datetime64[Y]").astype(int)+1970; rng=np.random.default_rng(5); borrow=.06/252
def dd(x): e=np.cumprod(1+x); return (e/np.maximum.accumulate(np.r_[1,e])[1:]-1).min()
base=r[yy>2016]
for exp in(.0020,.0024):
    for goal in(None,.0030):
        s=1. if goal is None else (goal-borrow)/(exp-borrow); x=base-base.mean()+exp; lev=lambda q:s*q-(s-1)*borrow; i=rng.integers(0,len(x)-21,(6000,36)); p=lev(x[(i[:,:,None]+np.arange(21)).reshape(6000,-1)]); e=np.cumprod(np.maximum(1+p,0),1); m=(e/np.maximum.accumulate(e,1)).min(1)-1; y1=e[:,251]-1
        print(f"expected {100*exp:.2f} size {s:.2f}: mean {100*lev(x).mean():.2f} | history worst day {100*lev(r).min():.0f}% max drawdown {100*dd(lev(r)):.0f}% | 3 years P(DD<-40) {(m<-.4).mean():.2f} P(<-60) {(m<-.6).mean():.2f} | losing year {(y1<0).mean():.2f} year worse than -50% {(y1<-.5).mean():.2f}")
