import pandas as pd
D='/tmp/claude-0/s/003151423616/scratchpad/r6/raw/events/'
E=pd.read_parquet(D+'events_long.parquet'); T=pd.read_parquet(D+'titles.parquet').set_index('code')
q=T.sample(230,random_state=2027)
for r in q.itertuples(): print(r.day.strftime('%y%m%d'),r.catalog,'|',r.title[:190],'|',r.classes.replace('_',''),'/',r.subclass,'|',r.tickers.replace(':main','').replace(':token','').replace(':paren',''),'|',r.tickers_from_body[:60])
