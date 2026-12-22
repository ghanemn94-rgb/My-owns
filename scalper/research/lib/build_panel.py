"""merge per-symbol parquet into T x N float32 npy panels. usage: build_panel.py <tf minutes> <start> <end(excl)> <outroot> [src um5m] [symfile]"""
import sys,os,json,glob,numpy as np,polars as pl
tf=int(sys.argv[1]);a,b,out=sys.argv[2:5]; src=sys.argv[5] if len(sys.argv)>5 else "um5m"
ms=lambda s:int(np.datetime64(s,"ms").astype(np.int64)); step=tf*60000; t0,t1=ms(a),ms(b); T=(t1-t0)//step; t=t0+np.arange(T)*step
fs=sorted(glob.glob(f"data/{src}/*.parquet")); syms=[]; cols=[]
name={60:"1h",15:"15m",5:"5m",240:"4h",1:"1m"}[tf]; d=f"{out}/{name}"; os.makedirs(d,exist_ok=True)
if len(sys.argv)>6: keep=set(sys.argv[6].split(",")); fs=[f for f in fs if os.path.basename(f)[:-8] in keep]
keepf=[]
for f in fs:
    m=pl.scan_parquet(f).select(pl.col("t").min().alias("a"),pl.col("t").max().alias("b")).collect()
    if m["a"][0]<t1-7*86400000 and m["b"][0]>=t0: keepf.append(f)
N=len(keepf); K=["o","h","l","c","qv","n","tbq"]; buf=[]; fund=[]
for j,f in enumerate(keepf):
    s=os.path.basename(f)[:-8]; syms.append(s)
    x=pl.read_parquet(f).filter((pl.col("t")>=t0)&(pl.col("t")<t1)).with_columns(((pl.col("t")-t0)//step).cast(pl.Int32).alias("i"))
    if tf>5: x=x.group_by("i",maintain_order=True).agg(pl.col("o").first(),pl.col("h").max(),pl.col("l").min(),pl.col("c").last(),pl.col("qv").sum(),pl.col("n").sum(),pl.col("tbq").sum())
    buf.append((x["i"].to_numpy().copy(),{k:x[k].to_numpy().astype(np.float32) for k in K})); g=f"data/funding/{s}.parquet"; q=None
    if os.path.exists(g):
        q=pl.read_parquet(g); ft=(q["t"].to_numpy()+30000)//60000*60000; k=(ft-1-t0)//step; ok=(k>=0)&(k<T); q=(k[ok],q["fr"].to_numpy()[ok].astype(np.float32))
    fund.append(q)
for k in K+["fund"]:
    A=np.full((T,N),np.nan if k!="fund" else 0,np.float32)
    for j in range(N):
        if k=="fund":
            if fund[j] is not None: np.add.at(A[:,j],*fund[j])
        else: A[buf[j][0],j]=buf[j][1][k]
    np.save(f"{d}/{k}.npy",A); del A
np.save(d+"/t.npy",t); json.dump({"syms":syms,"step":step,"start":a,"end":b},open(d+"/meta.json","w")); print(name,T,N)
