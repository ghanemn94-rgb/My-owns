import pandas as pd,re,collections
D='/tmp/claude-0/s/003151423616/scratchpad/r6/raw/events/'
T=pd.read_parquet(D+'titles.parquet'); L=pd.read_csv(D+'lives.csv',keep_default_na=False,parse_dates=['start','end'])
P=set(L.sym)
nm=collections.Counter()
for t in T.title:
    for m in re.finditer(r'((?:[A-Z][\w.\'’-]*|[a-z]+\.[a-z]+)(?: (?:[A-Z0-9][\w.\'’-]*|of|the))*) \(([A-Z0-9]{2,10})\)',t):
        s=m.group(2); n=m.group(1)
        n=re.sub(r'^(Binance|Introducing|Will|List|Lists|Support|the|The|Add|Adds|Buy|Trade|Completes|Completed|Introduces|Launches|Upcoming|Update|Integration|of|and|for|Wallet Maintenance|Bitcoin and) ','',n)
        for _ in range(4): n=re.sub(r'^(Binance|Introducing|Will|List|Lists|Support|the|The|Add|Adds|Buy|Trade|Completes|Completed|Introduces|Launches|Upcoming|Integration|of|and|for) ','',n)
        if s in P and len(n)>3: nm[(n,s)]+=1
bad={'Network','Token','Protocol','Coin','Network Upgrade'}
rows=[]
names={n:s for (n,s),c in sorted(nm.items(),key=lambda x:x[1])}
print(len(names))
CP={n:re.compile(r'(?<![\w])'+re.escape(n)+r'(?![\w])') for n in names}
for r in T.itertuples():
    if r.subclass in('stock_or_index','leveraged_token','alpha_removal'): continue
    have={a.split(':')[0] for a in r.tickers.split()}
    for n,s in names.items():
        if n in bad or s in have: continue
        if n in r.title and CP[n].search(r.title): rows.append((s,n,r.day,r.catalog,r.title,r.classes,r.tickers,r.code))
Q=pd.DataFrame(rows,columns='s n day cat title cls tk code'.split()).sort_values('n',key=lambda x:-x.str.len()).drop_duplicates(['s','code'])
print(len(Q),Q.n.value_counts().head(40).to_dict())
Q.to_pickle('names.pkl')
q=Q[~Q.s.isin(['BTC','ETH','BNB'])&(Q.cat!=93)]
for r in q.sort_values(['s','day']).itertuples(): print(r.s,'<',r.n,'|',r.day.strftime('%y%m%d'),r.title[:150],'|',r.cls[:30],'|',r.tk[:50])
