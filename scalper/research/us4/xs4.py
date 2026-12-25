"""US stock cross-section panel + trade engine (round 4).
build(root,out): daily + intraday snapshots for every liquid ticker, split adjusted, point in time.
P=load(out): arrays D x N (float32). Times T below; snapshot arrays are D x N x len(T).
  P.sig[...,k]  last trade BEFORE time T[k]  (what you may use in a signal decided at T[k])
  P.fil[...,k]  first trade AT/AFTER T[k]    (a market order sent at T[k] fills here)
  P.hi, P.lo    high / low of the day before T[k];  P.cdv dollar volume traded before T[k]
  P.o P.h P.l P.c daily (c = last regular trade, about 15:59:59), P.dv dollar volume, P.pmv P.pmh P.pml premarket volume, high, low
  P.f  split factor of the day: multiply yesterday's raw price by P.f[d] to compare it with today's (1 on normal days)
  P.on = o/(c[d-1]*f)-1 overnight return, P.id = c/o-1, P.cc = close to close. Dividends are NOT included (about 0.6 bp a day for a long).
  P.adv trailing 21 day median dollar volume, P.rk its rank among STOCKS, both known before the open (shifted one day)
  P.etf bool per ticker. P.uni(top) -> D x N mask of stocks, rank<=top, price>5, >=60 days of history. Point in time.
All prices are raw; ratios inside a day are safe, across days use P.f."""
import os; os.environ.setdefault("POLARS_MAX_THREADS","1")
import numpy as np,polars as pl,glob,sys
T=np.array([570,575,585,600,630,660,720,780,840,900,930,945,950,955,960])   # minutes after midnight New York; 960 = close
KS=[1.5,2,3,4,5,6,7,8,10,12,15,20,25,30,35,40,50,60,75,80,100]
def split_factor(o,pc,dv,mdv):
    """price ratio today/yesterday that is a split and not a crash: within 6 % of k or 1/k, dollar volume not exploding"""
    r=o/pc; f=np.ones_like(r)
    for k in KS:
        for q in (k,1/k):
            near=np.abs(np.log(r/q))<(0.06 if k>=2 else 0.03); calm=dv<(3.0 if k>=2 else 1.8)*mdv; f=np.where(near&calm,q,f)
    return f
