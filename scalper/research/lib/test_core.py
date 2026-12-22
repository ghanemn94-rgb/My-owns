"""sanity tests for engine: no-lookahead shift, cost accounting, funding sign, compounding"""
import numpy as np,sys; sys.path.insert(0,"lib"); import core
class P: pass
rng=np.random.default_rng(0); T,N=2000,3; p=P(); p.step=3600000; p.t=np.arange(T)*p.step
r=rng.normal(0,.01,(T,N)); c=100*np.exp(np.cumsum(r,0)); p.c=c; p.o=np.vstack([np.full(N,100.),c[:-1]]); p.qv=np.full((T,N),1e9/24); p.fund=np.zeros((T,N)); p.fund[::8]=1e-4
W=np.sign(r)/N                               # knows bar i return at bar i -> must earn ~0 after the shift
a=core.bt_weights(p,W,fee_bps=0,slip=np.zeros((T,N)),with_fund=False); print("lagged signal gross mean (≈0):",a["net"].mean())
b=core.bt_weights(p,W,fee_bps=0,slip=np.zeros((T,N)),with_fund=False,lag=0); print("cheating signal (>0):",b["net"].mean()); assert abs(a["net"].mean())<5e-4<b["net"].mean()
W=np.zeros((T,N)); W[:,0]=1; x=core.bt_weights(p,W,fee_bps=5,slip=np.zeros((T,N)))
hold=np.prod(1+x["gross"]); assert abs(hold-p.c[-1,0]/p.o[1,0])<1e-3*hold, (hold,p.c[-1,0]/p.o[1,0])
assert abs(x["cost"].sum()-5e-4)<1e-9,x["cost"].sum(); assert abs(x["fund"].sum()-1e-4*len(range(8,T,8)))<1e-6
print("buy&hold, cost once, funding sign ok")
