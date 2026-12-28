# coverage per year: coins with data / eligible coins (>=90 days old, 30-day median qv >= 3m); no returns are used
import numpy as np,pandas as pd,os
B=os.path.dirname(os.path.abspath(__file__)); S=os.path.abspath(B+'/../../sealed')
z=np.load(S+'/coins.npz',allow_pickle=True); cal=pd.to_datetime(z['cal']).normalize(); ent=[str(x) for x in z['ent']]
qv=pd.DataFrame(z['qv'],index=cal,columns=ent); c=pd.DataFrame(z['c'],index=cal,columns=ent)
if qv.shape!=(len(cal),len(ent)): raise SystemExit('shape')
on=c.notna(); age=on.cumsum(); el=on&(age>90)&(qv.rolling(30,min_periods=30).median()>=3e6)
X=pd.read_parquet(S+'/events.parquet'); E=pd.read_parquet(B+'/events_long.parquet'); E=E[E.ent.notna()]
P=lambda col:X.pivot(index='date',columns='ent',values=col).reindex(index=cal,columns=ent)
row=P('ann_30d'); ds=[k for k in X.columns if k.startswith('days_since_ev_')]
known=X.set_index(['date','ent'])[ds].notna().any(axis=1).unstack().reindex(index=cal,columns=ent).fillna(False).astype(bool)
print('year eligible_coins with_rows ever_named_by_then named_in_year | mean share of eligible coin-days: ever named, named in last 30 days')
for y in range(2017,2027):
    m=el.index.year==y; e=el[m]; k=e.any(); n=k.sum()
    if not n: print(y,0); continue
    r=(row[m].notna()&e).any().sum(); kk=(known[m]&e).any().sum(); a=((row[m]>0)&e)
    ny=E[(E.day.dt.year==y)].ent.unique(); nn=sum(k[x] for x in ny)
    print(y,n,r,kk,nn,'|',round((known[m]&e).values.sum()/e.values.sum(),3),round(a.values.sum()/e.values.sum(),3))
last=on.apply(lambda s:s[s].index.max()); dead=[x for x in ent if last[x]<cal.max()]
nm=set(E.ent); dl=set(E[E.f.str.contains('ev_delisting_spot')].ent)
import collections
symlast=set(x for x in ent if last[x]==cal.max())
print('ents',len(ent),'dead',len(dead),'dead with >=1 announcement',len([x for x in dead if x in nm]),'dead with a spot delisting notice',len([x for x in dead if x in dl]),'eligible at least once and dead',sum(el[x].any() for x in dead),'of them named',sum(el[x].any() and x in nm for x in dead))
sw=set(E[E.f.str.contains('ev_token_swap')].ent); print('dead without delisting notice but with swap/rename notice',len([x for x in dead if x not in dl and x in sw]),'neither:',[x for x in dead if x not in dl and x not in sw])
print('never named',[x for x in ent if x not in nm])
