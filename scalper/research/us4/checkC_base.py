"""test C again with the shipped code: median dollar volume over 21 days and a full year of history, as in the research (openC used a 20-day mean and only 9-13 months). Facts still hourly before 2026-10. Information, not a new test"""
import sys,os,pickle; sys.path[:0]=["/home/user/My-owns","work/r4/final"]; import numpy as np
from scalper import night as N, night_core as C, yahoo as Y; from open6 import S,tstat
D64=np.datetime64; names=[n for n in open("work/r4/final/cand_h.txt").read().split() if n not in("TQQQ","SOXL","SPY")]; f="work/r4/live/raw2.pkl"
if not os.path.exists(f): pickle.dump(N.many(["SPY"]+names,"1d","2y"),open(f,"wb"))
H={s:N.daily(r) for s,r in pickle.load(open(f,"rb")).items()}; days=sorted(H["SPY"]); sym=[s for s in names if s in H]; A=N.table(H,days,sym); B=N.table(H,days,["SPY"])[:,:,0]; z=np.load("work/r4/final/out_C_V2.npz"); zd=z["days"]
def hourly(s):
    q=np.load(f"locked/y26/h/{s}.npz"); out={}
    for i,t in enumerate(q["t"]):
        w=Y.ny(int(t)); m=w.hour*60+w.minute-570
        if 0<=m<390 and m%60==0: out.setdefault(w.date(),{})[m//60]=[q[k][i] for k in("open","high","low","close","volume")]
    return out
Q={s:hourly(s) for s in sym+["SPY"]}
def facts(s,d):
    r=Q[s].get(d,{})
    if any(k not in r for k in(0,3,4,5)): return [np.nan]*8
    v=np.array([r[k] for k in range(6) if k in r],float); return r[0][0],r[0][3],r[3][3],r[4][3],r[5][3],np.nanmax(v[:,1]),np.nanmin(v[:,2]),np.nansum(v[:,3]*v[:,4])
for lab,model in(("frozen model (data to 2024)","work/r4/live/model24.npz"),("shipped model (data to 2026-03)","/home/user/My-owns/scalper/night_model.npz")):
    C.MODEL=model; R={}; P={}
    for i,d in enumerate(days[:-1]):
        if d<np.datetime64("2026-03-31").astype(object) or Y.close_minute(d)<390 or i<360: continue
        T=np.array([facts(s,d) for s in sym],float).T; sp=facts("SPY",d); 
        if not np.isfinite(sp[4]): continue
        s,order=N.scores(A[:,i-360:i],T,(B[0,i-360:i],B[1,i-360:i],sp[0],sp[4])); u=(order<=100)&np.isfinite(s); b=C.pick(np.where(u,s,-np.inf)); r=A[0,i+1]/A[1,i]-1; c=2*(.8e-4+.0035/A[1,i])+1.2e-4; R[D64(d)]=float((C.WEIGHTS*(np.nan_to_num(r[b])-c[b])).sum()); P[D64(d)]=float((np.nan_to_num(r[u])-c[u]).mean())
    n=np.array([R.get(d,0.) for d in zd]); p=np.array([P.get(d,0.) for d in zd]); sh=lambda x:np.r_[0,x[:-1]]; v=z["t"]; L=z["live"]; g=sh(n*z["idle"]); al=(sh(n)-sh(p))[v]; print(lab,"nights",len(R)); print("  every night",S(sh(n)[v])); print("  same 100   ",S(sh(p)[v]),"| difference t",round(tstat(al),1)); print("  idle nights",S(g[v])); print("  shipped alone",S(L[v])); print("  with stocks  ",S((L+g)[v]))
