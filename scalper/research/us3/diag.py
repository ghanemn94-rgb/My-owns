"""after the opening, information only: the adopted F against base and against holding the funds"""
import sys; sys.path[:0]=["work/imp3/lead"]
from v3 import *; import pickle; R="locked/imp_all"; D=np.datetime64; L=lambda f:pickle.load(open(f"work/imp3/lead/{f}.pkl","rb")); w=sys.argv[1]
def g(d,r): s=e3.stats(d,r,skip=0,show=False); return f"{s['mean']:.3f} g{s['geo']:.3f} SR{s['sr']:.2f} DD{s['dd']:.0f} w{s['worst']:.1f} cv{s['cvar']:.1f}"
PER={"T2":[("99-10",D("1999-04-08"),D("2010-03-11"))],"REAL":[("10-15",D("2010-04-09"),D("2016-01-01")),("16-24",D("2016-01-01"),D("2025-01-01")),("25-26",D("2025-01-01"),D("2026-04-01"))],"V1":[("V1",D("2010-04-09"),D("2016-01-01"))],"V3":[("V3",D("2025-02-01"),D("2026-04-01"))]}
def alpha(r,h):
    A=np.column_stack([np.ones(len(h)),h]); c,_,_,_=np.linalg.lstsq(A,r,rcond=None); e=r-A@c; s=np.sqrt((e**2).sum()/(len(r)-2)*np.linalg.inv(A.T@A)[0,0]); return f"alpha {100*c[0]:.3f} t {c[0]/s:.1f} beta {c[1]:.2f}"
for f in w.split(","):
    X=L(f); d=X["day"]; B=e3.run(X); F,i=v3(X,R,T=.06,L=None,parts=True); hold=np.nanmean(np.column_stack([np.where(p["ok"],p["r"],np.nan) for p in X["P"]]),1); hold=np.nan_to_num(hold); S={"base":B,"F":F,"base 2x cost":e3.run(X,cm=2),"F 2x cost":v3(X,R,T=.06,L=None,cm=2),"F no events":i["core"],"F no stop":v3(X,R,T=.06,L=None,D=None),"stop only":v3(X,R,T=None,L=None),"hold the funds":hold}
    for n,a,b in PER[f]:
        q=(d>=a)&(d<b); print("==",f,n)
        for k,x in S.items(): print(f"  {k:16s}",g(d[q],x[q]),"" if k=="hold the funds" else alpha(x[q],hold[q]),flush=True)
        print("  years base",e3.years(d[q],B[q])); print("  years F   ",e3.years(d[q],F[q]))
        ks=(371,374,377,380,383,385,386,387); z=[(e3.run(X,k=k)[q],v3(X,R,T=.06,L=None,k=k)[q]) for k in ks]; st=lambda x:e3.stats(d[q],x,skip=0,show=False); print("  SR by minute",ks,"base"," ".join(f"{st(x)['sr']:.2f}" for x,_ in z),"| F"," ".join(f"{st(y)['sr']:.2f}" for _,y in z)); print("  worst day     base"," ".join(f"{st(x)['worst']:.0f}" for x,_ in z),"| F"," ".join(f"{st(y)['worst']:.0f}" for _,y in z),"| mean over minutes: base %.3f F %.3f"%(np.mean([x.mean() for x,_ in z])*100,np.mean([y.mean() for _,y in z])*100),flush=True)
