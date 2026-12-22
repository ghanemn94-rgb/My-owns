"""ML cross-sectional crypto perps (key: ml).  daily_returns(root,start,end) trains its own walk-forward models from root/panel/1h.
RULES  (variant "stag", the proposal)
 universe  : top 80 USDT perps by trailing 30d quote volume, >=30d old, no stables/indices, refreshed daily (point in time)
 decision  : every 4h at bar close 00,04,..20 UTC;  trade at next 1h bar open (market, 5bps taker + slip_bps)
 model     : LightGBM (fixed params wf.LP, 300 trees), target = next-24h return after funding / (14d hourly vol*sqrt24), clipped +-5, cross-sectionally demeaned;
             37 cross-sectional rank features + 22 market-state features; weights 1/n_names * 0.5^(age/365d); first model after 365d of samples, refit every 91d, expanding window,
             training targets must be fully realised 48h before the refit date
 portfolio : rank(prediction) / vol, dollar neutral 0.5/0.5, averaged over the last 72h of decisions (18 vintages), rescaled by a constant so that average gross exposure ~ GROSS;
             a name is only traded when |target-held| > BAND of equity (or target is 0)
 seeds     : prediction = mean of 3 LightGBM seeds (0,1,2)
 variants  : "base" = rank(-fund72)+rank(ret336)+rank(tbi168) through the identical portfolio step (no training)
NOTE root must contain >=13 months of history before the first day of interest; otherwise pass hist_root (e.g. the dev root) whose rows older than root's first bar are added to the training set."""
import os,sys
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
from wf import *
H=24; S_=72; GROSS=1.0; BAND=.0026; SEEDS=(0,1,2); NETTING={"stag":.76,"base":.95}          # dev average exposure of the un-rescaled 72h-averaged book (vintages net against each other)
def scores(root,hist_root=None,verbose=False,seed=0):
    p,D=build(root); f=os.path.join(HERE,"cache",f"st_{key(root)}_{key(hist_root) if hist_root else ''}_{seed}.npz"); u,s=groups(D["ti"])
    if os.path.exists(f): return p,D,u,s,np.load(f)["s"]
    def design(p,D,u,s):
        n=np.diff(s); nn=np.repeat(n,n); X=D["X"]; R=xrank(X,s); vol=X[:,XF.index("vol")]; y=demean((D["Y"][:,HS.index(H)]/(vol*math.sqrt(H))).astype(np.float64),s,5.); y[nn<20]=np.nan; y[(p.t[D["ti"]]//3600000+1)%8!=0]=np.nan
        return np.hstack([R,state_feats(p,D,u,s)[np.repeat(np.arange(len(u)),n)]]),y,nn,p.t[D["ti"]]
    A,y,nn,tt=design(p,D,u,s); k=0
    if hist_root:
        p0,D0=build(hist_root); u0,s0=groups(D0["ti"]); A0,y0,n0,t0=design(p0,D0,u0,s0); q=t0<tt[0]; A0,y0,n0,t0=A0[q],y0[q],n0[q],t0[q]; k=len(A0); A=np.vstack([A0,A]); y=np.r_[y0,y]; nn=np.r_[n0,nn]; tt=np.r_[t0,tt]; del A0
    P,_=wf_predict(tt,np.arange(len(tt)),A,A,y,H,nn,models=("lgb",),log="fit" if verbose else None,seed=seed); r=P["lgb"][k:]; np.savez(f,s=r); return p,D,u,s,r
def run(root="data",variant="stag",hist_root=None,cm=1.,delay=0,verbose=False,seeds=SEEDS):
    root=os.path.abspath(root)
    if variant=="base": p,D=build(root); u,s=groups(D["ti"]); R=xrank(D["X"],s); v=-R[:,XF.index("fund72")]+R[:,XF.index("ret336")]+R[:,XF.index("tbi168")]
    else:
        v=0.
        for sd in seeds: p,D,u,s,q=scores(root,hist_root,verbose,sd); v=v+q/len(seeds)
    W=stag(rank_target(v,D["X"][:,XF.index("vol")],D["ti"],D["sj"],u,s,len(p.syms)),S_)*(GROSS/NETTING[variant]); return p,Sim(p).run(u,W,cm=cm,delay=delay,band=BAND*GROSS)
def daily_returns(root="data",start=None,end=None,variant="stag",hist_root=None,**kw):
    p,r=run(root,variant,hist_root,**kw); d,x=daily(r["t"],r["net"]); d=d.astype("datetime64[D]"); on=r["lev"]>0
    if not on.any(): return d[:0],x[:0]
    k=d>=np.datetime64(int(r["t"][on][0]),"ms").astype("datetime64[D]")
    if start is not None: k&=d>=np.datetime64(start,"D")
    if end is not None: k&=d<=np.datetime64(end,"D")
    return d[k],x[k]
if __name__=="__main__":
    root=sys.argv[1] if len(sys.argv)>1 else "data"; d,x=daily_returns(root,verbose=True); print(stats(x))
    if "save" in sys.argv: np.savetxt(os.path.join(HERE,"dev_daily.csv"),np.c_[d.astype(str),x.astype(str)],fmt="%s",delimiter=",",header="day,ret",comments="")
