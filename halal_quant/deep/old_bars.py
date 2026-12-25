"""1999-01..2013-09 one-minute archives -> one row per ticker and day (raw prices, delisted names included). usage: old_bars.py OUT TMP WORKER N"""
import sys, os, time, subprocess, duckdb
OUT, TMP, W, N = sys.argv[1], sys.argv[2], int(sys.argv[3]), int(sys.argv[4])
URL = "https://huggingface.co/datasets/mito0o852/OHLCV-1m/resolve/main/data/ohlcv_{}.parquet"
months = [f"{y}-{m:02d}" for y in range(1999, 2014) for m in range(1, 13) if f"{y}-{m:02d}" <= "2013-09"][::-1]
os.makedirs(OUT, exist_ok=True); os.makedirs(TMP, exist_ok=True)
at = lambda n, a, b=960: f"arg_min(open,m) filter(where m between {a} and {b}) {n}"
SQL = """copy (
 with b as materialized (select ticker, et::date d, (date_part('hour',et)*60+date_part('minute',et))::int m, open, high, low, close, volume
   from (select ticker, (timestamp::timestamptz at time zone 'America/New_York') et, open, high, low, close, volume from '{f}'))
 select ticker, d, arg_min(open,m) filter(where m between 570 and 960) o, max(high) filter(where m between 570 and 960) h, min(low) filter(where m between 570 and 960) l, arg_max(close,m) filter(where m between 570 and 960) c,
   sum(volume) filter(where m between 570 and 960) v, sum(volume*(high+low+close)/3) filter(where m between 570 and 960) dv, count(*) filter(where m between 570 and 960) n, min(m) filter(where m>=570) fm, max(m) filter(where m<=960) lm,
   arg_max(close,m) filter(where m between 240 and 569) pre_c, sum(volume) filter(where m between 240 and 569) pre_v, arg_max(close,m) filter(where m>960) post_c, sum(volume) filter(where m>960) post_v,
   arg_max(close,m) filter(where m between 961 and 990) ah30_c, sum(volume) filter(where m between 961 and 990) ah30_v, """ + ', '.join([at('p0935', 575), at('p1000', 600), at('p1030', 630), at('p1200', 720), at('p1530', 930), at('p1550', 950)]) + """
 from b group by 1,2 having dv>=2e5 and c>=0.5 order by 1,2) to '{o}' (format parquet, compression zstd)"""
con = duckdb.connect(); con.execute(f"load icu; set timezone='UTC'; set threads=1; set memory_limit='2800MB'; set preserve_insertion_order=false; set temp_directory='{TMP}/spill{W}'")
for mth in months[W::N]:
    o = f"{OUT}/{mth}.parquet"
    if os.path.exists(o): continue
    f = f"{TMP}/{mth}.parquet"; t = time.time()
    for k in range(5):
        if subprocess.run(["curl", "-sfL", "--retry", "3", "-o", f, URL.format(mth)]).returncode == 0: break
        time.sleep(4 * (k + 1))
    t1 = time.time()
    try: con.execute(SQL.format(f=f, o=o + ".tmp")); os.replace(o + ".tmp", o); print(mth, f"dl {t1-t:.0f}s agg {time.time()-t1:.0f}s", flush=True)
    except Exception as e: print('FAILED', mth, str(e)[:200], flush=True)
    if os.path.exists(f): os.remove(f)
