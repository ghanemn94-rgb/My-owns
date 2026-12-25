"""Hindsight ceiling of the whole-market universe: buy-and-hold of every name eligible on the first day, and random equal-weight books of 5/10/20 eligible names redrawn every 63 sessions (0.10% a side ignored: gross)."""
import sys,os; G=os.path.dirname(os.path.abspath(__file__)); sys.path[:0]=[G,G+'/lib']
import numpy as np,pandas as pd,broad
D=broad.load(); idx=D.idx; FND=set("SPY QQQ DIA IWM TQQQ SQQQ SOXL SOXS EEM EDC CWI GLD SLV GDX".split()); keep=np.array([e.split('#')[0] not in FND for e in D.ent]); C=pd.DataFrame(D.C).ffill().values; P=D.P; Y=lambda a,b:(idx[b]-idx[a]).days/365.25; e=len(idx)-1; rng=np.random.default_rng(0)
for s in ('2021-01-04','2022-01-03'):
    i=idx.searchsorted(pd.Timestamp(s)); el=np.flatnonzero(D.EL[i]&keep&np.isfinite(D.C[i])); g=C[e,el]/C[i,el]; c=100*(g**(1/Y(i,e))-1); o=np.argsort(-c); print(s,'eligible',len(el),'>=50%/yr',int((c>=50).sum()),'median',round(float(np.median(c)),1),'best',[(str(D.ent[el[k]]),round(float(c[k]))) for k in o[:12]],'SPY',round(100*((D.spy[e]/D.spy[i])**(1/Y(i,e))-1),1))
    for K in (5,10,20):
        r=np.zeros(4000)
        for t in range(i,e,63):
            u=min(t+63,e); x=np.flatnonzero(D.EL[t]&keep&np.isfinite(D.C[t])); h=C[u,x]/C[t,x]; pick=np.argpartition(rng.random((4000,len(x))),K,axis=1)[:,:K]; r+=np.log(h[pick].mean(1))
        q=100*(np.exp(r/Y(i,e))-1); print('  random books of',K,'median',round(float(np.median(q)),1),'99th pct',round(float(np.percentile(q,99)),1),'max',round(float(q.max()),1),'share>=50%',float((q>=50).mean()))
