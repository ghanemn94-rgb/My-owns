"""FREEZE6 test C: April to December 2026, official Yahoo opens and closes, facts of the day from hourly bars (10:30, 13:30, 14:30, 15:30 instead of 10:00, 13:00, 15:00, 15:45). Fixed coefficients. Opened once.
`python openC.py shape` prints only counts"""
import sys,json,os,glob; sys.path[:0]=["work/r4/final"]; import numpy as np, night_core as NC
from open6 import S,tstat
D64=np.datetime64; ny=lambda t:np.asarray([np.datetime64(x) for x in __import__("pandas").to_datetime(np.asarray(t),unit="s",utc=True).tz_convert("America/New_York").tz_localize(None)])
def main(shape=False):
    names=open("work/r4/final/cand_h.txt").read().split(); st=[n for n in names if n not in("TQQQ","SOXL","SPY")]; F=sorted(glob.glob("locked/y26/d/*.npz")); allt=[os.path.basename(f)[:-4] for f in F]; dd=lambda t:(np.asarray(t)-18000).astype("datetime64[s]").astype("datetime64[D]")
    Z={t:np.load(f) for t,f in zip(allt,F)}; days=np.unique(np.concatenate([dd(Z[t]["t"]) for t in("AAPL","MSFT","IBM","KO")])); n=len(days); A={k:np.full((n,len(allt)),np.nan) for k in("open","close","volume")}
    for j,t in enumerate(allt):
        d=dd(Z[t]["t"]); i=np.searchsorted(days,d); g=(i<n)&(days[np.minimum(i,n-1)]==d)
        for k in A: A[k][i[g],j]=Z[t][k][g]
    dv=A["close"]*A["volume"]; m=np.isfinite(dv); adv=np.vstack([np.full(len(allt),np.nan),NC.rolling_mean(dv,20,10)[:-1]]); rk=np.argsort(np.argsort(-np.nan_to_num(adv,nan=-1),1,kind="stable"),1,kind="stable")+1; age=np.cumsum(m,0)-1; ix=[allt.index(t) for t in st]
    o,c=A["open"][:,ix],A["close"][:,ix]; pc=np.vstack([np.full(len(ix),np.nan),c[:-1]]); on,idr=o/pc-1,c/o-1; vol=NC.volatility(on,idr); B={k:np.full((n,len(names),7),np.nan) for k in("open","high","low","close","volume")}
    for j,t in enumerate(names):
        z=np.load(f"locked/y26/h/{t}.npz"); q=ny(z["t"]); d=q.astype("datetime64[D]"); mi=(q-d).astype("timedelta64[m]").astype(int); b=(mi-570)//60; g=(mi>=570)&(mi<960)&((mi-570)%60==0)&np.isin(d,days)
        for k in B: B[k][np.searchsorted(days,d[g]),j,b[g]]=z[k][g]
    s=slice(0,len(st)); H={k:v[:,s] for k,v in B.items()}; full=np.isfinite(H["close"][:,:,6]).mean(1)>.5; top=rk[:,ix]<=100; pool3=(rk[:,ix]<=300)&(age[:,ix]>=60)&(pc>5)&(vol>.004)&np.isfinite(H["close"][:,:,5]); pool=pool3&top
    today=dict(open=H["open"][:,:,0],p10=H["close"][:,:,0],p13=H["close"][:,:,3],p15=H["close"][:,:,4],now=H["close"][:,:,5],high=np.nanmax(H["high"][:,:,:6],2),low=np.nanmin(H["low"][:,:,:6],2))
    VR=np.nansum(H["volume"][:,:,:6]*H["close"][:,:,:6],2)/adv[:,ix]; X=NC.features(on,idr,today,VR,pool); b=np.array([json.load(open("work/r4/final/night_coef.json"))[k] for k in NC.NAMES])/1e4
    f={t:{k:B[k][:,len(st)+j] for k in B} for j,t in enumerate(("TQQQ","SOXL","SPY"))}; pos=np.column_stack([(np.nanmax(np.where(np.isfinite(v["close"]),v["close"],np.nan)[:,-1:],1)-np.nanmin(v["low"],1))/(np.nanmax(v["high"],1)-np.nanmin(v["low"],1)) for v in f.values()]); idle=(pos>=.3).all(1)
    t=(days>=D64("2026-04-01")); print("days",t.sum(),days[t][[0,-1]],"pool a day",pool[t].sum(1).min(),pool[t].sum(1).max(),"full days",full[t].mean().round(3),"idle",idle[t].mean().round(2))
    if shape: return
    import lightgbm as lgb; k=len(st)+2; so,scl,sn=B["open"][:,k,0],B["close"][:,k,6],B["close"][:,k,5]; spc=np.r_[np.nan,scl[:-1]]; cc=np.nan_to_num(scl/spc-1); lagc=np.r_[0,cc[:-1]]; cs=np.cumsum(lagc); w=lambda q:cs-np.r_[np.zeros(q),cs[:-q]]
    vs=np.r_[np.full(20,.01),[lagc[i-20:i+1].std() for i in range(20,n)]]; ns=np.where(pool3,np.clip(today["now"]/pc-1,-.3,.3),np.nan); M=np.nan_to_num(np.column_stack([so/spc-1,sn/so-1,w(5),w(21),vs,np.nanstd(ns,1)])); X3=NC.features(on,idr,today,VR,pool3); X3=np.concatenate([X3,np.broadcast_to(M[:,None,:],(n,len(ix),6))],-1).astype(np.float32); BM=[lgb.Booster(model_file=f"work/r4/final/tree_model_{q}.txt") for q in(1,2,3)]
    nx=np.full_like(o,np.nan); nx[:-1]=o[1:]; r=nx/c-1; r=np.where(np.abs(r)>1,np.nan,r); cst=2*(.8e-4+.0035/np.where(np.isfinite(c),c,50))+1.2e-4; sh=lambda x:np.r_[0,x[:-1]]
    ew=np.where(pool&full[:,None],1/np.maximum(pool.sum(1,keepdims=True),1),0); pn=(ew*(np.nan_to_num(r)-cst)).sum(1)
    u=np.genfromtxt("/home/user/My-owns/scalper/results/us_daily.csv",delimiter=",",names=True,dtype=None,encoding=None); L=dict(zip(u["date"].astype("datetime64[D]"),u["full"])); live=np.array([L.get(d,np.nan) for d in days]); t[np.nonzero(t)[0][0]]=False; v=t&np.isfinite(live); mo=days.astype("datetime64[M]")
    for lab in("V1","V2"):
        W=np.zeros(o.shape)
        for d in np.nonzero(full&(pool.sum(1)>60)&t)[0] if 0 else np.nonzero(full&(pool.sum(1)>60))[0]: g=np.nonzero(pool[d])[0]; W[d,g[NC.pick(X[d,g]@b if lab=="V1" else np.mean([m.predict(X3[d,g],num_threads=1) for m in BM],0),10)]]=np.arange(10,0,-1)/55
        night=(W*(np.nan_to_num(r)-cst)).sum(1); print("===== C",lab)
        for nm,x in(("10 names, every night",sh(night)),("all 100, equal",sh(pn)),("shipped alone",live),("shipped + night stocks",live+sh(night*idle)),("same, stocks at 3 x cost",live+sh((night-2*(W*cst).sum(1))*idle)),("night stocks part only",sh(night*idle))): print(f"  {nm:26s}",S(x[v]))
        q,p=sh(night)[v],sh(pn)[v]; be=np.cov(q,p)[0,1]/p.var(); al=q-be*p; print(f"  against the same 100: beta {be:.2f}, extra {100*al.mean():.3f}, t {tstat(al):.1f}"); print("  by month",{str(k):(round(100*live[v&(mo==k)].mean(),3),round(100*(live+sh(night*idle))[v&(mo==k)].mean(),3)) for k in np.unique(mo[v])})
        np.savez(f"work/r4/final/out_C_{lab}.npz",days=days,live=live,idle=idle,night=night,pool=pn,t=v,W=W,tk=np.array(st))
if __name__=="__main__": main(len(sys.argv)>1 and sys.argv[1]=="shape")
