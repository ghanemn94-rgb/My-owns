"""realistic (headline) versions: xs 1h delay + 1.5x cost, trend 1h extra delay + 2x cost, listing 2x cost, dip 10bp trade-through + 5m mark-to-market.
python seal_real.py <sleeve> <root> <out>  -> prints dev-period stats only"""
import sys,json; k,root,out=sys.argv[1:4]; sys.path[:0]=["lib",{"xs":"work/xs","trend":"work/trend","listing":"work/event","dip":"work/final"}[k]]; import core,numpy as np
core.STABLE.extend(x for x in json.load(open("work/final/tradfi.json")) if x not in core.STABLE)
from core import stats
m=None
if k=="dip":
    sys.argv=["x"]; import dip2; p=dip2.Panel("1h",root=root+"/panel"); A=np.concatenate(list(dip2.trades(root,30,dip2.CFG,pan=p,thru=1e-3).values())); np.save(out.replace(".npz","_tr.npy"),A); d,r,m,g=dip2.book(A,p,root)
else:
    import strategy as S
    d,r=S.daily_returns(root,**{"xs":dict(costx=1.5,delay=1),"trend":dict(costmult=2.0,lag=2),"listing":dict(sleeve="listing",cm=2.0)}[k])
np.savez(out,d=d,r=r,**({"m":m} if m is not None else {}))
for lo,hi in(("2020-02-01","2023-07-01"),("2023-07-01","2025-07-01")):
    q=(d>=np.datetime64(lo))&(d<np.datetime64(hi)); s=stats(r[q],365)
    if s["n"]>60: print(k,root,lo,f"n{s['n']} {s['mean_day_pct']:.3f}%/d SR {s['sharpe']:.2f} DD {s['maxdd_pct']:.1f} worst {s['worst_day']:.1f}"+(f" worst intraday {100*m[q].min():.1f}" if m is not None else ""))
