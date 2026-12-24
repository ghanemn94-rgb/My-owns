"""profiles: old balanced (everything x min(1, 4 %/vol)) and old careful (x min(.5, 3 %/vol)) against F times a constant"""
import sys; sys.path[:0]=["work/imp3/lead"]
from v3 import *; import pickle; R="locked/imp_all"; D=np.datetime64; L=lambda f:pickle.load(open(f"work/imp3/lead/{f}.pkl","rb"))
def g(d,r): s=e3.stats(d,r,skip=0,show=False); return f"{s['mean']:.3f} g{s['geo']:.3f} v{s['vol']:.2f} SR{s['sr']:.2f} DD{s['dd']:.0f} w{s['worst']:.1f} cv{s['cvar']:.1f}"
PER={"T2":[("99-10",D("1999-04-08"),D("2010-03-11"))],"REAL":[("10-15",D("2010-04-09"),D("2016-01-01")),("16-24",D("2016-01-01"),D("2025-01-01")),("25-26",D("2025-01-01"),D("2026-04-01"))],"V1":[("V1",D("2010-04-09"),D("2016-01-01"))],"V3":[("V3",D("2025-02-01"),D("2026-04-01"))]}
for f in sys.argv[1].split(","):
    X=L(f); d=X["day"]; sg=np.column_stack([RK._dvol(X,j,386,20) for j in range(len(X["P"]))]); s=np.vstack([np.full((1,sg.shape[1]),np.nan),sg[:-1]]); z=lambda cap,t:np.where(np.isfinite(s),np.minimum(cap,t/s),cap); F=v3(X,R,T=.06,L=None)
    S={"old balanced":e3.run(X,size=z(1,.04)),"F x 0.65":F*.65,"old careful":e3.run(X,size=z(.5,.03)),"F x 0.40":F*.4}
    for n,a,b in PER[f]:
        q=(d>=a)&(d<b); print("==",n); [print(f"  {k:14s}",g(d[q],x[q]),flush=True) for k,x in S.items()]
