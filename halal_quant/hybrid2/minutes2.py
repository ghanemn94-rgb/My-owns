"""Extra clock prices from the minute archives: 09:31-09:34, 09:40, 15:40, 15:45, last trade before 09:28, lows after 09:35, volume share of the first and the last minute.
python3 minutes2.py get 2005-01 2013-09      one small file per month in work/hyb2/exec/mb (about 15-40 s a month; the archive month is deleted again). Months after 2020-12 are refused until FROZEN_HYBRID2.json exists
python3 minutes2.py map old|design|nineties  -> matrices [day, stock], split-adjusted like the panel, in work/hyb2/exec/mm_<era>/<key>.npy; execution.clock(D, key) opens them
Rows are matched to panel cells by the day's own fingerprint (raw close, open, high, low), so no ticker table is needed; v0 / v16 = share of the day's volume in the minute bars 09:30 / 16:00. Row t of p.... = known at that clock time of day t; l5 / l25 = lowest trade 09:36-09:39 / 09:36-09:59; l31 = 09:32-09:34"""
import os, sys, glob, time, subprocess; HERE = os.path.dirname(os.path.abspath(__file__)); sys.path[:0] = [HERE]
import numpy as np, pandas as pd, duckdb, lab as B; W = f'{B.OUT}/exec'; URL = 'https://huggingface.co/datasets/mito0o852/OHLCV-1m/resolve/main/data/ohlcv_{}.parquet'; at = lambda n, s, e=960: f'arg_min(open,m) filter(where m between {s} and {e}) {n}'
CK = dict(p0931=571, p0932=572, p0933=573, p0934=574, p0935=575, p0940=580, p1000=600, p1540=940, p1545=945, p1550=950, p1555=955); KEYS = ['pre28', 'pre30'] + list(CK) + ['l5', 'l25', 'l31', 'h0', 'l0', 'c0', 'c59']
SQL = """copy (with b as (select ticker, et::date d, (date_part('hour',et)*60+date_part('minute',et))::int m, open, high, low, close, volume from (select ticker, (timestamp::timestamptz at time zone 'America/New_York') et, open, high, low, close, volume from '{f}'))
 select ticker, d, arg_min(open,m) filter(where m between 570 and 960)::float o, max(high) filter(where m between 570 and 960)::float h, min(low) filter(where m between 570 and 960)::float l, arg_max(close,m) filter(where m between 570 and 960)::float c, sum(volume) filter(where m between 570 and 960)::float v,
 arg_max(close,m) filter(where m between 240 and 567)::float pre28, arg_max(close,m) filter(where m between 240 and 569)::float pre30, max(volume) filter(where m=570)::float v0, max(high) filter(where m=570)::float h0, min(low) filter(where m=570)::float l0, arg_max(close,m) filter(where m=570)::float c0, """ + ', '.join(at(k, m) for k, m in CK.items()) + """,
 min(low) filter(where m between 576 and 579)::float l5, min(low) filter(where m between 576 and 599)::float l25, min(low) filter(where m between 572 and 574)::float l31, arg_max(close,m) filter(where m between 570 and 959)::float c59, max(volume) filter(where m=960)::float v16, max(high) filter(where m=960)::float h16, min(low) filter(where m=960)::float l16
 from b group by 1,2 having c>=1 and v*c>=1e6 order by d, ticker) to '{o}' (format parquet, compression zstd)"""
def get(a, b):
    if b > '2020-12' and not os.path.exists(B.FROZEN2): raise SystemExit('months after 2020-12 are locked until FROZEN_HYBRID2.json exists')
    os.makedirs(f'{W}/mb', exist_ok=True); os.makedirs(f'{W}/tmp', exist_ok=True); con = duckdb.connect(); con.execute(f"load icu; set timezone='UTC'; set threads=1; set memory_limit='2500MB'; set preserve_insertion_order=false; set temp_directory='{W}/tmp/sp{a}'")
    for m in [f'{y}-{k:02d}' for y in range(int(a[:4]), int(b[:4]) + 1) for k in range(1, 13) if a <= f'{y}-{k:02d}' <= b]:
        o, f, t = f'{W}/mb/{m}.parquet', f'{W}/tmp/{m}.parquet', time.time()
        if os.path.exists(o): continue
        for k in range(5):
            if subprocess.run(['curl', '-sfL', '-A', 'research client', '--speed-limit', '300000', '--speed-time', '6', '--retry', '3', '--retry-all-errors', '--retry-delay', '1', '-o', f, URL.format(m)]).returncode == 0: break
            time.sleep(5 * (k + 1))
        try: con.execute(SQL.format(f=f, o=o + '.tmp')); os.replace(o + '.tmp', o); print(m, round(time.time() - t), 's', flush=True)
        except Exception as e: print('FAILED', m, str(e)[:300], flush=True)
        if os.path.exists(f): os.remove(f)
def link(era):
    D = B.load(era); d = D['dates']; T, N = np.asarray(D['c']).shape; p = f"{B.S}/{B.P.DIR[era]}"; G = {k: np.load(f'{p}/{k}.npy', mmap_mode='r') for k in 'o h l c raw_c'.split()}; cr = np.asarray(D['c']); Q = {k: np.full((T, N), np.nan, 'f4') for k in KEYS + ['v0', 'v16']}; hit = tot = 0; a0, a1 = [pd.Timestamp(x) for x in B.X.WIN[era]]
    for f in sorted(glob.glob(f'{W}/mb/*.parquet')):
        m = pd.Timestamp(os.path.basename(f)[:7] + '-01')
        if m > a1 or m < a0 - pd.Timedelta('32D'): continue
        q = pd.read_parquet(f); q['t'] = d.searchsorted(pd.to_datetime(q.d)); q = q[q.t < T]; q = q[d[q.t.values] == pd.to_datetime(q.d).values]; q['key'] = np.round(q.c.astype(float) * 100).astype(int); t0, t1 = q.t.min(), q.t.max() + 1; rc = np.asarray(G['raw_c'][t0:t1], float); t, j = np.where(np.isfinite(rc) & (np.asarray(D['adv'][t0:t1]) >= 2e6)); x = pd.DataFrame(dict(t=t + t0, j=j, rc=rc[t, j])); k0 = np.round(x.rc * 100).astype(int); x = pd.concat([x.assign(key=k0 + k) for k in (-1, 0, 1)]); z = x.merge(q, on=['t', 'key']); g = lambda k: np.asarray(G[k])[z.t.values, z.j.values].astype(float); c = g('c'); ok = np.abs(z.c / z.rc - 1) < 1e-5 + .00006 / z.rc
        for k in 'ohl': ok &= np.abs(g(k) / c - z[k] / z.c) < 3e-5 + 1e-4 / z.rc
        z = z[ok].drop_duplicates(['t', 'j']); hit += len(z); tot += len(t); i = z.t.values, z.j.values; s = cr[i] / z.c.values
        for k in KEYS: Q[k][i] = z[k].values * s
        for k in ('v0', 'v16'): Q[k][i] = z[k].values / z.v.values
    r = Q['p0935'] / np.asarray(D['p0935']) - 1; print(era, 'stock-days', tot, 'matched', round(hit / max(tot, 1), 4), '| 09:35 price equals the panel', round(float((np.abs(r[np.isfinite(r)]) < 1e-4).mean()), 4)); os.makedirs(f'{W}/mm_{era}', exist_ok=True)
    for k, v in Q.items(): np.save(f'{W}/mm_{era}/{k}.npy', v)
if __name__ == '__main__': get(*sys.argv[2:4]) if sys.argv[1] == 'get' else link(sys.argv[2])
