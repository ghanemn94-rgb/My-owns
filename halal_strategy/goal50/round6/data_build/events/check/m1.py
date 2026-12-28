import pandas as pd,re,os,sys
D='/tmp/claude-0/s/003151423616/scratchpad/r6/raw/events/'; sys.path.insert(0,D)
from bodytext import text
T=pd.read_parquet(D+'titles.parquet')
q=T[(T.tickers.str.len()==0)&(T.subclass=='deriv_margin_loan_delist')].sort_values('day')
a,b=int(sys.argv[1]),int(sys.argv[2]); n=int(sys.argv[3])
for r in q.iloc[a:b].itertuples():
    t=text(r.code)
    print('\n###',r.day.date(),r.code[:10],r.title); 
    if t is None: print('NOT YET'); continue
    m=re.search(r'Fellow Binancians,?\s*',t); t=t[m.end():] if m else t
    m=re.search(r'\n\s*(Please note|Notes?:)',t); print(t[:min(n,m.start()+200 if m else n)])
