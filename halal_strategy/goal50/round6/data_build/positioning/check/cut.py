# rebuild with everything after a date removed: earlier rows must not move
import sys, os, shutil; sys.path.insert(0,'/tmp/claude-0/s/003151423616/scratchpad/r6/raw/positioning'); import build_positioning as b, pandas as pd, numpy as np
R0,S0=b.R,b.S; W=os.path.dirname(os.path.abspath(__file__))+'/cut'
for T in ['2022-06-10','2023-02-22','2023-12-17','2024-06-25','2026-03-24']:
    shutil.rmtree(W,ignore_errors=True); os.makedirs(W+'/r'); os.makedirs(W+'/s'); T=pd.Timestamp(T)
    z=np.load(S0+'/coins.npz'); k=pd.DatetimeIndex(z['cal'])<=T; np.savez(W+'/s/coins.npz',**{n:(z[n][k] if n!='ent' else z[n]) for n in z.files}); q=np.isfinite(z['c'][k]).any(0); z2={n:(z[n][k] if n=='cal' else z[n][k][:,q] if n!='ent' else z[n][q]) for n in z.files}; np.savez(W+'/s/coins.npz',**z2)
    for f,c in [('klines_raw','open_time'),('premium_raw','open_time'),('funding_raw','calc_time')]: x=pd.read_parquet(f'{R0}/{f}.parquet'); x[pd.to_datetime(x[c],unit='ms')<T+pd.Timedelta('1D')].to_parquet(f'{W}/r/{f}.parquet')
    for f,c in [('candles_fix','date'),('premium_fix','date'),('funding_rebuilt','t')]: x=pd.read_parquet(f'{R0}/{f}.parquet'); x[x[c]<T+pd.Timedelta('1D')].to_parquet(f'{W}/r/{f}.parquet')
    x=pd.read_csv(R0+'/closing_days.csv',parse_dates=['date']); x[x.date<=T].to_csv(W+'/r/closing_days.csv',index=False)
    os.makedirs(W+'/r/metrics_daily')
    for f in os.listdir(R0+'/metrics_daily'): x=pd.read_parquet(f'{R0}/metrics_daily/{f}'); x=x[x.date.astype(str)<=str(T.date())]; x.to_parquet(f'{W}/r/metrics_daily/{f}') if len(x) and 'taker_n' in x else None
    b.R,b.S,b.LAST=W+'/r',W+'/s',T; b.stage_build()
    for f,key in [('positioning',['date','ent']),('positioning_mkt',['date'])]:
        a=pd.read_parquet(f'{W}/s/{f}.parquet').set_index(key).sort_index(); c=pd.read_parquet(f'{S0}/{f}.parquet').set_index(key).sort_index(); c=c[c.index.get_level_values(0)<=T]; assert a.index.equals(c.index); d=~((a==c)|(a.isna()&c.isna())); d&=~((a-c).abs()<=1e-12*np.maximum(a.abs(),1)); print(T.date(),f,a.shape,'cells that differ',int(d.values.sum()),d.sum()[d.sum()>0].to_dict())
shutil.rmtree(W,ignore_errors=True)
