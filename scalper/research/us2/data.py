"""minute matrices + daily total returns -> input dict of m2.run. real=False builds 3x / -3x minute bars from the index ETF (before the 3x ETFs existed)"""
import numpy as np, polars as pl, glob, os
KEYS=("TQQQ","SQQQ","SOXL","SOXS","QQQ","SPY")
def mats(root,tks,d0=None,d1=None):
    fs=[f for f in sorted(glob.glob(f"{root}/*.parquet")) if (d0 is None or os.path.basename(f)[:7]>=d0) and (d1 is None or os.path.basename(f)[:7]<=d1)]
    x=pl.concat([pl.scan_parquet(f).filter(pl.col("ticker").is_in(list(tks))).select("ticker","t","open","high","low","close",pl.col("volume").cast(pl.Float64)) for f in fs]).collect()
    z=pl.from_epoch(pl.col("t"),time_unit="ms").dt.replace_time_zone("UTC").dt.convert_time_zone("America/New_York"); x=x.with_columns(z.dt.date().alias("d"),(z.dt.hour().cast(pl.Int32)*60+z.dt.minute().cast(pl.Int32)-570).alias("m")).filter((pl.col("m")>=0)&(pl.col("m")<390)); O={}
    for t in tks:
        y=x.filter(pl.col("ticker")==t)
        if not len(y): continue
        d,i=np.unique(y["d"].to_numpy().astype("datetime64[D]"),return_inverse=True); M={k:np.full((len(d),390),np.nan) for k in"ohlcv"}
        for k,q in zip("ohlcv",("open","high","low","close","volume")): M[k][i,y["m"].to_numpy()]=y[q].to_numpy()
        ok=np.isfinite(M["c"]).sum(1)>=60; O[t]=dict(d=d[ok],**{k:v[ok] for k,v in M.items()})
    return O
def clean(M,half):
    """fill gaps: close carried forward, o = next traded open (last price after the last trade); on half days everything after 13:00 is the last price"""
    o,h,l,c,v=(M[k].copy() for k in"ohlcv"); 
    for i in np.nonzero(half)[0]:
        for z in(o,h,l,c,v): z[i,210:]=np.nan
    f=np.argmax(np.isfinite(o),1); a=np.arange(len(o)); c[:,0]=np.where(np.isnan(c[:,0]),o[a,f],c[:,0])
    for j in range(1,390): g=np.isnan(c[:,j]); c[g,j]=c[g,j-1]
    for z in(h,l): g=np.isnan(z); z[g]=c[g]
    o[:,389]=np.where(np.isnan(o[:,389]),c[:,389],o[:,389])
    for j in range(388,-1,-1): g=np.isnan(o[:,j]); o[g,j]=o[g,j+1]
    return dict(o=o,h=h,l=l,c=c,v=np.nan_to_num(v))
def halfdays(M,day):
    """13:00 closes: only in July, November and December, almost no QQQ volume after 13:05"""
    v=np.nan_to_num(M["v"]); mo=day.astype("datetime64[M]").astype(int)%12+1; return (v[:,215:385].sum(1)<.18*v[:,:205].sum(1))&np.isin(mo,(7,11,12))
def ret(root,s,day):
    z=np.load(f"{root}/{s}.npz"); i=np.searchsorted(z["d"],day); ok=(i<len(z["d"]))&(z["d"][np.minimum(i,len(z["d"])-1)]==day); p=np.where(ok,z["adj"][np.minimum(i,len(z["d"])-1)],np.nan); return p
def build(m1,daily,d0=None,d1=None,cut=None,real=True,alias=None,rf=None):
    alias=alias or {}; need=list(KEYS if real else ("QQQ","SMH","SPY"))+list(alias); R=mats(m1,need,d0,d1)
    for a,b in alias.items():                                       # e.g. QQQQ -> QQQ
        if a in R: k=~np.isin(R[a]["d"],R[b]["d"]) if b in R else np.ones(len(R[a]["d"]),bool); Y={z:np.concatenate([R[b][z],R[a][z][k]]) if b in R else R[a][z] for z in("d",)+tuple("ohlcv")}; o=np.argsort(Y["d"]); R[b]={z:v[o] for z,v in Y.items()}
    day=np.intersect1d(R["QQQ"]["d"],R["SPY"]["d"])
    if cut is not None: day=day[(day>=cut[0])&(day<cut[1])]
    dq=ret(daily,"QQQ",day); day=day[np.isfinite(dq)]
    if real: day=day[np.all([np.isin(day,R[t]["d"]) for t in("TQQQ","SQQQ")],0)]
    pick=lambda t:{k:R[t][k][np.searchsorted(R[t]["d"],day)] for k in"ohlcv"}; half=halfdays(pick("QQQ"),day); X=dict(day=day,half=half,ok={},on={}); n=len(day); last=np.where(half,209,389); a=np.arange(n)
    def onr(M,s): p=ret(daily,s,day); return np.r_[0,p[1:]/p[:-1]]/(M["c"][a,last]/M["o"][:,0])-1
    for t in("QQQ","SPY"): X[t]=clean(pick(t),half)
    p=ret(daily,"QQQ",day); X["qtr"]=p/p[0]; z=np.load(f"{daily}/QQQ.npz"); X["qhist"]=z["adj"][z["d"]<day[0]][-199:]/p[0]          # earlier daily closes, only for the moving averages
    if real:
        for t in("TQQQ","SQQQ","SOXL","SOXS"):
            i=np.isin(day,R[t]["d"]); M={k:np.full((n,390),1. if k!="v" else 0.) for k in"ohlcv"}; j=np.searchsorted(R[t]["d"],day[i]); c=clean({k:R[t][k][j] for k in"ohlcv"},half[i])
            for k in"ohlcv": M[k][i]=c[k]
            X[t]=M; X["on"][t]=onr(M,t); X["ok"][t]=i&np.isfinite(X["on"][t])
        for t,iv in(("TQQQ","SQQQ"),("SOXL","SOXS")): X["ok"][t]&=np.isin(day,R[iv]["d"]); X["on"][t]=np.nan_to_num(X["on"][t])
    else:
        for u,t,iv in(("QQQ","TQQQ","SQQQ"),("SMH","SOXL","SOXS")):
            i=np.isin(day,R[u]["d"]) if u in R else np.zeros(n,bool); M={k:np.full((n,390),1. if k!="v" else 0.) for k in"ohlcv"}
            if i.any():
                c=clean({k:R[u][k][np.searchsorted(R[u]["d"],day[i])] for k in"ohlcv"},half[i])
                for k in"ohlcv": M[k][i]=c[k]
            on=onr(M,u); X["ok"][t]=i&np.isfinite(on); on=np.nan_to_num(on); O=M["o"][:,:1]; drag=(2*(rf(day) if rf is not None else np.full(n,.02))+.0095)/252
            for q,s in((t,3.),(iv,-3.)):
                lv=lambda k:1+s*((1+on[:,None])*M[k]/O-1)-(drag if s>0 else 0*drag)[:,None]; Z={k:np.maximum(lv(k),.01) for k in"oc"}; hi,lo=np.maximum(lv("h"),.01),np.maximum(lv("l"),.01); Z["h"],Z["l"]=(hi,lo) if s>0 else (lo,hi); Z["v"]=M["v"]; X[q]=Z
                if s>0: X["on"][t]=Z["o"][:,0]-1
    return X
