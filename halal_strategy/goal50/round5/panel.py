"""d1.parquet -> coins.npz (all days) and design/coins.npz (cut 2020-12-31). One entity per coin and trading life; USD prices; USDT pair first, BTC pair when no USDT pair trades."""
import numpy as np,pandas as pd,os,sys; import screen; assert hasattr(screen,'DOUBT')
D=os.environ.get('BX','.')+'/'; d=pd.read_parquet(D+'d1.parquet').drop_duplicates(['sym','date']); d=d[d.date<='2026-11-30']; d['q']=d['sym'].str.extract('(USDT|BTC)$')[0]; d['b']=d['sym'].str.replace('(USDT|BTC)$','',regex=True); d=d[d.b.map(lambda b: screen.why(b)=='')]
b=d[d['sym']=='BTCUSDT'].set_index('date'); full=pd.date_range(b.index[0],b.index[-1]); print('BTC days',len(b),'of',len(full)); b=b.reindex(full).ffill()
m=d.q=='BTC'; x=d[m]
for k,r in(('o','o'),('h','c'),('l','c'),('c','c'),('qv','c'),('tbq','c')): d.loc[m,k]=x[k].values*b[r].reindex(x.date).values
d['h']=d[['o','h','c']].max(axis=1); d['l']=d[['o','l','c']].min(axis=1)      # BTC-quoted highs and lows are converted at Bitcoin's close, opens at its open
A=d[d.q=='USDT'].set_index(['b','date']); B=d[m].set_index(['b','date']); one=pd.Timedelta(days=1); pv=pd.MultiIndex.from_arrays([A.index.get_level_values(0),A.index.get_level_values(1)-one]); sw=A.index[pv.isin(B.index)&~pv.isin(A.index)&A.index.isin(B.index)]; print('first USDT days of coins already quoted in BTC',len(sw))
A.loc[sw,['o','h','l']]=B.loc[sw,['o','h','l']].values; A.loc[sw,'h']=np.fmax(A.loc[sw,'h'],A.loc[sw,'c']); A.loc[sw,'l']=np.fmin(A.loc[sw,'l'],A.loc[sw,'c'])          # that day's USDT candle starts mid-day at a placeholder
u=A.combine_first(B)[['o','h','l','c','qv','n','tbq']]                      # price from USDT if present
s=A[['qv','n','tbq']].add(B[['qv','n','tbq']],fill_value=0); u[['qv','n','tbq']]=s.reindex(u.index); u['usdt']=u.index.isin(A.index); u=u[(u.c>0)&(u.o>0)].reset_index().sort_values(['b','date'])
g=u.groupby('b'); gap=g.date.diff().dt.days; jump=(u.o/g.c.shift()); new=(gap>=5)|((gap>=2)&((jump>4)|(jump<.2)))|(jump>8)|(jump<.1); u['life']=new.groupby(u.b).cumsum(); u['e']=u.b+'#'+u.life.astype(int).astype(str); print('splits of a ticker into lives',int(new.sum())); print(u[new][['b','date']].assign(g=gap[new],j=jump[new].round(4)).to_string()[:6000])
E=sorted(u.e.unique()); ix=pd.Index(E); T=len(full); Z={}
for k in('o','h','l','c','qv','n','tbq'): M=np.full((T,len(E)),np.nan); M[full.get_indexer(u.date),ix.get_indexer(u.e)]=u[k].values; Z[k]=M
M=np.zeros((T,len(E)),bool); M[full.get_indexer(u.date),ix.get_indexer(u.e)]=u.usdt.values; Z['usdt']=M; Z['cal']=full.values; Z['ent']=np.array(E)
os.makedirs(D+'full',exist_ok=True); os.makedirs(D+'design',exist_ok=True); np.savez(D+'full/coins.npz',**Z); n=int((full<='2020-12-31').sum()); k=np.isfinite(Z['c'][:n]).sum(0)>0; np.savez(D+'design/coins.npz',**{a:(v[:n][:,k] if v.ndim==2 else v[:n] if a=='cal' else v[k]) for a,v in Z.items()})
L=pd.DataFrame(Z['qv'],full).rolling(30,min_periods=25).median().values; H=np.cumsum(np.isfinite(Z['c']),0); y=full.year.values
for t in(1e6,3e6,1e7): e=(L>=t)&(H>=90); print('eligible at',t,{int(k):int(np.median(e[y==k].sum(1))) for k in sorted(set(y))})
print(Z['c'].shape,'design',n,int(k.sum()))
