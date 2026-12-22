"""US 1m universe -> per month: 1m bars for key ETFs/megacaps; 5m RTH bars + premarket agg + daily for all liquid tickers"""
import sys,os,polars as pl,subprocess,time,concurrent.futures as cf
base="https://huggingface.co/datasets/mito0o852/OHLCV-1m/resolve/main/data/ohlcv_%s.parquet"
KEY=["SPY","QQQ","TQQQ","SQQQ","SOXL","SOXS","IWM","DIA","UPRO","SPXL","TNA","GLD","GDX","NUGT","SLV","UVXY","VXX","NVDA","TSLA","AAPL","MSFT","AMZN","META","FB","GOOGL","AMD","NFLX","COIN","MSTR","PLTR","SMCI","AVGO","IBIT","TLT","XLE","XLF","SMH","NVDL","TSLL","BITO","FNGU","LABU"]
os.makedirs("data/us1m",exist_ok=True);os.makedirs("data/us5m",exist_ok=True);os.makedirs("data/usday",exist_ok=True)
def run(m):
    f5=f"data/us5m/{m}.parquet"
    if os.path.exists(f5): return m,"skip"
    raw=f"data/us_raw/{m}.parquet"
    r=subprocess.run(["curl","-sfL","--retry","5","--retry-delay","3","-o",raw,base%m])
    if r.returncode: return m,"ERR curl %d"%r.returncode
    d=pl.scan_parquet(raw).with_columns(pl.col("timestamp").dt.convert_time_zone("America/New_York").alias("ts"))
    d.filter(pl.col("ticker").is_in(KEY)).with_columns((pl.col("timestamp").dt.epoch("ms")).alias("t")).select("ticker","t","open","high","low","close",pl.col("volume").cast(pl.Float32)).sort("ticker","t").collect().write_parquet(f"data/us1m/{m}.parquet")
    d=d.with_columns(pl.col("ts").dt.date().alias("d"),(pl.col("ts").dt.hour().cast(pl.Int32)*60+pl.col("ts").dt.minute().cast(pl.Int32)).alias("mm"))
    rth=d.filter((pl.col("mm")>=570)&(pl.col("mm")<960))
    day=rth.sort("timestamp").group_by("ticker","d").agg(pl.col("open").first().alias("o"),pl.col("high").max().alias("h"),pl.col("low").min().alias("l"),pl.col("close").last().alias("c"),pl.col("volume").sum().alias("v"),(pl.col("volume")*pl.col("close")).sum().alias("dv"),pl.len().alias("nb")).collect()
    pm=d.filter(pl.col("mm")<570).group_by("ticker","d").agg(pl.col("volume").sum().alias("pmv"),pl.col("high").max().alias("pmh"),pl.col("low").min().alias("pml")).collect()
    day=day.join(pm,on=["ticker","d"],how="left"); day.write_parquet(f"data/usday/{m}.parquet")
    liq=day.filter((pl.col("dv")>20e6)&(pl.col("c")>3)).group_by("ticker").agg(pl.len().alias("k")).filter(pl.col("k")>=2)["ticker"].to_list()
    b=rth.filter(pl.col("ticker").is_in(liq)).with_columns((pl.col("mm")//5*5).cast(pl.Int16).alias("m5")).sort("timestamp").group_by("ticker","d","m5").agg(pl.col("open").first().alias("o"),pl.col("high").max().alias("h"),pl.col("low").min().alias("l"),pl.col("close").last().alias("c"),pl.col("volume").sum().cast(pl.Float32).alias("v")).sort("ticker","d","m5").collect()
    b.write_parquet(f5); os.remove(raw)
    return m,len(liq),len(b)
if __name__=="__main__":
    ms=[f"{y}-{k:02d}" for y in range(2016,2027) for k in range(1,13)]; ms=[m for m in ms if m<="2026-03"][::-1]
    t0=time.time()
    with cf.ThreadPoolExecutor(2) as ex:
        for r in ex.map(run,ms): print(r,round(time.time()-t0),flush=True)
