import polars as pl, glob, os, json, sys
R="work/final/mr_root"; T=1740787200000; ex=set(json.load(open("work/final/tradfi.json"))); 
for k in ("um5m_dev","um1m_dev"): os.makedirs(f"{R}/{k}",exist_ok=True)
if not os.path.islink(R+"/funding_dev"): os.symlink(os.path.abspath("locked/raw/funding"),R+"/funding_dev")
n=0
for f in sorted(glob.glob("locked/raw/um5m/*.parquet")):
    s=os.path.basename(f)[:-8]; o=f"{R}/um5m_dev/{s}.parquet"
    if s in ex or os.path.exists(o): continue
    d=pl.scan_parquet(f).filter(pl.col("t")>=T).collect()
    if len(d)>10: d.write_parquet(o); n+=1
for f in glob.glob("data/um1m_dev/*.parquet"):
    s=os.path.basename(f); o=f"{R}/um1m_dev/{s}"
    if not os.path.exists(o): pl.scan_parquet("locked/raw/um1m/"+s).filter(pl.col("t")>=T).collect().write_parquet(o)
print("ok",n)
