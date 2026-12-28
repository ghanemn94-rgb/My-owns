import sys; sys.path.insert(0,'.')
from net import *; import numpy as np, functools
from concurrent.futures import ThreadPoolExecutor
S='/tmp/claude-0/s/003151423616/scratchpad/r6/sealed/'
seed=int(sys.argv[1]); per=int(sys.argv[2])
z=np.load(S+'coins.npz'); ent=list(z['ent'].astype(str)); cal=pd.DatetimeIndex(z['cal']).as_unit('ns'); c=z['c']; qv=z['qv']
P=pd.read_parquet(S+'positioning.parquet'); P['date']=P.date.astype('datetime64[ns]')
rng=np.random.default_rng(seed); T=[]
for y in range(2020,2027):
    q=P[P.date.dt.year==y]; T.append(q.iloc[rng.choice(len(q),per,replace=False)])
T=pd.concat(T)
AL={'XEC#0':('1000XECUSDT',1000),'BTTC#0':('1000BTTCUSDT',1000),'DODO#0':('DODOXUSDT',1),'RAY#0':('RAYSOLUSDT',1),'LUNA#1':('LUNA2USDT',1)}
@functools.lru_cache(None)
def month(kind,s,m):
    if kind=='f': x=csv(f'monthly/fundingRate/{s}/{s}-fundingRate-{m}.zip')
    elif kind=='k': x=csv(f'monthly/klines/{s}/1d/{s}-1d-{m}.zip',KN)
    else: x=csv(f'monthly/premiumIndexKlines/{s}/1d/{s}-1d-{m}.zip',KN)
    if x is None: return None
    col='calc_time' if kind=='f' else 'open_time'; x['ts']=pd.to_datetime(x[col],unit='ms'); return x
def rng_(kind,s,a,b):          # rows stamped in [a, b+1day)
    r=[month(kind,s,m.strftime('%Y-%m')) for m in pd.period_range(a,b,freq='M')]; r=[x for x in r if x is not None]
    if not r: return None
    x=pd.concat(r); return x[(x.ts>=a)&(x.ts<b+pd.Timedelta('1D'))]
@functools.lru_cache(None)
def met(s,d):
    x=csv(f'daily/metrics/{s}/{s}-metrics-{d}.zip')
    if x is None: return None
    x=x[x.create_time.str[:10]==d].drop_duplicates('create_time',keep='last').sort_values('create_time'); return x if len(x) else None
def one(r):
    e=r.ent; t=r.date; tk=e.split('#')[0]; s,u=AL.get(e,(tk+'USDT',1))
    if e=='RAY#0' and t<pd.Timestamp('2023-01-01'): s='RAYUSDT'
    if e=='DODO#0' and t<pd.Timestamp('2023-06-01'): s='DODOUSDT'
    o={}; D=pd.Timedelta('1D')
    F=rng_('f',s,t-29*D,t)
    if F is not None and len(F):
        g=F.groupby(F.ts.dt.normalize()).last_funding_rate.sum(); 
        if t in g.index:
            o['funding_day']=g[t]; o['funding_events']=(F.ts.dt.normalize()==t).sum(); g7=g[g.index>t-7*D]; o['funding_7d']=g7.mean()*7 if len(g7)>=6 else np.nan; o['funding_30d']=g.mean()*30 if len(g)>=27 else np.nan
            o['_lastfund']=F.ts.max()
    K=rng_('k',s,t,t); X=rng_('p',s,t-6*D,t); j=ent.index(e); i=cal.get_loc(t)
    if K is not None and len(K):
        k=K.iloc[0]; o['fut_qv']=k.quote_volume; o['fut_taker_share']=k.taker_buy_quote_volume/k.quote_volume; o['fut_qv_to_spot']=k.quote_volume/qv[i,j]; o['_basis']=k.close/u/c[i,j]-1; o['_ct']=pd.to_datetime(k.close_time,unit='ms')
    if X is not None and len(X):
        a=X.set_index('ts').close
        if t in a.index: o['premium_close']=a[t]; o['premium_mean_7d']=a.mean() if len(a)>=6 else np.nan
    m=met(s,str(t.date()))
    if m is not None:
        lastv=lambda c:(lambda v: v.iloc[-1] if len(v) else np.nan)(m[c][m[c]>0]); mean=lambda c:m[c][m[c]>0].mean()
        o['oi_usd']=lastv('sum_open_interest_value'); o['oi_coins']=lastv('sum_open_interest')*u; o['_stamp']=m.create_time.iloc[-1][11:16]; o['_n']=len(m)
        for a,b in [('ls_all','count_long_short_ratio'),('ls_top_acc','count_toptrader_long_short_ratio'),('ls_top_pos','sum_toptrader_long_short_ratio'),('taker_ratio','sum_taker_long_short_vol_ratio')]:
            o[a]=mean(b) ; o[a+'_last']=lastv(b)
        lq=np.nanmedian(qv[max(i-29,0):i+1,j]); n=np.isfinite(qv[max(i-29,0):i+1,j]).sum(); o['oi_to_spotvol']=o['oi_usd']/lq if n>=25 else np.nan
        for w in range(7,11):
            b=met(s,str((t-w*D).date()))
            if b is not None and (b.sum_open_interest_value>0).any(): o['oi_usd_chg_7d']=o['oi_usd']/b.sum_open_interest_value[b.sum_open_interest_value>0].iloc[-1]-1; o['oi_coins_chg_7d']=o['oi_coins']/u/b.sum_open_interest[b.sum_open_interest>0].iloc[-1]-1; break
    return o
R=T.to_dict('records')
with ThreadPoolExecutor(16) as ex: O=list(ex.map(lambda r:one(pd.Series(r)),R))
cols=[x for x in P.columns if x not in('date','ent','days_since_perp_listed')]; cnt={}
for x in cols:
    ok=bad=nn=ours=theirs=0; ex=[]
    for r,o in zip(R,O):
        a=r[x]; b=o.get(x,np.nan)
        if np.isnan(a) and np.isnan(b): nn+=1
        elif np.isnan(a): ours+=1; ex.append((r['ent'],str(r['date'].date()),a,b))
        elif np.isnan(b): theirs+=1; ex.append((r['ent'],str(r['date'].date()),a,b))
        elif abs(a-b)<=1e-6*max(abs(a),abs(b),1e-9)+1e-12: ok+=1
        else: bad+=1; ex.append((r['ent'],str(r['date'].date()),a,b))
    print(f'{x:18s} equal {ok} differ {bad} both-nan {nn} file-nan-but-I-have {ours} file-has-but-I-dont {theirs}',ex[:8])
print('last funding stamp beyond day',sum(o.get('_lastfund',r['date'])>=r['date']+pd.Timedelta('1D') for r,o in zip(R,O)),'candle close beyond',sum(o.get('_ct',r['date'])>=r['date']+pd.Timedelta('1D') for r,o in zip(R,O)))
print('basis max',max(abs(o.get('_basis',0)) for o in O),'stamps',pd.Series([o.get('_stamp') for o in O]).value_counts().to_dict())
