"""per-sleeve daily returns of the recommended version (inverse ETFs + cash rule, realistic costs) 2016-01..2026-12-21 -> us_sleeves.npz"""
import sys; sys.path[:0]=["work/v_exec","lib","work/usfinal","/home/user/My-owns"]; import numpy as np
from sim import *; from scalper import us_core as U
SS=[S(t,fixhalf=True) for t in PAIR]; K0=dict(br=LOW,sp="meas",stale=False,delay=1,inv=True,cash=True)
A=np.array([sim(s,**K0)["ret"] for s in SS]); V=np.array([s.bh for s in SS])
ref=np.load("work/final/us_real.npz")["full_inv_cash"]; print("matches us_real",np.abs(A.mean(0)-ref).max())
for f in(2.5e-4,3.5e-4,5e-4): r=np.mean([sim(s,br=None,sp="none",flat=f,stale=False,delay=1,inv=True,cash=True)["ret"] for s in SS],0); print("flat",f,"dev/hold mean %",[round(100*r[q].mean(),3) for q in(DAY<H,DAY>=H)],"measured",[round(100*ref[q].mean(),3) for q in(DAY<H,DAY>=H)])
np.savez("work/final/us_sl_a.npz",d=DAY,A=A,V=V)
