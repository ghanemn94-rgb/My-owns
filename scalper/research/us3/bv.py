"""validation input: five US 3x pairs that played no part in the design. Builds and saves only, prints day counts, no returns"""
import sys; sys.path[:0]=["work/imp3/lead"]
import e3,numpy as np,pickle,time,glob,os,polars as pl; D=np.datetime64; w=sys.argv[1]; V=(("UPRO","SPXU"),("TNA","TZA"),("TECL","TECS"),("FAS","FAZ"),("UDOW","SDOW")); K=[t for p in V for t in p]
if w=="merge":
    for f in sorted(glob.glob("locked/new1m/*.parquet")):
        g=f"locked/val1m/{os.path.basename(f)}"
        if not os.path.exists(g): a=pl.read_parquet(f).filter(pl.col("ticker").is_in(K)); b=pl.read_parquet(f"locked/all1m/{os.path.basename(f)}").filter(pl.col("ticker").is_in(["SPY","QQQ","QQQQ"])).select(a.columns).cast(dict(a.schema)); pl.concat([a,b]).write_parquet(g)
    print("merged",len(glob.glob("locked/val1m/*")))
else:
    cut={"V1":(D("2010-03-11"),D("2016-01-01")),"V3":(D("2025-01-01"),D("2026-04-01"))}[w]; m=("2010-02","2015-12") if w=="V1" else ("2025-01","2026-03"); X=e3.build("locked/val1m","locked/imp_all",V,m[0],m[1],cut,{"QQQQ":"QQQ"}); pickle.dump(X,open(f"work/imp3/lead/{w}.pkl","wb")); print(w,len(X["day"]),{p["t"]:int(p["ok"].sum()) for p in X["P"]})
