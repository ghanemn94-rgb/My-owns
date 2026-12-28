import os,sys,numpy as np,pandas as pd
R='/tmp/claude-0/s/003151423616/scratchpad/r6/raw/coinbase';S=R+'/../../sealed';pd.set_option('display.width',250);pd.set_option('display.max_rows',999);pd.set_option('display.max_columns',50)
D=pd.read_parquet(S+'/coinbase.parquet');K=pd.read_parquet(S+'/coinbase_mkt.parquet').set_index('date')
z=np.load(S+'/coins.npz',allow_pickle=True);cal=pd.DatetimeIndex(z['cal']);ent=z['ent'].astype(str);C=z['c'];QV=z['qv'];h=np.isfinite(C);AGE=h.cumsum(0);LQ=pd.DataFrame(QV).rolling(30,min_periods=25).median().values;EL=h&(AGE>=90)&(LQ>=3e6)
E=pd.DataFrame(EL,cal,ent).stack();E=E[E].reset_index();E.columns=['date','ent','el'];E['date']=E.date.astype('datetime64[ns]');X=E.merge(D,how='left',on=['date','ent']);X['y']=X.date.dt.year
last={e:cal[np.flatnonzero(h[:,j])[-1]] for j,e in enumerate(ent)};X['dead']=X.ent.map(last)<cal[-1]
g=X.groupby('y');lst=X[X.cb_listed==1].groupby('y');tr=X[X.cb_trading==1].groupby('y')
t=pd.DataFrame(dict(elig=g.ent.nunique(),rows=X[X.cb_listed.notna()].groupby('y').ent.nunique(),listed=lst.ent.nunique(),traded=tr.ent.nunique(),prem=X[X.cb_premium.notna()].groupby('y').ent.nunique(),eligdays=g.size(),listed_days=(g.cb_listed.mean()*100).round(1),dead_elig=X[X.dead].groupby('y').ent.nunique(),dead_listed=X[X.dead&(X.cb_listed==1)].groupby('y').ent.nunique()));print(t.to_string())
print('dead eligible',X[X.dead].ent.nunique(),'listed',X[X.dead&(X.cb_listed==1)].ent.nunique());print(X[X.y.notna()].ent.nunique(),X[X.cb_listed==1].ent.nunique())
for c in ['cb_premium','cb_premium_fx','cb_premium_rel']: print(c);print(X.groupby('y')[c].describe(percentiles=[.001,.01,.05,.5,.95,.99,.999]).round(4).to_string())
print(X.groupby('y')[['cb_share_7d','cb_share_30d','cb_qv','cb_qv_all']].median().round(4).to_string())
print(D.describe().T.to_string());print(D.isna().mean().round(3).to_string())
print(K.groupby(K.index.year).median().round(5).T.to_string());print(K.isna().sum().to_string())
print(K.loc['2023-03-08':'2023-03-14',['btc_premium','btc_premium_fx','usdt_usd','cb_vol_ratio','cb_new_30d']])
i=X.cb_premium.abs().sort_values(ascending=False).index[:25];print(X.loc[i,['date','ent','cb_premium','cb_premium_rel','cb_qv']].to_string())
