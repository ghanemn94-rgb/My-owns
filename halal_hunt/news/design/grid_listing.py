from common import *
import itertools
from multiprocessing import Pool
G=pd.read_pickle(OUT/'feat.pkl'); G=G[~G.stamp_late].copy(); B=G[(G.exchange=='Binance')&(G.kind=='new_spot')]; op=B.trade_start.fillna(B.ts+pd.Timedelta('240min'))
def run(p):
    x,H,tr,cap,st=p; M=B if cap is None else B[B.gp<cap]; e=(op[M.index]-pd.Timedelta(minutes=x)); e=e.where(e>M.ts,M.ts); s=simulate(mk(M,hold=H,exit_time=e,trail=tr,stop=st)); q=s['stats']; t=s['trades']; t=t[t.status=='ok']
    return [x,H,str(tr),str(cap),str(st),q['trades'],q['per_day_pct'],q['max_drawdown_pct'],q['mean_ret_pct'],q['median_ret_pct'],100*t.ret.min()]
if __name__=='__main__':
    P=list(itertools.product((0,2,5,10,30),(60,120,240,360,480,1440,4320),(None,.1,.15,.25),(None,.3),(None,)))
    with Pool(2) as p: R=pd.DataFrame(p.map(run,P),columns=['x','H','trail','cap','stop','n','day','dd','avg','med','worst'])
    R.to_pickle(OUT/'g1.pkl'); print(len(R),R.day.describe()); print(R.sort_values('day',ascending=False).head(15).round(3).to_string()); 
    for c in ('x','H','trail','cap'): print(R.groupby(c).day.median().round(4).to_dict())
