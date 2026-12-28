import pandas as pd,sys
D='/tmp/claude-0/s/003151423616/scratchpad/r6/raw/events/'
T=pd.read_parquet(D+'titles.parquet')
for c in sys.argv[1:]:
    q=T[T.classes.str.contains(c)]; print('=====',c,len(q))
    for r in q.itertuples(): print(r.release_time_utc.strftime('%y%m%d'),r.title[:230],'|',r.classes.replace(c,'*')[:40],r.phase[:3],'|',r.tickers.replace(':main','').replace(':token','').replace(':paren',''),'|',str(r.title_date)[:10] if pd.notna(r.title_date) else '')
