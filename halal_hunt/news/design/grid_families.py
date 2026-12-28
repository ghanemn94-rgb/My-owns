from common import *
import time
G=T[~T.stamp_late&(T.entry.notna())].copy(); K=G.k2
fam={'BIN list':(G.exchange=='Binance')&(K=='new_spot'),'CB list':(G.exchange=='Coinbase')&(K=='new_spot'),'UP list':(G.exchange=='Upbit')&(K=='new_spot'),'UP krw pair':(G.exchange=='Upbit')&(K=='new_pair_krw'),'BT list':(G.exchange=='Bithumb')&(K=='new_spot'),
 'BIN fut':(G.exchange=='Binance')&(K=='futures'),'BIN pair':(G.exchange=='Binance')&(K=='new_pair'),'CB roadmap+wallet':(G.exchange=='Coinbase')&K.isin(['roadmap','wallet_added']),'BIN wallet':(G.exchange=='Binance')&(K=='wallet_added')}
EX={'1m':dict(hold=1),'5m':dict(hold=5),'15m':dict(hold=15),'1h':dict(hold=60),'4h':dict(hold=240),'1d':dict(hold=1440),'3d':dict(hold=4320),'7d':dict(hold=10080),'1d tr5':dict(hold=1440,trail=.05),'1d tr10':dict(hold=1440,trail=.1),'7d tr15':dict(hold=10080,trail=.15),'4h tp10':dict(hold=240,take=.1),'1d tp20 sl10':dict(hold=1440,take=.2,stop=.1)}
R=[]; t=time.time()
for f,m in fam.items():
    for x,k in EX.items():
        o=simulate(mk(G[m],**k)); s=o['stats']; z=simulate(mk(G[m],**k),cost=0,part=1e9)['stats']; R.append([f,x,s['trades'],s['per_day_pct'],s['max_drawdown_pct'],s['filled_share'],s['mean_ret_pct'],s['median_ret_pct'],z['per_day_pct'],z['mean_ret_pct']])
R=pd.DataFrame(R,columns=['fam','exit','n','day%','dd','fill','avg','med','day% free/uncapped','avg free']); print(R.round(3).to_string()); print(time.time()-t); R.to_pickle(OUT/'fam.pkl')
