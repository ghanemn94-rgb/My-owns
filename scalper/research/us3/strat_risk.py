"""risk/strategy.py - the base dip+momentum system with a constant risk budget on the 24-hour dip position.
 size   s[d,j] = min(1, T / vol20[d,j])     vol20 = standard deviation of the last 20 returns from decision minute to decision minute (15:57 to 15:57, today included)
 limit  total dip exposure of the account overnight <= L (both sleeves are cut in proportion)
 stop   30-minute checks from the 10:00 close to the last check before the dip decision: price < entry*(1 - D*sig) -> sell the whole dip position of this ETF, filled one full minute later, then cash until 15:57
        (sig = standard deviation of the last 20 official close-to-close returns, known before the open)
 the momentum sleeve is unchanged (full sleeve on days without a dip signal, never on dip days). T=None, L=None, D=None gives the base system.
 g < 1 (not a candidate): only the fraction g is held overnight, the rest is bought at 9:31."""
import numpy as np, e3
CANDIDATES={"C1_constrisk":dict(T=.04,D=1.5,L=None),"C2_constrisk_cap":dict(T=.04,D=1.5,L=.6)}
def _dvol(X,j,k,N):
    p=X["P"][j]; n=len(X["day"]); px=e3.price(X,p["L"],k); O=p["L"]["o"][:,0]; r=np.full(n,np.nan)
    with np.errstate(all="ignore"): r[1:]=p["C"][:-1]/px[:-1]*(1+p["on"][1:])*px[1:]/O[1:]-1
    i=np.nonzero(p["ok"]&np.isfinite(r))[0]; o=np.full(n,np.nan)
    for a in range(N-1,len(i)): o[i[a]]=r[i[a-N+1:a+1]].std()
    return o
def strat(X,daily_root=None,T=.04,D=1.5,L=None,g=1.,k=386,every=30,start=29,N=20,cm=1.,w=None,mult=1.):
    n=len(X["day"]); J=len(X["P"]); a=np.arange(n); mm=np.arange(390); K=e3.kk(X,k); sg=e3.signal(X,k) if w is None else w; okm=np.column_stack([p["ok"] for p in X["P"]]); ns=np.maximum(okm.sum(1),1)
    v=np.column_stack([_dvol(X,j,k,N) for j in range(J)]); s=np.ones((n,J)) if T is None else np.where(np.isfinite(v),np.minimum(1,T/np.maximum(v,1e-9)),1.)
    W=sg*s*mult; tot=W.sum(1)/ns
    if L is not None: W=W*np.minimum(1,L/np.maximum(tot,1e-9))[:,None]
    out=np.zeros((n,J)); stopm=np.full((n,J),-1); dayw=np.zeros((n,J))
    for j,p in enumerate(X["P"]):
        M=p["L"]; ok=p["ok"]; c=p["cl"]*cm; F=e3.fill(X,j,k); O=M["o"][:,0]; b=np.ones(n)
        with np.errstate(all="ignore"): b[1:]=p["C"][:-1]/F[:-1]*(1+p["on"][1:]); e=b*F/O; val=M["c"]/O[:,None]*b[:,None]            # value of one unit bought at yesterday's fill
        h=np.r_[0,W[:-1,j]]*ok; m=e3.mom_unit(X,j,k)[0]*mult; m=np.r_[1,1-sg[:-1,j]]*(m-(cm-1)*2*p["cl"]*(m!=0)*mult)
        up=np.where(ok,1-g,0.) if g<1 else np.zeros(n); pu=np.where(ok,b*M["o"][:,1]/O,1.); sell=np.zeros(n); ps=np.ones(n)
        if D is not None:
            with np.errstate(all="ignore"): z=(val<1-D*p["sig"][:,None])&((mm>=start)&((mm-start)%every==0))[None]&(mm[None]<K[:,None]-1)
            t=np.where(z.any(1)&ok,z.argmax(1),-1); q=t>=0; sell=q.astype(float); ps=np.where(q,b*M["o"][a,np.minimum(np.maximum(t,0)+2,389)]/O,1.); stopm[:,j]=np.where(h>0,t,-1)
        e=np.where(ok,e,1.); left=1-sell; u=np.where(ok,-g-up*pu+sell*ps+left*e,0.); cost=(up*pu+sell*ps)*c; drift=h*left*e/(1+h*u)
        out[:,j]=h*u+m-h*cost-np.abs(np.where(ok,W[:,j]*g,0)-drift)*c; dayw[:,j]=h
    r=(out*okm).sum(1)/ns
    return r,dict(sleeves=out,signal=sg,weights=W,stop_minute=stopm,vol=v,overnight=(W*g*okm).sum(1)/ns)
