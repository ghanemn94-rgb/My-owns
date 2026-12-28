import sys; sys.path.insert(0,'.')
from net import *; import numpy as np
from concurrent.futures import ThreadPoolExecutor
M=pd.read_parquet('../manifest.parquet'); m=M[M.kind=='metrics']; rng=np.random.default_rng(77)
pick=[]
for a,b in [('2020-09','2021-11'),('2021-12','2022-03'),('2022-03','2022-09'),('2022-09','2023-03'),('2023-03','2023-10'),('2023-10','2024-03'),('2024-03','2024-10'),('2024-10','2025-06'),('2025-06','2026-01'),('2026-01','2026-08'),('2026-08','2026-12')]:
    q=m[(m.per>=a)&(m.per<b)&~m.sym.str.contains('SETT')]; pick+=q.iloc[rng.choice(len(q),5,replace=False)][['sym','per']].values.tolist()
pick+=[['BTCUSDT','2023-07-04'],['ETHUSDT','2025-02-11'],['BTCUSDT','2021-05-19']]
def one(a):
    s,d=a; x=csv(f'daily/metrics/{s}/{s}-metrics-{d}.zip'); k=csv(f'daily/klines/{s}/1m/{s}-1m-{d}.zip',KN); p=csv(f'daily/markPriceKlines/{s}/1m/{s}-1m-{d}.zip',KN)
    if x is None or k is None: return s,d,'missing',x is None,k is None
    x['t']=pd.to_datetime(x.create_time); x=x.drop_duplicates('t').set_index('t').sort_index(); off=set((x.index-x.index.normalize()).total_seconds()%300)
    out=[s,d,len(x),x.index[0].strftime('%m-%d %H:%M:%S'),x.index[-1].strftime('%m-%d %H:%M:%S'),'offs',len(off)]
    x.index=x.index.floor('5min')
    k.index=pd.to_datetime(k.open_time,unit='ms')
    if p is not None: p.index=pd.to_datetime(p.open_time,unit='ms')
    ip=x.sum_open_interest_value/x.sum_open_interest
    R={}
    src=p if p is not None else k
    for o in range(-10,11):                       # price at stamp+o minutes = open of the minute candle
        y=src.open.reindex(x.index+pd.Timedelta(minutes=o)); y.index=x.index; R[o]=(ip/y-1).abs().median()
    b=min(R,key=R.get); out+=['price at stamp%+dmin'%b,round(R[b]*1e4,3),'bp; at+5',round(R[5]*1e4,2),'at-5',round(R[-5]*1e4,2),'at0',round(R[0]*1e4,3)]
    T={}; k5=k[['volume','taker_buy_volume']].resample('5min').sum()
    for o in (-10,-5,0,5):                         # window [stamp+o, stamp+o+5)
        z=k5.reindex(x.index+pd.Timedelta(minutes=o)); z.index=x.index; r=z.taker_buy_volume/(z.volume-z.taker_buy_volume); e=(x.sum_taker_long_short_vol_ratio/r-1).abs(); T[o]=(e.median() if e.notna().any() else np.nan)
    out+=['taker window start',{a:round(float(v),5) for a,v in T.items()}]
    return tuple(out)
with ThreadPoolExecutor(12) as ex:
    for r in ex.map(one,pick): print(*r,flush=True)
