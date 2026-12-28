import pandas as pd,numpy as np
pd.set_option('display.width',280); pd.set_option('display.max_columns',50); pd.set_option('display.max_rows',400)
S='../../../sealed/'; z=np.load(S+'coins.npz'); ent=pd.Index(z['ent'].astype(str)); cal=pd.DatetimeIndex(z['cal']).as_unit('ns'); c=z['c']; qv=z['qv']; h=np.isfinite(c)
d=pd.read_parquet(S+'positioning.parquet'); d['date']=d.date.astype('datetime64[ns]')
K=pd.read_parquet('../klines_raw.parquet'); K['date']=pd.to_datetime(K.open_time,unit='ms').astype('datetime64[ns]'); K=K[(K.quote_volume>0)&~K.sym.str.contains('SETT')]
AL={'1000XECUSDT':'XEC','1000BTTCUSDT':'BTTC','DODOXUSDT':'DODO','RAYSOLUSDT':'RAY','LUNA2USDT':'LUNA'}; K['tk']=[AL.get(s,s[:-4]) for s in K.sym]
H=pd.DataFrame([(cal[i],ent[j]) for i,j in zip(*np.nonzero(h))],columns=['date','ent']); H['tk']=H.ent.str.split('#').str[0]
j=K[['date','tk','sym']].merge(H,on=['date','tk']); q=j.merge(d[['date','ent']],on=['date','ent'],how='outer',indicator=True); print('expected rows',len(j),'file',len(d),q._merge.value_counts().to_dict()); print(q[q._merge!='both'].groupby('ent').size())
age=np.cumsum(h,0); LQ=pd.DataFrame(qv).rolling(30,min_periods=25).median().values; EL=h&(age>=90)&(LQ>=3e6); last=np.array([np.flatnonzero(h[:,k])[-1] for k in range(h.shape[1])]); dead=last<len(cal)-6; yr=cal.year.values
I,J=cal.get_indexer(d.date),ent.get_indexer(d.ent); Z={}
for x in ['fut_qv','funding_day','premium_close','oi_usd','ls_all','ls_top_pos','taker_ratio']: M=np.zeros(h.shape,bool); M[I,J]=d[x].notna(); Z[x]=M
for x in Z:
    print(x,{y:f"{(Z[x]&EL)[yr==y].any(0).sum()}/{EL[yr==y].any(0).sum()} ({100*(Z[x]&EL)[yr==y].sum()/EL[yr==y].sum():.0f})" for y in range(2019,2027)})
print('dead',dead.sum(),'with data',(Z['fut_qv'].any(0)&dead).sum(),'eligible on such a day',((Z['fut_qv']&EL).any(0)&dead).sum(),'dead eligible since 2020',(EL[yr>=2020].any(0)&dead).sum())
# given a live perp: share missing for coins that die within 365 days vs the others
rem=last[None,:]-np.arange(len(cal))[:,None]; soon=dead[None,:]&(rem<=365)
for x in ['funding_day','oi_usd','ls_all','ls_top_pos','taker_ratio']:
    L=Z['fut_qv']; print(x,'missing given perp: dies within a year vs others %',{y:tuple(round(100*(L&~Z[x]&g)[yr==y].sum()/max((L&g)[yr==y].sum(),1),2) for g in (soon,~soon)) for y in range(2020,2027)})
print('perp given eligible: dies within a year vs others %',{y:tuple(round(100*(Z['fut_qv']&EL&g)[yr==y].sum()/max((EL&g)[yr==y].sum(),1),1) for g in (soon,~soon)) for y in range(2019,2027)})
# which ents have funding / oi holes while perp live
f=d[d.funding_day.isna()]; print('funding holes',f.groupby('ent').date.agg(['min','max','size']).sort_values('size',ascending=False).head(12).to_string())
f=d[d.oi_usd.isna()&(d.date>='2021-12-01')]; print('oi holes',f.groupby('ent').date.agg(['min','max','size']).sort_values('size',ascending=False).head(12).to_string())
# perp end vs spot end, dead coins
e=d.groupby('ent').date.max(); g=pd.Series(cal[last],ent).reindex(e.index); lag=(g-e).dt.days; print('spot days left after last perp row, dead coins',lag[pd.Series(dead,ent).reindex(e.index)].describe().round(1).to_dict()); print('alive coins without a perp at the end',[(k,str(e[k].date())) for k in e.index if not dead[ent.get_loc(k)] and lag[k]>0])
