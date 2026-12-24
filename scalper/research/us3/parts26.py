import sys,io,contextlib; sys.argv=["x"]; sys.path[:0]=["work/imp3/lead"]
import hourly3 as h,numpy as np,e3
D=np.datetime64; m=h.day>=D("2026-04-01"); k0=h.kinds; o={"d":h.day[m]}
nx=h.V.kind
def go(name,**a): o[name]=np.column_stack([h.sleeve(t,**a) for t in("TQQQ","SOXL")]).mean(1)[m]
go("size",events=False,stop=99); go("both",events=False); full=np.column_stack([h.sleeve(t) for t in("TQQQ","SOXL")]).mean(1)[m]
h.kinds=[k if k=="holiday" else None for k in k0]; h.V.kind=lambda x:nx(x) if nx(x)=="holiday" else None; go("bh"); o["hol"]=o.pop("bh")-o["both"]; h.kinds=[k if k=="fomc" else None for k in k0]; h.V.kind=lambda x:nx(x) if nx(x)=="fomc" else None; go("bf"); o["fed"]=o.pop("bf")-o["both"]; o["base"]=h.Bs.mean(1)[m]
for k in("base","size","both"): e3.stats(o["d"],o[k],k,skip=0)
print("holiday",(100*o["hol"].sum()).round(1),"fed",(100*o["fed"].sum()).round(1)); np.savez("work/imp3/lead/PARTS_26.npz",**o)
