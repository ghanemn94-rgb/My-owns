import numpy as np,pandas as pd,warnings;warnings.simplefilter('ignore')
pd.set_option('display.width',220);pd.set_option('display.max_rows',600)
R='/tmp/claude-0/s/003151423616/scratchpad/r6/raw/coinbase';S=R+'/../../sealed/'
z=np.load(S+'coins.npz',allow_pickle=True);cal=pd.DatetimeIndex(z['cal']);ent=list(z['ent'].astype(str));C=z['c'];Q=z['qv'];H=np.isfinite(C)
D=pd.read_parquet(S+'coinbase.parquet');num=[c for c in D if c not in('date','ent')]
n0=D[D.cb_listed==0];print('rows cb_listed=0',len(n0),'patterns',{c:(int(n0[c].notna().sum()),n0[c].dropna().unique()[:3]) for c in num})
n1=D[D.cb_listed==1];print('listed rows',len(n1),'NaN share',n1[num].isna().mean().round(4).to_dict());print('trading but cb_qv 0',((n1.cb_trading==1)&(n1.cb_qv==0)).sum(),'trading & premium NaN',n1[(n1.cb_trading==1)&n1.cb_premium.isna()].groupby('ent').date.agg(['size','min','max']).to_string());print('trading & qv NaN',n1[(n1.cb_trading==1)&n1.cb_qv.isna()].ent.value_counts().to_dict());print('listed & qv NaN',n1[n1.cb_qv.isna()].groupby('ent').date.agg(['size','min','max']).to_string())
# monotone listed, days counter
g=D.sort_values(['ent','date']);print('cb_listed ever falls',(g.groupby('ent').cb_listed.diff()<0).sum());dd=g[g.cb_listed==1];a=dd.date-pd.to_timedelta(dd.days_since_cb_list,unit='D');print('listing date constant per ent',(a.groupby(dd.ent).nunique()==1).all())
# frozen
mp=pd.read_csv(R+'/map_coinbase.csv');mp=mp[mp.status=='ok'].set_index('ent');out=[]
for e,x in mp.coinbase.items():
    b=x.split('/')[0]
    import os
    f=f'{R}/candles/{b}-USD.csv'
    if not os.path.exists(f): print('no USD',e,b);continue
    d=pd.read_csv(f);r=(d.close!=d.close.shift()).cumsum();k=d.groupby(r).size();m=k.max()
    dup=(d[['low','high','open','close','volume']].duplicated()&(d.volume>0)).sum()
    if m>=4 or dup: i=k.idxmax();out.append((e,b,m,str(pd.Timestamp(d.time[r==i].iloc[0],unit='s').date()),dup,d.volume[r==i].mean()*d.close[r==i].mean()))
print(pd.DataFrame(out,columns='ent b run start dup dollars'.split()).to_string())
# coverage
AGE=H.cumsum(0);LQ=pd.DataFrame(Q).rolling(30,min_periods=25).median().values;EL=H&(AGE>=90)&(LQ>=3e6)
P=D.pivot(index='date',columns='ent',values='cb_listed').reindex(index=cal,columns=ent).values;PR=D.pivot(index='date',columns='ent',values='cb_premium').reindex(index=cal,columns=ent).values
last=np.array([np.flatnonzero(H[:,j])[-1] for j in range(len(ent))]);dead=last<len(cal)-1;yr=cal.year
for y in range(2017,2027):
    m=yr==y;e=EL[m];print(y,'elig',e.any(0).sum(),'row',(e&np.isfinite(P[m])).any(0).sum(),'listed',(e&(P[m]==1)).any(0).sum(),'prem',(e&np.isfinite(PR[m])).any(0).sum(),'%% days %.0f'%(100*np.nansum(P[m][e])/e.sum()),'dead',(e.any(0)&dead).sum(),'/',((e&(P[m]==1)).any(0)&dead).sum())
el=EL.any(0);li=(EL&(P==1)).any(0);print('dead elig',(el&dead).sum(),'listed',(li&dead).sum(),'alive elig',(el&~dead).sum(),'listed',(li&~dead).sum())
