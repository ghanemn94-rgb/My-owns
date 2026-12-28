from common import *
import grid_combined as g2
from news import candidates as C
g=lambda n:365.25*np.log(1.003)
for nm,f in C.CANDIDATES.items():
    F=f(); o=simulate(F); t=o['trades']; t=t[t.status=='ok']; u=simulate(F,part=1e9)['trades']; u=u[u.status=='ok']; n=len(F)/7; print(nm,len(F),'per year',round(n,1),'needed net on the whole account per event',round(100*(np.exp(g(0)/n)-1),1),'measured account gain per event (log)',round(100*np.log(o['stats']['final']/5e4)/len(t),2),'uncapped mean ret',round(100*u.ret.mean(),1),'se',round(100*u.ret.std()/np.sqrt(len(u)),1),'median dollars filled',round(t.spent.median()), 'mean',round(t.spent.mean()))
    e=o['equity']; print('2022-24 per day',100*((e.iloc[-1]/e['2021-12-31'])**(1/1096)-1), '2018-21', 100*((e['2021-12-31']/5e4)**(1/1461)-1)); print('worst loss as share of account', (t.pnl/t.asked).min())
    m=e.resample('ME').last().pct_change(); print('months with zero return',(m.abs()<1e-12).mean(), 'days in market share', (e.pct_change().abs()>1e-12).mean())
for nm,cnt in (('all usable',1367),('spot listings + first won pair',int((T.k2.isin(['new_spot','new_pair_krw'])).sum())),('not Binance pair/delist',int((~T.k2.isin(['new_pair','delisting'])).sum()))): n=cnt/7.3; print(nm,cnt,round(n,1),'needed %',round(100*(np.exp(g(0)/n)-1),2))
# best variants again, zero cost and no cap
R=pd.read_pickle(OUT/'g2.pkl').sort_values('day',ascending=False); 
for i,r in R.head(3).iterrows():
    p={k:(None if (k=='tr2' and pd.isna(r[k])) else r[k]) for k in ('uni','lo','hi','szmax','h2','tr2')}; TT=g2.trades(**p); print(p,'base',round(r.day,4),'zero cost',round(simulate(TT,cost=0)['stats']['per_day_pct'],4),'no cap',round(simulate(TT,part=1e9)['stats']['per_day_pct'],4),'no cap zero cost',round(simulate(TT,part=1e9,cost=0)['stats']['per_day_pct'],4),'one-minute fill',round(simulate(TT,fill_minutes=1)['stats']['per_day_pct'],4))
# oracle: perfect knowledge of which events win, same exits, real volume cap
G=pd.read_pickle(OUT/'feat.pkl'); G=G[~G.stamp_late]; 
for nm,U in (('listings+won pairs',G[G.k2.isin(['new_spot','new_pair_krw'])]),('all but delistings',G[G.kind!='delisting'])):
    for h in (60,240): W=U[U[f'r{h}']>.004]; line(f'ORACLE winners only, {nm}, hold {h}',simulate(mk(W,hold=h))); line('   uncapped',simulate(mk(W,hold=h),part=1e9))
print('capacity: 5% of the first minute / first five minutes, median $'); L=G.assign(c1=.05*G.fill_usd1,c5=.05*G.fill_usd5); print(L.groupby(['exchange','k2'])[['c1','c5']].describe(percentiles=[.25,.5,.75]).round(0)[[('c1','50%'),('c5','25%'),('c5','50%'),('c5','75%')]].to_string())
S=G[G.has_seconds]; print((.05*S.groupby(['exchange','k2'])[['susd5','susd15']].median()).round(0).to_string())
