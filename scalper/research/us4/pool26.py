"""which stocks were among the 330 most traded on any day since 2026-03 (volume only)"""
import numpy as np,glob,os
F=sorted(glob.glob("locked/y26/d/*.npz")); tk=[os.path.basename(f)[:-4] for f in F]; Z=[np.load(f) for f in F]; dd=lambda t:(np.asarray(t)-18000).astype("datetime64[s]").astype("datetime64[D]"); days=np.unique(np.concatenate([dd(z["t"]) for z in Z])); V=np.full((len(days),len(F)),np.nan); C=V.copy()
for j,z in enumerate(Z): i=np.searchsorted(days,dd(z["t"])); V[i,j]=z["close"]*z["volume"]; C[i,j]=z["close"]
m=np.isfinite(V); a=np.cumsum(np.where(m,V,0),0); n=np.cumsum(m,0).astype(float); a[20:]-=a[:-20].copy(); n[20:]-=n[:-20].copy(); adv=np.vstack([np.full(V.shape[1],np.nan),np.where(n>=10,a/np.maximum(n,1),np.nan)[:-1]]); rk=np.argsort(np.argsort(-np.nan_to_num(adv,nan=-1),1),1)+1
q=(rk<=330)&(days[:,None]>=np.datetime64("2026-03-20")); j=np.nonzero(q.any(0))[0]; print(len(days),days[-1],"names",len(j)," ".join(tk[i] for i in j)); open("work/r4/final/cand_h.txt","w").write("\n".join([tk[i] for i in j]+["TQQQ","SOXL","SPY"]))
