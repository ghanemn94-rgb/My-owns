import numpy as np; D=np.datetime64; Z={k:dict(np.load(f"work/imp3/lead/SIMPLE_{k}.npz")) for k in("REAL","T2","V1","V3")}
def cut(z,a,b): q=(z["d"]>=D(a))&(z["d"]<D(b)); return {k:v[q] for k,v in z.items()}
R=Z["REAL"]; S={"1999-2010 syn":cut(Z["T2"],"1999-04-08","2011-01-01"),"2010-15":cut(R,"2010-04-09","2016-01-01"),"2016-24 DEV":cut(R,"2016-02-01","2025-01-01"),"2025-26/03":cut(R,"2025-01-01","2026-04-01"),"new 10-15":{k:v[20:] for k,v in Z["V1"].items()},"new 25-26":{k:v[20:] for k,v in Z["V3"].items()}}
def st(r): e=np.cumprod(1+r); m=max(1,round(len(r)/100)); return f"mean {100*r.mean():.3f} geo {100*np.log1p(r).mean():.3f} SR {r.mean()/r.std()*252**.5:.2f} DD {100*(e/np.maximum.accumulate(np.r_[1,e])[1:]-1).min():.0f} worst {100*r.min():.1f} CVaR1 {100*np.sort(r)[:m].mean():.1f}"
K=["hold","one","s6","s4","dip_one","dip_s6","dip_s4","oldbal","oldcar","dip_car"]; G=[(k,[k]) for k in S]+[("REAL outside",["2010-15","2025-26/03"]),("all outside main",["1999-2010 syn","2010-15","2025-26/03"]),("new funds",["new 10-15","new 25-26"]),("ALL real",["2010-15","2016-24 DEV","2025-26/03"])]
for n,ks in G:
    print(n)
    for k in K: r=np.concatenate([S[q][k] for q in ks]); r2=np.concatenate([S[q][k+"2"] for q in ks]) if k+"2" in S[ks[0]] else None; print(f"   {k:9s}",st(r),("| 2x cost mean %.3f SR %.2f"%(100*r2.mean(),r2.mean()/r2.std()*252**.5) if r2 is not None else ""))
q=(R["d"]>=D("2010-04-09")); W=R["W"][q]; h=W>0; y=q.sum()/252; ch=(h[1:]!=h[:-1]).sum()/y; rs=(h[1:]&h[:-1]&(np.abs(W[1:]-W[:-1])>.05)).sum()/y; print("orders a year: dip",round(ch),"resizes >5 %",round(rs),"momentum",round(2*R["momdays"][q].sum()/y))
