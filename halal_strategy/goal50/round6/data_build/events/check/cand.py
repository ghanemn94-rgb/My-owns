import pandas as pd,re,os
D='/tmp/claude-0/s/003151423616/scratchpad/r6/raw/events/'
T=pd.read_parquet(D+'titles.parquet'); T['has']=T.code.map(lambda c:os.path.exists(D+f'detail/{c}.json'))
c4=set(open(D+'codes4.txt').read().split())
q=T[T.classes.str.contains('.')&T.subclass.isin(['deriv_margin_loan_delist','pair_removed'])&T.catalog.isin([48,49,93,161,157])]
q=q.assign(nom=q.tickers.str.len()==0,y=q.day.dt.year,in4=q.code.isin(c4))
print(q.groupby(['subclass','y','nom']).agg(n=('code','size'),has=('has','sum'),in4=('in4','sum')).to_string())
for r in q[(q.nom)&(q.subclass=='deriv_margin_loan_delist')].sort_values('day').itertuples(): print(r.day.date(),int(r.has),int(r.in4),r.catalog,r.title[:140])
