"""second pass: 1m RTH bars for top-60 first-5min relative-volume names each day. out: {data|locked}/usrv1m/<m>.parquet + usrv_c/<m> (candidates)"""
import sys,os,polars as pl,subprocess,time,concurrent.futures as cf,glob
base="https://huggingface.co/datasets/mito0o852/OHLCV-1m/resolve/main/data/ohlcv_%s.parquet"
root=lambda m:"locked" if m>="2025" else "data"
for r in("data","locked"):
    os.makedirs(r+"/usrv1m",exist_ok=True)
allm=sorted(os.path.basename(f)[:-8] for r in("data","locked") for f in glob.glob(r+"/us5m/*.parquet"))
def cands(m):
    i=allm.index(m); ms=allm[max(0,i-1):i+1]
    day=pl.concat([pl.read_parquet(f"{root(x)}/usday/{x}.parquet") for x in ms]).sort("ticker","d").with_columns(pl.col("c").shift(1).over("ticker").alias("pc"))
    tr=pl.max_horizontal(pl.col("h")-pl.col("l"),(pl.col("h")-pl.col("pc")).abs(),(pl.col("l")-pl.col("pc")).abs())
    day=day.with_columns(pl.when((pl.col("o")/pl.col("pc")>1.8)|(pl.col("o")/pl.col("pc")<0.55)).then(pl.col("h")-pl.col("l")).otherwise(tr).alias("tr"))
    day=day.with_columns(pl.col("tr").rolling_mean(14).shift(1).over("ticker").alias("atr"),pl.col("v").rolling_mean(14).shift(1).over("ticker").alias("adv"),pl.col("dv").rolling_mean(14).shift(1).over("ticker").alias("addv"))
    f=pl.concat([pl.read_parquet(f"{root(x)}/us5m/{x}.parquet").filter(pl.col("m5")==570).select("ticker","d",pl.col("v").alias("v5"),pl.col("o").alias("o5"),pl.col("h").alias("h5"),pl.col("l").alias("l5"),pl.col("c").alias("c5")) for x in ms]).sort("ticker","d")
    f=f.with_columns(pl.col("v5").rolling_mean(14).shift(1).over("ticker").alias("av5")).with_columns((pl.col("v5")/pl.col("av5")).alias("rv"))
    f=f.join(day.select("ticker","d","atr","adv","addv","pc","pmv","pmh","pml"),on=["ticker","d"]).filter((pl.col("d").dt.strftime("%Y-%m")==m)&(pl.col("o5")>5)&(pl.col("adv")>5e5)&(pl.col("atr")>0.3)&pl.col("rv").is_finite()&(pl.col("rv")>0.8))
    return f.with_columns(pl.col("rv").rank(descending=True).over("d").alias("rk")).filter(pl.col("rk")<=60)
def run(m):
    out=f"{root(m)}/usrv1m/{m}.parquet"
    if os.path.exists(out): return m,"skip"
    g=cands(m); 
    if len(g)==0: return m,"nocand"
    raw=f"data/us_raw/{m}_2.parquet"
    r=subprocess.run(["curl","-sfL","--retry","5","--retry-delay","3","-o",raw,base%m])
    if r.returncode: return m,"ERR"
    d=pl.scan_parquet(raw).filter(pl.col("ticker").is_in(g["ticker"].unique().to_list())).with_columns(pl.col("timestamp").dt.convert_time_zone("America/New_York").alias("ts")).with_columns(pl.col("ts").dt.date().alias("d"),(pl.col("ts").dt.hour().cast(pl.Int32)*60+pl.col("ts").dt.minute().cast(pl.Int32)-570).cast(pl.Int16).alias("m")).filter((pl.col("m")>=0)&(pl.col("m")<390)).select("ticker","d","m",*[pl.col(x).alias(x[0]) for x in["open","high","low","close"]],pl.col("volume").cast(pl.Float32).alias("v")).collect()
    d=d.join(g.select("ticker","d"),on=["ticker","d"],how="semi").sort("ticker","d","m"); g.write_parquet(f"{root(m)}/usrv1m/cand_{m}.parquet".replace("usrv1m/cand_","usrv_c_")); d.write_parquet(out); os.remove(raw); return m,len(g),len(d)
if __name__=="__main__":
    t0=time.time()
    with cf.ThreadPoolExecutor(2) as ex:
        for r in ex.map(run,[m for m in allm[::-1]]): print(r,round(time.time()-t0),flush=True)
    print("DONE")
