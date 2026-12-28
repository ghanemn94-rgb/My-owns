from common import *
import itertools
from multiprocessing import Pool
G=pd.read_pickle(OUT/'feat.pkl'); G=G[~G.stamp_late].copy(); B=G[(G.exchange=='Binance')&(G.kind=='new_spot')]; op=B.trade_start.fillna(B.ts+pd.Timedelta('240min'))
C=G[(G.quote=='USD')&(~((G.exchange=='Binance')&(G.kind=='new_spot')))&(G.k2.isin(['new_spot','new_pair_krw','futures','roadmap','wallet_added'])|(G.k2=='new_pair'))]
SP=C[C.k2.isin(['new_spot','new_pair_krw'])]
def trades(x=30,H=1440,uni='spot',lo=.15,hi=.3,szmax=3e7,h2=60,tr2=None,legs='12'):
    e=(op-pd.Timedelta(minutes=x)); e=e.where(e>B.ts,B.ts); a=mk(B,hold=H,exit_time=e); U=SP if uni=='spot' else C; M=U[(U.gp>=lo)&(U.gp<hi)&(U.usd_day<szmax)]; b=mk(M,hold=h2,trail=tr2); return pd.concat([t for t,k in ((a,'1'),(b,'2')) if k in legs],ignore_index=True)
def run(p):
    s=simulate(trades(**p)); q=s['stats']; t=s['trades']; t=t[t.status=='ok']; return {**p,'n':q['trades'],'day':q['per_day_pct'],'dd':q['max_drawdown_pct'],'avg':q['mean_ret_pct'],'med':q['median_ret_pct'],'worst':100*t.ret.min()}
if __name__=='__main__':
    P=[dict(uni=u,lo=l,hi=h,szmax=s,h2=m,tr2=t) for u in ('spot','all') for l in (.1,.15,.2) for h in (.25,.3,.5,9) for s in (1e7,3e7,1e12) for m in (30,60,120,240) for t in (None,.1)]
    with Pool(2) as p: R=pd.DataFrame(p.map(run,P))
    R.to_pickle(OUT/'g2.pkl'); print(len(R),R.day.describe()); print(R.sort_values('day',ascending=False).head(12).round(3).to_string())
    for c in ('uni','lo','hi','szmax','h2'): print(R.groupby(c).day.median().round(4).to_dict())
    with Pool(2) as p: R2=pd.DataFrame(p.map(run,[{**x,'legs':'2'} for x in P])); 
    R2.to_pickle(OUT/'g2b.pkl'); print('leg 2 alone',R2.day.describe()); print(R2.sort_values('day',ascending=False).head(8).round(3).to_string())
