from common import *
G=pd.read_pickle(OUT/'feat.pkl'); G=G[~G.stamp_late].copy(); R=[]
# later entries on event coins: full give-back, new high, delisting rebound
for e in G.itertuples():
    d=load_minutes(e.event_id); c=d.c.to_numpy(); v=d.vwap.bfill(limit=30).to_numpy(); n=len(c); f=int(e.f); p0=e.p0; g='del' if e.kind=='delisting' else ('list' if e.k2 in('new_spot','new_pair_krw') else e.k2); r=dict(g=g,y=e.y,event_id=e.event_id)
    a=f+60; b=min(f+4320,n-1)
    if a<b:
        hi=np.maximum.accumulate(c[f:b]); w=np.flatnonzero((c[a:b]<=p0)); 
        if hi[60]>p0*1.05 and len(w): i=a+w[0]+1; [r.__setitem__(f'gb{m}',v[i+m]/v[i]-1) for m in (60,1440,4320) if i+m<n]
        w=np.flatnonzero(c[a:b]>np.concatenate([[9e9],hi[:-1]])[a-f:b-f]*1.0)
        if hi[60]>p0*1.05 and len(w): i=a+w[0]+1; [r.__setitem__(f'nh{m}',v[i+m]/v[i]-1) for m in (60,1440,4320) if i+m<n]
    for s in (1440,4320,7200):
        for m in (1440,4320,7200):
            if f+s+m<n: r[f'w{s}_{m}']=v[f+s+m]/v[f+s]-1
    R.append(r)
R=pd.DataFrame(R); print('give-back entry / new-high entry'); show(R.groupby('g'),['gb60','gb1440','gb4320','nh60','nh1440','nh4320'],'g'); show(R[R.g=='list'].groupby('y'),['gb1440','nh1440','nh4320'],'y')
print('buy s minutes later, hold m'); show(R.groupby('g'),['w1440_1440','w1440_4320','w4320_1440','w4320_4320','w4320_7200','w7200_4320'],'g'); show(R[R.g=='del'].groupby('y'),['w1440_4320','w4320_4320','w7200_4320'],'del')
# new Binance coins: first-day momentum
N=pd.read_pickle(OUT/'newcoin.pkl'); N=N[N.ts>='2018']; N['m1d']=pd.qcut(N.e60_1440,4,labels=False); N['h1']=pd.qcut(N.e1_60,4,labels=False); print('new coin, by quartile of first-day return'); show(N.groupby('m1d'),['e1440_1440','e1440_4320','e1440_10080','e1440_20160'],'q'); show(N.groupby('h1'),['e60_60','e60_240','e60_1440','e60_10080'],'first hour q')
for y,x in N.groupby('y'): x=x[x.m1d==3]; print(y,len(x),round(100*x.e1440_10080.mean(),1),round(100*x.e1440_10080.median(),1))
