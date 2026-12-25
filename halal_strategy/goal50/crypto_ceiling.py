# what the market itself offered: buy-and-hold of single coins, and random monthly books of the coins that existed then
import sys; import pathlib; sys.path[:0]=[str(pathlib.Path(__file__).resolve().parent/"lib")]
import numpy as np,pandas as pd,universe as U
cg=lambda r,y:100*(np.maximum(r,1e-9)**(1/y)-1)
for c in ("user","pit"):
    D=U.crypto(c); C=pd.DataFrame(D.C,D.idx,D.names)
    for a in ("2021-01-01","2022-01-01"):
        i=D.idx.searchsorted(pd.Timestamp(a)); L=C.iloc[i].dropna().index; e=C.ffill().loc[:"2026-11-30",L].iloc[-1]; y=(pd.Timestamp("2026-11-30")-pd.Timestamp(a)).days/365.25; r=cg((e/C.iloc[i][L]).values,y); s=pd.Series(r,L).sort_values(ascending=False); print(c,a,"coins",len(s),">=60%/yr:",int((s>=60).sum()),"BTC %.1f"%s["BTC" if "BTC" in s else s.index[0]],"median %.1f"%s.median(),"best",s.head(4).round(1).to_dict())
    # random monthly rotations of K coins, long only, rebalanced every 30 days, only on days BTC > SMA50 (the filter all good rules share)
    rng=np.random.default_rng(0); O=pd.DataFrame(D.O,D.idx,D.names); ro=(O.astype(float).shift(-1)/O.astype(float)-1).clip(-.99,3).fillna(0).values.astype(float); b=C["BTC"]; on=(b>b.rolling(50).mean()).shift(1).fillna(False).values.astype(float); av=(C.notna().rolling(200).sum()>=200).shift(1).fillna(False).values.astype(bool)
    for a in ("2021-01-01","2022-01-01"):
        i0,i1=D.idx.searchsorted(pd.Timestamp(a)),D.idx.searchsorted(pd.Timestamp("2026-11-30")); y=(i1-i0)/365.25; out=[]
        for k in range(2000):
            K=int(rng.integers(1,5)); lg=0.
            for t in range(i0,i1,30):
                p=np.flatnonzero(av[t]); h=rng.choice(p,min(K,len(p)),replace=False); g=on[t:min(t+30,i1)]; lg+=np.log1p(ro[t:min(t+30,i1)][:,h].mean(1)*g).sum()-.0015*2*max(1,np.abs(np.diff(g.astype(int))).sum())
            out.append(cg(np.exp(lg),y))
        print("   random monthly books with the SMA50 filter from",a[:4],"median %.1f, 95th %.1f, 99th %.1f, max %.1f, share >=60%%: %.2f%%"%(np.median(out),*np.percentile(out,[95,99]),max(out),100*np.mean(np.array(out)>=60)))
