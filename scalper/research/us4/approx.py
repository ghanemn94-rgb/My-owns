"""development only: does the rule survive hourly-like snapshots (10:30, 13:00, 14:00, 15:30) with fixed coefficients?"""
import sys; sys.path[:0]=["lib","work/r4","work/r4/tug","work/r4/final"]; from run_dev import *; import json,warnings; warnings.simplefilter("ignore")
z=prepare("data/xs",100); b=np.array([json.load(open("work/r4/final/night_coef.json"))[n] for n in NC.NAMES])/1e4; P,kk=z["P"],z["kk"]; G=lambda a:np.asarray(a[:,kk]).astype(float); S=lambda a,t:np.asarray(a[:,:,P.ix(t)])[:,kk].astype(float)
on,idr=G(P.on),G(P.id); on=np.where((on>2)|(G(P.cc)>2),np.nan,on); X=NC.features(on,idr,dict(open=G(P.o),p10=S(P.sig,630),p13=S(P.sig,780),p15=S(P.sig,840),now=S(P.sig,930),high=S(P.hi,930),low=S(P.lo,930)),S(P.cdv,930)/G(P.adv),z["pool"])
s,_,_=walk(z); a=np.where(z["pool"]&z["full"][:,None],X@b,np.nan); f=np.where(z["pool"]&z["full"][:,None],z["X"]@b,np.nan); y=z["days"].astype("datetime64[Y]").astype(int)+1970
for nm,q in(("walk-forward, exact times",s),("fixed coefficients (in-sample), exact times",f),("fixed coefficients (in-sample), hourly-like times",a)): r=net(z,book(z,q,10,"lin"),True); print(nm,[(k,round(1e4*r[y==k].mean(),1)) for k in range(2018,2025)])
