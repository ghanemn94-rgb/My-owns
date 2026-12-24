"""is the momentum half worth keeping? dip alone, sized or not, on every set (AFTER the opening: information, not a test)"""
import sys; sys.path[:0]=["work/imp3/lead"]
from v3 import *; import pickle; R="locked/imp_all"; mu=e3.mom_unit; zero=lambda X,j,k=386,*a,**q:(np.zeros(len(X["day"])),)+tuple(mu(X,j,k)[1:])
for f in sys.argv[1].split(","):
    X=pickle.load(open(f"work/imp3/lead/{f}.pkl","rb")); o=dict(d=X["day"])
    for cm in(1.,2.):
        s="" if cm==1 else "2"
        for n,g in(("",mu),("dip_",zero)):
            e3.mom_unit=g
            for t,T,m in(("one",None,1.),("s6",.06,1.),("s4",.04,1.),("s3h",.06,.5)): o[n+t+s]=RK.strat(X,R,T=T,D=None,L=None,cm=cm,mult=m)[0]
        e3.mom_unit=mu
    sg=np.column_stack([RK._dvol(X,j,386,20) for j in range(len(X["P"]))]); q=np.vstack([np.full((1,sg.shape[1]),np.nan),sg[:-1]]); z=lambda cap,t:np.where(np.isfinite(q),np.minimum(cap,t/q),cap)
    o["oldbal"]=e3.run(X,size=z(1,.04)); o["oldcar"]=e3.run(X,size=z(.5,.03)); o["oldcar2"]=e3.run(X,size=z(.5,.03),cm=2); e3.mom_unit=zero; o["dip_car"]=e3.run(X,size=z(.5,.03),mom=False); e3.mom_unit=mu; o["hold"]=np.nan_to_num(np.nanmean(np.column_stack([np.where(p["ok"],p["r"],np.nan) for p in X["P"]]),1)); W=RK.strat(X,R,T=.06,D=None,L=None)[1]["weights"]; o["W"]=W; o["momdays"]=np.column_stack([mu(X,j,386)[0]!=0 for j in range(len(X["P"]))])&np.vstack([np.ones((1,W.shape[1]),bool),W[:-1]==0]); np.savez(f"work/imp3/lead/SIMPLE_{f}.npz",**o); del X
