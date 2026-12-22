"""portfolio layer: acceptance under gross cap with worst-first ordering inside a bar, bar-by-bar mark to market"""
from mr import *
@nb.njit(cache=True)
def mtm(pnl,gross,netx,c,off,eb,xb,L,P,side,cost_in,cost_out,fund,w):
    """add w*side*return path (relative to entry notional) of each trade to the global pnl array"""
    for q in range(len(eb)):
        j=eb[q]; x=xb[q]; prev=L[q]
        for k in range(j,x+1):
            gross[off+k]+=w; netx[off+k]+=w*side[q]
            p=P[q] if k==x else (c[k] if np.isfinite(c[k]) else prev)
            pnl[off+k]+=w*side[q]*(p-prev)/L[q]; prev=p
        pnl[off+j]-=w*cost_in[q]; pnl[off+x]-=w*(cost_out[q]+fund[q])
def portfolio(S,TR,w,cap,g0,T,getc=None,seed=None):
    """TR: dict sym-> array of wick_sim/mkt_sim rows + side col 12. returns dict with per-bar pnl etc. seed: random instead of worst-first order"""
    rows=[]
    for si,x in enumerate(S.syms):
        if x not in TR or len(TR[x])==0: continue
        a=TR[x]; off=(S.meta[x]["t0"]-g0)//STEP; rows.append(np.c_[a,np.full(len(a),si),a[:,0]+off,a[:,1]+off])
    if not rows: return None
    R=np.concatenate(rows); si,eb,xb=R[:,-3].astype(int),R[:,-2].astype(np.int64),R[:,-1].astype(np.int64)
    adv=R[:,11] if seed is None else np.random.default_rng(seed).random(len(R))
    od=np.lexsort((adv,eb)); R,si,eb,xb=R[od],si[od],eb[od],xb[od]; ok=accept(eb,xb,w,cap,1); 
    pnl=np.zeros(T); gr=np.zeros(T); nx=np.zeros(T); Q=R[ok]; qs=si[ok]
    for s in np.unique(qs):
        x=S.syms[s]; b=Q[qs==s]; c=np.asarray(S.get(x,True)[1][3],dtype=np.float64); off=(S.meta[x]["t0"]-g0)//STEP
        maker_in=2e-4; mtm(pnl,gr,nx,c,off,b[:,0].astype(np.int64),b[:,1].astype(np.int64),b[:,2],b[:,3],b[:,12],np.full(len(b),maker_in),b[:,5]-maker_in,b[:,6],w)
    return dict(pnl=pnl,gross=gr,netx=nx,trades=Q,sid=qs,eb=eb[ok],taken=ok.mean(),n=int(ok.sum()))
def day_series(pnl,g0,first=None):
    d=(g0+np.arange(len(pnl))*STEP)//86400000; u,s=np.unique(d,return_index=True); return u.astype("datetime64[D]"),np.add.reduceat(pnl,s)
def rep(name,days,r,split=np.datetime64("2023-07-01"),ann=365):
    y=days.astype("datetime64[Y]").astype(int)+1970; f=lambda q:(0,0,0) if len(q)<2 else (100*q.mean(),q.mean()/q.std()*ann**.5 if q.std()>0 else 0,100*((np.cumprod(1+q)/np.maximum.accumulate(np.cumprod(1+q)))-1).min())
    k=np.nonzero(r)[0]; days,r,y=days[k[0]:],r[k[0]:],y[k[0]:]; a,b=r[days<split],r[days>=split]
    print(f"{name}\n  ALL %.4f%%/d SR %.2f DD %.1f | DESIGN %.4f SR %.2f DD %.1f | CONFIRM %.4f SR %.2f DD %.1f | worst day %.2f%%"%(*f(r),*f(a),*f(b),100*r.min()))
    print("  "+" ".join(f"{q}:{100*r[y==q].mean():.4f}/{f(r[y==q])[1]:.2f}" for q in np.unique(y)))
    return f(r),f(a),f(b)
