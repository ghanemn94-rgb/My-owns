import sys,numpy as np; sys.path[:0]=["lib","work/orb"]; from strategy import *; from core import stats
i=int(sys.argv[1]); G=[dict(),dict(opt=True),dict(stopk=.5),dict(stopk=1.),dict(orm=30,stopk=.5),dict(orm=30,stopk=1.),dict(orm=15,stopk=1.),dict(topn=10,stopk=1.)]
for kw in G[i::3]:
    t=trades(**kw); r,x=book(t,stopk=kw.get("stopk",.1),topn=kw.get("topn",20)); p=r["pnl"].to_numpy(); y=r["d"].dt.year().to_numpy(); s=stats(p,252); e=1e4*(x["R"]/x["E"]).to_numpy(); sd=x["side"].to_numpy()
    print(kw,f"day {s['mean_day_pct']:.3f}% SR {s['sharpe']:.2f} DD {s['maxdd_pct']:.0f}% lev {r['nt'].mean():.2f} edge {e.mean():.1f}bps (L {e[sd>0].mean():.1f} S {e[sd<0].mean():.1f}) "," ".join(f"{q%100}:{100*p[y==q].mean():.2f}" for q in np.unique(y)),flush=True)
