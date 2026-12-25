# assemble broad.npz: full version in data/, version cut at 2020-12-31 (days and entities) in goal/design/
import numpy as np,pandas as pd,shutil; D=__import__('os').environ['HALAL_DATA']+'/broad/'; z=dict(np.load(D+'wide.npz')); h=dict(np.load(D+'halal.npz'))
# COPY: sessions on which more than half of the liquid names repeat the previous close and dollar volume are holidays filled by the vendor
C0,V0=z['ac'],z['dv']; same=np.zeros(C0.shape,bool); same[1:]=(z['c'][1:]==z['c'][:-1])&(V0[1:]==V0[:-1])&(V0[1:]>2e7); liq0=V0>2e7; bad=same.sum(1)>.5*np.maximum(liq0.sum(1),1); print('copied sessions dropped',[str(x)[:10] for x in z['cal'][bad]])
for k in('ao','ac','c','dv'): z[k]=z[k][~bad]
z['cal']=z['cal'][~bad]; h['ok']=h['ok'][~bad]
cal=pd.DatetimeIndex(z['cal']); ent=z['ent']; ck=h['cik']
r=pd.read_parquet(D+'rev.parquet'); f=pd.read_parquet(D+'frames.parquet'); U=set(ck[ck>0]); R=r[r.tag!='NetIncomeLoss']; R=R[R.cik.isin(U)].groupby(['cik','per']).agg(val=('val','max'),end=('end','max')).reset_index()
a=f[f.tag.isin(['Revenues','RevenueFromContractWithCustomerExcludingAssessedTax','SalesRevenueNet'])&f.cik.isin(U)&f.per.str.fullmatch(r'CY\d{4}')].groupby(['cik','per']).agg(val=('val','max'),end=('end','max')).reset_index(); a['y']=a.per.str[2:].astype(int)
R['y'],R['q']=R.per.str[:4].astype(int),R.per.str[5].astype(int); P=R.pivot(index=['cik','y'],columns='q',values='val'); A=a.set_index(['cik','y'])
x=P.join(A[['val','end']]); x[4]=x[4].fillna(x['val']-x[[1,2,3]].sum(axis=1,min_count=3)); q=x[[1,2,3,4]].stack().rename('v').reset_index(); q.columns=['cik','y','q','v']
E=R.set_index(['cik','y','q']).end; q['end']=pd.to_datetime(q.set_index(['cik','y','q']).index.map(E.to_dict())); m=q.end.isna(); q.loc[m,'end']=pd.to_datetime([A.end.get((c,y)) for c,y in zip(q.cik[m],q.y[m])]); q=q.dropna(subset=['end']); q['t']=q.y*4+q.q
p=q[['cik','t','v']].rename(columns={'v':'p'}); p['t']+=4; q=q.merge(p,on=['cik','t'],how='left'); q['g']=np.where(q.p>0,(q.v/q.p-1).clip(-1,5),np.nan); g1=q[['cik','t','g']].rename(columns={'g':'g1'}); g1['t']+=1; q=q.merge(g1,on=['cik','t'],how='left'); q['acc']=q.g-q.g1; q['use']=q.end+pd.Timedelta(days=100); q=q.sort_values(['use','t'])
def wide(col):
    w=q.dropna(subset=[col]).drop_duplicates(['cik','use'],keep='last').pivot(index='use',columns='cik',values=col); u=w.index.union(cal); w=w.reindex(u).ffill(limit_area=None); s=q.dropna(subset=[col]).drop_duplicates(['cik','use'],keep='last').assign(d=lambda k:k.use.astype('int64')).pivot(index='use',columns='cik',values='d').reindex(u).ffill()
    age=(u.values.astype('datetime64[ns]').astype('int64')[:,None]-s.values)/8.64e13 if s.values.max()>1e17 else (u.values.astype('datetime64[us]').astype('int64')[:,None]-s.values)/8.64e10
    v=np.where(age<=130,w.values,np.nan); v=pd.DataFrame(v,u,w.columns).reindex(cal); c=np.full((len(cal),len(ent)),np.nan,'f4'); ix={k:i for i,k in enumerate(v.columns)}
    for j,k in enumerate(ck):
        if k in ix: c[:,j]=v.values[:,ix[k]]
    return c
G,AC=wide('g'),wide('acc'); print('growth known share of halal-liquid cells',float(np.isfinite(G[h['ok']]).mean()))
o=dict(cal=z['cal'],ent=ent,O=z['ao'],C=z['ac'],P=z['c'],DV=z['dv'],OK=h['ok'],GROW=G,ACC=AC,sic=h['sic'])
np.savez(__import__('os').environ['HALAL_DATA']+'/broad.npz',**o); n=int(cal.searchsorted(pd.Timestamp('2021-01-01'))); k=np.isfinite(o['C'][:n]).sum(0)>=30; W={a:(b[:n][:,k] if b.ndim==2 else b[:n] if a=='cal' else b[k]) for a,b in o.items()}
# prices are split-adjusted with later splits: rescale so that the last design-window price equals the raw price (removes any trace of later splits)
C=W['C']; li=len(C)-1-np.isfinite(C)[::-1].argmax(0); s=W['P'][li,np.arange(C.shape[1])]/C[li,np.arange(C.shape[1])]; W['O']=W['O']*s; W['C']=C*s
np.savez(__import__('os').environ['HALAL_DATA']+'/broad/design_broad.npz',**W); print('design',W['C'].shape,str(W['cal'][-1])[:10],'full',o['C'].shape)
