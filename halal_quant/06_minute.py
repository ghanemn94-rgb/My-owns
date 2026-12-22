"""Minute bars (regular session) for every halal-eligible stock-day.
  map : build (d,ticker)->(t,sid column) by exact match of the raw close, for days whose PRIOR close (or same close) passed the halal/liquidity screen
  get : 06_minute.py get WORKER NWORKERS  - stream monthly archives, keep only mapped stock-days
usage: 06_minute.py map | get W N"""
import sys, os, time, subprocess, glob, numpy as np, pandas as pd, duckdb
R = os.environ.get('HQ_ROOT', '/tmp/claude-0/s/634671056335/scratchpad'); OUT = f'{R}/minute'; os.makedirs(OUT, exist_ok=True); URL = "https://huggingface.co/datasets/mito0o852/OHLCV-1m/resolve/main/data/ohlcv_{}.parquet"
if sys.argv[1] == 'map':
    import lib; P = f'{R}/panel'; D = lib.load(design=False); m = D['meta']; d = D['dates']; e = D['elig']; use = e | np.vstack([np.zeros((1, e.shape[1]), bool), e[:-1]]); use &= np.isfinite(D['raw_c'])
    t, j = np.where(use & (d <= pd.Timestamp('2026-03-31'))[:, None]); n = pd.DataFrame({'d': d[t].values, 't': t.astype('int32'), 'sid': m.sid.values[j], 'cik': m.cik.values[j], 'rc': D['raw_c'][t, j]})
    th = pd.read_parquet(f'{P}/ticker_hist.parquet'); con = duckdb.connect(); con.register('n', n); con.register('th', th)
    q = con.execute(f"select n.d, b.ticker, n.t, n.sid, n.rc, b.c, b.dv from n join th using(cik) join read_parquet('{R}/bars/*.parquet') b on b.ticker=th.ticker and b.d=n.d::date").df()
    q['e'] = (q.c / q.rc - 1).abs(); q = q[q.e < .06].sort_values(['e', 'dv'], ascending=[True, False]).drop_duplicates(['d', 'sid']).drop_duplicates(['d', 'ticker']); print('wanted', len(n), 'mapped', len(q), 'exact', (q.e < 1e-4).mean()); q[['d', 'ticker', 't', 'sid']].to_parquet(f'{OUT}/map.parquet', index=False); sys.exit()
W, N = int(sys.argv[2]), int(sys.argv[3]); T = f'{R}/tmpm{W}'; os.makedirs(T, exist_ok=True); con = duckdb.connect(); con.execute(f"load icu; set timezone='UTC'; set threads=1; set memory_limit='2500MB'; set preserve_insertion_order=false; set temp_directory='{T}/spill'")
months = [f'{y}-{k:02d}' for y in range(2014, 2027) for k in range(1, 13) if '2014-07' <= f'{y}-{k:02d}' <= '2026-03']
for mth in months[W::N]:
    o = f'{OUT}/{mth}.parquet'; f = f'{T}/{mth}.parquet'
    if os.path.exists(o): continue
    t0 = time.time()
    for k in range(4):
        if subprocess.run(['curl', '-sfL', '--retry', '3', '-o', f, URL.format(mth)]).returncode == 0: break
        time.sleep(3 * (k + 1))
    t1 = time.time(); con.execute(f"""copy (with w as (select ticker, d::date d, t, sid from '{OUT}/map.parquet' where strftime(d,'%Y-%m')='{mth}'),
      b as (select ticker, (timestamp::timestamptz at time zone 'America/New_York') et, open, high, low, close, volume from '{f}' where ticker in (select ticker from w))
      select w.t::int t, w.sid::bigint sid, (date_part('hour',et)*60+date_part('minute',et)-570)::smallint m, open::float o, high::float h, low::float l, close::float c, volume::float v from b join w on w.ticker=b.ticker and w.d=b.et::date
      where date_part('hour',et)*60+date_part('minute',et) between 570 and 959 order by 1,2,3) to '{o}.tmp' (format parquet, compression zstd)"""); os.replace(o + '.tmp', o); os.remove(f); print(mth, f'dl {t1-t0:.0f}s agg {time.time()-t1:.0f}s {os.path.getsize(o)/1e6:.0f}MB', flush=True)
