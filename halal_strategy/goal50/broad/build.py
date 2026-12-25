# Full-market panel 2011..2026-01-28 from the raw Dolt file: liquid names only, splits inferred from the prices themselves (checked against the split table later)
import duckdb,numpy as np,pandas as pd,time; t0=time.time()
c=duckdb.connect(); c.execute("set threads=2; set memory_limit='6GB'"); import os; Q=os.environ['HALAL_DATA']; f=f"'{Q}/dolt/ohlcv.parquet'"
# keep symbols that were ever reasonably liquid: median daily dollar volume of some calendar quarter >= $5m and price >= 3; plain tickers only (no units, warrants, preferreds)
c.execute(f"create table k as select distinct sym from (select sym,year(date) y,quarter(date) q,median(c*v) dv,median(c) p,count(*) n from {f} group by 1,2,3) where dv>=5e6 and p>=3 and n>=30 and regexp_matches(sym,'^[A-Z]{{1,5}}([.][AB])?$')")
print(c.execute("select count(*) from k").fetchone(),round(time.time()-t0),flush=True)
d=c.execute(f"select date,sym,o,h,l,c,v from {f} where sym in (select sym from k) and c>0 order by sym,date").df(); print(d.shape,round(time.time()-t0),flush=True)
d.to_parquet(Q+'/broad/raw.parquet')
