"""independent recomputation of random coin-days: fresh candles from the API, own formulas in plain loops. usage: recompute.py <seed>"""
import requests,time,numpy as np,pandas as pd,json
R='/tmp/claude-0/s/003151423616/scratchpad/r6/raw/coinbase';S=R+'/../../sealed/'
z=np.load(S+'coins.npz',allow_pickle=True);cal=pd.DatetimeIndex(z['cal']);ent=list(z['ent'].astype(str));C=z['c'];Q=z['qv']
D=pd.read_parquet(S+'coinbase.parquet').set_index(['ent','date']).sort_index();mp=pd.read_csv(R+'/map_coinbase.csv').set_index('ent')
prods={p['id'] for p in json.load(open(R+'/products.json'))}
s=requests.Session();s.headers['User-Agent']='research-client/1.0';cache={}
def fetch(pid,a,b):
    k=(pid,a,b)
    if k not in cache:
        for _ in range(6):
            time.sleep(.2);r=s.get(f'https://api.exchange.coinbase.com/products/{pid}/candles',params=dict(granularity=86400,start=f'{a:%Y-%m-%d}T00:00:00Z',end=f'{b:%Y-%m-%d}T00:00:00Z'),timeout=40)
            if r.status_code==200: break
            time.sleep(2)
        cache[k]={pd.Timestamp(x[0],unit='s'):x for x in r.json()} if r.status_code==200 else {}
    return cache[k]
one=pd.Timedelta(days=1)
def tp(x):
    lo,hi,o,c=x[1],x[2],x[3],x[4];hi=min(hi,1.5*max(o,c));lo=max(lo,min(o,c)/1.5);return (o*hi*lo*c)**.25
def fine(pid,d):
    k=(pid,'f',d)
    if k not in cache:
        for _ in range(6):
            time.sleep(.2);r=s.get(f'https://api.exchange.coinbase.com/products/{pid}/candles',params=dict(granularity=300,start=f'{d:%Y-%m-%d}T00:00:00Z',end=f'{d:%Y-%m-%d}T23:55:00Z'),timeout=40)
            if r.status_code==200: break
            time.sleep(2)
        cache[k]=r.json()
    x=cache[k];return sum(v[5]*(v[1]+v[2]+v[3]+v[4])/4 for v in x)/sum(v[5] for v in x),max(v[0]%86400//3600 for v in x if v[5]>0)
def day(bases,d,a,b):
    """close, dollars: first quote with a candle; close from first base, dollars from all"""
    cl=np.nan;q=0;tr=False
    for n,bb in enumerate(bases):
        for k in('USD','USDC','USDT'):
            if f'{bb}-{k}' in prods:
                x=fetch(f'{bb}-{k}',a,b).get(d)
                if x: 
                    if not np.isfinite(cl): cl=x[4]
                    q+=x[5]*(fine(f'{bb}-{k}',d)[0] if x[2]/x[1]>1.4 else tp(x));tr=True;break
    return cl,q,tr
def features(e,t):
    j=ent.index(e);bases=mp.coinbase[e].split('/');a,b=t-31*one,t;i=cal.get_loc(t);r={}
    ser=[day(bases,t-k*one,a,b) for k in range(30)];usdt=[fetch('USDT-USD',a,b).get(t-k*one,[np.nan]*6)[4] for k in range(30)];btc=[day(['BTC'],t-k*one,a,b)[0]/C[i-k,ent.index('BTC#0')]-1 if i-k>=0 else np.nan for k in range(7)]
    first=pd.Timestamp(mp.cb_first[e])
    P=[ser[k][0]/C[i-k,j]-1 if i-k>=0 else np.nan for k in range(7)]
    r['cb_premium']=P[0];ok=[p for p in P if np.isfinite(p)];r['cb_premium_7d']=np.mean(ok) if len(ok)>=4 else np.nan
    F=[(1+P[k])/usdt[k]-1 for k in range(7)];r['cb_premium_fx']=F[0];ok=[p for p in F if np.isfinite(p)];r['cb_premium_fx_7d']=np.mean(ok) if len(ok)>=4 else np.nan
    L=[(1+P[k])/(1+btc[k])-1 for k in range(7)];r['cb_premium_rel']=L[0];ok=[p for p in L if np.isfinite(p)];r['cb_premium_rel_7d']=np.mean(ok) if len(ok)>=4 else np.nan
    r['cb_qv']=ser[0][1];r['cb_trading']=float(ser[0][2]);r['days_since_cb_list']=float((t-first).days);r['cb_listed']=1.
    for n,m in((7,5),(30,20)):
        x=y=0;c=0
        for k in range(n):
            if i-k>=0 and np.isfinite(C[i-k,j]) and t-k*one>=first: x+=ser[k][1];y+=Q[i-k,j];c+=1
        r[f'cb_share_{n}d']=x/(x+y) if c>=m else np.nan
    r['cb_share_chg']=r['cb_share_7d']-r['cb_share_30d'];return r
rng=np.random.default_rng(int(__import__('sys').argv[1]) if len(__import__('sys').argv)>1 else 11);cols=['cb_listed','cb_trading','days_since_cb_list','cb_qv','cb_premium','cb_premium_7d','cb_premium_fx','cb_premium_fx_7d','cb_premium_rel','cb_premium_rel_7d','cb_share_7d','cb_share_30d','cb_share_chg']
X=D[(D.cb_listed==1)&~D.index.get_level_values(0).isin(['IOTX#0','QUICK#1'])];idx=[X.index[k] for k in rng.choice(len(X),18,replace=False)]
idx+=[('MATIC#0',pd.Timestamp('2024-09-08')),('POL#0',pd.Timestamp('2024-10-05')),('GLM#0',pd.Timestamp('2022-03-12')),('RNDR#0',pd.Timestamp('2024-07-20')),('RENDER#0',pd.Timestamp('2024-08-10')),('LUNA#0',pd.Timestamp('2022-05-11')),('BCC#0',pd.Timestamp('2018-03-01')),('AXL#0',pd.Timestamp('2024-06-01'))]
bad={c:0 for c in cols};n=dict(bad)
for e,t in idx:
    f=features(e,t);g=D.loc[(e,t)];o=[]
    for c in cols:
        a,b=f[c],g[c];n[c]+=1
        if not np.isclose(a,b,rtol=1e-6,atol=1e-9,equal_nan=True): bad[c]+=1;o.append((c,a,b))
    print(e,t.date(),'ok' if not o else o,'prem %.4f'%f['cb_premium'])
print('checked',n,'\nmismatch',{k:v for k,v in bad.items() if v})
