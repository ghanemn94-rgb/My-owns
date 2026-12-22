"""Shared research engine.  Conventions
 * panel row i covers bar [t_i, t_i+tf).  A signal computed from rows <= i may only be traded from the OPEN of row i+1.
 * bt_weights shifts by one bar internally -> pass weights computed with info through the close of row i in row i.
"""
import numpy as np, json, os, math
ROOT=os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PAN=ROOT+"/data/panel"
class Panel:
    def __init__(s,tf="1h",root=PAN):
        s.tf=tf; s.dir=f"{root}/{tf}"; m=json.load(open(s.dir+"/meta.json")); s.syms=m["syms"]; s.t=np.load(s.dir+"/t.npy"); s.step=m["step"]
        s.ix={x:i for i,x in enumerate(s.syms)}
    def __getattr__(s,k):
        # o,h,l,c,qv(quote vol),n(trades),tbq(taker buy quote vol),fund (funding charged to a position held during the bar)
        if k in("o","h","l","c","qv","n","tbq","fund"):
            a=np.load(f"{s.dir}/{k}.npy",mmap_mode="r"); setattr(s,k,a); return a
        raise AttributeError(k)
def bars_per_day(p): return int(86400000//p.step)
def roll_sum(x,w):
    x=np.nan_to_num(np.asarray(x,dtype=np.float64)); c=np.cumsum(x,0); r=c.copy(); r[w:]=c[w:]-c[:-w]; return r
def universe(p,topk=50,days=30,min_age_days=30,min_qv=0,exclude=()):
    """point-in-time mask: top-k by trailing quote volume, using only rows <= i. Refreshed daily."""
    b=bars_per_day(p); v=roll_sum(p.qv,b*days)/days; ok=np.isfinite(p.c); age=np.cumsum(ok,0); 
    v=np.where(ok&(age>=min_age_days*b),v,-1); 
    for s in exclude:
        if s in p.ix: v[:,p.ix[s]]=-1
    m=np.zeros(v.shape,bool); 
    for i in range(b-1,len(v),b):
        r=v[i]; idx=np.argsort(-r)[:topk]; idx=idx[(r[idx]>max(min_qv,0))]; m[i:i+b,idx]=True
    return m&ok, v
STABLE=["USDCUSDT","BUSDUSDT","FDUSDUSDT","TUSDUSDT","USDPUSDT","USTCUSDT","USTUSDT","BTCDOMUSDT","DEFIUSDT","BTCSTUSDT","FOOTBALLUSDT","BLUEBIRDUSDT","USDEXUSDT","EURUSDT"]
def slip_bps(dayqv):
    """half-spread+impact per side in bps by trailing daily quote volume (USD). conservative retail size (<$20k per clip)."""
    v=np.maximum(np.nan_to_num(dayqv),1e5); return np.clip(1.0+6.0*np.sqrt(5e7/v)/1.0*0.5,1.0,25.0)   # 5bn->1.3, 500m->1.95, 100m->3.1, 50m->4, 10m->7.7bps
def bt_weights(p,W,fee_bps=5.0,dayqv=None,slip=None,with_fund=True,lag=1):
    """W[T,N]: target weights (fraction of equity) known at close of row i. executed at open of i+lag. returns dict of per-bar arrays."""
    T,N=W.shape; W=np.nan_to_num(W); w=np.zeros_like(W,dtype=np.float32); w[lag:]=W[:T-lag]
    o=np.asarray(p.o,dtype=np.float64); c=np.asarray(p.c,dtype=np.float64)
    nx=np.full_like(o,np.nan); nx[:-1]=o[1:]; nx=np.where(np.isfinite(nx),nx,c); r=np.nan_to_num(nx/o-1)
    w=np.where(np.isfinite(o),w,0)
    # drift-aware turnover: weight before trade = previous w grown by its return relative to equity
    g=(w*r).sum(1); prev=np.zeros_like(w); prev[1:]=w[:-1]*(1+r[:-1])/(1+g[:-1])[:,None]
    dw=np.abs(w-prev)
    if slip is None: slip=slip_bps(roll_sum(p.qv,bars_per_day(p)*7)/7 if dayqv is None else dayqv); s2=np.empty_like(slip); s2[1:]=slip[:-1]; s2[0]=slip[0]; slip=s2
    cost=(dw*(fee_bps+slip)/1e4).sum(1); f=(w*np.nan_to_num(p.fund)).sum(1) if with_fund else np.zeros(T)
    net=g-cost-f
    return dict(net=net,gross=g,cost=cost,fund=f,turn=dw.sum(1),lev=np.abs(w).sum(1),expo=w.sum(1),t=p.t)
def daily(t,net,tz_ms=0):
    """compound per-bar net returns to UTC-day returns -> (day index array of ints, returns)"""
    d=(np.asarray(t)+tz_ms)//86400000; u,s=np.unique(d,return_index=True); l=np.log1p(np.maximum(net,-0.999)); return u,np.expm1(np.add.reduceat(l,s))
def stats(dr,ann=365,trials=1):
    dr=np.asarray(dr,float); n=len(dr)
    if n<5 or dr.std()==0: return dict(n=n)
    eq=np.cumprod(1+dr); pk=np.maximum.accumulate(np.r_[1,eq])[1:]; dd=(eq/pk-1).min(); sr=dr.mean()/dr.std(ddof=1); z=(dr-dr.mean())/dr.std()
    sk=(z**3).mean(); ku=(z**4).mean(); se=math.sqrt(max(1e-12,(1-sk*sr+(ku-1)/4*sr*sr)/(n-1)))
    # deflated sharpe: expected max sharpe of `trials` null strategies
    from math import erf,sqrt,log
    e0=0.0
    if trials>1:
        from statistics import NormalDist as ND
        g=0.5772156649; e0=se*((1-g)*ND().inv_cdf(1-1/trials)+g*ND().inv_cdf(1-1/(trials*math.e)))
    psr=0.5*(1+erf(((sr-e0)/se)/sqrt(2)))
    return dict(n=n,mean_day_pct=100*dr.mean(),geo_day_pct=100*(eq[-1]**(1/n)-1) if eq[-1]>0 else -100,sharpe=sr*math.sqrt(ann),t=sr*math.sqrt(n),maxdd_pct=100*dd,win_days=100*(dr>0).mean(),worst_day=100*dr.min(),best_day=100*dr.max(),skew=sk,total_x=eq[-1],psr_deflated=psr)
def show(name,res,ann=365,split_years=True,trials=1):
    u,dr=daily(res["t"],res["net"]); 
    nz=np.nonzero(res["lev"]>0)[0]
    if len(nz)==0: print(name,"no trades"); return u,dr
    a=res["t"][nz[0]]//86400000; k=u>=a; u,dr=u[k],dr[k]; s=stats(dr,ann,trials); T=len(res["net"])/max(1,len(np.unique(res["t"]//86400000)))
    m=res["t"]//86400000>=a
    print(f"{name}: day {s['mean_day_pct']:.3f}% geo {s['geo_day_pct']:.3f}% SR {s['sharpe']:.2f} t {s['t']:.1f} DD {s['maxdd_pct']:.1f}% win {s['win_days']:.0f}% | gross/d {100*res['gross'][m].mean()*T:.3f} cost/d {100*res['cost'][m].mean()*T:.3f} fund/d {100*res['fund'][m].mean()*T:.3f} turn/d {res['turn'][m].mean()*T:.2f} lev {res['lev'][m].mean():.2f} DSR {s['psr_deflated']:.3f}")
    if split_years:
        y=(np.array(u,dtype="datetime64[D]")).astype("datetime64[Y]").astype(int)+1970
        print("   "+" | ".join(f"{q}: {100*dr[y==q].mean():.3f}%/d SR {dr[y==q].mean()/dr[y==q].std()*math.sqrt(ann):.2f}" for q in np.unique(y) if (y==q).sum()>20))
    return u,dr
