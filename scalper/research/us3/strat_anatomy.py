"""anatomy: graded size of the dip trade by the pressure behind the weak close. Everything else is base.
rule  : ETF or SPY closes (15:57) in the lowest 30 % of its day range  (unchanged)
E1    : size `first` (0.5) when the ETF itself was not weak yesterday, size 1 when it was weak yesterday too (own ibs < th on both days)
C2    : as E1, but on the first day the size is a ramp in late selling: z = return of the last `win` minutes / 20-day daily vol ; 1 below lo, 0 above hi
The share not used by the dip is free for the momentum trade, as in e3.run. daily_root is not needed (no daily series is used)."""
import sys,os
for _p in ("work/imp3/lead","work/imp/final","lib"):
    if _p not in sys.path: sys.path.insert(0,_p)
import e3,numpy as np
def weights(X,mode="E1",k=386,th=.30,first=.5,win=30,lo=-.1,hi=.1,scale=1.):
    n=len(X["day"]); a=np.arange(n); K=e3.kk(X,k); base=e3.signal(X,k,th); W=np.zeros_like(base); rep=np.zeros(base.shape,bool); Z=np.zeros_like(base)
    for j,p in enumerate(X["P"]):
        i=e3.ibs_etf(X,j,k); weak=(i<th)&p["ok"]; rep[:,j]=np.r_[False,weak[:-1]]; c=p["L"]["c"]; Z[:,j]=np.nan_to_num((c[a,K]/c[a,K-win]-1)/np.where(p["sig"]>1e-4,p["sig"],np.nan))        # sig = std of the 20 daily returns before day d ; unknown -> z = 0 -> half size
        f=np.full(n,first) if mode=="E1" else np.clip((hi-Z[:,j])/(hi-lo),0,1) if mode=="C2" else np.ones(n); W[:,j]=base[:,j]*np.where(rep[:,j],1.,f)*scale
    return W,base,rep,Z
def strat(X,daily_root=None,mode="E1",cm=1.,**o):
    W,base,rep,Z=weights(X,mode,**o); r,q=e3.run(X,w=W,k=o.get("k",386),cm=cm,parts=True); q.update(base=base,repeat=rep,z=Z); return r,q
