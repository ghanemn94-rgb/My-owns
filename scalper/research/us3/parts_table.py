import numpy as np; D=np.datetime64; P="work/imp3/lead/PARTS_"; Z={k:dict(np.load(P+k+".npz")) for k in("REAL","T2","V1","V3","26")}
def cut(z,a,b): q=(z["d"]>=D(a))&(z["d"]<D(b)); return {k:v[q] for k,v in z.items()}
R=Z["REAL"]; S={"1999-2010 syn":cut(Z["T2"],"1999-04-08","2011-01-01"),"2010-15":cut(R,"2010-04-09","2016-01-01"),"2016-24 DEV":cut(R,"2016-02-01","2025-01-01"),"2025-26/03":cut(R,"2025-01-01","2026-04-01"),"26/04-12 h":Z["26"],"new funds 10-15":{k:v[20:] for k,v in Z["V1"].items()},"new funds 25-26":{k:v[20:] for k,v in Z["V3"].items()}}
def mk(z,s=""):
    if "size"+s not in z: return {}
    h,f=z["hol"+s],z["fed"+s]; return {"base":z["base"+s],"size":z["size"+s],"size+stop":z["both"+s],"size+hol":z["size"+s]+h,"size+stop+hol":z["both"+s]+h,"size+stop+hol+fed":z["both"+s]+h+f}
def st(r,b=None): e=np.cumprod(1+r); m=max(1,round(len(r)/100)); return np.array([100*r.mean(),100*np.log1p(r).mean(),r.mean()/r.std()*252**.5,100*(e/np.maximum.accumulate(np.r_[1,e])[1:]-1).min(),100*r.min(),100*np.sort(r)[:m].mean(),(100*np.sort(r)[:m].mean()/r.std()/100) ])
def show(n,V):
    print(n)
    for k,r in V.items(): x=st(r); print(f"   {k:18s} mean {x[0]:.3f} geo {x[1]:.3f} SR {x[2]:.2f} DD {x[3]:.0f} worst {x[4]:.1f} CVaR1 {x[5]:.1f} CVaR/vol {x[6]:.2f}")
for n,z in S.items(): show(n,mk(z))
pool=lambda ks,s="":{k:np.concatenate([mk(S[q],s)[k] for q in ks if mk(S[q],s)]) for k in mk(S["2010-15"],s)}
O=["2010-15","2025-26/03","26/04-12 h"]; show("REAL, outside design",pool(O)); show("REAL+syn outside design",pool(["1999-2010 syn"]+O)); show("new funds",pool(["new funds 10-15","new funds 25-26"])); show("ALL real",pool(["2010-15","2016-24 DEV","2025-26/03","26/04-12 h"]))
O2=["1999-2010 syn","2010-15","2025-26/03"]; show("2x cost: outside design main (rule 4)",pool(O2,"2")); show("2x cost: new funds",pool(["new funds 10-15","new funds 25-26"],"2")); show("2x cost: real outside",pool(["2010-15","2025-26/03"],"2"))
print("event sums %",{n:(round(100*z["hol"].sum(),1),round(100*z["fed"].sum(),1)) for n,z in S.items()})
