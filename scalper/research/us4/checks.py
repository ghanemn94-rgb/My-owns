import sys; sys.path[:0]=["lib","work/r4","work/r4/tug","work/r4/final"]; import numpy as np, warnings; warnings.simplefilter("ignore")
from run_dev import *; z=prepare("data/xs",100); s,b,_=walk(z); W=book(z,s,10,"lin"); o=np.load("work/r4/final/out_dev.npz"); idle,t,days=o["idle"],o["t"],o["days"]; y=days.astype("datetime64[Y]").astype(int)+1970
# 1 future erased: everything after day m removed, today's row must not change
for m in(700,1300,2000):
    zz={k:(v[:m+1].copy() if isinstance(v,np.ndarray) and v.shape[0]==len(days) else v) for k,v in z.items()}; P=z["P"]; kk=z["kk"]; G=lambda a:np.asarray(a[:m+1,kk]).astype(float); S=lambda a,q:np.asarray(a[:m+1][:,:,P.ix(q)])[:,kk].astype(float)
    on,idr=G(P.on),G(P.id); on=np.where((on>2)|(G(P.cc)>2),np.nan,on); idr[m]=np.nan; on2=on.copy(); vol=NC.volatility(on2,idr); pool=zz["pool"]; today=dict(open=G(P.o),p10=S(P.sig,600),p13=S(P.sig,780),p15=S(P.sig,900),now=S(P.sig,945),high=S(P.hi,945),low=S(P.lo,945))
    X=NC.features(on2,idr,today,S(P.cdv,945)/G(P.adv),pool); zz["X"]=X; zz["vol"]=vol; zz["r_close"]=zz["r_close"].copy(); zz["r_close"][m]=np.nan; s2,_,_=walk(zz); q=np.isfinite(s[m]); print("cut at",days[m],"max score difference",np.nanmax(np.abs(s2[m][q]-s[m][q])),"same pool",(np.isfinite(s2[m])==q).all())
# 2 exits later than the opening print
P=z["P"]; f=np.ones_like(z["c"]); g=np.asarray(P.f[:,z["kk"]]).astype(float); f[:-1]=np.where(np.isfinite(g[1:]),g[1:],1)
for T in(570,575,585,600,630):
    px=np.asarray(P.fil[:,:,P.ix(T)])[:,z["kk"]].astype(float) if T>570 else np.asarray(P.o[:,z["kk"]]).astype(float); nx=np.full_like(px,np.nan); nx[:-1]=px[1:]; r=nx/f/z["late"]-1; r=np.where(np.abs(r)>1,0,np.nan_to_num(r)); c=2*(.8e-4+.0035/np.where(np.isfinite(z["late"]),z["late"],50))+1.2e-4+(1.5e-4 if T>570 else 0); n=(W*(r-c)).sum(1); print("exit",T,"idle nights bp",*[f"{a}-{b}: {1e4*n[t&idle&(y>=a)&(y<=b)].mean():.1f}" for a,b in((2017,2020),(2021,2024),(2022,2024))])
# 3 who makes the money
c=W*(np.nan_to_num(z["r_late"])); c=c*idle[:,None]*t[:,None]; tot=c.sum(0); j=np.argsort(-tot); tk=z["P"].tk[z["kk"]]; print("names held",(W>0).any(0).sum(),"| best",[(str(tk[i]),round(100*tot[i])) for i in j[:12]],"| worst",[(str(tk[i]),round(100*tot[i])) for i in j[-6:]],"| total",round(100*tot.sum()),"without best 10",round(100*(tot.sum()-tot[j[:10]].sum())),"without best 20",round(100*(tot.sum()-tot[j[:20]].sum()))); k=np.argsort(c.ravel())[:5]; print("worst single positions",[(str(days[i//c.shape[1]]),str(tk[i%c.shape[1]]),round(100*c.ravel()[i],1)) for i in k])
print("mean price",np.nanmedian(np.where(W>0,z["late"],np.nan)).round(1),"typical 20-day dollar volume of a pick, million",np.nanmedian(np.where(W>0,np.asarray(P.adv[:,z["kk"]]),np.nan)/1e6).round())