def days_of(root): return sorted(glob.glob(f"{root}/usday/*.parquet")) or sorted(glob.glob(f"{root}/hday/*.parquet"))
def build(root,out,day="usday",m5="us5m",topk=1500,half=()):
    os.makedirs(out,exist_ok=True); fs=sorted(glob.glob(f"{root}/{day}/*.parquet"))
    a=pl.concat([pl.scan_parquet(f).select("ticker","d","o","h","l","c","dv","nb","pmv","pmh","pml").filter((pl.col("dv")>1e6)|(pl.col("nb")>150)) for f in fs]).collect().sort("ticker","d")
    a=a.with_columns(pl.col("dv").rolling_median(21,min_samples=15).shift(1).over("ticker").alias("adv"),pl.col("c").shift(1).over("ticker").alias("pc"))
    keep=a.with_columns(pl.col("adv").rank(descending=True).over("d").alias("r")).filter(pl.col("r")<=topk*1.6).group_by("ticker").len().filter(pl.col("len")>=20)["ticker"].to_list()
    a=a.filter(pl.col("ticker").is_in(keep)); tk=np.array(sorted(keep)); dd=np.unique(a["d"].to_numpy()); D,N=len(dd),len(tk); print("days",D,"tickers",N,flush=True)
    di=np.searchsorted(dd,a["d"].to_numpy()); ni=np.searchsorted(tk,a["ticker"].to_numpy().astype(str)); M={}
    for k in("o","h","l","c","dv","adv","pmv","pmh","pml"):
        M[k]=np.full((D,N),np.nan,np.float32); M[k][di,ni]=a[k].to_numpy()
    c=M["c"]; pc=np.full((D,N),np.nan,np.float32); last=np.full(N,np.nan,np.float32); lastd=np.full(N,-99)
    for d in range(D):
        pc[d]=np.where(d-lastd<=5,last,np.nan); g=np.isfinite(c[d]); last[g]=c[d][g]; lastd[g]=d
    M["f"]=np.where(np.isfinite(pc)&np.isfinite(M["o"]),split_factor(M["o"],pc,M["dv"],np.where(np.isfinite(M["adv"]),M["adv"],np.inf)),1).astype(np.float32); M["pc"]=pc*M["f"]
    for k in M: np.save(f"{out}/{k}.npy",M[k])
    np.save(f"{out}/days.npy",dd); np.save(f"{out}/tk.npy",tk)
    S={k:np.lib.format.open_memmap(f"{out}/{k}.npy",mode="w+",dtype=np.float32,shape=(D,N,len(T))) for k in("sig","fil","hi","lo","cdv")}
    for f in sorted(glob.glob(f"{root}/{m5}/*.parquet")):
        b=pl.read_parquet(f).filter(pl.col("ticker").is_in(keep)); dm=np.unique(b["d"].to_numpy()); d0=np.searchsorted(dd,dm[0]); n=len(dm); di=np.searchsorted(dd,b["d"].to_numpy())-d0; W=np.searchsorted(dd,dm[-1])-d0+1
        ni=np.searchsorted(tk,b["ticker"].to_numpy().astype(str)); j=(b["m5"].to_numpy().astype(int)-570)//5; Q={k:np.full((W,N,78),np.nan,np.float32) for k in"ohlcv"}
        for k in"ohlcv": Q[k][di,ni,j]=b[k].to_numpy()
        have=np.isfinite(Q["c"]).any(2); C=Q["c"].copy()
        for q in range(1,78): g=np.isnan(C[:,:,q]); C[:,:,q][g]=C[:,:,q-1][g]
        H=np.fmax.accumulate(Q["h"],2); L=np.fmin.accumulate(Q["l"],2); V=np.cumsum(np.nan_to_num(Q["v"]*(Q["h"]+Q["l"]+Q["c"])/3),2)
        for i,t in enumerate(T):
            q=(t-570)//5; s=slice(d0,d0+W)
            for k in S: S[k][s,:,i]=np.nan
            if q>0:
                S["sig"][s,:,i]=C[:,:,q-1]; S["hi"][s,:,i]=H[:,:,q-1]; S["lo"][s,:,i]=L[:,:,q-1]; S["cdv"][s,:,i]=np.where(have,V[:,:,q-1],np.nan)
            if q<78:
                x=Q["o"][:,:,q].copy()
                for z in range(q+1,min(q+3,78)): g=np.isnan(x); x[g]=Q["o"][:,:,z][g]
                S["fil"][s,:,i]=x
            else: S["fil"][s,:,i]=C[:,:,77]
        print(os.path.basename(f),flush=True)
    for k in S: S[k].flush()
class load:
    def __init__(s,out,etf="ext_dl/nasdaqtraded.txt",mm="r"):
        s.out=out; s.days=np.load(f"{out}/days.npy"); s.tk=np.load(f"{out}/tk.npy"); s.T=T
        for k in("o","h","l","c","dv","adv","pmv","pmh","pml","f","pc"): setattr(s,k,np.load(f"{out}/{k}.npy"))
        for k in("sig","fil","hi","lo","cdv"): setattr(s,k,np.load(f"{out}/{k}.npy",mmap_mode=mm))
        E=set()
        for ln in open(etf,encoding="utf8"):
            p=ln.split("|")
            if len(p)>6 and p[5]=="Y": E.add(p[1].strip())
        x=f"{out}/etf_extra.npy"
        if os.path.exists(x): E|=set(np.load(x).tolist())
        s.etf=np.array([t in E for t in s.tk]); s.on=s.o/s.pc-1; s.id=s.c/s.o-1; s.cc=s.c/s.pc-1
        s.age=np.cumsum(np.isfinite(s.c),0)-1; a=np.where(s.etf[None,:],np.nan,s.adv); s.rk=np.full(a.shape,9999,np.int32)
        for d in range(len(a)):
            g=np.isfinite(a[d]); o=np.argsort(-a[d][g]); r=np.empty(g.sum(),int); r[o]=np.arange(1,g.sum()+1); s.rk[d][g]=r
    def ix(s,t): return int(np.nonzero(T==t)[0][0])
    def uni(s,top=1000,price=5.0,age=60): return (s.rk<=top)&(s.pc>price)&(s.age>=age)&np.isfinite(s.o)
def cost(rk,price,when="mid"):
    """one side, as a fraction. when: 'open' market order in the first 30 minutes, 'mid' later, 'close' market-on-close auction, 'moo' opening auction.
    half spread by liquidity rank (never below half a cent) + 0.35 cent a share commission + 0.3 bp fees"""
    hs=np.select([rk<=100,rk<=300,rk<=600,rk<=1000,rk<=1500],[1.0,2.0,3.0,4.5,7.0],12.0)*1e-4; hs=np.maximum(hs,0.005/price)
    k={"open":2.0,"mid":1.0,"close":0.5,"moo":1.0}[when]; return hs*k+0.0035/price+3e-5
