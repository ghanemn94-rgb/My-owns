# old against new output: list every cell that changed, by column
import pandas as pd,numpy as np,sys
D='/tmp/claude-0/s/003151423616/scratchpad/r6/'
a=pd.read_parquet(D+'raw/events/check/old/events.parquet').set_index(['date','ent']); b=pd.read_parquet(D+'sealed/events.parquet').set_index(['date','ent'])
print('rows',len(a),len(b),'cols',a.shape[1],b.shape[1],'| rows gone',len(a.index.difference(b.index)),'rows new',len(b.index.difference(a.index)))
n=b.index.difference(a.index); print('new rows by ent',n.get_level_values(1).value_counts().to_dict())
print('new columns',[c for c in b.columns if c not in a.columns])
j=a.index.intersection(b.index); A=a.loc[j]; B_=b.loc[j]
for c in a.columns:
    x,y=A[c].values,B_[c].values; w=~((x==y)|(np.isnan(x)&np.isnan(y)))
    if w.any():
        q=A.index[w]; up=''
        if c.startswith('ev') : 
            up=' +:'+' '.join(f'{e}@{d.date()}' for (d,e),k in zip(q,y[w]>x[w]) if k)[:420]+' -:'+' '.join(f'{e}@{d.date()}' for (d,e),k in zip(q,y[w]<x[w]) if k)[:420]
        print(f'{c}: {w.sum()} cells, ents {len(set(q.get_level_values(1)))}{up}')
m0=pd.read_parquet(D+'raw/events/check/old/events_mkt.parquet').set_index('date'); m1=pd.read_parquet(D+'sealed/events_mkt.parquet').set_index('date')
print('mkt',m0.shape,m1.shape)
for c in m0.columns:
    w=(m0[c]!=m1[c]); 
    if w.any(): print(c,w.sum(),str(w[w].index.min().date()),str(w[w].index.max().date()),'max change',float((m1[c]-m0[c]).abs().max()))
