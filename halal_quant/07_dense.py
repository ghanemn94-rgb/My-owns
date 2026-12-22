"""Dense minute cubes: DIR/YYYY.npy float32 [stock-day, 390, 5] = o,h,l,c,v (raw prices, NaN = no trade that minute) and DIR/YYYY_ix.parquet (d, sid). 2015-2020 -> minute_design, 2021+ -> minute_oos."""
import sys, os, glob, numpy as np, pandas as pd, duckdb
R = os.environ.get('HQ_ROOT', '/tmp/claude-0/s/634671056335/scratchpad'); mp = pd.read_parquet(f'{R}/minute/map.parquet')
for y in map(int, sys.argv[1:]):
    O = f"{R}/{'minute_design' if y <= 2020 else 'minute_oos'}"; os.makedirs(O, exist_ok=True); ix = mp[mp.d.dt.year == y].sort_values(['d', 'sid']).reset_index(drop=True); fs = sorted(glob.glob(f'{R}/minute/{y}-*.parquet')); key = pd.Series(np.arange(len(ix)), index=pd.MultiIndex.from_frame(ix[['t', 'sid']]))
    X = np.lib.format.open_memmap(f'{O}/{y}.npy.tmp', 'w+', 'float32', (len(ix), 390, 5)); X[:] = np.nan
    for f in fs: b = pd.read_parquet(f); r = key.reindex(pd.MultiIndex.from_arrays([b.t.values.astype('int32'), b.sid.values])).values; ok = np.isfinite(r); r = r[ok].astype('int64'); m = b.m.values[ok]; X[r, m] = b[['o', 'h', 'l', 'c', 'v']].values[ok]; print(f[-15:-8], len(b), 'unmatched', (~ok).sum(), flush=True) if (~ok).any() else None
    n = np.isfinite(X[:, :, 3]).sum(1); X.flush(); os.replace(f'{O}/{y}.npy.tmp', f'{O}/{y}.npy'); ix.assign(nmin=n)[['d', 't', 'sid', 'ticker', 'nmin']].to_parquet(f'{O}/{y}_ix.parquet'); print(y, X.shape, 'median minutes', np.median(n), 'months', len(fs), 'empty', (n == 0).sum(), flush=True)
