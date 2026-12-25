"""the shipped functions fed with the research panel must give the research scores (frozen model)"""
import sys; sys.path[:0]=["/home/user/My-owns","lib","work/r4","work/r4/tug","work/r4/final"]; import numpy as np, warnings; warnings.simplefilter("ignore")
from scalper import night as N, night_core as C; from xs4 import load; import strategy_night as SN
C.MODEL="work/r4/live/model24.npz"; P=SN.repair(load("locked/xsN",etf="ext_dl/nasdaqtraded.txt")); z=np.load("work/r4/final/out_N_V2.npz"); D=len(P.days); kk=np.nonzero(~P.etf&np.isfinite(P.adv).any(0))[0]; js=int(np.nonzero(P.tk=="SPY")[0][0]); g=lambda a:np.asarray(a[:,kk]).astype(float)
f=np.where(np.isfinite(P.f),P.f,1).astype(float); back=lambda i:np.vstack([np.cumprod(f[1:i+1][::-1],0)[::-1],np.ones(f.shape[1])])          # price of day k x product of later split factors = price in units of day i
x=lambda a,t,i:np.asarray(a[i,:,P.ix(t)]).astype(float); ov,co=[],[]
for i in range(362,D-1,8):
    b=back(i); o,c=np.asarray(P.o[:i+1])*b,np.asarray(P.c[:i+1])*b; dv=np.asarray(P.dv[:i]).astype(float); a=max(0,i-360); A=np.stack([o[a:i],c[a:i],dv[a:i]])[:,:,kk]; T=np.stack([o[i],x(P.sig,600,i),x(P.sig,780,i),x(P.sig,900,i),x(P.sig,945,i),x(P.hi,945,i),x(P.lo,945,i),x(P.cdv,945,i)])[:,kk]
    s,order=N.scores(A,T,(o[a:i,js],c[a:i,js],o[i,js],x(P.sig,945,i)[js])); W=z["W"][i]; ref=set(z["tk"][np.argsort(-W)[:10]]) if W.sum()>0 else None
    if ref is None: continue
    q=np.where((order<=100)&np.isfinite(s),s,-np.inf); mine=set(P.tk[kk][C.pick(q)]); ov.append(len(mine&ref)); full=np.full(len(P.tk),np.nan); full[kk]=s; r=z["score"][i]; u=full[z["kk"]]; v=np.isfinite(r)&np.isfinite(u); co.append(np.corrcoef(r[v],u[v])[0,1])
print("days",len(ov),"names of 10 in common: mean %.2f min %d"%(np.mean(ov),min(ov)),"score correlation: mean %.4f min %.4f"%(np.mean(co),min(co)))
