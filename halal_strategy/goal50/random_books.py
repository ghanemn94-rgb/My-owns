# random 3-, 5-, 8- and 12-name halal books, weekly membership check, names kept until not eligible or a random ~3-month exit; equal slots, 0.03% a side. What does luck alone give in 2021-2026?
import os,numpy as np,pandas as pd
D=os.environ['HALAL_DATA']; P=pd.read_pickle(D+'/panel.pkl'); H=pd.read_pickle(D+'/sharia.pkl'); C=P['close'].ffill(limit=5); ok=(H['ok'].reindex_like(C).fillna(False)&P['member'].fillna(False)).values
i0=C.index.searchsorted(pd.Timestamp('2021-01-01'))-1; i1=C.index.searchsorted(pd.Timestamp('2026-11-30'),'right')-1; W=np.arange(i0,i1,5); W=np.append(W,i1); X=C.values; y=(C.index[i1]-C.index[i0]).days/365.25; rng=np.random.default_rng(0)
R=np.nan_to_num(X[W[1:]]/X[W[:-1]]-1,nan=0.); A=ok[W[:-1]]&np.isfinite(X[W[:-1]])
for K in (3,5,8,12):
    out=[]
    for d in range(3000):
        h=[]; g=0.
        for t in range(len(R)):
            n=[j for j in h if A[t,j] and rng.random()>1/13]; e=len(n)
            if e<K: c=np.flatnonzero(A[t]); c=c[~np.isin(c,n)]; n+=list(rng.choice(c,K-e,replace=False))
            g+=np.log((1+R[t,n].mean())*(1-2*.0003*(K-e)/K)); h=n
        out.append(100*(np.exp(g/y)-1))
    o=np.array(out); print(K,'names: median %.1f p90 %.1f p99 %.1f max %.1f share>=50%%: %.2f%%'%(np.median(o),*np.percentile(o,[90,99]),o.max(),100*(o>=50).mean()),flush=True)
