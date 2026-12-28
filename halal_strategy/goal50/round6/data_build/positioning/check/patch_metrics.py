import sys; sys.path.insert(0,'/tmp/claude-0/s/003151423616/scratchpad/r6/raw/positioning'); import build_positioning as b, pandas as pd, glob, os
M=pd.read_parquet(b.R+'/manifest.parquet'); M=M[M.kind=='metrics'].set_index(['sym','per']).key; n=0
for f in sorted(glob.glob(b.R+'/metrics_daily/*.parquet')):
    s=os.path.basename(f)[:-8]; d=pd.read_parquet(f)
    if 'taker_tied' not in d: 
        d.to_parquet(f); continue
    bad=d.taker_tied>0; d['swapped']=(0*d.rows).astype('float64')
    for i in d.index[bad]:
        o=b.metric_day(d.date[i],M[(s,d.date[i])]); n+=1; print(s,d.date[i],{k:(d.loc[i,k],o[k]) for k in ['all_acc_mean','all_acc_last','taker_mean','taker_n']},o['swapped'])
        for k,v in o.items(): d.loc[i,k]=v
    d=d.drop(columns='taker_tied'); d.to_parquet(f+'.tmp'); os.replace(f+'.tmp',f)
print(n,'days re-read')
v=pd.read_csv(b.R+'/funding_rebuild_check.csv',parse_dates=['t']); v['e']=(v.est-v.last_funding_rate).abs(); print(v.sort_values('e').tail(8)); print(v[v.sym.isin(['ICPUSDT','TLMUSDT','BNXUSDT','QTUMUSDT'])].groupby('sym').e.describe(percentiles=[.5,.9,.99])); print(v.groupby(v.t.dt.to_period('Q')).e.describe(percentiles=[.5,.9,.99]))
r=pd.read_parquet(b.R+'/funding_rebuilt.parquet'); print(r.groupby('sym').rate.describe()); print('at the limit',(r.rate.abs()>=.0075-1e-9).groupby(r.sym).sum()); print(r.groupby(['sym',r.t.dt.normalize()]).size().groupby('sym').value_counts())
print(r[(r.sym=='ICPUSDT')].head(12)); print(r[(r.sym=='ICPUSDT')].tail(3))
