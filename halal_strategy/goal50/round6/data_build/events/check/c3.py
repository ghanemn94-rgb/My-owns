import re,random,json
import numpy as np,pandas as pd
R='/tmp/claude-0/s/003151423616/scratchpad/r6/'; D=R+'raw/events/'
X=pd.read_parquet(R+'sealed/events.parquet'); E=pd.read_parquet(D+'events_long.parquet'); T=pd.read_parquet(D+'titles.parquet').set_index('code')
E['rel']=T.release_time_utc.reindex(E.code).values
ren={'ev_risk_label_added':'x_risk_label','ev_monitoring_tag_added':'x_monitoring_tag_added','ev_margin_futures_loan_delist':'x_product_delisted','ev_pair_removed':'x_pair_removed','ev_airdropped_token':'x_airdropped_token','ev_launchpool_staked':'x_launchpool_staked','ev_network_integration':'x_network_integration','ev_swap_completed':'x_swap_completed','evb_new_pair':'b_new_pair','evb_margin_or_futures_added':'b_margin_or_futures_added','evb_pair_removed':'b_pair_removed','evb_main_pair_removed':'b_main_pair_removed','evb_margin_futures_loan_delist':'b_margin_futures_loan_delist','evb_margin_pair_removed':'b_margin_pair_removed'}
E['sy']=E.ent.str.split('#').str[0]; E=E[E.ent.notna()]
E['fs']=E.f.str.split().map(set)
rng=np.random.default_rng(3); X['sy']=X.ent.str.split('#').str[0]
ec=[c for c in X if re.match('evb?_',c)]
tot=0;bad=[]
sm=X.sample(4000,random_state=5)
# only rows with something in them for each column: 40 random non-NaN rows for every days_since column
for c in ec:
    k=ren.get(c,c); q=E[E.fs.map(lambda s:k in s)]
    g=X[X['days_since_'+c].notna()].sample(40,random_state=11)
    for r in g.itertuples():
        close=r.date+pd.Timedelta(days=1)
        p=q[(q.sy==r.sy)&(q.rel<close)&(q.day<=r.date)]
        if r.sy=='LUNA': p=p[p.ent==r.ent]
        v=(r.date-p.day.max()).days if len(p) else np.nan
        tot+=1
        if v!=getattr(r,'days_since_'+c): bad.append((c,r.ent,r.date.date(),v,getattr(r,'days_since_'+c)))
    # NaN rows: must have no earlier event
    g=X[X['days_since_'+c].isna()].sample(40,random_state=12)
    for r in g.itertuples():
        p=q[(q.sy==r.sy)&(q.day<=r.date)]
        if r.sy=='LUNA': p=p[p.ent==r.ent]
        tot+=1
        if len(p): bad.append((c,r.ent,r.date.date(),'exists',p.day.max()))
print('days_since checks',tot,'bad',len(bad),bad[:20])
bad=[];n=E[E.named.astype(bool)].drop_duplicates(['sy','code'])
for w in (1,7,30):
    g=X[X[f'ann_{w}d']>0].sample(150,random_state=w)
    for r in g.itertuples():
        lo=r.date-pd.Timedelta(days=w-1); hi=r.date+pd.Timedelta(days=1)
        p=n[(n.sy==r.sy)&(n.rel>=lo)&(n.rel<hi)]
        if r.sy=='LUNA': p=p[p.ent==r.ent]
        if len(p)!=getattr(r,f'ann_{w}d'): bad.append((w,r.ent,r.date.date(),len(p),getattr(r,f'ann_{w}d')))
print('ann bad',len(bad),bad[:20])
M=pd.read_parquet(R+'sealed/events_mkt.parquet').set_index('date')
rel=T.release_time_utc
bad=0
for d in rng.choice(M.index,150,replace=False):
    d=pd.Timestamp(d); hi=d+pd.Timedelta(days=1)
    for w in(1,7,30,90):
        v=((rel>=hi-pd.Timedelta(days=w))&(rel<hi)).sum()
        if v!=M.loc[d,f'mkt_articles_{w}d']: bad+=1
print('mkt_articles bad',bad)
# countdowns
def seen(r,col): return None
for col in('days_to_upgrade_title','days_to_upgrade','days_to_delisting'):
    g=X[X[col].notna()].sample(25,random_state=2); print('\n',col)
    for r in g.itertuples():
        q=E[(E.sy==r.sy)&(E.known<=r.date)&(E.day<=r.date)]
        if col=='days_to_upgrade_title': tg=q.upg.dropna()
        elif col=='days_to_upgrade': tg=q.upg.fillna(q.upg_body).dropna()
        else: tg=q.delist_eff.dropna()
        v=(tg-r.date).dt.days.values; up=v[v>=0]; dn=v[(v<0)&(v>=-10)]
        z=up.min() if len(up) else (dn.max() if len(dn) else np.nan)
        f='' if z==getattr(r,col) else '  <<<<'
        if f: print(r.ent,r.date.date(),getattr(r,col),z,f)
