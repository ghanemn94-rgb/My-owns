"""US leveraged-ETF system: (A) noise-area intraday momentum + (B) weak-close dip buy. 30-min segments, next-minute-open fills."""
import sys,os,numpy as np,numba as nb; sys.path[:0]=["lib"]
from us1 import mat,prep
F=np.array([2,3,4,5,10,.5,1/3,.25,.2,.1,1/15,1/10])
@nb.njit(cache=True)
def mompos(o,h,l,c,v,last,pc,split,look,mult,step,K):
    """P[d,k]=desired momentum position decided at the close of minute step*k-1, k=1..K-1 (P[:,0]=0)"""
    D=o.shape[0]; P=np.zeros((D,K)); mv=np.abs(c/o[:,:1]-1)
    for d in range(look,D):
        op=o[d,0]; p=pc[d] if not split[d] else op; ub=max(op,p); lb=min(op,p); pos=0; pv=0.; vv=0.
        for m in range(0,last[d]):
            ty=(h[d,m]+l[d,m]+c[d,m])/3; pv+=ty*v[d,m]; vv+=v[d,m]
            if (m+1)%step!=0: continue
            k=(m+1)//step
            if k>=K: break
            vw=pv/vv if vv>0 else c[d,m]; s=mv[d-look:d,m].mean()*mult; U=ub*(1+s); B=lb*(1-s); x=c[d,m]
            if pos==1 and x<max(U,vw): pos=0
            if pos==-1 and x>min(B,vw): pos=0
            if x>U and x>vw: pos=1
            elif x<B and x<vw: pos=-1
            P[d,k]=pos
        kl=(last[d])//step
        for k in range(kl+1,K): P[d,k]=P[d,kl]
    return P
class Sym:
    def __init__(s,tk,root="data",d0=None,d1=None,look=14,mult=1.0,step=30):
        M=mat(tk,d0=d0,d1=d1,root=f"{root}/us1m") if isinstance(root,str) else mat_multi(tk,root)
        s.tk=tk; s.d=M["d"]; pc,sp=prep(M); K=390//step; s.P=mompos(M["o"],M["h"],M["l"],M["c"],M["v"],M["last"],pc,sp,look,mult,step,K)
        cl=M["c"][:,-1]; px=np.concatenate([M["o"][:,::step],cl[:,None]],1); s.seg=px[:,1:]/px[:,:-1]-1    # D x K segment returns
        j=np.r_[1,px[1:,0]/cl[:-1]]
        for i in np.nonzero((j>1.6)|(j<.62))[0]: j[i]/=F[np.argmin(np.abs(np.log(F/j[i])))]
        s.on=j-1                                                                          # overnight return INTO day d
        k=np.minimum(M["last"],379); a=np.arange(len(k)); hi=np.array([M["h"][i,:k[i]+1].max() for i in a]); lo=np.array([M["l"][i,:k[i]+1].min() for i in a]); s.ibs=(M["c"][a,k]-lo)/np.maximum(hi-lo,1e-9)
        s.r=(1+s.on)*np.prod(1+s.seg,1)-1; s.px=cl
def mat_multi(tk,roots):
    A=[mat(tk,root=f"{r}/us1m") for r in roots]; return {k:np.concatenate([a[k] for a in A]) for k in A[0]}
def pnl(s,wm=1.,wd=1.,th=.3,cap=1.0,cost=2.5e-4,short=True,dip=None,path=False):
    """combined target position per segment, clipped to +-cap of equity; overnight leg = dip position"""
    D,K=s.P.shape; g=(s.ibs<th)*1. if dip is None else dip; dp=np.r_[0,g[:-1]]*wd; P=s.P if short else np.maximum(s.P,0)
    W=np.clip(P*wm+dp[:,None],-cap,cap); ov=np.clip(dp,-cap,cap)
    eq=np.zeros(D); prev=np.zeros(D)      # position carried at previous close == ov
    tr=np.abs(np.diff(np.concatenate([ov[:,None],W],1),axis=1)).sum(1)       # first segment change happens at the open
    nxt=np.r_[ov[1:],0]; tr=tr+np.abs(nxt-W[:,-1])
    r=ov*s.on+(W*s.seg).sum(1)-tr*cost
    return (r,W,ov,tr) if path else r
