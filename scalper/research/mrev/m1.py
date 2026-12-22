"""1m portfolio engine for wick bids on majors (symbols = whatever is in <root>/um1m_dev except metals)"""
from mr import *
from cache import load_sym
from pf import mtm
STEP1=60000
class M1:
    def __init__(s,root="data",syms=None,src="um1m_dev"):
        import glob
        s.root=root; s.src=src; s.syms=syms or [x for x in sorted(os.path.basename(f)[:-8] for f in glob.glob(f"{root}/{src}/*.parquet")) if x not in EXCL and not x.startswith(("PAXG","XAU","XAG"))]
        import polars as pl
        m=[pl.scan_parquet(f"{root}/{src}/{x}.parquet").select(pl.col("t").min().alias("a"),pl.col("t").max().alias("b")).collect().row(0) for x in s.syms]; s.g0=min(a for a,b in m)//86400000*86400000; s.T=int((max(b for a,b in m)-s.g0)//STEP1+1); s.C={}
    def load(s,x):
        t0,A=load_sym(s.root,x,s.src,STEP1); A=A.astype(np.float64); n=A.shape[1]; dv=rmean(np.nan_to_num(A[4]),1440*7)*1440; dv=np.nan_to_num(np.r_[0,dv[:-1]]); s.C[x]=((t0-s.g0)//STEP1,A[3].astype(np.float32)); return t0,A,n,dv
    def run(s,cfgs):
        out=np.zeros((400000,12)); TR=[{} for _ in cfgs]; btc=None
        need=any(c["bm"]<90 for c in cfgs)
        if need: t0,A,n,dv=s.load("BTCUSDT"); off=(t0-s.g0)//STEP1; btc=np.full(s.T,np.nan); btc[off:off+n]=A[3]; f=np.maximum.accumulate(np.where(np.isfinite(btc),np.arange(s.T),0)); btc=btc[f]
        for x in s.syms:
            t0,A,n,dv=s.load(x); slip=slip_bps(dv)/1e4; a=(t0-s.g0)//STEP1; sig=None
            for q,c in enumerate(cfgs):
                el=dv>c["mindv"]
                if c["bm"]<90: ix=np.arange(n)+a; el&=(btc[ix]/btc[np.maximum(ix-c["bw"],0)]-1)*c["side"]<=c["bm"]/100
                if c["k"]>0:
                    if sig is None: r1=lagr(A[3],1); sig=np.sqrt(np.maximum(rmean(np.minimum(r1**2,.04),1440),0))
                    dist=np.clip(np.maximum(c["k"]*sig,c["d"]/100),.004,.2)
                else: dist=np.full(n,c["d"]/100)
                m=wick_sim(A[0],A[1],A[2],A[3],A[4],A[3],dist,el,slip,A[7],c["side"],c["lag"],c["thru"],c["tp"],c["hold"],c["stop"],c["cool"],0.1,out)
                if m: TR[q][x]=np.c_[out[:m].copy(),np.full(m,c["side"])]
        return TR
    def pf(s,tr,w,cap,seed=None,costx=1.):
        rows=[np.c_[a,np.full(len(a),s.syms.index(x)),a[:,0]+s.C[x][0],a[:,1]+s.C[x][0]] for x,a in tr.items()]; R=np.concatenate(rows)
        adv=R[:,11] if seed is None else np.random.default_rng(seed).random(len(R)); R=R[np.lexsort((adv,R[:,-2]))]; ok=accept(R[:,-2].astype(np.int64),R[:,-1].astype(np.int64),w,cap,1); Q=R[ok]
        pnl=np.zeros(s.T); gr=np.zeros(s.T); nx=np.zeros(s.T)
        for x in tr:
            b=Q[Q[:,-3]==s.syms.index(x)]
            if len(b): mtm(pnl,gr,nx,s.C[x][1].astype(np.float64),s.C[x][0],b[:,0].astype(np.int64),b[:,1].astype(np.int64),b[:,2],b[:,3],b[:,12],np.full(len(b),2e-4*costx),b[:,5]*costx-2e-4*costx,b[:,6],w)
        d=(s.g0+np.arange(s.T)*STEP1)//86400000; u,st=np.unique(d,return_index=True); days=u.astype("datetime64[D]"); r=np.add.reduceat(pnl,st); return dict(days=days,r=r,Q=Q,gross=gr,net=Q[:,4]-costx*Q[:,5]-Q[:,6],eb=Q[:,-2].astype(np.int64),pnl=pnl,te=((s.g0+Q[:,-2]*STEP1)//86400000).astype(np.int64).astype("datetime64[D]"))
SP=np.datetime64("2023-07-01")
def ln(tag,R):
    o=[]
    for nm,k,kt in(("D",R["days"]<SP,R["te"]<SP),("C",R["days"]>=SP,R["te"]>=SP)):
        r=R["r"][k]; n=R["net"][kt]; eq=np.cumprod(1+r); dd=(eq/np.maximum.accumulate(np.r_[1,eq])[1:]-1).min(); o.append(f"{nm} n {len(n):5d} net {1e4*n.mean():6.1f}bp win {100*(n>0).mean():2.0f}% %/d {100*r.mean():.4f} SR {r.mean()/r.std()*365**.5:5.2f} DD {100*dd:6.1f} wd {100*r.min():6.1f}")
    print(f"{tag:34s} "+" | ".join(o),flush=True)
B1=dict(side=1,d=2.,k=0.,bm=99.,bw=30,tp=1.,hold=240,stop=0.,lag=1,thru=2e-4,cool=0,mindv=2e7)
if __name__=="__main__":
    E=M1(); TR=E.run([B1,{**B1,"thru":10e-4}]); print(E.syms)
    for nm,tr in zip(("thru2","thru10"),TR):
        R=E.pf(tr,.1,1.); ln("1m base "+nm+" w.1 cap1",R); y=R["days"].astype("datetime64[Y]").astype(int)+1970
        print("  "+" ".join(f"{q}:{100*R['r'][y==q].mean():.4f}/{R['r'][y==q].mean()/R['r'][y==q].std()*365**.5:.2f}" for q in np.unique(y)))
        for x in tr: k=R["Q"][:,-3]==E.syms.index(x); c=R["te"]>=SP; print("   %-13s D n %4d net %6.1f | C n %4d net %6.1f"%(x,(k&~c).sum(),1e4*R["net"][k&~c].mean() if (k&~c).any() else 0,(k&c).sum(),1e4*R["net"][k&c].mean() if (k&c).any() else 0))
        o=np.argsort(R["r"]); print("  best",[(str(R["days"][i]),round(100*R["r"][i],1)) for i in o[::-1][:10]]); print("  worst",[(str(R["days"][i]),round(100*R["r"][i],1)) for i in o[:10]])
        for k,nmm in((R["days"]<SP,"design"),(R["days"]>=SP,"confirm")): q=np.sort(R["r"][k]); n1=int(np.ceil(.01*len(q))); print("  ",nmm,"drop best 1%% days: %.4f of %.4f; active %d/%d avg gross %.4f"%(100*q[:-n1].sum()/len(q),100*q.mean(),(q!=0).sum(),len(q),R["gross"].mean()))
