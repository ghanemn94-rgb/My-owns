import os,glob,json,numpy as np,pandas as pd,warnings;warnings.simplefilter('ignore')
R='/tmp/claude-0/s/003151423616/scratchpad/r6/raw/coinbase';S=R+'/../../sealed'
P={p['id']:p for p in json.load(open(R+'/products.json'))};print(len(P))
rows=[]
for i in P:
    f=f'{R}/candles/{i}.csv'
    if not os.path.exists(f): print('no file',i);continue
    d=pd.read_csv(f)
    if not len(d): rows.append((i,P[i]['status'],0));continue
    t=pd.to_datetime(d.time,unit='s');g=t.diff().dt.days
    rows.append((i,P[i]['status'],len(d),t.iloc[0].date(),t.iloc[-1].date(),int((g-1).clip(lower=0).sum()),int(g.max()) if len(d)>1 else 0,(d.time%86400).max(),t.duplicated().sum(),(d.high<d[['open','close','low']].max(axis=1)).sum(),(d.close<=0).sum(),(d.volume<=0).sum(),d.close.max()/d.close.min()))
x=pd.DataFrame(rows,columns='id status n first last miss maxgap mod dup badhl nonpos zerovol range'.split());x.to_csv(R+'/check/products.csv',index=False)
pd.set_option('display.width',220);pd.set_option('display.max_rows',500)
print(x.status.value_counts());print('empty',x[x.n==0].id.tolist())
print(x[['mod','dup','badhl','nonpos','zerovol']].sum())
u=x[x.id.str.endswith('-USD')]
print('gaps in USD books');print(u[u.miss>0].sort_values('miss',ascending=False).to_string())
print('online but ends early');print(x[(x.status=='online')&(pd.to_datetime(x['last'])<'2026-11-30')].to_string())
print('delisted but alive at end');print(x[(x.status=='delisted')&(pd.to_datetime(x['last'])>='2026-11-28')].to_string())
