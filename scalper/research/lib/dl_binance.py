"""usage: dl_binance.py <market um|spot> <interval|fundingRate> <outdir> <symfile|comma list>  -> one parquet per symbol"""
import sys,os,io,zipfile,json,concurrent.futures as cf,time
import requests,polars as pl
sys.path.insert(0,os.path.dirname(__file__))
from list_syms import ls
mk,itv,out,syms=sys.argv[1:5]
os.makedirs(out,exist_ok=True)
base="https://data.binance.vision/"
root={"um":"data/futures/um/monthly/","spot":"data/spot/monthly/"}[mk]
names=["t","o","h","l","c","v","ct","qv","n","tbv","tbq","ig"]
syms=json.load(open(syms))if syms.endswith(".json") else syms.split(",")
def get(key):
    for a in range(5):
        try:
            r=requests.get(base+key,timeout=60)
            if r.status_code==200: return r.content
            if r.status_code==404: return None
        except Exception: pass
        time.sleep(1+a*2)
    return None
def parse(b):
    z=zipfile.ZipFile(io.BytesIO(b)); raw=z.read(z.namelist()[0])
    hdr=not raw[:1].isdigit()
    if itv=="fundingRate":
        d=pl.read_csv(io.BytesIO(raw),has_header=True); d.columns=["t","ih","fr"][:len(d.columns)]
        return d.select(pl.col("t").cast(pl.Int64),pl.col("ih").cast(pl.Float32),pl.col("fr").cast(pl.Float64))
    d=pl.read_csv(io.BytesIO(raw),has_header=hdr,infer_schema_length=0)
    d.columns=names
    d=d.select(pl.col("t").cast(pl.Int64),*[pl.col(x).cast(pl.Float64) for x in "ohlc"],pl.col("qv").cast(pl.Float32),pl.col("n").cast(pl.Float64).cast(pl.Int32),pl.col("tbq").cast(pl.Float32))
    return d.with_columns(pl.when(pl.col("t")>10**14).then(pl.col("t")//1000).otherwise(pl.col("t")).alias("t"))
def one(s):
    f=f"{out}/{s}.parquet"
    if os.path.exists(f): return s,-1
    pre=f"{root}{itv}/{s}/" if itv=="fundingRate" else f"{root}klines/{s}/{itv}/"
    keys=[k for k in ls(pre) if k.endswith(".zip")]
    with cf.ThreadPoolExecutor(6) as ex: bs=list(ex.map(get,keys))
    miss=[k for k,b in zip(keys,bs) if b is None]
    ds=[parse(b) for b in bs if b]
    if not ds: return s,0
    d=pl.concat(ds).unique("t").sort("t"); d.write_parquet(f)
    if miss: print("MISSING",miss,flush=True)
    return s,len(d)
if __name__=="__main__":
    t0=time.time();n=0
    with cf.ThreadPoolExecutor(5) as ex:
        fu={ex.submit(one,s):s for s in syms}
        for f in cf.as_completed(fu):
            n+=1
            try: r=f.result()
            except Exception as e: print("ERR",fu[f],repr(e),flush=True);continue
            if n%25==0: print(n,len(syms),r,round(time.time()-t0),flush=True)
    print("DONE",n,round(time.time()-t0))
