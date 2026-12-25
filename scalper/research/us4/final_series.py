"""the numbers of the report: shipped funds + night stocks (V2). April-December 2026 is measured with the shipped code (scalper/night.py) instead of openC.py, whose facts differed from the recipe.
2016-01 .. 2017-06: the walk-forward has no model there; the stock part comes from a model fitted on 2013-2015 only (work/r4/att_stats/gap2.py)"""
import numpy as np, sys; D=np.datetime64; sh=lambda x:np.r_[0,x[:-1]]; F="work/r4/final/out_"
u=np.genfromtxt("/home/user/My-owns/scalper/results/us_daily.csv",delimiter=",",names=True,dtype=None,encoding=None) if len(sys.argv)<2 else np.genfromtxt(sys.argv[1],delimiter=",",names=True,dtype=None,encoding=None)
day=u["date"].astype("datetime64[D]"); fund=u["full"].astype(float); G={}; src={}; LATE={}
for w in("H","dev","N"):                 # fair prices: bought at 15:57, opening auction, published spreads (work/r4/att_prices/comb.py)
    z=np.load(f"work/r4/att_prices/base_{w}_V2.npz"); v=z["m"]
    for d,x,l in zip(z["days"][v],z["base"][v],z["late"][v]): G[d]=x; src[d]=w; LATE[d]=l
for w in("C",):
    z=np.load(f"{F}{w}_V2.npz"); n=z["night"]
    if w=="C": n=np.load("work/r4/live/c3.npz")["frozen_median21_all_history"]
    v=z["t"]&np.isfinite(z["live"]); g=sh(n*z["idle"])
    for d,x in zip(z["days"][v],g[v]): G[d]=x; src[d]=w
z=np.load("work/r4/att_stats/gap_0.npz"); L=np.load("work/r4/final/live.npz"); idle=dict(zip(L["days"],L["idle"])); g=sh(z["v2"]*np.array([bool(idle.get(d,False)) for d in z["days"]])*z["have"])
for d,x in zip(z["days"],g):
    if D("2015-12-31")<d and d not in G: G[d]=x; src[d]="gap"
night=np.array([G.get(d,0.) for d in day]); late=np.array([LATE.get(d,G.get(d,0.)) for d in day]); s=np.array([src.get(d,"none") for d in day]); print({k:(int((s==k).sum()),str(day[s==k][0]),str(day[s==k][-1])) for k in np.unique(s)}); r=fund+night; y=day.astype("datetime64[Y]").astype(int)+1970
np.savez("work/r4/final/final_series.npz",day=day,fund=fund,night=night,src=s,bh=u["buy_hold_50_50"],late=late)
def S(r): e=np.cumprod(1+r); return f"mean {100*r.mean():.3f} SR {r.mean()/r.std()*252**.5:.2f} DD {100*(e/np.maximum.accumulate(np.r_[1,e])[1:]-1).min():.0f} worst {100*r.min():.1f} a year {100*(e[-1]**(252/len(r))-1):.0f}%"
rng=np.random.default_rng(3)
def ci(r,b=4000,L=21): i=rng.integers(0,len(r)-L,(b,len(r)//L)); m=100*r[(i[:,:,None]+np.arange(L)).reshape(b,-1)].mean(1); return f"90 % {np.percentile(m,5):.2f}..{np.percentile(m,95):.2f} P(<.30) {(m<.3).mean():.2f}"
for n,q in(("2010-2015 sealed",y<2016),("2016-2024 research",(y>2015)&(y<2025)),("2025-26 sealed",y>2024),("2026 Apr-Dec",day>=D("2026-04-01")),("2017-2026",y>2016),("last 5 years",y>2021),("last 252 days",day>day[-253]),("2026 H2",day>=D("2026-07-01")),("clean 2025-01..2026-03",(y>2024)&(day<D("2026-04-01"))),("sealed joined",(y<2016)|(y>2024)),("everything",y>0)):
    print(f"{n:20s} days {q.sum()} stock part {100*night[q].mean():.3f}, sold 9:35 instead {100*late[q].mean():.3f}"); print(f"{'':20s} funds {S(fund[q])}\n{'':20s} both  {S(r[q])} {ci(r[q])}\n{'':20s} hold  {S(u['buy_hold_50_50'][q].astype(float))}")
for k in np.unique(y): q=y==k; print(int(k),"funds %.2f both %.2f | total funds %.0f both %.0f"%(100*fund[q].mean(),100*r[q].mean(),100*(np.prod(1+fund[q])-1),100*(np.prod(1+r[q])-1)))
m=day.astype("datetime64[M]"); M=np.array([np.prod(1+r[m==k])-1 for k in np.unique(m)]); print("months up",(M>0).mean().round(2),"worst month",M.min().round(3),"days down worst",np.sort(r)[:5].round(3))
