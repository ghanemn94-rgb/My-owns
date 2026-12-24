"""Base system + two scheduled-event holdings for idle money (calendar researcher).
Rule: at the 15:57 decision of day d-1 a sleeve without a dip signal is idle. If day d is (a) the last trading day before a scheduled NYSE holiday or (b) a scheduled FOMC statement day, the idle sleeve buys
`asset` at the fill of day d-1 and sells it at the first of: the fill of that day's momentum entry, 13:55 on an FOMC day (12:25 when the statement came at 12:30), the 15:57 decision/fill of day d.
Everything else is base. Total exposure never above 1. Calendar = NYSE rule + the published FOMC schedule, both known in advance; no fitted parameter."""
import os,sys,numpy as np
_H=os.path.dirname(os.path.abspath(__file__)); sys.path[:0]=[os.path.join(_H,"..","lead"),_H]
import e3,cal,fomc as FO
def _on(X,t,droot):
    n=len(X["day"]); z=np.load(f"{droot}/{t}.npz"); i=np.searchsorted(z["d"],X["day"]); i=np.minimum(i,len(z["d"])-1); g=z["d"][i]==X["day"]; p=np.where(g,z["adj"][i],np.nan); C=X[t]["c"][np.arange(n),X["last"]]; on=np.r_[np.nan,p[1:]/p[:-1]]/(C/X[t]["o"][:,0])-1; return on,C
def _spy3(X,droot):
    """3x S&P 500 (UPRO) simulated from SPY minute bars, reset at every close; 1.5 bp per night for fee and financing, 5 bp cost per side (checked on real UPRO bars: 0.995 correlation of the event nights)"""
    n=len(X["day"]); on,C=_on(X,"SPY",droot); M=X["SPY"]["o"]; O=M[:,:1]; g=np.nan_to_num(on)[:,None]; o=1+3*((1+g)*M/O-1)-1.5e-4; return dict(o=o,on=o[:,0]-1,C=1+3*((1+g[:,0])*C/O[:,0]-1)-1.5e-4,c=np.full(n,5e-4),ok=np.isfinite(on))
def _asset(X,t,droot):
    n=len(X["day"])
    if t=="SPY3": return _spy3(X,droot)
    for p in X["P"]:
        if p["t"]==t: return dict(o=p["L"]["o"],on=np.nan_to_num(p["on"]),C=p["C"],c=p["cl"],ok=p["ok"])
    on,C=_on(X,t,droot); return dict(o=X[t]["o"],on=np.nan_to_num(on),C=C,c=np.maximum(e3.BASE.get(t,3e-4),.005/X[t]["o"][:,0]),ok=np.isfinite(on))
def strat(X,daily_root=None,asset="SPY3",size=1.,k=386,cm=1.,prehol=True,fomc=True,fomc_days=None,exit_fomc=265,w=None):
    """asset: 'SPY3' = 3x S&P 500 (UPRO) built from SPY bars (candidate 1); 'TQQQ' or any other long ETF of the pairs (candidate 2; falls back to 'self' when it is not there); 'self' = each sleeve's own ETF; 'QQQ'; 'SPY'. size: share of the idle sleeve put to work. exit_fomc: minute of the fill (265 = 13:55 open)
    -> daily net return of the whole portfolio, info(base, extra, flags, extra per sleeve, exposure)"""
    day=X["day"]; n=len(day); a=np.arange(n); J=len(X["P"]); S=e3.signal(X,k) if w is None else w; M=[]; E=[]
    for j in range(J): m,sd,e=e3.mom_unit(X,j,k); M.append(m); E.append(np.where(sd!=0,e[:,0],999))
    base,q=e3.run(X,w=S,k=k,mom=M,cm=cm,parts=True); lst=FO.D if fomc_days is None else list(fomc_days); F=cal.flags(day,lst); end=np.minimum(e3.kk(X,k)+2,X["last"])
    ph=F["Pre-holiday"]&bool(prehol); fo=F["FOMC day"]&bool(fomc)&~ph; early=np.isin(day,np.array(FO.EARLY,"datetime64[D]")); flag=ph|fo; stopm=np.where(fo,np.where(early,min(exit_fomc,175),exit_fomc),999)
    names=[p["t"] for p in X["P"]]; asset=asset if asset in names+["SPY3","self","QQQ","SPY"] else "self"; out=np.zeros((n,J)); ex=np.zeros((n,J)); okm=q["ok"]; ns=np.maximum(okm.sum(1),1)
    for j,p in enumerate(X["P"]):
        A=_asset(X,p["t"] if asset=="self" else asset,daily_root); f0=A["o"][a,end]; ov=np.zeros(n); ov[1:]=A["C"][:-1]/f0[:-1]*(1+A["on"][1:])-1; ok=A["ok"]&p["ok"]
        h=np.r_[0.,1-S[:-1,j]]*flag*ok*size; x=np.minimum(np.minimum(stopm,E[j]),end); full=x>=end; g=(1+ov)*A["o"][a,x]/A["o"][:,0]-1; c=A["c"]*cm; held=h*full; nxt=np.r_[h[1:],0.]
        out[:,j]=np.where(okm[:,j],h*np.nan_to_num(g)-np.where(full,0,h)*c-np.abs(nxt-held)*c,0.); ex[:,j]=h
    extra=out.sum(1)/ns; return base+extra,dict(base=base,extra=extra,flag=flag,prehol=ph,fomc=fo,sleeves=out,hold=ex,w=S,asset=asset)
