"""US 1m day-matrix loader (RTH 390 minutes) for key tickers + noise-area intraday momentum"""
import polars as pl,numpy as np,glob,os,numba as nb
def mat(tk,ms=None,d0=None,d1=None,root="data/us1m"):
    fs=sorted(glob.glob(root+"/*.parquet")); fs=[f for f in fs if (d0 is None or os.path.basename(f)[:7]>=d0) and (d1 is None or os.path.basename(f)[:7]<=d1)]
    x=pl.concat([pl.scan_parquet(f).filter(pl.col("ticker")==tk) for f in fs]).collect()
    x=x.with_columns(pl.from_epoch(pl.col("t"),time_unit="ms").dt.replace_time_zone("UTC").dt.convert_time_zone("America/New_York").alias("z")).with_columns(pl.col("z").dt.date().alias("d"),(pl.col("z").dt.hour().cast(pl.Int32)*60+pl.col("z").dt.minute().cast(pl.Int32)-570).alias("m")).filter((pl.col("m")>=0)&(pl.col("m")<390))
    d,di=np.unique(x["d"].to_numpy(),return_inverse=True); D=len(d); M={k:np.full((D,390),np.nan) for k in"ohlcv"}
    for k,q in zip("ohlcv",["open","high","low","close","volume"]): M[k][di,x["m"].to_numpy()]=x[q].to_numpy()
    nb_=np.isfinite(M["c"]).sum(1); last=np.array([np.nonzero(np.isfinite(r))[0][-1] for r in M["c"]])
    M["v"]=np.nan_to_num(M["v"]); c=M["c"]
    for j in range(1,390): 
        g=np.isnan(c[:,j]); c[g,j]=c[g,j-1]
    for k in"ohl": g=np.isnan(M[k]); M[k][g]=c[g]
    M["d"]=d; M["last"]=np.minimum(last,389); keep=(nb_>150)&np.isfinite(M["o"][:,0])
    return {k:v[keep] for k,v in M.items()}
@nb.njit
def noise(o,h,l,c,v,last,pc,split,look,mult,step,first,cost,allow_short,stopvwap):
    D=o.shape[0]; ret=np.zeros(D); ntr=np.zeros(D); mv=np.abs(c/o[:,:1]-1)
    for d in range(look,D):
        op=o[d,0]; p=pc[d] if not split[d] else op; ub=max(op,p); lb=min(op,p); pos=0; ent=0.0; pv=0.0; vv=0.0; eq=0.0; L=last[d]
        for m in range(0,L):
            ty=(h[d,m]+l[d,m]+c[d,m])/3; pv+=ty*v[d,m]; vv+=v[d,m]; vw=pv/vv if vv>0 else c[d,m]
            if (m+1)%step!=0 or m+1<first: continue
            s=mv[d-look:d,m].mean()*mult; U=ub*(1+s); B=lb*(1-s); x=c[d,m]; nx=o[d,m+1]; want=pos
            if pos==1 and x<(max(U,vw) if stopvwap else U): want=0
            if pos==-1 and x>(min(B,vw) if stopvwap else B): want=0
            if x>U and (not stopvwap or x>vw): want=1
            elif x<B and allow_short and (not stopvwap or x<vw): want=-1
            if want!=pos:
                if pos!=0: eq+=pos*(nx/ent-1)-cost
                if want!=0: ent=nx; eq-=cost; ntr[d]+=1
                pos=want
        if pos!=0: eq+=pos*(c[d,L]/ent-1)-cost
        ret[d]=eq
    return ret,ntr
def prep(M):
    L=M["last"]; cl=M["c"][np.arange(len(L)),L]; pc=np.r_[np.nan,cl[:-1]]; r=M["o"][:,0]/pc; sp=~((r>0.7)&(r<1.4)); pc=np.where(np.isfinite(pc),pc,M["o"][:,0]); return pc,sp
if __name__=="__main__":
    import sys; sys.path.insert(0,"lib"); from core import stats
    lo,hi=sys.argv[1:3]
    for tk,co in [("SPY",.00005),("QQQ",.00005),("TQQQ",.0002),("SOXL",.0003),("NVDA",.0001),("TSLA",.0001),("IWM",.0001)]:
        M=mat(tk,d0=lo,d1=hi); pc,sp=prep(M)
        for mult in (0.8,1.0,1.3):
            r,n=noise(M["o"],M["h"],M["l"],M["c"],M["v"],M["last"],pc,sp,14,mult,30,30,co,True,True); s=stats(r[14:],252)
            print(tk,mult,len(r),f"day {s['mean_day_pct']:.3f}% SR {s['sharpe']:.2f} DD {s['maxdd_pct']:.0f}% trades/d {n.mean():.2f} win {s['win_days']:.0f}%")
