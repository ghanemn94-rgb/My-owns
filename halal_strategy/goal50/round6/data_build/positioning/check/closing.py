import sys; sys.path.insert(0,'.')
from net import *; import numpy as np
from concurrent.futures import ThreadPoolExecutor
pd.set_option('display.width',280); pd.set_option('display.max_columns',50); pd.set_option('display.max_rows',400)
K=pd.read_parquet('../klines_raw.parquet'); K['date']=pd.to_datetime(K.open_time,unit='ms').astype('datetime64[ns]'); K=K[(K.quote_volume>0)&~K.sym.str.contains('SETT')].sort_values(['sym','date'])
K['nx']=K.groupby('sym').date.shift(-1); q=K[((K.nx-K.date).dt.days!=1)&(K.date<'2026-11-30')][['sym','date','nx']]
def one(r):
    s,d=r; d=str(d.date()); k=csv(f'daily/klines/{s}/1m/{s}-1m-{d}.zip',KN); src='d'
    if k is None:
        k=csv(f'monthly/klines/{s}/1m/{s}-1m-{d[:7]}.zip',KN); src='m'
        if k is None: return None,None,None
        k=k[pd.to_datetime(k.open_time,unit='ms').dt.strftime('%Y-%m-%d')==d]
    v=k[k.volume>0]; return pd.to_datetime(v.open_time.max(),unit='ms').strftime('%H:%M'),len(v),src
with ThreadPoolExecutor(8) as ex: R=list(ex.map(one,zip(q.sym,q.date)))
q[['last_trade','minutes','src']]=R; q.to_csv('closing.csv',index=False)
d=pd.read_parquet('../rows_with_symbol.parquet'); d['date']=d.date.astype('datetime64[ns]')
q=q.merge(d[['sym','date','ent','oi_usd','oi_usd_chg_7d','ls_all','ls_all_last','ls_top_acc_last','premium_close','premium_mean_7d']],on=['sym','date'],how='left'); print(len(q),q.ent.notna().sum()); print(q.to_string())
