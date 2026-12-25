"""light tree model: the same facts of night_core, ranks inside the `top` most traded stocks, LightGBM, walk-forward"""
import sys; sys.path[:0]=["lib","work/r4","work/r4/tug","work/r4/final"]; from run_dev import *; import warnings,lightgbm as lgb; warnings.simplefilter("ignore")
def tree_scores(z,step=126,win=756,gap=5,first=390,trees=300,leaves=31,lr=.03,mind=1000,l2=100.,ff=.4,bf=.5,seed=1,weight=True,raw=None,threads=2,keep=None):
    X=z["X"] if raw is None else np.concatenate([z["X"],raw],-1); g=z["pool"]&z["full"][:,None]&np.isfinite(z["r_close"])&np.isfinite(z["vol"]); Y=np.where(g,z["r_close"],np.nan); Y=Y-np.nanmean(Y,1,keepdims=True); Y=np.clip(Y,-.08,.08); D=len(X); s=np.full(g.shape,np.nan); m=None
    for d in range(first,D):
        if (d-first)%step==0:
            a=max(126,d-gap-win); q=g.copy(); q[:a]=False; q[d-gap:]=False; w=1/np.maximum(z["vol"][q],.005) if weight else np.ones(q.sum()); m=lgb.train(dict(objective="regression",learning_rate=lr,num_leaves=leaves,min_data_in_leaf=mind,lambda_l2=l2,feature_fraction=ff,bagging_fraction=bf,bagging_freq=1,seed=seed,num_threads=threads,verbose=-1,max_bin=63),lgb.Dataset(X[q].astype(np.float32),Y[q]*1e4,weight=w/w.mean()),trees)
            if keep is not None: keep.append(m)
        if z["full"][d]:
            i=np.nonzero(z["pool"][d])[0]
            if len(i): s[d,i]=m.predict(X[d,i].astype(np.float32),num_threads=1)
    return s
def report(z,E):
    o=np.load("work/r4/final/out_dev.npz"); idle,t,live,days=o["idle"],o["t"],o["live"],o["days"]; y=days.astype("datetime64[Y]").astype(int)+1970; sh=lambda x:np.r_[0,x[:-1]]; v=t&np.isfinite(live)
    st=lambda r:f"{100*r.mean():.3f} SR {r.mean()/r.std()*252**.5:.2f} DD {100*(np.cumprod(1+r)/np.maximum.accumulate(np.r_[1,np.cumprod(1+r)])[1:]-1).min():.0f}"
    for k,s in E.items(): n=net(z,book(z,np.where(z["rk"]<=100,s,np.nan),10,"lin"),True); g=sh(n*idle); print(f"{k:30s} part {st(g[v&(y<2021)])} | {st(g[v&(y>2020)])} || with live {st((live+g)[v&(y<2021)])} | {st((live+g)[v&(y>2020)])} |"," ".join(f"{q}:{100*g[v&(y==q)].mean():.3f}" for q in range(2017,2025)),flush=True)
if __name__=="__main__":
    for top in [int(x) for x in sys.argv[1].split(",")]:
        z=prepare("data/xs",top); r=walk(z)[0]; s=tree_scores(z); rk=lambda x:NC.rank(x,np.isfinite(x)); b=np.where(np.isfinite(r)&np.isfinite(s),rk(r)+rk(s),np.nan); report(z,{f"ridge pool {top}":r,f"trees pool {top}":s,f"both pool {top}":b}); np.savez_compressed(f"work/r4/final/tree_{top}.npz",s=s.astype(np.float32),r=r.astype(np.float32),kk=z["kk"])
