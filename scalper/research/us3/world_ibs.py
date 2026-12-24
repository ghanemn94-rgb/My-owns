"""does the day after a weak close (range position < 0.30) pay more than other days? rule fixed before looking: threshold 0.30, close to close, every index, no cost"""
import json,glob,os,numpy as np
US={"GSPC","IXIC","DJI","RUT","NDX","SOX"}; R={}
for f in sorted(glob.glob("work/imp3/world/raw/*.json")):
    r=json.load(open(f))
    if "timestamp" not in r: continue
    q=r["indicators"]["quote"][0]; d=(np.array(r["timestamp"])//86400).astype("datetime64[D]"); o,h,l,c=(np.array([np.nan if x is None else x for x in q[k]],float) for k in("open","high","low","close"))
    k=np.isfinite(h+l+c)&(h>l)&(c>0)&(c>=l*.999)&(c<=h*1.001); d,h,l,c=d[k],h[k],l[k],c[k]; ret=np.r_[c[1:]/c[:-1]-1,np.nan]; ret[np.abs(ret)>.25]=np.nan; ib=(c-l)/(h-l); v=np.full(len(c),np.nan); p=np.r_[np.nan,ret[:-1]]
    cs=np.r_[0,np.cumsum(np.nan_to_num(p)**2)]; v[20:]=np.sqrt((cs[21:]-cs[1:-20])/20) if len(c)>20 else np.nan; R[os.path.basename(f)[:-5]]=(d,ib,ret,v)
def diff(ib,ret,m):
    k=np.isfinite(ret)&m; a=ret[k&(ib<.3)]; b=ret[k&(ib>=.3)]
    return (np.nan,np.nan,0) if min(len(a),len(b))<100 else (1e4*(a.mean()-b.mean()),(a.mean()-b.mean())/np.sqrt(a.var()/len(a)+b.var()/len(b)),len(a))
D=np.datetime64; PER=[("all",D("1960-01-01"),D("2027-01-01")),("-1999",D("1960-01-01"),D("2000-01-01")),("2000-09",D("2000-01-01"),D("2010-01-01")),("2010-15",D("2010-01-01"),D("2016-01-01")),("2016-20",D("2016-01-01"),D("2021-01-01")),("2021-24",D("2021-01-01"),D("2025-01-01")),("2025-26",D("2025-01-01"),D("2027-01-01"))]
print("extra return next day after weak close, basis points (t)"); print(f"{'':12s}"+"".join(f"{p[0]:>15s}" for p in PER)); T={}
for s,(d,ib,ret,v) in R.items():
    L=[diff(ib,ret,(d>=a)&(d<b)) for _,a,b in PER]; T[s]=L; print(f"{s:12s}"+"".join(f"{x[0]:9.1f} ({x[1]:4.1f})" if x[2] else f"{'-':>15s}" for x in L))
for nm,g in(("non-US",[s for s in R if s not in US]),("US",sorted(US))):
    # pooled by calendar day: average across markets first, so correlated markets do not inflate t
    print(nm,end=" "); 
    for j,(_,a,b) in enumerate(PER):
        x={}; 
        for s in g:
            d,ib,ret,v=R[s]; k=np.isfinite(ret)&(d>=a)&(d<b); 
            if k.sum()<300: continue
            mu=ret[k].mean(); w=(ib[k]<.3); z=(w-w.mean())*(ret[k]-mu)/(w.var())                      # per-day contribution to the difference
            for q,y in zip(d[k],z): x.setdefault(q,[]).append(y)
        if len(x)<200: print("-",end=" | "); continue
        y=np.array([np.mean(q) for q in x.values()]); print(f"{PER[j][0]}: {1e4*y.mean():.1f} (t {y.mean()/y.std()*len(y)**.5:.1f})",end=" | ")
    print()
print("by trailing volatility tercile of each market, non-US, all years:"); 
for q in range(3):
    x=[]; 
    for s in R:
        if s in US: continue
        d,ib,ret,v=R[s]; k=np.isfinite(v); e=np.quantile(v[k],[0,1/3,2/3,1]); m=k&(v>=e[q])&(v<=e[q+1]); x.append(diff(ib,ret,m)[0])
    print(["low","middle","high"][q],"mean",np.nanmean(x).round(1),"bp, positive in",int((np.array(x)>0).sum()),"of",len(x))
