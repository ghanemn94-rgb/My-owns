"""Stream monthly 1-minute archives (all US tickers that traded, incl. later-delisted) -> one row per ticker/day.

Prices are RAW (unadjusted) and tickers are the ones that traded on the day. Each month is downloaded, aggregated, deleted.
usage: 01_build_bars.py OUTDIR TMPDIR WORKER NWORKERS
"""
import sys, os, time, subprocess, duckdb
OUT, TMP, W, N = sys.argv[1], sys.argv[2], int(sys.argv[3]), int(sys.argv[4])
URL = "https://huggingface.co/datasets/mito0o852/OHLCV-1m/resolve/main/data/ohlcv_{}.parquet"
months = [f"{y}-{m:02d}" for y in range(2013, 2027) for m in range(1, 13) if "2013-10" <= f"{y}-{m:02d}" <= "2026-03"]
os.makedirs(OUT, exist_ok=True); os.makedirs(TMP, exist_ok=True)

def orb(k):  # opening-range breakout, long only: buy stop at range high, protective stop at range low, else exit at close
    return f"""
 br{k} as (select b.ticker,b.d,min(m) bm from b join a using(ticker,d) where a.dv>=3e6 and m>={570+k} and m<=930 and b.high>a.orh{k} group by 1,2),
 en{k} as (select b.ticker,b.d,m bm,greatest(a.orh{k},b.open) e, b.low<=a.orl{k} samebar from b join br{k} r on b.ticker=r.ticker and b.d=r.d and b.m=r.bm join a on a.ticker=b.ticker and a.d=b.d),
 st{k} as (select b.ticker,b.d,min(b.m) sm,arg_min(least(a.orl{k},b.open),b.m) sx from b join en{k} e on b.ticker=e.ticker and b.d=e.d join a on a.ticker=b.ticker and a.d=b.d where b.m>e.bm and b.m<=960 and b.low<=a.orl{k} group by 1,2),
 o{k} as (select e.ticker,e.d,e.bm orb{k}_m,e.e orb{k}_e, case when samebar then a.orl{k} when s.sm is not null then s.sx else a.c end orb{k}_x, (samebar or s.sm is not null) orb{k}_stopped
          from en{k} e left join st{k} s using(ticker,d) join a on a.ticker=e.ticker and a.d=e.d)"""

SQL = """copy (
 with b as materialized (select ticker, et::date d, (date_part('hour',et)*60+date_part('minute',et))::int m, open, high, low, close, volume
   from (select ticker, (timestamp::timestamptz at time zone 'America/New_York') et, open, high, low, close, volume from '{f}')),
 a as materialized (select ticker, d,
   arg_min(open,m) filter(where m between 570 and 960) o,
   max(high) filter(where m between 570 and 960) h, min(low) filter(where m between 570 and 960) l,
   arg_max(close,m) filter(where m between 570 and 960) c,
   sum(volume) filter(where m between 570 and 960) v,
   sum(volume*(high+low+close)/3) filter(where m between 570 and 960) dv,
   count(*) filter(where m between 570 and 960) n, min(m) filter(where m>=570) fm, max(m) filter(where m<=960) lm,
   arg_max(close,m) filter(where m between 240 and 569) pre_c, sum(volume) filter(where m between 240 and 569) pre_v,
   arg_max(close,m) filter(where m>960) post_c, sum(volume) filter(where m>960) post_v,
   arg_min(open,m) filter(where m between 575 and 960) p0935, arg_min(open,m) filter(where m between 600 and 960) p1000,
   arg_min(open,m) filter(where m between 630 and 960) p1030, arg_min(open,m) filter(where m between 720 and 960) p1200,
   arg_min(open,m) filter(where m between 930 and 960) p1530, arg_min(open,m) filter(where m between 950 and 960) p1550,
   max(high) filter(where m between 570 and 574) orh5, min(low) filter(where m between 570 and 574) orl5, sum(volume) filter(where m between 570 and 574) orv5,
   max(high) filter(where m between 570 and 599) orh30, min(low) filter(where m between 570 and 599) orl30, sum(volume) filter(where m between 570 and 599) orv30
   from b group by 1,2 having dv>=2e5 and c>=0.5),""" + orb(5) + "," + orb(30) + """
 select a.*, o5.* exclude(ticker,d), o30.* exclude(ticker,d) from a left join o5 using(ticker,d) left join o30 using(ticker,d) order by a.ticker,a.d
) to '{o}' (format parquet, compression zstd)"""

con = duckdb.connect(); con.execute("load icu; set timezone='UTC'; set threads=1; set memory_limit='3500MB'; set preserve_insertion_order=false")
con.execute(f"set temp_directory='{TMP}/spill{W}'")
for mth in months[W::N]:
    o = f"{OUT}/{mth}.parquet"
    if os.path.exists(o): continue
    f = f"{TMP}/{mth}.parquet"; t = time.time()
    for k in range(4):
        if subprocess.run(["curl", "-sfL", "--retry", "3", "-o", f, URL.format(mth)]).returncode == 0: break
        time.sleep(3 * (k + 1))
    t1 = time.time(); con.execute(SQL.format(f=f, o=o + ".tmp")); os.replace(o + ".tmp", o); os.remove(f)
    print(mth, f"dl {t1-t:.0f}s agg {time.time()-t1:.0f}s", flush=True)
