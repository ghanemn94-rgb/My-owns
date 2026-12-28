import pandas as pd,re,collections
D='/tmp/claude-0/s/003151423616/scratchpad/r6/raw/events/'
T=pd.read_parquet(D+'titles.parquet'); L=pd.read_csv(D+'lives.csv',keep_default_na=False,parse_dates=['start','end'])
P=set(L.sym); print(len(P))
for x in 'REZ BABY CFG PYTH GMX GNS CAKE BEL SHIB LINK WBETH'.split(): print(x,x in P,end='; ')
print()
n=0;rows=[]
for r in T.itertuples():
    have={a.split(':')[0] for a in r.tickers.split()}
    if r.subclass in('stock_or_index','leveraged_token','alpha_removal'): continue
    for m in re.finditer(r'(?<![A-Za-z0-9])([A-Z0-9]{1,12}?)(?:/?(?:USDT|USDC|BUSD|USD))?(?![A-Za-z0-9])',r.title):
        x=m.group(1)
        if x in P and x not in have: rows.append((x,r.day,r.catalog,r.classes,r.title,r.code,r.tickers))
Q=pd.DataFrame(rows,columns='x day cat cls title code tk'.split()).drop_duplicates(['x','code'])
print(len(Q)); print(Q.x.value_counts().head(60).to_dict()); Q.to_pickle('miss.pkl')
