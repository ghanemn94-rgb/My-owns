"""building blocks of the 'smooth' research. All causal: a quantity at minute k uses bars 0..k only."""
import sys; sys.path[:0]=["work/imp3/lead"]
import e3,numpy as np,numba as nb
def rpos(X,M,k,kind="hl"):
    """position of the last price inside the day's range at minute k. hl raw high/low; c1 1-minute closes; c5 5-minute closes; vw 5-minute VWAPs (all incl. the open and the last price)"""
    n=len(X["day"]); K=e3.kk(X,k); p=e3.price(X,M,k); O=M["o"][:,0]; ok=np.arange(390)[None]<=K[:,None]
    if kind=="hl": lo=np.where(ok,M["l"],np.inf).min(1); hi=np.where(ok,M["h"],-np.inf).max(1)
    elif kind=="c1": lo=np.where(ok,M["c"],np.inf).min(1); hi=np.where(ok,M["c"],-np.inf).max(1)
    elif kind=="c5": b=M["c"][:,4::5]; o5=ok[:,4::5]; lo=np.where(o5,b,np.inf).min(1); hi=np.where(o5,b,-np.inf).max(1)
    elif kind=="vw":
        tp=(M["h"]+M["l"]+M["c"])/3; v=M["v"].reshape(n,78,5).sum(2); pv=(tp*M["v"]).reshape(n,78,5).sum(2); b=np.where(v>0,pv/np.maximum(v,1e-9),M["c"][:,4::5]); o5=ok[:,4::5]; lo=np.where(o5,b,np.inf).min(1); hi=np.where(o5,b,-np.inf).max(1)
    if kind!="hl": lo=np.minimum(np.minimum(lo,p),O); hi=np.maximum(np.maximum(hi,p),O)
    return (p-lo)/np.maximum(hi-lo,1e-9)
def ramp(s,lo,hi): return np.clip((hi-s)/(hi-lo),0,1) if hi>lo else (s<hi).astype(float)
def comb(a,b,how):
    return np.maximum(a,b) if how=="max" else (a+b)/2 if how=="mean" else 1-(1-a)*(1-b) if how=="or" else np.minimum(1,a+b) if how=="sum" else a
@nb.njit
def _momg(o,h,l,c,v,io,pc,flatm,ok,iok,cl,ci,look,first,every,mult):
    """e3._mom with a free first check minute"""
    n=o.shape[0]; R=np.zeros(n); S=np.zeros(n,np.int8); mv=np.abs(c/o[:,:1]-1)
    for d in range(look,n):
        if not ok[d]: continue
        ub=max(o[d,0],pc[d]); lb=min(o[d,0],pc[d]); g=o[d,0]-pc[d]; pos=0; done=False; pv=0.; vv=0.; ent=0.; end=flatm[d]
        for m in range(end-1):
            pv+=(h[d,m]+l[d,m]+c[d,m])/3*v[d,m]; vv+=v[d,m]
            if m+1>=first and (m+1-first)%every==0:
                w=pv/vv if vv>0 else c[d,m]; s=mult*mv[d-look:d,m].mean(); U=max(ub*(1+s),w); B=min(lb*(1-s),w); x=c[d,m]
                if (pos==1 and x<U) or (pos==-1 and x>B): cc=cl[d] if pos==1 else ci[d]; px=o[d,m+2] if pos==1 else io[d,m+2]; R[d]=px/ent*(1-cc)*(1-cc)-1; pos=0
                if pos==0 and not done:
                    if x>U and g>0: pos=1; done=True; ent=o[d,m+2]; S[d]=1
                    elif x<B and g<0 and iok[d]: pos=-1; done=True; ent=io[d,m+2]; S[d]=-1
        if pos: px=o[d,end] if pos==1 else io[d,end]; cc=cl[d] if pos==1 else ci[d]; R[d]=px/ent*(1-cc)*(1-cc)-1
    return R,S
def momg(X,j,k=386,look=14,first=30,every=30,mult=1.):
    p=X["P"][j]; M,I=p["L"],p["I"]; e=np.minimum(e3.kk(X,k)+2,X["last"])
    return _momg(M["o"],M["h"],M["l"],M["c"],M["v"],I["o"] if I is not None else M["o"],np.nan_to_num(p["pc"]),e,p["ok"],p["iok"],p["cl"],p["ci"],look,first,every,mult)
def okm(X): return np.column_stack([p["ok"] for p in X["P"]])