def trade(P,W,tin,tout,overnight=False,kin=None,kout=None,cm=1.0,lag=0,detail=False):
    """W: D x N weights (fraction of equity, + long, - short, 0 none) decided with information before tin on day d.
    Buys at fil[tin] (tin=960: closing auction, same day), sells at fil[tout] the same day, or of the NEXT session if overnight=True.
    kin/kout override the cost class ('open','mid','close','moo'); cm multiplies all costs; lag=k moves entry and exit k snapshots later (not for auctions).
    Missing entry -> no trade. Missing exit -> last trade of the exit day, else last trade of the entry day (halts, delistings).
    -> daily net return booked on the EXIT day (sum of weights x net return), gross exposure, dict"""
    ki,ko=P.ix(tin),P.ix(tout); ki=min(ki+lag,13) if tin<960 else ki; ko=min(ko+lag,14) if tout<960 else ko; a=P.fil[...,ki].astype(float); b=P.fil[...,ko].astype(float); D=len(P.days)
    if overnight:
        f=np.vstack([P.f[1:],np.ones((1,P.f.shape[1]))]); nb=np.vstack([b[1:],np.full((1,b.shape[1]),np.nan)])/f; nc=np.vstack([P.c[1:],np.full((1,b.shape[1]),np.nan)])/f; b=np.where(np.isfinite(nb),nb,np.where(np.isfinite(nc),nc,P.c))
    else: b=np.where(np.isfinite(b),b,P.c)
    cl=lambda t:"close" if t==960 else "open" if t<600 else "mid"
    r=b/a-1; ok=np.isfinite(r)&np.isfinite(W)&(W!=0); w=np.where(ok,W,0.0); r=np.where(ok,r,0.0); c=cm*(cost(P.rk,a,kin or cl(tin))+cost(P.rk,a,kout or cl(tout))); c=np.where(ok,c,0.0)
    g=(w*r).sum(1); k=(np.abs(w)*c).sum(1); L=(np.where(w>0,w*r-w*c,0)).sum(1); S=g-k-L; net=g-k; e=np.abs(w).sum(1)
    if overnight: net,g,k,L,S,e=[np.r_[0.0,x[:-1]] for x in(net,g,k,L,S,e)]
    i=dict(gross=g,cost=k,long=L,short=S,n=ok.sum(1),edge_bp=1e4*(w*r).sum()/max(np.abs(w).sum(),1e-12),cost_bp=1e4*(np.abs(w)*c).sum()/max(np.abs(w).sum(),1e-12))
    if detail: i.update(w=w,r=r,c=c)
    return net,e,i
def st(r,ann=252):
    r=np.asarray(r,float); r=r[np.isfinite(r)]; e=np.cumprod(1+r); pk=np.maximum.accumulate(np.r_[1,e])[1:]; y=np.sort(r)[::-1]; k=max(1,len(r)//100); s=max(r.std(),1e-12)
    return dict(n=len(r),mean_pct=round(100*r.mean(),4),growth_yr=round(100*(e[-1]**(ann/len(r))-1),1),sharpe=round(r.mean()/s*ann**.5,2),t=round(r.mean()/s*len(r)**.5,2),vol_yr=round(100*s*ann**.5,1),dd=round(100*(e/pk-1).min(),1),worst=round(100*r.min(),1),no_best1pct=round(100*y[k:].sum()/len(r),4))
def years(d,r): y=np.asarray(d).astype("datetime64[Y]").astype(int)+1970; return " ".join(f"{q}:{100*np.nanmean(r[y==q]):.3f}" for q in np.unique(y))
def xrank(x,U):
    """cross-sectional rank inside mask U, scaled to -0.5..0.5, NaN outside"""
    z=np.full(x.shape,np.nan,np.float32)
    for d in range(len(x)):
        g=np.nonzero(U[d]&np.isfinite(x[d]))[0]
        if len(g)>20: o=np.argsort(x[d][g],kind="stable"); r=np.empty(len(g)); r[o]=np.arange(len(g)); z[d][g]=r/(len(g)-1)-.5
    return z
if __name__=="__main__": build(*sys.argv[1:3],*(sys.argv[3:5]),**({"topk":int(sys.argv[5])} if len(sys.argv)>5 else {}))
