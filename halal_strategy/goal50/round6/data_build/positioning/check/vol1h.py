import sys; sys.path.insert(0,'.')
from net import *; import numpy as np
from concurrent.futures import ThreadPoolExecutor
pd.set_option('display.width',280); pd.set_option('display.max_rows',400)
K=pd.read_parquet('../klines_raw.parquet'); K['date']=pd.to_datetime(K.open_time,unit='ms').astype('datetime64[ns]'); K=K[(K.quote_volume>0)&~K.sym.str.contains('SETT')]; K['m']=K.date.dt.strftime('%Y-%m')
sm=K[['sym','m']].drop_duplicates(); a=sm[(sm.m>='2023-08')&(sm.m<='2023-12')]; b=sm.drop(a.index).sample(700,random_state=3); jobs=pd.concat([a,b])
def one(r):
    s,m=r; x=csv(f'monthly/klines/{s}/1h/{s}-1h-{m}.zip',KN)
    if x is None: return None
    x['date']=pd.to_datetime(x.open_time,unit='ms').dt.normalize().astype('datetime64[ns]'); g=x.groupby('date').agg(v=('volume','sum'),q=('quote_volume','sum'),tb=('taker_buy_volume','sum'),tq=('taker_buy_quote_volume','sum'),c=('close','last'),n=('count','sum'),h=('open_time','size')).reset_index(); g['sym']=s; return g
with ThreadPoolExecutor(16) as ex: R=pd.concat([r for r in ex.map(one,jobs[['sym','m']].values) if r is not None])
R.to_parquet('vol1h.parquet'); z=K.merge(R,on=['sym','date']); print(len(jobs),len(z),'days compared')
z['rq']=z.quote_volume/z.q-1; z['rv']=z.volume/z.v-1; z['rt']=z.taker_buy_quote_volume/z.tq-1; z['rc']=z.close/z.c-1; z['rn']=z['count']/z.n-1
for c in ['rq','rv','rt','rc','rn']: print(c,'off by >0.1%',(z[c].abs()>.001).sum())
b=z[(z.rq.abs()>.001)|(z.rv.abs()>.001)|(z.rt.abs()>.001)]; print(b.groupby('date').size().to_dict()); print(b.sort_values('rq',key=abs,ascending=False)[['sym','date','h','quote_volume','q','rq','rv','rt','rn','rc']].head(60).to_string())
