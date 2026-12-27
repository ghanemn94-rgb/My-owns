import os,sys; B=os.getcwd(); os.environ['COINS_DIR']=B+'/nb/gate'; sys.path[:0]=[B,B+'/lib']; import numpy as np,pandas as pd,evaluate5 as e,coins; from coins import stats,yearly
D=coins.load(); m=e.load('tracks/stack'); P0=m.params; W=[('2021-01-01','2026-11-30'),('2022-01-01','2026-11-30')]; rng=np.random.default_rng(11)
for div in(1,6):
    def par(d=0,div=div): p=dict(P0(d)); p['floor']=p['floor']/div; return p
    m.params=par; m._weights.cache_clear(); E=m.elig(D,par(0)); y=D.idx.year; print(f'== floor / {div}: eligible coins a day, median',{int(k):int(np.median(E[y==k].sum(1))) for k in np.unique(y)}, 'BTC ever eligible',bool(E[:,D.btc].any()))
    for a,b in W:
        g=lambda **q: m.build(a,b,mods=('t2',),**q); n=g(); c=np.array([stats(g(draw=k))['cagr'] for k in range(1,41)]); p=par(0); G=m.gate(D,p,E); R=[]
        for _ in range(200):
            K=rng.random((D.C.shape[0]//7+2,D.C.shape[1]))[np.arange(D.C.shape[0])//7]; V=m.tranche(m.topk(K,E,p['k2']),p['h2'])*G[:,None]; R.append(stats(coins.sim(D,V/np.maximum(V.sum(1,keepdims=True),1),a,b))['cagr'])
        ew=E/np.maximum(E.sum(1,keepdims=True),1); print(f"{a[:4]}: central {stats(n)['cagr']:.1f}%/yr DD {stats(n)['dd']:.0f} | 40 neighbours median {np.median(c):.1f} (10th {np.percentile(c,10):.1f} 90th {np.percentile(c,90):.1f}, >=60: {(c>=60).mean():.0%}) | 0.30% {stats(g(fee_mult=2.))['cagr']:.1f} | +1 day {stats(g(delay=1))['cagr']:.1f} | random same gate median {np.median(R):.1f} 95th {np.percentile(R,95):.1f} | all coins equal {stats(coins.sim(D,ew,a,b,band=0))['cagr']:.1f} | years {yearly(n)}")
