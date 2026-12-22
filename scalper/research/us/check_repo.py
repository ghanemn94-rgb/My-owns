import sys; sys.path[:0]=["work/v_exec","lib","work/usfinal","/home/user/My-owns"]; from sim import *; from scalper import us_core as U
import warnings; warnings.filterwarnings("ignore")
F=np.load("work/final/us_final.npz"); R=[];C=[]
for t in PAIR:
    M={k:Z[f"{t}_{k}"][:,:390].reshape(len(DAY),78,5) for k in "ohlcv"}
    f=np.array([[next((x for x in b if np.isfinite(x)),np.nan) for b in dd] for dd in M["o"]]); l=np.array([[next((x for x in b[::-1] if np.isfinite(x)),np.nan) for b in dd] for dd in M["c"]])
    a=dict(o=f,h=np.nanmax(M["h"],2),l=np.nanmin(M["l"],2),c=l,v=np.nansum(M["v"],2))
    if HALF.any():
        for k in "ohlc": a[k][HALF,42:]=np.nan
        a["v"][HALF,42:]=0
    n=np.where(HALF,42,78); R.append(U.run(a,n_bars=n)["net"]); C.append(U.run(a,n_bars=n,vol_target=.03,cap=.5)["net"])
r=np.mean(R,0); c=np.mean(C,0); m=F["d"]<np.datetime64("2026-04-01"); s=F["A"][:,m].mean(0); cs=(F["A"]*F["s3"])[:,m].mean(0); q=np.arange(len(r))>=20
for nm,a,b in(("full",r,s),("careful",c,cs)):
    for p,k in(("2016-24",DAY<H),("2025-01..2026-03",DAY>=H)): k=k&q; print(nm,p,"repo code",round(100*a[k].mean(),3),"SR",round(a[k].mean()/a[k].std()*252**.5,2),"| simulator",round(100*b[k].mean(),3),"SR",round(b[k].mean()/b[k].std()*252**.5,2),"| corr",round(np.corrcoef(a[k],b[k])[0,1],3))
