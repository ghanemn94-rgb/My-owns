"""Candidate of the axis "uncorrelated sleeves": base + a small Bitcoin trend sleeve (BTREND).
  b[d]   = u[d] * min(cap, risk/sig[d])  share of the account in Bitcoin from the close of day d to the close of day d+1
  u[d]   = share of the look-backs (30, 60, 90, 180 calendar days) over which Bitcoin has risen; sig = standard deviation of its last 30 daily returns.
           Both use Bitcoin closes (00:00 UTC) up to the calendar day BEFORE d only; the order is filled at the Bitcoin close dated d (19:00-20:00 New York, about three hours after the decision at 15:57)
  base   = e3.run of the unchanged system on the other (1 - b) of the account. Total exposure never above 1.
Works on any X of e3.build / e3.synth and any daily_root with <btc>.npz (d, close or adj). No file or no history -> b = 0 and the result is exactly base.
strat(X, daily_root, risk=.005, cap=.25, looks=(30,60,90,180), volwin=30, btc="BTCUSD", cb=1e-3, cm=1., trend=True) -> (daily net return, info)"""
import numpy as np, os, sys
sys.path[:0]=[os.path.join(os.path.dirname(os.path.abspath(__file__)),"..","lead")]
import e3
def btc_weight(day,daily_root,risk,cap,looks,volwin,btc,trend=True):
    """-> b[d] (decided on day d), ret[d] = Bitcoin return from the close dated day[d-1] to the close dated day[d]"""
    n=len(day); f=f"{daily_root}/{btc}.npz"; z0=np.zeros(n)
    if not os.path.exists(f): return z0,z0.copy()
    z=np.load(f); d=z["d"].astype("datetime64[D]"); c=(z["adj"] if "adj" in z.files else z["close"]).astype(float); g=np.isfinite(c)&(c>0); d,c=d[g],c[g]
    if not len(d): return z0,z0.copy()
    D=np.arange(d[0],d[-1]+1); C=c[np.searchsorted(d,D,side="right")-1]; m=len(D); lr=np.r_[0,C[1:]/C[:-1]-1]                    # calendar grid, gaps carried forward
    up=np.zeros(m)
    for L in looks: up[L:]+=(C[L:]>C[:-L])/len(looks)
    if not trend: up[:]=1.; up[:max(looks)]=0
    cs,cq=np.cumsum(np.r_[0,lr]),np.cumsum(np.r_[0,lr*lr]); sg=np.full(m,np.nan); k=np.arange(volwin,m); a,b=(cs[k+1]-cs[k+1-volwin])/volwin,(cq[k+1]-cq[k+1-volwin])/volwin; sg[k]=np.sqrt(np.maximum(b-a*a,1e-12))
    w=up*np.nan_to_num(np.minimum(cap,risk/sg)); i=((day-D[0]).astype(int)); has=(i>=1)&(i<m); b_=np.zeros(n); b_[has]=w[i[has]-1]                    # yesterday's (calendar) close decides
    px=np.where((i>=0)&(i<m),C[np.clip(i,0,m-1)],np.nan); r=np.zeros(n); q=px[1:]/px[:-1]-1; r[1:]=np.where(np.isfinite(q),q,0.); b_[~np.isfinite(px)]=0; return b_,r
def strat(X,daily_root,risk=.005,cap=.25,looks=(30,60,90,180),volwin=30,btc="BTCUSD",cb=1e-3,cm=1.,trend=True,**kw):
    day=X["day"].astype("datetime64[D]"); n=len(day); b,rb=btc_weight(day,daily_root,risk,cap,looks,volwin,btc,trend); h=np.r_[0,b[:-1]]; base,q=e3.run(X,cm=cm,parts=True,**kw)
    J=len(X["P"]); ns=np.maximum(q["ok"].sum(1),1); clw=sum(np.where(p["ok"],q["w"][:,j],0)*p["cl"] for j,p in enumerate(X["P"]))/ns*cm
    g=(1-h)*base+h*rb; drift=h*(1+rb)/(1+g); r=g-np.abs(b-drift)*cb*cm-np.abs(b-h)*clw                                       # last term: the dip position is resized when b moves
    return r,dict(base=base,b=b,btc_ret=rb,btc_leg=h*rb-np.abs(b-drift)*cb*cm,exposure=(1-h)*q["exposure"]+h)
