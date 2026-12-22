"""dip v2: same quotes, at most CAP open names; when one 5m bar offers more fills than free slots the WORST outcomes are taken (pessimistic). Marked to market on 5m closes.
python dip2.py <root> <out.npz> : prints dev-period numbers only"""
import sys,os,json; sys.path[:0]=["lib","work/gold"]; import core,numpy as np,polars as pl,heapq
core.STABLE.extend(x for x in json.load(open("work/final/tradfi.json")) if x not in core.STABLE)
from dip5 import trades,Panel,folder,B
CFG=((48,96,5.0),)
CAP=10; W=1/15
def take(A,cap,mode="worst",seed=0):
    net=A[:,3]-A[:,4]-A[:,5]; key=net if mode=="worst" else np.random.default_rng(seed).random(len(A)); ex=[]; k=np.zeros(len(A),bool)
    for i in np.lexsort((key,A[:,0])):
        while ex and ex[0]<=A[i,0]: heapq.heappop(ex)
        if len(ex)<cap: heapq.heappush(ex,A[i,1]+B); k[i]=True
    return k
def book(A,p,root,w=W):
    """equity path (additive within a day, compounded across days) on 5m closes -> days, daily MTM returns, worst intraday drawdown from day open"""
    t0=int(p.t[0]); N=int((int(p.t[-1])+3600000-t0)//B); clo=np.zeros(N); real=np.zeros(N); gr=np.zeros(N); D=folder(root,"um5m")
    for s in np.unique(A[:,2].astype(int)):
        d=pl.read_parquet(f"{D}/{p.syms[s]}.parquet",columns=["t","c"]).sort("t").unique("t",keep="first",maintain_order=True); t=d["t"].to_numpy(); c=d["c"].to_numpy().astype(float)
        for r in A[A[:,2]==s]:
            a,b=int((r[0]-t0)//B),int((r[1]-t0)//B); q=np.clip(np.searchsorted(t,t0+np.arange(a,b)*B,side="right")-1,0,len(t)-1); real[min(b,N-1)]+=(r[3]-r[4]-r[5])*w
            if b>a: clo[a:b]+=(c[q]/r[7]-1)*w; gr[a:b]+=w
    E=np.cumsum(real)+clo; n=N//288; e=E[:n*288].reshape(n,288); op=np.r_[0,e[:-1,-1]]; return (t0//86400000+np.arange(n)).astype("datetime64[D]"),e[:,-1]-op,e.min(1)-op,gr[:n*288].reshape(n,288).max(1)
if __name__=="__main__":
    root,out=sys.argv[1:3]; f=out.replace(".npz","_tr.npy"); p=Panel("1h",root=root+"/panel")
    if os.path.exists(f): A=np.load(f)
    else: A=np.concatenate(list(trades(root,30,CFG,pan=p).values())); np.save(f,A)
    from core import stats
    for cap in (99,CAP):
        d,r,m,g=book(A[take(A,cap)],p,root); 
        if cap==CAP: np.savez(out,d=d,r=r,m=m,g=g)
        for lo,hi in(("2020-02-01","2023-07-01"),("2023-07-01","2025-07-01")):
            k=(d>=np.datetime64(lo))&(d<np.datetime64(hi)); s=stats(r[k],365); eq=np.cumprod(1+r[k]); pk=np.maximum.accumulate(np.r_[1,eq])[:-1]; low=(np.r_[1,eq[:-1]]*(1+m[k])/pk-1).min(); print(f"cap {cap} {lo}: {s['mean_day_pct']:.3f}%/d SR {s['sharpe']:.2f} DD daily {s['maxdd_pct']:.1f} DD 5m {100*low:.1f} worst day {s['worst_day']:.1f} worst intraday {100*m[k].min():.1f} max gross {g[k].max():.2f}")
