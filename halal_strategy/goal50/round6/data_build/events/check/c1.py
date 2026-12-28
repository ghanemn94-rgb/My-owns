import numpy as np,pandas as pd
R='/tmp/claude-0/s/003151423616/scratchpad/r6/'
z=np.load(R+'sealed/coins.npz',allow_pickle=True)
print({k:(z[k].shape,z[k].dtype) for k in z.files})
cal=pd.to_datetime(z['cal']).normalize(); ent=[str(x) for x in z['ent']]
print(cal[0],cal[-1],len(cal),pd.Series(cal).diff().value_counts().to_dict())
X=pd.read_parquet(R+'sealed/events.parquet'); M=pd.read_parquet(R+'sealed/events_mkt.parquet')
print(X.shape,X.dtypes.value_counts().to_dict(),X.date.dtype,M.shape,M.date.dtype)
print('dup',X.duplicated(['date','ent']).sum(),'ents ok',set(X.ent)==set(ent),'dates in cal',X.date.isin(cal).all(),'inf',np.isinf(X.drop(columns=['date','ent']).values).sum(),np.isinf(M.drop(columns='date').values).sum())
c=pd.DataFrame(z['c'],index=cal,columns=ent); on=c.notna()
st=on.idxmax(); en=on.apply(lambda s:s[s].index.max())
P=X.assign(v=1).pivot(index='date',columns='ent',values='v').reindex(index=cal,columns=ent).notna()
print('panel days without row',(on&~P).sum().sum(),'rows outside trading',(P&~on).sum().sum())
o=(P&~on); 
inside=0;before=0;after=0
for e in ent:
    k=o[e][o[e]].index
    before+=(k<st[e]).sum(); after+=(k>en[e]).sum(); inside+=((k>=st[e])&(k<=en[e])).sum()
print('before',before,'after',after,'gaps inside',inside)
L=pd.read_csv(R+'raw/events/lives.csv',parse_dates=['start','end'],keep_default_na=False).set_index('ent')
print('lives match',(L.start.reindex(ent)==st).all(),(L.end.reindex(ent)==en).all())
d=X.describe().T[['count','min','max','mean']]; pd.set_option('display.width',200,'display.max_rows',200); print(d)
print(M.describe().T[['count','min','max','mean']])
multi=pd.Series([e.split('#')[0] for e in ent]).value_counts(); multi=multi[multi>1]; print(multi)
for s in multi.index: print(s,[(e,st[e].date(),en[e].date()) for e in ent if e.split('#')[0]==s])
