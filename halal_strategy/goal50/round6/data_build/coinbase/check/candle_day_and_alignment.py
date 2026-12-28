"""which minute does a daily candle end? daily candle vs own aggregation of hourly candles; plus same-day / previous-day alignment with the panel"""
import requests,time,numpy as np,pandas as pd
R='/tmp/claude-0/s/003151423616/scratchpad/r6/raw/coinbase';S=R+'/../../sealed/'
z=np.load(S+'coins.npz',allow_pickle=True);cal=pd.DatetimeIndex(z['cal']);ent=list(z['ent'].astype(str));C=z['c'];O=z['o']
mp=pd.read_csv(R+'/map_coinbase.csv');mp=mp[mp.status=='ok'].set_index('ent');s=requests.Session();s.headers['User-Agent']='research-client/1.0';rng=np.random.default_rng(5);n=0;bad=[]
def raw(b):
    import os
    for q in('USD','USDC','USDT'):
        f=f'{R}/candles/{b}-{q}.csv'
        if os.path.exists(f): d=pd.read_csv(f);d.index=pd.to_datetime(d.time,unit='s');return f'{b}-{q}',d
for e in rng.choice(mp.index,30,replace=False):
    pid,d=raw(mp.coinbase[e].split('/')[0]);t=d.index[rng.integers(3,len(d))]
    r=s.get(f'https://api.exchange.coinbase.com/products/{pid}/candles',params=dict(granularity=3600,start=t.isoformat()+'Z',end=(t+pd.Timedelta(hours=23)).isoformat()+'Z'));time.sleep(.25);h=pd.DataFrame(r.json(),columns='time low high open close volume'.split()).sort_values('time')
    if not len(h): bad.append((pid,t,'none'));continue
    x=d.loc[t];ok=np.isclose(h.close.iloc[-1],x.close)and np.isclose(h.open.iloc[0],x.open)and np.isclose(h.high.max(),x.high)and np.isclose(h.low.min(),x.low)and np.isclose(h.volume.sum(),x.volume,rtol=1e-6);n+=1
    if not ok: bad.append((pid,str(t.date()),h.close.iloc[-1],x.close,h.volume.sum(),x.volume,len(h)))
print('daily = 24 hourly candles 00..23 UTC',n-len(bad),'of',n,bad)
rows=[]
for e in mp.index:
    pid,d=raw(mp.coinbase[e].split('/')[0]);j=ent.index(e);pc=pd.Series(C[:,j],cal).dropna();c=d.close.reindex(pc.index);o=d.open.reindex(pc.index)
    a=(np.log(c/pc)).abs().median();b=np.log(o/pc.shift()).abs().median();q=np.log(c/pc.shift()).abs().median();rows.append((e,len(c.dropna()),a,b,q))
x=pd.DataFrame(rows,columns='ent n same_close open_vs_prev_close close_vs_prev_close'.split());print(x.describe());print(x[x.same_close>=x.close_vs_prev_close*.5])
