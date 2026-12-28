"""coverage and hole checks for positioning.parquet (no prices or returns of later days are used)"""
import sys; sys.path.insert(0,'/tmp/claude-0/s/003151423616/scratchpad/r6/raw/positioning')
import build_positioning as b, pandas as pd, numpy as np
pd.set_option('display.width',240); pd.set_option('display.max_columns',60); pd.set_option('display.max_rows',400)
P=b.panel(); d=pd.read_parquet(b.S+'/positioning.parquet'); d['date']=d.date.astype('datetime64[ns]'); cal=P['cal']; h=np.isfinite(P['c']); age=np.cumsum(h,0); LQ=pd.DataFrame(P['qv']).rolling(30,min_periods=25).median().values; EL=h&(age>=90)&(LQ>=3e6)
i=cal.get_indexer(d.date); j=pd.Index(P['ent']).get_indexer(d.ent); assert (i>=0).all() and (j>=0).all() and h[i,j].all(); assert (d.date==d.date.dt.normalize()).all()
last=np.array([np.flatnonzero(h[:,q])[-1] for q in range(h.shape[1])]); dead=last<len(cal)-1-5; yr=cal.year.values
print('panel',len(P['ent']),'dead',dead.sum(),'ever eligible',EL.any(0).sum(),'dead ever eligible',(dead&EL.any(0)).sum(),'dead alive in 2020+ and eligible',(dead&EL[yr>=2020].any(0)).sum())
cols=[c for c in d.columns if c not in('date','ent')]; Z={}
for c in cols: m=np.zeros(h.shape,bool); m[i,j]=d[c].notna().values; Z[c]=m
sh=pd.DataFrame({c:{y:100*(Z[c]&EL)[yr==y].sum()/EL[yr==y].sum() for y in range(2019,2027)} for c in cols}).T.round(1); print('share of eligible coin-days with a value, %'); print(sh.to_string())
print('coins with data / coins eligible in the year (at least one eligible day)')
print(pd.DataFrame({k:{y:f"{(Z[c]&EL)[yr==y].any(0).sum()}/{EL[yr==y].any(0).sum()}" for y in range(2019,2027)} for k,c in [('funding','funding_day'),('oi','oi_usd'),('ls_all','ls_all'),('ls_top','ls_top_pos'),('taker','taker_ratio'),('premium','premium_close'),('fut_qv','fut_qv')]}).to_string())
print('dead coins with data:',{c:int((Z[c].any(0)&dead).sum()) for c in ['funding_day','oi_usd','ls_top_pos','premium_close','fut_qv']},'and eligible on a day with data',{c:int(((Z[c]&EL).any(0)&dead).sum()) for c in ['funding_day','oi_usd','fut_qv']}, '| all coins',{c:int(Z[c].any(0).sum()) for c in ['funding_day','oi_usd','fut_qv']})
L=Z['fut_qv']&EL
print('eligible days with a trading perpetual: missing share % dead vs alive, by year')
for c in ['funding_day','oi_usd','ls_all','ls_top_pos','premium_close']: print(c,{y:tuple(round(100*(L&~Z[c])[yr==y][:,g].sum()/max(L[yr==y][:,g].sum(),1),1) for g in (dead,~dead)) for y in range(2020,2027)})
print('eligible coin-days with a perp, % by dead/alive',{y:tuple(round(100*L[yr==y][:,g].sum()/max(EL[yr==y][:,g].sum(),1),1) for g in (dead,~dead)) for y in range(2020,2027)})
A=pd.read_parquet(b.R+'/metrics_all.parquet'); print('metric days',len(A)); q=A[A.swapped>0]; print('all-account and taker columns swapped (repaired):',q[['sym','date']].values.tolist()); print('rows per day',A.rows.describe().to_string()); r=A[(A.oi_usd_last>0)]; print('oi stamp before 23:00',(r.oi_stamp<'23:00').sum(),'before 12:00',(r.oi_stamp<'12:00').sum()); print('other_day rows',A.other_day.sum())
live=d[d.fut_qv.notna()&(d.date>='2021-12-01')]; mi=live[live.oi_usd.isna()]; print('perp days since 2021-12 without oi',len(mi),'of',len(live)); print(mi.groupby('date').size().sort_values(ascending=False).head(15)); print(mi.groupby('ent').size().sort_values(ascending=False).head(15))
mt=live[live.ls_top_pos.isna()&live.oi_usd.notna()]; print('no top trader ratios',len(mt)); print(mt.groupby(mt.date.dt.to_period('M')).size().to_string())
ta=live[live.taker_ratio.isna()&live.oi_usd.notna()]; print('no taker',len(ta)); print(ta.groupby(ta.date.dt.to_period('M')).size().to_string())
