import sys,re,pandas as pd
D='/tmp/claude-0/s/003151423616/scratchpad/r6/raw/events/'; sys.path.insert(0,D)
from bodytext import text
T=pd.read_parquet(D+'titles.parquet')
for k in sys.argv[2:]:
    for r in T[T.code.str.startswith(k)].itertuples():
        print('#####',r.release_time_utc,r.title,'|',r.classes,'|',r.tickers,'|',r.tickers_from_body,'|',r.upg_date_body); print((text(r.code) or 'NO BODY')[:int(sys.argv[1])])
