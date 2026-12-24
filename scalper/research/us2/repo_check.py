"""runs the shipped repo code (5-minute bars) on every real day 2010-03..2026-03 and compares it with the minute engine"""
import sys; sys.path[:0]=["lib","work/imp/final","/home/user/My-owns"]
import numpy as np, pickle; from scalper import us_core as U; from usd import st; D=np.datetime64
X=pickle.load(open("work/imp/final/real.pkl","rb")); Z=np.load("work/imp/final/CANCEL_REAL.npz"); n=len(X["day"]); R=[]
def five(M,half): b=lambda k:M[k].reshape(n,78,5); a=dict(o=b("o")[:,:,0].copy(),h=b("h").max(2),l=b("l").min(2),c=b("c")[:,:,-1].copy(),v=b("v").sum(2)); [a[k].__setitem__((half,slice(42,None)),np.nan) for k in"ohlcv"]; return a
spy=five(X["SPY"],X["half"]); nb=np.where(X["half"],42,78)
for t in("TQQQ","SOXL"):
    ok=X["ok"][t]; r=np.zeros(n); r[ok]=U.run({k:v[ok] for k,v in five(X[t],X["half"]).items()},{k:v[ok] for k,v in spy.items()},n_bars=nb[ok])["net"]; R.append(r)
ok=np.column_stack([X["ok"][t] for t in("TQQQ","SOXL")]); r=((np.column_stack(R)*ok).sum(1)/np.maximum(ok.sum(1),1))[20:]; d=Z["d"]
for q,a,b in(("2010-15","2010-01-01","2016-01-01"),("2016-24","2016-01-01","2025-01-01"),("2025-26/03","2025-01-01","2027-01-01")): k=(d>=D(a))&(d<D(b)); print(q,"repo",st(r[k])["mean"],st(r[k])["sr"],st(r[k])["dd"],"| engine",st(Z["new"][k])["mean"],st(Z["new"][k])["sr"],"corr",np.corrcoef(r[k],Z["new"][k])[0,1].round(3))
