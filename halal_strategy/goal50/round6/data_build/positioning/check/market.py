import pandas as pd,numpy as np
S='/tmp/claude-0/s/003151423616/scratchpad/r6/sealed/'; d=pd.read_parquet(S+'positioning.parquet'); m=pd.read_parquet(S+'positioning_mkt.parquet').set_index('date'); z=np.load(S+'coins.npz'); cal=pd.DatetimeIndex(z['cal']).as_unit('ms'); ent=pd.Index(z['ent'].astype(str)); h=np.isfinite(z['c']); L=pd.DataFrame(z['qv']).rolling(30,min_periods=25).median().values; EL=h&(np.cumsum(h,0)>=90)&(L>=3e6)
i,j=cal.get_indexer(d.date),ent.get_indexer(d.ent); d['el']=EL[i,j]; d['sq']=z['qv'][i,j]; R={}
for t,x in d.groupby('date'):
    f=x[x.funding_day.notna()]; e=f[f.el]; o=x[x.oi_usd.notna()]; r=dict(n_perps=len(x),n_funding=len(f),fund_median=f.funding_day.median(),fund_vw=(f.funding_day*f.fut_qv).sum()/f.fut_qv.sum() if len(f) else np.nan,fund_share_neg=(f.funding_day<0).mean() if len(f) else np.nan,fund_7d_median=x.funding_7d.median(),fund_30d_median=x.funding_30d.median(),fund_median_el=e.funding_day.median(),fund_share_neg_el=(e.funding_day<0).mean() if len(e) else np.nan,premium_median=x.premium_close.median(),fut_qv_total=x.fut_qv.sum(),fut_qv_to_spot_total=x.fut_qv.sum()/x.sq.sum(),fut_taker_share_total=(x.fut_taker_share*x.fut_qv).sum()/x.fut_qv.sum(),n_oi=len(o) or np.nan)
    ok=len(o)>=.8*len(x); r.update(oi_total=o.oi_usd.sum() if ok else np.nan,oi_total_ex_btc_eth=o[~o.ent.isin(['BTC#0','ETH#0'])].oi_usd.sum() if ok else np.nan,oi_chg_7d_median=x.oi_usd_chg_7d.median() if ok else np.nan)
    for c in ['ls_all','ls_top_pos']: r[c+'_median']=x[c].median() if x[c].notna().sum()>=.8*len(x) else np.nan
    for n,k in [('btc','BTC#0'),('eth','ETH#0')]:
        y=x[x.ent==k]
        for c in [q[4:] for q in m if q.startswith('btc_')]: r[f'{n}_{c}']=y[c].iloc[0] if len(y) else np.nan
    R[t]=r
R=pd.DataFrame(R).T; R.index=pd.DatetimeIndex(R.index).as_unit('ms'); print('days',len(R),(R.index==m.index).all(),'calendar gaps',(np.diff(m.index)!=np.timedelta64(1,'D')).sum()); bad={}
for c in m: a,b=m[c],R[c].astype(float); q=(a.isna()!=b.isna())|((a-b).abs()>1e-9*np.maximum(b.abs(),1e-9)+1e-15); bad[c]=int(q.sum())
print('columns missing in mine',set(m)-set(R),'cells that differ',{k:v for k,v in bad.items() if v})
