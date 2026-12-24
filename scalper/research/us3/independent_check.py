import sys; sys.dont_write_bytecode=True; sys.path[:0]=["work/imp3/rev_ind"]
import sim as S,numpy as np
r=S.both(mom=False,events=False,stop=False)[0]; np.savez("work/imp3/ver/ind.npz",d=S.D.astype("datetime64[D]"),r=r); print("independent simulator, one decision a day:",S.stats(r)); r2=S.both(mom=False,events=False,stop=False,costmult=2)[0]; print("2x cost",S.stats(r2))
z=np.load("work/imp3/lead/SIMPLE_REAL.npz"); d=S.D.astype("datetime64[D]"); i=np.isin(z["d"],d)&(z["d"]>=np.datetime64("2010-04-09")); j=np.searchsorted(d,z["d"][i]); x=z["dip_s6"][i]; print("mine",100*x.mean(),"theirs on the same days",100*r[j].mean(),"corr",np.corrcoef(x,r[j])[0,1])
