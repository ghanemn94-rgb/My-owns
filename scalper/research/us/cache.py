"""cache raw (NaN where no trade) RTH minute matrices 0..389 plus the 16:00 bar for 4 ETFs, dev+holdout"""
import polars as pl,numpy as np,glob,os
fs=sorted(glob.glob("data/us1m/*.parquet"))+sorted(glob.glob("locked/us1m/*.parquet"))
T=["TQQQ","SOXL","SQQQ","SOXS"]
x=pl.concat([pl.scan_parquet(f).filter(pl.col("ticker").is_in(T)).collect() for f in fs])
x=x.with_columns(pl.from_epoch(pl.col("t"),time_unit="ms").dt.replace_time_zone("UTC").dt.convert_time_zone("America/New_York").alias("z")).with_columns(pl.col("z").dt.date().alias("d"),(pl.col("z").dt.hour().cast(pl.Int32)*60+pl.col("z").dt.minute().cast(pl.Int32)-570).alias("m")).filter((pl.col("m")>=0)&(pl.col("m")<395))
d=np.unique(x["d"].to_numpy()); out={"d":d}
for t in T:
    y=x.filter(pl.col("ticker")==t); di=np.searchsorted(d,y["d"].to_numpy())
    for k,q in zip("ohlcv",["open","high","low","close","volume"]):
        A=np.full((len(d),395),np.nan); A[di,y["m"].to_numpy()]=y[q].to_numpy(); out[t+"_"+k]=A
np.savez("work/v_exec/cache.npz",**out)
for t in T:
    c=out[t+"_c"][:,:390]; n=np.isfinite(c).sum(1); yr=d.astype("datetime64[Y]").astype(int)+1970
    print(t,"days",(n>0).sum()); 
    for y in np.unique(yr):
        m=(yr==y)&(n>0); fm=np.isnan(out[t+"_o"][m][:,30:390:30]).mean()
        print("  ",y,"days",m.sum(),"bars/day med",np.median(n[m]),"missing at 30-min marks %.1f%%"%(100*fm),"median px %.2f min %.2f max %.2f"%(np.nanmedian(c[m]),np.nanmin(c[m]),np.nanmax(c[m])),"$vol/day M %.0f"%(np.nanmedian(np.nansum(c[m]*out[t+"_v"][m][:,:390],1))/1e6))
