"""SMOOTH version of the leveraged-ETF system: every hard choice of the base is replaced by an average, traded as ONE net position per ETF.
 dip weight of ETF e at 15:57 = mean over the decision minutes 15:50..15:57 and over 4 range measures (raw high/low, 1-min closes, 5-min closes, 5-min VWAPs; each with the open and the last price)
                                of max(f(pos_e), f(pos_SPY)),  f = 1 below 0.20, 0 above 0.40, linear between  (= the average of all hard thresholds 0.20..0.40 of the base rule)
 one order, filled at the open of the minute 15:58 (one full minute after the decision). fill="close": closing auction instead, decision minutes then 15:47..15:54
 the rest of the sleeve, 1-w, does the gap-momentum trade, itself the average of 27 versions: band lookback 7/14/28 days x check grid (30 min from 10:00, 10:05 .. 10:25; 15 min from 10:00; 60 min from 10:00 and 10:30)
strat(X, daily_root, **opt) -> daily net return aligned to X["day"], info. No dates, no paths, works for any list of pairs in X. daily_root is not needed by the rule."""
import numpy as np, numba as nb, os, sys
for q in (os.path.join(os.path.dirname(os.path.abspath(__file__)),"..","lead"),os.path.dirname(os.path.abspath(__file__))): sys.path.insert(0,q)
import e3, sm
GRIDS=((30,30),(35,30),(40,30),(45,30),(50,30),(55,30),(30,15),(30,60),(60,60)); GRIDS_P=((30,30),(30,15),(30,60)); KINDS=("hl","c1","c5","vw")
def weights(X,mins,lo=.2,hi=.4,kinds=KINDS,spy=True):
    n=len(X["day"]); W=np.zeros((n,len(X["P"])))
    for q in kinds:
        for k in mins:
            s=sm.ramp(sm.rpos(X,X["SPY"],k,q),lo,hi) if spy else np.zeros(n)
            for j,p in enumerate(X["P"]):
                if p["L"] is not None: W[:,j]+=np.maximum(s,sm.ramp(sm.rpos(X,p["L"],k,q),lo,hi))
    return W/(len(kinds)*len(mins))
def strat(X,daily_root=None,mode="full",fill="minute",k=386,window=8,lo=.2,hi=.4,kinds=None,looks=(7,14,28),grids=None,spy=True,cm=1.):
    """mode "full": as above; "practical": raw high/low only and 9 momentum versions (3 lookbacks x 15/30/60 minutes from 10:00). cm = cost multiplier"""
    kinds=kinds or (KINDS if mode=="full" else ("hl",)); grids=grids or (GRIDS if mode=="full" else GRIDS_P); n=len(X["day"]); J=len(X["P"]); close=fill=="close"
    kd=383 if close and k==386 else k; kf=387 if close else k                 # decision / minute at which momentum is closed
    ok=np.column_stack([p["ok"] if p["L"] is not None else np.zeros(n,bool) for p in X["P"]]); w=weights(X,range(kd-window+1,kd+1),lo,hi,kinds,spy)*ok; out=np.zeros((n,J)); ex=np.zeros((n,J)); mom=np.zeros((n,J)); act=np.zeros((n,J))
    for j,p in enumerate(X["P"]):
        if p["L"] is None: continue
        u=np.where(p["ok"],(1+p["on"])*p["C"]/p["L"]["o"][:,0]-1,0.) if close else e3.dip_unit(X,j,k)[0]
        for l in looks:
            for g in grids: r,s=sm.momg(X,j,kf,l,*g); mom[:,j]+=r; act[:,j]+=r!=0
        v=len(looks)*len(grids); mom[:,j]/=v; act[:,j]/=v
        h=np.r_[0,w[:-1,j]]*ok[:,j]; m=mom[:,j]-(cm-1)*2*p["cl"]*act[:,j]; dr=h*(1+u)/(1+h*u); out[:,j]=h*u+(1-h)*m-np.abs(w[:,j]-dr)*p["cl"]*cm; ex[:,j]=h
    ns=np.maximum(ok.sum(1),1); return (out*ok).sum(1)/ns,dict(w=w,sleeves=out,ok=ok,mom=mom,mom_active=act,exposure=(ex*ok).sum(1)/ns)
