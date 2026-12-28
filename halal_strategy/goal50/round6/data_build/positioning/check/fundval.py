# can the archive's own premium index reproduce the funding rate? test on contracts that have both, in the months of the holes
import sys; sys.path.insert(0,'.')
from net import *; import numpy as np
from concurrent.futures import ThreadPoolExecutor
F=pd.read_parquet('../funding_raw.parquet'); F['t']=pd.to_datetime(F.calc_time,unit='ms').dt.round('min')
def est(s,m):
    p=csv(f'monthly/premiumIndexKlines/{s}/1m/{s}-1m-{m}.zip',KN)
    if p is None: return None
    t=pd.to_datetime(p.open_time,unit='ms'); p=pd.DataFrame({'o':p.open.values,'c':p.close.values,'h':p.high.values,'l':p.low.values},index=t); p=p[~p.index.duplicated()]
    e=p.index.floor('8h')+pd.Timedelta('8h'); w=((p.index-p.index.floor('8h')).total_seconds()/60+1).values; out={}
    for n,x in {'close':p.c,'mid':(p.o+p.c)/2,'hl':(p.h+p.l+p.o+p.c)/4}.items():
        P=(x*w).groupby(e).sum()/pd.Series(w,p.index).groupby(e).sum(); out[n]=P+np.clip(1e-4-P,-5e-4,5e-4)
    out['eq']=(lambda P:P+np.clip(1e-4-P,-5e-4,5e-4))(p.c.groupby(e).mean()); r=pd.DataFrame(out); r['n']=p.c.groupby(e).size(); r['sym']=s; return r
jobs=[(s,m) for s in ['FILUSDT','LTCUSDT','DOTUSDT','ALICEUSDT','CHRUSDT','AXSUSDT','SOLUSDT','GTCUSDT','KLAYUSDT','ENSUSDT'] for m in ['2021-05','2021-09','2021-12','2022-03','2022-05','2022-07','2022-11','2023-01']]
with ThreadPoolExecutor(6) as ex: R=[r for r in ex.map(lambda a:est(*a),jobs) if r is not None]
R=pd.concat(R).rename_axis('t').reset_index().merge(F[['sym','t','last_funding_rate']],on=['sym','t']); R=R[R.n>400]; R['mon']=R.t.dt.to_period('M').astype(str)
print(len(R)); 
for n in ['close','mid','hl','eq']:
    e=R[n]-R.last_funding_rate; print(n,'corr',round(np.corrcoef(R[n],R.last_funding_rate)[0,1],5),'median abs',e.abs().median(),'p90',e.abs().quantile(.9),'p99',e.abs().quantile(.99),'max',e.abs().max(),'default agrees',((R[n]-1e-4).abs().lt(1e-9)==(R.last_funding_rate-1e-4).abs().lt(1e-9)).mean())
print(R.assign(e=(R['close']-R.last_funding_rate).abs()).groupby('mon').e.describe(percentiles=[.5,.9,.99]).to_string()); R.to_parquet('fundval.parquet')
print(R.assign(e=(R['close']-R.last_funding_rate)).sort_values('e',key=abs).tail(12)[['sym','t','close','mid','eq','last_funding_rate','n']].to_string())
