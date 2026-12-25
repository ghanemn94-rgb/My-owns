import numpy as np
z=np.load("work/r4/final/final_series.npz"); d,f,n,l,h=z["day"],z["fund"],z["night"],z["late"],z["bh"].astype(float); y=d.astype("datetime64[Y]").astype(int)+1970; D=np.datetime64
def dd(r): e=np.cumprod(1+r); return 100*(e/np.maximum.accumulate(np.r_[1,e])[1:]-1).min()
def row(r): return f"{100*r.mean():.3f}% | {100*(np.prod(1+r)**(252/len(r))-1):.0f}% | {r.mean()/r.std()*252**.5:.2f} | {dd(r):.0f}% | {100*r.min():.1f}%"
P=(("2010-15",y<2016),("2016-24",(y>2015)&(y<2025)),("2025-26",y>2024),("clean",(y<2016)|(y>2024)),("all",y>0),("2017-26",y>2016))
for nm,q in P: print(nm,"| funds",row(f[q])); print(" "*8,"| both",row((f+n)[q])); print(" "*8,"| late",row((f+l)[q])); print(" "*8,"| half",row((f+n)[q]*.5))
print("last 252: stock part",100*n[-252:].mean(),"total",100*(np.prod(1+n[-252:])-1),"SE",100*n[-252:].std()/252**.5,"2026 stock part",100*n[y==2026].mean(),"Q",[round(100*n[(d>=D(a))&(d<D(b))].mean(),3) for a,b in(("2026-01-01","2026-04-01"),("2026-04-01","2026-07-01"),("2026-07-01","2026-10-01"),("2026-10-01","2027-01-01"))])
print("stock part worst nights",[(str(d[i]),round(100*n[i],1)) for i in np.argsort(n)[:4]],"SE 2025-26",100*n[y>2024].std()/(y>2024).sum()**.5,"t",n[y>2024].mean()/(n[y>2024].std()/(y>2024).sum()**.5))
for k in np.unique(y): q=y==k; r=(f+n)[q]; print(f"| {k} | {100*(np.prod(1+f[q])-1):+.0f}% | {100*f[q].mean():.2f}% | {100*(np.prod(1+r)-1):+.0f}% | {100*r.mean():.2f}% | {dd(r):.0f}% | {100*(np.prod(1+h[q])-1):+.0f}% |")
rng=np.random.default_rng(5); r=f+n
for lab,base,mean in(("funds clean",f[(y<2016)|(y>2024)],None),("both, expected .20",r[y>2016],.0020),("both, expected .13",r[y>2016],.0013)):
    x=base-base.mean()+(mean if mean else base.mean()); i=rng.integers(0,len(x)-21,(20000,12)); s=x[(i[:,:,None]+np.arange(21)).reshape(20000,-1)]; t=np.prod(1+s,1)-1; print(lab,"median year",np.median(t).round(2),"5%",np.percentile(t,5).round(2),"P loss",(t<0).mean().round(2),"P mean>=.3",(s.mean(1)>=.003).mean().round(2)); i=rng.integers(0,len(x)-21,(5000,36)); s=x[(i[:,:,None]+np.arange(21)).reshape(5000,-1)]; e=np.cumprod(1+s,1); m=(e/np.maximum.accumulate(e,1)).min(1)-1; print("   3 years: P(DD<-40)",(m<-.4).mean().round(2),"P(DD<-50)",(m<-.5).mean().round(2))
