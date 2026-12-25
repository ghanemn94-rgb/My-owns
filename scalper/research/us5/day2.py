"""where does the open-to-close gain come from? A: nothing from today used (order can be sent the evening before), bought at the open. B: with the gap, bought at 9:35. C: A bought at 9:35. Development years only"""
import sys; sys.path[:0]=["work/r5"]; from day import *
z=prepare("data/xs",300); y=z["days"].astype("datetime64[Y]").astype(int)+1970; v=z["days"]>=np.datetime64("2017-07-10"); X=day_facts(z,570); XA=X.copy(); XA[...,0]=0; XA[...,15]=0; XA[...,18]=0; XA[...,24]=0
ro,po=target(z,570); r5,p5=target(z,575)
def show(nm,s,r):
    s=np.where(z["rk"]<=100,s,np.nan)
    for K in(5,10): g=(book(z,s,K,"lin")*np.nan_to_num(r)).sum(1); print(f"{nm:34s} K{K} gross bp",[round(1e4*np.nanmean(g[v&m]),1) for m in(y<2021,y>2020)],"t",[round(np.nanmean(g[v&m])/np.nanstd(g[v&m])*(v&m).sum()**.5,1) for m in(y<2021,y>2020)],"by year",{k:round(1e4*float(np.nanmean(g[v&(y==k)])),1) for k in range(2017,2025)},flush=True)
T=lambda X,r:np.mean([tree_scores(dict(z,X=X,r_close=r),seed=k,threads=4) for k in (1,2,3)],0)
sA=T(XA,ro); sB=T(X,ro); sB5=T(X,r5); sA5=T(XA,r5)
np.savez_compressed("work/r5/day2.npz",sA=sA.astype(np.float32),sB=sB.astype(np.float32),sB5=sB5.astype(np.float32),sA5=sA5.astype(np.float32),ro=ro.astype(np.float32),r5=r5.astype(np.float32),po=po.astype(np.float32),rk=z["rk"].astype(np.float32),days=z["days"],tk=z["P"].tk[z["kk"]])
show("with gap, bought at open (not real)",sB,ro); show("with gap, bought 9:35",sB,r5); show("with gap, trained 9:35, 9:35",sB5,r5); show("yesterday only, open",sA,ro); show("yesterday only, 9:35",sA,r5); show("yesterday only, trained 9:35",sA5,r5)
