"""US frozen rules at realistic cost: real SQQQ/SOXS bars, measured spreads, per-share commission, 25k. Saves daily series 2016..2026-03, then causal Apr-Dec 2026."""
import sys; sys.path[:0]=["work/v_exec","lib","work/usfinal"]; from sim import *
SS=[S(t,fixhalf=True) for t in PAIR]; out={"days":DAY}
V=dict(full_inv=dict(inv=True),full_inv_cash=dict(inv=True,cash=True),long_cash=dict(inv=True,short=False,cash=True),dip_only=dict(mom=False,cash=True))
for n,k in V.items():
    R=port(SS,br=LOW,sp="meas",stale=False,delay=1,**k); line(n,R); out[n]=R["ret"]
    r=R["ret"]; print("   years"," ".join(f"{y}:{100*r[YR==y].mean():.2f}" for y in range(2016,2027)))
out["bh"]=np.mean([s.bh-1 if abs(s.bh.mean())>.5 else s.bh for s in SS],0); np.savez("work/final/us_real.npz",**out)
