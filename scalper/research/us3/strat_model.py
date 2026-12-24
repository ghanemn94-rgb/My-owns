"""Candidate of researcher `model`: base rule, but a dip position is only `half` size when the ETF ROSE during the last `win` minutes before the decision.
strat(X, daily_root, k=386, th=.30, win=60, half=.5, cut=0., mom=True, cm=1.) -> (daily net return aligned to X["day"], info). daily_root is not needed (kept for the common interface). half=1 is exactly base."""
import os,sys; sys.path[:0]=[os.path.join(os.path.dirname(os.path.abspath(__file__)),"..","lead")]
import numpy as np,e3
def last_move(X,j,k,win): p=X["P"][j]; return e3.price(X,p["L"],k)/e3.price(X,p["L"],k-win)-1
def weights(X,k=386,th=.30,win=60,half=.5,cut=0.):
    B=e3.signal(X,k,th); W=B.copy()
    for j,p in enumerate(X["P"]):
        c=0. if cut==0 else cut*np.nan_to_num(p["sig"])            # cut in units of the 20-day volatility known before the open
        W[:,j]=B[:,j]*np.where(last_move(X,j,k,win)>c,half,1.)
    return W,B
def strat(X,daily_root=None,k=386,th=.30,win=60,half=.5,cut=0.,mom=True,cm=1.,**_):
    W,B=weights(X,k,th,win,half,cut); r,q=e3.run(X,w=W,k=k,mom=mom,cm=cm,parts=True); q["base_w"]=B; return r,q
