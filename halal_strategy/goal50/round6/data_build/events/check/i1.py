import pandas as pd,re,sys
D='/tmp/claude-0/s/003151423616/scratchpad/r6/raw/events/'
sys.path.insert(0,D); import classify as K
T=pd.read_parquet(D+'titles.parquet')
q=T[T.subclass=='network_integration'].sort_values('day')
print(len(q))
for r in q.itertuples():
    t=K.clean(r.title)
    m=re.search(r' on .*?(Network|Chain|Arbitrum|One|Optimism|Base|Solana|Starknet|zkSync|Era|Avalanche)?',t)
    rest=t[t.find(' on ')+4:] if ' on ' in t else ''
    if re.search(r'\band\b|,',rest) : print(r.day.date(),r.code[:12],t,'|',r.tickers)
