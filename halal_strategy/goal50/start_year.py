"""D1's yearly average to 2026-11-30 from every monthly start. usage: HALAL_DATA=<dir> python3 goal50/start_year.py"""
import os, sys; sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__)))); import numpy as np,pandas as pd; from two_accounts import *
P=R_.pit_data(); L=EC.CryptoData(); E='2026-11-30'; c=lambda n:100*((n.iloc[-1]/n.iloc[0])**(365/(len(n)-1))-1)
print('index',type(P.idx),P.idx.dtype,P.idx[0],P.idx[-1],len(P.idx),'daily without holes:',(np.diff(P.idx.values)==np.timedelta64(1,'D')).all()); n=EC.run(P,'2017-01-01',E,EC.D1,cap=1.); print('run from 2017 returns',n.index[0],len(n),'nan',int(n.isna().sum()))
for nm,D in(('19 coins',L),('with dead',P)):
    S0=pd.date_range('2017-01-01' if nm=='19 coins' else '2018-04-01','2024-11-01',freq='MS'); st=pd.Series([c(EC.run(D,str(s.date()),E,EC.D1,cap=1.)) for s in S0],index=S0); ok=st[st>=60]
    print(nm,'| starts',len(st),'nan',int(st.isna().sum()),'| >=60:',len(ok),'| first/last such start',ok.index.min(),ok.index.max(),'| from 2021-01 on:',int((st['2021':]>=60).sum()),'of',len(st['2021':]),'median %.1f'%st['2021':].median(),'| from 2022:',int((st['2022':]>=60).sum()),'of',len(st['2022':]),'median %.1f max %.1f'%(st['2022':].median(),st['2022':].max())); print('   Jan starts',st[st.index.month==1].round(1).to_dict())
y=n.groupby(n.index.year).last(); print('with dead by year',(100*(y/y.shift().fillna(1)-1)).round(0).to_dict())
