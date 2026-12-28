import pandas as pd,numpy as np
R='/tmp/claude-0/s/003151423616/scratchpad/r6/'; D=R+'raw/events/'
X=pd.read_parquet(R+'sealed/events.parquet'); L=pd.read_csv(D+'lives.csv',keep_default_na=False,parse_dates=['start','end']).set_index('ent')
E=pd.read_parquet(D+'events_long.parquet'); T=pd.read_parquet(D+'titles.parquet').set_index('code')
E['title']=T.title.reindex(E.code).values
g=X.groupby('ent')
F=pd.DataFrame({'ls_day':X[X.ev_listing_spot>0].groupby('ent').date.min(),'np_day':X[(X.ev_new_pair>0)|(X.evb_new_pair>0)].groupby('ent').date.min(),'sw':X[X.ev_token_swap_or_rename>0].groupby('ent').date.min()}).reindex(L.index)
fl=L[L.life==0].copy() if 'life' in L else L
F=F.loc[fl.index]; F['start']=fl.start
F['lag']=(F.start-F.ls_day).dt.days; F['lagnp']=(F.start-F.np_day).dt.days
print('no listing_spot within 15 days before first day:')
q=F[~((F.lag>=0)&(F.lag<=15))]; print(len(q)); print(q.to_string())
