import pandas as pd,sys
D='/tmp/claude-0/s/003151423616/scratchpad/r6/raw/events/'
T=pd.read_parquet(D+'titles.parquet')
pd.set_option('display.width',250)
rx=sys.argv[1]; a=pd.Timestamp(sys.argv[2]) if len(sys.argv)>2 else pd.Timestamp('2017'); b=pd.Timestamp(sys.argv[3]) if len(sys.argv)>3 else pd.Timestamp('2027')
q=T[T.title.str.contains(rx,regex=True)&(T.day>=a)&(T.day<=b)]
for r in q.itertuples(): print(r.release_time_utc.strftime('%Y-%m-%d %H:%M'),r.catalog,r.code[:8],r.title[:170],'|',r.classes,'/',r.subclass,'|',r.tickers,'|',r.tickers_from_body[:80],'|',r.ents[:80])
