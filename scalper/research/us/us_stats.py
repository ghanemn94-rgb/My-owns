import numpy as np, json
a=np.load("work/final/us_sl_a.npz"); b=np.load("work/final/us_sl_b.npz"); m=a["d"]<np.datetime64("2026-04-01"); d=np.r_[a["d"][m],b["d"]]; A=np.c_[a["A"][:,m],b["A"]]; V=np.c_[a["V"][:,m],b["V"]]
V=np.where(np.isfinite(V),V,0)
sg=np.array([[v[max(0,i-20):i].std() if i>=20 else np.nan for i in range(len(d))] for v in V])
P={"100%":np.ones_like(sg),"vol4 (balanced)":np.minimum(1,.04/sg),"50%":np.full_like(sg,.5),"min(50%,3%/s)":np.minimum(.5,.03/sg)}
ok=np.isfinite(sg[0]); per={"dev 2016-24":(d<np.datetime64("2025-01-01")),"holdout 25-01..26-03":(d>=np.datetime64("2025-01-01"))&(d<np.datetime64("2026-04-01")),"recent 26-04..26-12":d>=np.datetime64("2026-04-01"),"unseen all":d>=np.datetime64("2025-01-01"),"all":d>np.datetime64("1900-01-01")}
def st(r): e=np.cumprod(1+r); pk=np.maximum.accumulate(np.r_[1,e])[1:]; y=np.sort(r)[::-1]; return dict(n=len(r),mean=round(100*r.mean(),3),geo=round(100*(e[-1]**(1/len(r))-1),3),sr=round(r.mean()/r.std()*252**.5,2),t=round(r.mean()/r.std()*len(r)**.5,2),dd=round(100*(e/pk-1).min(),1),worst=round(100*r.min(),1),best=round(100*r.max(),1),x=round(e[-1],2),no5=round(100*y[5:].sum()/len(r),3),win=round(100*(r[r!=0]>0).mean(),1),active=round(100*(r!=0).mean()))
rng=np.random.default_rng(1); out={}
def boot(r,n=252,B=20000,L=21):
    k=n//L; s=rng.integers(0,len(r)-L,(B,k)); q=r[(s[:,:,None]+np.arange(L)).reshape(B,-1)]; e=np.cumprod(1+q,1); pk=np.maximum.accumulate(np.c_[np.ones(B),e],1)[:,1:]; dd=(e/pk-1).min(1); mu=q.mean(1); return dict(mean5_50_95=[round(100*x,3) for x in np.percentile(mu,[5,50,95])],p_ge03=round((mu>=.003).mean(),2),p_lose=round((e[:,-1]<1).mean(),2),dd50_95=[round(100*x) for x in np.percentile(dd,[50,5])],p_dd25=round((dd<-.25).mean(),2),p_dd50=round((dd<-.5).mean(),3))
for n,s in P.items():
    r=(A*np.where(np.isfinite(s),s,0)).mean(0); print("==",n,"avg size",round(np.nanmean(s[:,ok]),2),"in unseen",round(np.nanmean(s[:,per["unseen all"]]),2)); out[n]={}
    for q,k in per.items(): out[n][q]=st(r[k&ok]); print("  ",q,out[n][q])
    out[n]["boot1y all"]=boot(r[ok]); print("   1y bootstrap (all 11y)",out[n]["boot1y all"]); r2=r.copy(); g=np.argsort(-r2)[:10]; h=np.delete(r2[ok],np.argsort(-r2[ok])[:10]); out[n]["boot1y no10"]=boot(h); print("   1y bootstrap w/o the 10 best days",out[n]["boot1y no10"])
    print("   years"," ".join(f"{y}:{100*(np.prod(1+r[(d.astype('datetime64[Y]').astype(int)+1970==y)&ok])-1):.0f}%" for y in range(2016,2027)))
bh=V.mean(0); print("== buy&hold 50/50"); [print("  ",q,st(bh[k&ok])) for q,k in per.items()]
i=np.argsort(A.mean(0))[:8]; print("worst days",[(str(d[j]),round(100*A.mean(0)[j],1)) for j in i]); i=np.argsort(-A.mean(0))[:8]; print("best days",[(str(d[j]),round(100*A.mean(0)[j],1)) for j in i]); j=np.nonzero(d==np.datetime64("2026-11-05"))[0]; print("2026-11-05",A[:,j].T*100,V[:,j].T*100)
json.dump(out,open("work/final/us_stats.json","w")); np.savez("work/final/us_final.npz",d=d,A=A,V=V,**{f"s{i}":np.where(np.isfinite(s),s,0) for i,s in enumerate(P.values())},names=np.array(list(P)))
