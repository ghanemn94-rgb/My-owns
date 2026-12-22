"""US stocks-in-play opening-range breakout, 1-minute simulation. daily_returns(root) -> days, net returns"""
import polars as pl,numpy as np,glob,os,sys,numba as nb
@nb.njit(cache=True)
def sim(m,o,h,l,c,s0,n,side,atr,orm,stopk,tgt,slip,mincent,opt,last_entry,exit_min):
    K=len(s0); R=np.zeros(K); E=np.full(K,np.nan); J=np.full(K,-1); Q=np.zeros(K)
    for k in range(K):
        s=s0[k]; e=s+n[k]; hi=-1e18; lo=1e18; i=s
        while i<e and m[i]<orm:
            hi=max(hi,h[i]); lo=min(lo,l[i]); i+=1
        if i==s or i>=e: continue
        sd=side[k]; lev=hi if sd>0 else lo; j0=-1; ent=0.0
        for j in range(i,e):
            if m[j]>last_entry: break
            if sd>0 and h[j]>lev: ent=max(lev,o[j]); j0=j;break
            if sd<0 and l[j]<lev: ent=min(lev,o[j]); j0=j;break
        if j0<0: continue
        sl=max(slip*ent,mincent); ent+=sd*sl; d=stopk*atr[k]; st=ent-sd*d; tp=ent+sd*tgt*d if tgt>0 else sd*1e18; ex=np.nan; lim=False
        for j in range(j0,e):
            if m[j]>=exit_min and j>j0: ex=o[j]; break
            if j>j0 and ((sd>0 and o[j]<=st) or (sd<0 and o[j]>=st)): ex=o[j];break
            hit=(l[j]<=st) if sd>0 else (h[j]>=st)
            if hit and (j>j0 or not opt or (c[j]<=st if sd>0 else c[j]>=st)): ex=st;break
            if tgt>0 and j>j0 and ((h[j]>tp*1.0002) if sd>0 else (l[j]<tp*0.9998)): ex=tp;lim=True;break
        if np.isnan(ex): ex=c[e-1]
        if not lim: ex-=sd*sl
        R[k]=sd*(ex-ent); E[k]=ent; J[k]=m[j0]; Q[k]=ex
    return R,E,J,Q
def trades(root="data",orm=5,stopk=0.10,tgt=0.0,slip=5e-4,mincent=0.01,opt=False,last_entry=385,exit_min=388,topn=20,minrv=1.0,minprice=5,minadv=1e6,minatr=0.5,both=True,side_mode="bar",start=None,end=None):
    out=[]
    for f in sorted(glob.glob(f"{root}/usrv1m/*.parquet")):
        mo=os.path.basename(f)[:-8]
        if (start and mo<start[:7]) or (end and mo>end[:7]): continue
        b=pl.read_parquet(f); g=pl.read_parquet(f"{root}/usrv_c_{mo}.parquet")
        g=g.filter((pl.col("o5")>minprice)&(pl.col("adv")>minadv)&(pl.col("atr")>minatr)&(pl.col("rv")>minrv)&(pl.col("c5")!=pl.col("o5")))
        g=g.with_columns(pl.when(pl.col("c5")>pl.col("o5")).then(1).otherwise(-1).alias("side"))
        if not both: g=g.filter(pl.col("side")>0)
        g=g.with_columns(pl.col("rv").rank(descending=True).over("d").alias("rk2")).filter(pl.col("rk2")<=topn)
        ix=b.with_row_index("i").group_by("ticker","d",maintain_order=True).agg(pl.col("i").first(),pl.len().alias("n"))
        g=g.join(ix,on=["ticker","d"])
        R,E,J,Q=sim(b["m"].to_numpy().astype(np.int64),*[b[x].to_numpy() for x in "ohlc"],g["i"].to_numpy().astype(np.int64),g["n"].to_numpy().astype(np.int64),g["side"].to_numpy().astype(np.int64),g["atr"].to_numpy(),orm,stopk,tgt,slip,mincent,opt,last_entry,exit_min)
        out.append(g.with_columns(pl.Series("R",R),pl.Series("E",E),pl.Series("J",J),pl.Series("X",Q)))
    return pl.concat(out)
def book(t,stopk=0.10,risk=0.01,topn=20,maxlev=4.0,comm=0.0035):
    """risk = equity fraction lost if one FULL slot set is stopped (paper: 1 % / topn per name), per-name notional cap maxlev/topn"""
    days=t.select("d").unique().sort("d"); x=t.filter(pl.col("E").is_not_nan())
    x=x.with_columns(pl.min_horizontal(risk/topn/(pl.col("atr")*stopk)*10 if False else risk/(pl.col("atr")*stopk),maxlev/topn/pl.col("E")).alias("sh"))
    x=x.with_columns((pl.col("sh")*(pl.col("R")-2*comm)).alias("pnl"),(pl.col("sh")*pl.col("E")).alias("nt"))
    r=days.join(x.group_by("d").agg(pl.col("pnl").sum(),pl.col("nt").sum(),pl.len().alias("k")),on="d",how="left").fill_null(0).sort("d"); return r,x
def daily_returns(root="data",start=None,end=None,**kw):
    t=trades(root,start=start,end=end,**kw); r,_=book(t); return r["d"].to_numpy().astype("datetime64[D]"),r["pnl"].to_numpy()
if __name__=="__main__":
    sys.path.insert(0,"lib"); from core import stats
    lo,hi=sys.argv[1:3]
    for kw in [dict(),dict(opt=True),dict(slip=2e-4),dict(slip=1e-3),dict(stopk=.25),dict(stopk=.5),dict(stopk=1.),dict(stopk=.25,tgt=4.),dict(orm=15,stopk=.25),dict(orm=30,stopk=.25),dict(topn=10),dict(topn=50),dict(both=False)]:
        t=trades(start=lo,end=hi,**kw); r,x=book(t,stopk=kw.get("stopk",.1),topn=kw.get("topn",20)); s=stats(r["pnl"].to_numpy(),252)
        e=1e4*(x["R"]/x["E"]).to_numpy(); print(kw,f"days {s['n']} day {s['mean_day_pct']:.3f}% SR {s['sharpe']:.2f} DD {s['maxdd_pct']:.0f}% lev {r['nt'].mean():.2f} tr/d {r['k'].mean():.1f} edge/trade {e.mean():.1f}bps win {100*(e>0).mean():.0f}%",flush=True)
