import pandas as pd,numpy as np,re
R='/tmp/claude-0/s/003151423616/scratchpad/r6/'; D=R+'raw/events/'
X=pd.read_parquet(R+'sealed/events.parquet'); L=pd.read_csv(D+'lives.csv',keep_default_na=False,parse_dates=['start','end']).set_index('ent')
T=pd.read_parquet(D+'titles.parquet')
dead=L[L.end<pd.Timestamp('2026-11-30')]
g={e:x for e,x in X.groupby('ent')}
none=[]
for e,l in dead.iterrows():
    x=g[e]; w=x[x.date>l.end-pd.Timedelta(days=40)]
    d=w[w.ev_delisting_spot>0].date; s=w[w.ev_token_swap_or_rename>0].date; b=w[w.evb_pair_removed>0].date
    if not len(d) and not len(s): none.append((e,l.start.date(),l.end.date(),[str(q.date()) for q in b]))
print(len(dead),len(none))
for n in none:
    print('\n##',*n); sy=n[0].split('#')[0]; en=pd.Timestamp(n[2])
    q=T[(T.day>=en-pd.Timedelta(days=45))&(T.day<=en+pd.Timedelta(days=200))&(T.title.str.contains(r'(?<![A-Za-z0-9])'+sy+r'(?![A-Za-z0-9])')|T.tickers_from_body.str.contains(r'\b'+sy+r'\b'))]
    for r in q[(q.catalog!=93)].head(9).itertuples(): print('   ',r.day.date(),r.title[:120],'|',r.classes[:34],'|',(sy in r.tickers),'|',sy in r.tickers_from_body,'|',n[0] in r.ents)
