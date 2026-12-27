"""AFTER the opening: module t2 of the stack (calm leaders under a two-horizon breadth gate) looked at on its own. It was not a registered candidate, so this is description, not a test."""
import sys; sys.path[:0]=['.','./lib']; import numpy as np,pandas as pd,evaluate5 as e,coins; from coins import stats,yearly
m=e.load('tracks/stack'); D=coins.load(); g=lambda a,b='2026-11-30',**q: m.build(a,b,mods=('t2',),**q)
for a in('2021-01-01','2022-01-01','2018-03-01','2023-01-01'):
    c=np.array([stats(g(a,draw=k))['cagr'] for k in range(1,41)]); n=g(a); d=n.pct_change().dropna(); f=lambda k:((1+d.drop(d.nlargest(k).index)).prod()**(365.25/len(d))-1)*100
    print(a,'central %.1f DD %.0f | 40 neighbours median %.1f (10th %.1f 90th %.1f, >=60: %.0f%%) | 0.30%% %.1f | +1 day %.1f | without 10 best days %.1f'%(stats(n)['cagr'],stats(n)['dd'],np.median(c),*np.percentile(c,[10,90]),100*(c>=60).mean(),stats(g(a,fee_mult=2.))['cagr'],stats(g(a,delay=1))['cagr'],f(10)))
n=g('2021-01-01'); q=n.groupby([n.index.year,n.index.quarter]).last(); print((100*(q/q.shift(1).fillna(1)-1)).round(0).astype(int).to_dict())
W,_=m._weights(0,('t2',)); i=D.idx.get_loc(pd.Timestamp('2021-01-01')); j=D.idx.get_loc(pd.Timestamp('2021-12-31')); r=np.nan_to_num(pd.DataFrame(D.O).shift(-2).values/pd.DataFrame(D.O).shift(-1).values-1); s=(W*np.log1p(np.clip((W*r).sum(1),-.9,9))[:,None]*0+W*r)[i:j].sum(0); o=np.argsort(-s)[:10]; print('2021 sum of daily contributions, points',[(str(D.ent[k]),round(100*s[k])) for k in o],'total',round(100*s.sum()))
for k in(1,3,5,10):
    V=W.copy(); V[:,np.argsort(-s)[:k]]=0; print('2021-26 with the',k,'best coins of 2021 in cash',round(stats(coins.sim(D,V,'2021-01-01','2026-11-30'))['cagr'],1))
# random coins under the same gate and slots
rng=np.random.default_rng(5); on=W.sum(1); p=m.params(0); E=m.elig(D,p); out=[]
G=m.gate(D,p,E)
for z in range(200):
    K=rng.random((D.C.shape[0]//7+2,D.C.shape[1]))[np.arange(D.C.shape[0])//7]; V=m.tranche(m.topk(K,E,p['k2']),p['h2'])*G[:,None]; out.append([stats(coins.sim(D,V/np.maximum(V.sum(1,keepdims=True),1),a,'2026-11-30'))['cagr'] for a in('2021-01-01','2022-01-01')])
out=np.array(out); print('random coins, same gate: from 2021 median %.1f 95th %.1f max %.1f | from 2022 median %.1f 95th %.1f'%(np.median(out[:,0]),np.percentile(out[:,0],95),out[:,0].max(),np.median(out[:,1]),np.percentile(out[:,1],95)))
