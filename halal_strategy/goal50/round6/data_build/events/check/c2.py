import json,glob,os,random,re,datetime as dt
import numpy as np,pandas as pd
R='/tmp/claude-0/s/003151423616/scratchpad/r6/'; D=R+'raw/events/'
raw={}
for f in glob.glob(D+'lists/*.json'):
    for cat in json.load(open(f))['data']['catalogs']:
        for a in cat['articles']: raw[a['code']]=(a['releaseDate'],a['title'])
T=pd.read_parquet(D+'titles.parquet'); 
bad=0
for r in T.itertuples():
    ms,ti=raw[r.code]; s=dt.datetime.fromtimestamp(ms/1000,dt.timezone.utc)
    if s.strftime('%Y-%m-%d')!=r.day.strftime('%Y-%m-%d') or ti!=r.title: bad+=1
print('titles table vs raw: mismatches',bad,len(T),len(raw))
X=pd.read_parquet(R+'sealed/events.parquet'); E=pd.read_parquet(D+'events_long.parquet')
# own event list, straight from raw ms
E['d2']=[np.datetime64(raw[c][0],'ms').astype('datetime64[D]') for c in E.code]
print('event line day != release day (body rows moved):',(E.d2.values!=E.day.values.astype('datetime64[D]')).sum(),'earlier than release:',(E.day.values.astype('datetime64[D]')<E.d2.values).sum())
ren={'ev_risk_label_added':'x_risk_label','ev_monitoring_tag_added':'x_monitoring_tag_added','ev_margin_futures_loan_delist':'x_product_delisted','ev_pair_removed':'x_pair_removed','ev_airdropped_token':'x_airdropped_token','ev_launchpool_staked':'x_launchpool_staked','ev_network_integration':'x_network_integration','ev_swap_completed':'x_swap_completed','evb_new_pair':'b_new_pair','evb_margin_or_futures_added':'b_margin_or_futures_added','evb_pair_removed':'b_pair_removed','evb_main_pair_removed':'b_main_pair_removed','evb_margin_futures_loan_delist':'b_margin_futures_loan_delist','evb_margin_pair_removed':'b_margin_pair_removed'}
XI=X.set_index(['ent','date']).sort_index()
ec=[c for c in X if re.match('evb?_',c)]
E2=E[E.ent.notna()].copy(); E2['fs']=E2.f.str.split()
rng=random.Random(7)
# full recompute of the 0/1 columns from the long table and of rolling counts
for c in ec:
    k=ren.get(c,c); q=E2[E2.fs.map(lambda s:k in s)][['ent','day']].drop_duplicates()
    q=set(zip(q.ent,q.day)); g=X[X[c]>0]; h=set(zip(g.ent,g.date))
    lost=[x for x in q if x not in h]; extra=[x for x in h if x not in q]
    if lost or extra: print(c,'in long not in panel',len(lost),lost[:4],'extra',len(extra),extra[:4])
a=E2[E2.named.astype(bool)].drop_duplicates(['ent','code']).groupby(['ent','day']).size()
g=X[X.ann_1d>0].set_index(['ent','date']).ann_1d
j=pd.concat([a.rename('a'),g.rename('b')],axis=1); print('ann_1d diffs',(j.a.fillna(0)!=j.b.fillna(0)).sum(), j[j.a.fillna(0)!=j.b.fillna(0)].head(12))
