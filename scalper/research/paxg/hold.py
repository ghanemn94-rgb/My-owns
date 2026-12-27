import numpy as np, polars as pl
O="/tmp/claude-0/s/079399616019/scratchpad/gold_all/"
p=pl.read_parquet(O+"paxg1m.parquet").filter(pl.col("n")>0).with_columns(d=pl.from_epoch("t",time_unit="ms").dt.date()).group_by("d").agg(pl.col("c").last()).sort("d")
D,C=p["d"].to_numpy().astype("datetime64[D]"),p["c"].to_numpy(); print(D[0],C[0],D[-1],C[-1],len(C))
r=np.r_[0,C[1:]/C[:-1]-1]
def dd(x): e=np.cumprod(1+x); return 100*(e/np.maximum.accumulate(e)-1).min()
Y=D.astype("datetime64[Y]").astype(int)+1970
for y in range(2020,2027):
    k=Y==y; x=r[k]; print(y,k.sum(),*[f"{w:.2f}: {100*(np.prod(1+w*x)-1):+.1f}% fall {dd(w*x):.0f} |" for w in(1,.5,.3)],f"mean/day {100*x.mean():+.3f}")
n=(D[-1]-D[0]).astype(int)
for w in(1,.7,.5,.3): x=w*r; print("all",w,f"mean/day {100*x.sum()/n:+.4f} cagr {100*(np.prod(1+x)**(365.25/n)-1):+.1f} fall {dd(x):.1f} days>=.3%: {(x>=.003).mean():.2f}")
k=np.argmax(np.maximum.accumulate(C)/C); i=np.argmax(C[:k+1]); print("peak",D[i],C[i],"low",D[k],C[k])
g=pl.read_parquet(O+"d_GC_F.parquet").sort("d"); c=g["c"].drop_nulls().to_numpy(); print("GC fall",round(100*(c/np.maximum.accumulate(c)-1).min(),1))
print("0.3%/day a year:",round(100*(1.003**365-1)))
