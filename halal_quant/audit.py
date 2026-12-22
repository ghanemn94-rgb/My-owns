import sys, numpy as np, pandas as pd
S = sys.argv[1] + '/'; m = pd.read_parquet(S + 'meta.parquet'); d = pd.DatetimeIndex(pd.read_parquet(S + 'dates.parquet').d); z = np.load(S + 'screen.npz'); adv = z['adv']; mx = np.nan_to_num(np.nanmax(np.nan_to_num(adv), 0)); end = d[-1] - pd.Timedelta('16D')
g = m[m['last'] < end]; print('securities that vanished, by year (peak ADV>20M):', g[mx[g.index] > 2e7]['last'].dt.year.value_counts().sort_index().to_dict())
q = g[mx[g.index] > 3e8]; print(', '.join(f"{t}:{l:%y-%m}" for t, l in zip(q.ticker, q['last'])))
